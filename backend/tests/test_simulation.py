"""Contract and correlation checks; firmware effects are tested separately in Wokwi."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.mqtt_config import MqttConfig
from app.main import create_app
from app.mqtt.bridge import SENSOR_ACK_TOPIC
from app.schemas.messaging import SensorAck, SensorCommandRequest, Telemetry
from app.services.state import RuntimeState


def sample(room="living-room", mode="live", overridden=False):
    devices = {
        "living-room": [("living-room-lamp", 12), ("living-room-ac", 750)],
        "bedroom": [("bedroom-lamp", 12), ("bedroom-ac", 500)],
        "kitchen": [("kitchen-lamp", 10), ("kitchen-fan", 45)],
    }
    return {"schema_version": 2, "message_type": "telemetry", "node_id": "ecohome-esp32-01",
            "room_id": room, "sequence": 1, "uptime_ms": 5000, "wifi_connected": True,
            "sensor_mode": mode,
            "temperature_c": 30.0 if overridden else 24.0, "humidity_pct": 40.0,
            "light_lux": 300.0, "motion_detected": False,
            "raw_sensors": {"temperature_c": 24.0, "humidity_pct": 40.0,
                            "light_lux": 300.0, "motion_detected": False},
            "sensor_sources": {"temperature_c": "override" if overridden else "raw",
                               "humidity_pct": "raw", "light_lux": "raw", "motion_detected": "raw"},
            "devices": [{"device_id": ident, "rated_power_w": watts, "is_on": False}
                        for ident, watts in devices[room]]}


def test_v2_telemetry_requires_consistent_raw_and_effective_values():
    Telemetry.model_validate(sample())
    Telemetry.model_validate(sample(mode="simulation", overridden=True))
    invalid = sample(overridden=True)
    with pytest.raises(ValidationError):
        Telemetry.model_validate(invalid)  # Live mode cannot claim an override.
    invalid = sample()
    invalid["temperature_c"] = 30.0
    with pytest.raises(ValidationError):
        Telemetry.model_validate(invalid)  # Raw source must equal raw reading.
    invalid = sample()
    invalid["raw_sensors"]["humidity_pct"] = float("nan")
    with pytest.raises(ValidationError):
        Telemetry.model_validate(invalid)


@pytest.mark.parametrize("body", [
    {"operation": "set", "room_id": "living-room", "sensor": "temperature_c", "value": 90},
    {"operation": "set", "room_id": "bedroom", "sensor": "motion_detected", "value": 1},
    {"operation": "clear", "room_id": "kitchen", "sensor": "light_lux", "value": 20},
    {"operation": "mode", "mode": "simulation", "room_id": "kitchen"},
])
def test_sensor_command_rejects_bad_ranges_and_shapes(body):
    with pytest.raises(ValidationError):
        SensorCommandRequest.model_validate(body)


def test_api_only_publishes_with_fresh_v2_telemetry_and_matches_esp32_ack():
    state = RuntimeState()
    app = create_app(MqttConfig(), state)
    published = []

    class FakeClient:
        def publish(self, topic, payload, qos, retain):
            import json
            published.append((topic, json.loads(payload), qos, retain))
            return SimpleNamespace(rc=0)
        def disconnect(self):
            pass
        def loop_stop(self):
            pass

    with TestClient(app) as client:
        for room in ("living-room", "bedroom", "kitchen"):
            state.receive_telemetry(Telemetry.model_validate(sample(room)))
        assert client.get("/api/simulation/state").json()["mode"] == "live"
        assert client.post("/api/simulation/commands", json={"operation": "mode", "mode": "simulation"}).status_code == 503
        app.state.mqtt._client = FakeClient()
        app.state.mqtt._set_status("connected")
        app.state.mqtt._confirmed_subscriptions.add(SENSOR_ACK_TOPIC)
        assert client.post("/api/simulation/commands", json={"operation": "set", "room_id": "living-room",
                "sensor": "temperature_c", "value": 30}).status_code == 409
        response = client.post("/api/simulation/commands", json={"operation": "mode", "mode": "simulation"})
        assert response.status_code == 202
        command_id = response.json()["command_id"]
        assert published[-1][0] == "ecohome/v2/sensor-control"
        assert published[-1][2:] == (1, False)
        assert client.get(f"/api/simulation/commands/{command_id}").status_code == 404
        bad = {"schema_version": 2, "message_type": "sensor_ack", "node_id": "ecohome-esp32-01",
               "command_id": command_id, "operation": "mode", "room_id": "", "sensor": "",
               "mode": "live", "ok": True}
        assert not state.receive_sensor_ack(SensorAck.model_validate(bad))
        good = {**bad, "mode": "simulation"}
        assert state.receive_sensor_ack(SensorAck.model_validate(good))
        assert client.get(f"/api/simulation/commands/{command_id}").json()["ok"] is True
        for room in ("living-room", "bedroom", "kitchen"):
            changed = sample(room, mode="simulation", overridden=room == "living-room")
            changed["sequence"] = 2
            state.receive_telemetry(Telemetry.model_validate(changed))
        status = client.get("/api/simulation/state").json()
        assert status["confirmed"] and status["mode"] == "simulation"
        result = client.post("/api/simulation/commands", json={"operation": "set", "room_id": "bedroom",
                "sensor": "motion_detected", "value": True})
        assert result.status_code == 202
        assert published[-1][1]["value"] is True
