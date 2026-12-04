import json
from types import SimpleNamespace
from uuid import UUID

from fastapi.testclient import TestClient

from app.core.mqtt_config import MqttConfig
from app.main import create_app
from app.mqtt.bridge import MqttBridge
from app.schemas.messaging import CommandRequest, Telemetry
from app.services.state import RuntimeState


def sample(room="living-room"):
    devices = {
        "living-room": [("living-room-lamp", 12), ("living-room-ac", 750)],
        "bedroom": [("bedroom-lamp", 12), ("bedroom-ac", 500)],
        "kitchen": [("kitchen-lamp", 10), ("kitchen-fan", 45)],
    }
    return {"schema_version": 1, "message_type": "telemetry", "node_id": "ecohome-esp32-01",
            "room_id": room, "sequence": 1, "uptime_ms": 5000, "wifi_connected": True,
            "temperature_c": 24.0, "humidity_pct": 40.0, "light_lux": None,
            "motion_detected": False,
            "devices": [{"device_id": ident, "rated_power_w": watts, "is_on": False}
                        for ident, watts in devices[room]]}


def message(topic, payload):
    return SimpleNamespace(topic=topic, payload=json.dumps(payload).encode())


def test_receive_telemetry_assigns_real_utc_receipt_and_rejects_bad_topic_or_payload():
    state = RuntimeState()
    bridge = MqttBridge(MqttConfig(), state)
    topic = "ecohome/v1/telemetry/living-room"
    bridge._on_message(None, None, message(topic, sample()))
    assert len(state.latest()) == 1
    record = state.latest()[0]
    assert record["received_at_utc"].endswith("+00:00")
    assert record["light_lux"] is None
    bad = sample("bedroom")
    bridge._on_message(None, None, message(topic, bad))
    assert len(state.latest()) == 1
    bad = sample()
    bad["temperature_c"] = float("nan")
    bridge._on_message(None, None, message(topic, bad))
    assert state.latest()[0] == record
    bad = sample()
    bad["devices"][0]["rated_power_w"] = 999
    bridge._on_message(None, None, message(topic, bad))
    assert state.latest()[0] == record


def test_command_publish_topic_payload_and_ack():
    state = RuntimeState()
    bridge = MqttBridge(MqttConfig(), state)
    published = []

    class FakeClient:
        def publish(self, topic, payload, qos, retain):
            published.append((topic, json.loads(payload), qos, retain))
            return SimpleNamespace(rc=0)

    bridge._client = FakeClient()
    bridge._set_status("connected")
    command_id = bridge.publish_command(CommandRequest(device_id="kitchen-fan", is_on=True))
    UUID(command_id)
    topic, payload, qos, retain = published[0]
    assert topic == "ecohome/v1/commands/kitchen-fan"
    assert payload == {"schema_version": 1, "message_type": "command", "command_id": command_id,
                       "device_id": "kitchen-fan", "is_on": True}
    assert (qos, retain) == (1, False)
    ack = {**payload, "message_type": "command_ack", "node_id": "ecohome-esp32-01", "ok": True}
    bridge._on_message(None, None, message("ecohome/v1/acks", ack))
    assert state.ack(command_id)["ok"] is True


def test_api_when_broker_unconfigured():
    app = create_app(MqttConfig(), RuntimeState())
    with TestClient(app) as client:
        assert client.get("/api/telemetry/latest").json()["rooms"] == []
        assert client.get("/api/status").json()["mqtt"]["connection"] == "unconfigured"
        assert len(client.get("/api/rooms").json()["rooms"]) == 3
        response = client.post("/api/commands", json={"device_id": "kitchen-fan", "is_on": True})
        assert response.status_code == 503
        assert client.post("/api/commands", json={"device_id": "wrong", "is_on": True}).status_code == 422
        assert client.get("/api/commands/unknown").status_code == 404


def test_snapshot_is_bounded_and_restored(tmp_path):
    path = tmp_path / "latest-telemetry.json"
    state = RuntimeState(path)
    for room in ("living-room", "bedroom", "kitchen"):
        state.receive_telemetry(Telemetry.model_validate(sample(room)))
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["schema_version"] == 1
    assert len(saved["rooms"]) == 3
    assert state.persistence_status == "ok"
    restored = RuntimeState(path)
    assert {r["room_id"] for r in restored.latest()} == {"living-room", "bedroom", "kitchen"}
    assert all(r["fresh"] for r in restored.rooms())


def test_restored_old_sample_is_not_fresh(tmp_path):
    path = tmp_path / "latest-telemetry.json"
    record = {**sample(), "received_at_utc": "2020-01-01T00:00:00+00:00"}
    path.write_text(json.dumps({"schema_version": 1, "rooms": [record]}), encoding="utf-8")
    restored = RuntimeState(path)
    living = restored.rooms()[0]
    assert living["telemetry"]["sequence"] == 1
    assert living["fresh"] is False
    assert living["age_seconds"] > 15


def test_websocket_pushes_accepted_telemetry_and_denies_other_origin():
    app = create_app(MqttConfig(), RuntimeState())
    with TestClient(app) as client:
        with client.websocket_connect("/ws/telemetry") as socket:
            assert socket.receive_json() == {"type": "snapshot", "rooms": []}
            app.state.runtime.receive_telemetry(Telemetry.model_validate(sample()))
            update = socket.receive_json()
            assert update["type"] == "telemetry" and update["room"]["room_id"] == "living-room"
            assert client.get("/api/status").json()["fresh_rooms"] == 1
            assert client.get("/api/rooms").json()["rooms"][0]["fresh"] is True
        assert client.get("/api/status").json()["websocket_clients"] == 0
        from starlette.websockets import WebSocketDisconnect
        import pytest
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/ws/telemetry", headers={"Origin": "https://example.com"}):
                pass


def test_subscription_acknowledgements_are_reported():
    bridge = MqttBridge(MqttConfig(), RuntimeState())

    class FakeClient:
        def __init__(self):
            self.mid = 0
        def subscribe(self, _topic, qos):
            assert qos == 1
            self.mid += 1
            return 0, self.mid

    fake = FakeClient()
    bridge._on_connect(fake, None, None, 0, None)
    assert bridge.diagnostics()["connection"] == "connected"
    assert bridge.diagnostics()["confirmed_subscriptions"] == []
    for mid in (1, 2, 3):
        bridge._on_subscribe(fake, None, mid, [SimpleNamespace(is_failure=False)], None)
    bridge._on_subscribe(fake, None, 4, [SimpleNamespace(is_failure=True)], None)
    info = bridge.diagnostics()
    assert len(info["confirmed_subscriptions"]) == 3
    assert info["failed_subscriptions"] == ["ecohome/v1/acks"]
    bridge._on_disconnect(fake, None, None, 0, None)
    assert bridge.diagnostics()["confirmed_subscriptions"] == []


def test_mqtt_callback_to_memory_snapshot_and_websocket(tmp_path):
    path = tmp_path / "latest-telemetry.json"
    state = RuntimeState(path)
    app = create_app(MqttConfig(), state)
    with TestClient(app) as client:
        with client.websocket_connect("/ws/telemetry") as socket:
            assert socket.receive_json()["type"] == "snapshot"
            app.state.mqtt._on_message(None, None,
                                       message("ecohome/v1/telemetry/kitchen", sample("kitchen")))
            pushed = socket.receive_json()
            assert pushed["type"] == "telemetry" and pushed["room"]["room_id"] == "kitchen"
            latest = client.get("/api/telemetry/latest").json()["rooms"]
            assert len(latest) == 1 and latest[0]["room_id"] == "kitchen"
            assert client.get("/api/status").json()["persistence"] == "ok"
            saved = json.loads(path.read_text(encoding="utf-8"))
            assert saved["rooms"][0]["received_at_utc"] == latest[0]["received_at_utc"]
