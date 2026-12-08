"""Fixture tests for automatic mode negotiation and safe priority handling."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.mqtt_config import MqttConfig
from app.main import create_app
from app.mqtt.bridge import SENSOR_ACK_TOPIC
from app.schemas.messaging import SensorAck, Telemetry
from app.services.energy import EnergyService
from app.services.schedule import ScheduleService
from app.services.simulation_negotiator import SimulationNegotiator
from app.services.state import RuntimeState
from test_advisor import StubModel, sample as advisor_sample
from test_simulation import sample


def test_automatic_mode_requires_fresh_v2_ack_and_telemetry():
    state = RuntimeState()
    sent = []
    seconds = [0.0]
    def publish(command):
        command_id = str(uuid4())
        state.register_sensor_command(command_id, command)
        sent.append(command)
        return command_id
    mqtt = SimpleNamespace(sensor_control_ready=False, publish_sensor_command=publish)
    negotiation = SimulationNegotiator(state, mqtt, monotonic=lambda: seconds[0])
    negotiation.tick()
    assert not sent
    for room in ("living-room", "bedroom", "kitchen"):
        state.receive_telemetry(Telemetry.model_validate(sample(room)))
    negotiation.tick()
    assert not sent  # MQTT ack subscription is mandatory.
    mqtt.sensor_control_ready = True
    negotiation.tick()
    assert len(sent) == 1 and sent[0].mode == "simulation"
    assert negotiation.view()["status"] == "awaiting_ack"
    assert state.receive_sensor_ack(SensorAck.model_validate({
        "schema_version": 2, "message_type": "sensor_ack", "node_id": "ecohome-esp32-01",
        "command_id": negotiation.command_id, "operation": "mode", "room_id": "", "sensor": "",
        "mode": "simulation", "ok": True}))
    negotiation.tick()
    assert negotiation.view()["status"] == "awaiting_telemetry"
    for room in ("living-room", "bedroom", "kitchen"):
        row = sample(room, mode="simulation")
        row["sequence"] = 2
        state.receive_telemetry(Telemetry.model_validate(row))
    negotiation.tick()
    assert negotiation.view()["status"] == "confirmed"
    for room in ("living-room", "bedroom", "kitchen"):
        row = sample(room, mode="live")  # A firmware reboot returns to raw protocol mode.
        row["sequence"] = 3
        state.receive_telemetry(Telemetry.model_validate(row))
    negotiation.tick()
    assert len(sent) == 2 and negotiation.view()["status"] == "awaiting_ack"
    mqtt.sensor_control_ready = False
    negotiation.tick()
    assert negotiation.view()["status"] == "waiting_for_esp32"


def test_persisted_snapshot_cannot_confirm_mode_without_new_session_samples(tmp_path):
    path = tmp_path / "latest.json"
    original = RuntimeState(path)
    for room in ("living-room", "bedroom", "kitchen"):
        original.receive_telemetry(Telemetry.model_validate(sample(room, mode="simulation")))
    restored = RuntimeState(path)
    assert restored.confirmed_sensor_mode() == "unknown"
    sent = []
    mqtt = SimpleNamespace(sensor_control_ready=True, publish_sensor_command=lambda command: sent.append(command))
    negotiation = SimulationNegotiator(restored, mqtt)
    negotiation.tick()
    assert not sent
    for room in ("living-room", "bedroom", "kitchen"):
        row = sample(room, mode="simulation")
        row["sequence"] = 2
        restored.receive_telemetry(Telemetry.model_validate(row))
    assert restored.confirmed_sensor_mode() == "simulation"


def test_schedule_crosses_21_only_on_virtual_time_and_reports_manual_skip():
    published = []
    energy = EnergyService(None)
    service = ScheduleService(None, energy, lambda command: published.append(command) or str(uuid4()))
    service.schedules = [item for item in service.schedules if item["time"] == "21:00"]
    from test_schedule import clock, rooms
    service.manual_override("bedroom-ac")
    service.tick(clock("2026-12-08T20:59:00+07:00"), rooms(), True)
    service.tick(clock("2026-12-08T21:01:00+07:00"), rooms(), True)
    assert not published
    assert "prioritas manual aktif" in energy.activity(5)[0]["message"]
    service.release("bedroom-ac")
    service.tick(clock("2026-12-09T20:59:00+07:00", epoch=1), rooms(), True)
    service.tick(clock("2026-12-09T21:01:00+07:00", epoch=1), rooms(), True)
    assert len(published) == 1 and published[0].device_id == "bedroom-ac"


def test_manual_expiry_and_release_do_not_publish_or_enable_automation(tmp_path):
    published = []
    service = ScheduleService(tmp_path, EnergyService(None), lambda command: published.append(command))
    service.set_manual_duration(0)
    service.manual_override("living-room-lamp")
    assert service.view()["manual_expires_at"]["living-room-lamp"] is None
    service.set_manual_duration(30)
    service.manual_override("bedroom-ac")
    service.manual_expires_at["bedroom-ac"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    assert not service.is_held("bedroom-ac")
    service.release_all()
    assert service.view()["manual_holds"] == [] and not published
    app = create_app(MqttConfig(), RuntimeState())
    with TestClient(app) as client:
        app.state.automation.set_mode("kitchen-fan", "manual")
        app.state.schedule.manual_override("kitchen-fan")
        assert client.post("/api/schedules/release/kitchen-fan").status_code == 200
        assert app.state.automation.config()["modes"]["kitchen-fan"] == "manual"
        assert client.put("/api/schedules/manual-duration", json={"minutes": 0}).json()["manual_hold_minutes"] == 0


def test_ai_takeover_requires_consent_and_keeps_hold_on_failed_publish():
    state = RuntimeState()
    app = create_app(MqttConfig(), state)
    app.state.advisor._model = StubModel()
    app.state.advisor._reason = None
    with TestClient(app) as client:
        app.state.mqtt._set_status("connected")
        state.receive_telemetry(advisor_sample(on=True))
        app.state.schedule.manual_override("living-room-lamp")
        app.state.schedule.manual_override("bedroom-ac")
        assert client.post("/api/ai/recommendations/living-room-lamp/apply").status_code == 409
        assert client.post("/api/ai/recommendations/living-room-lamp/apply", json={"takeover_priority": True}).status_code == 503
        assert app.state.schedule.is_held("living-room-lamp")
        assert set(app.state.schedule.view()["manual_holds"]) == {"living-room-lamp", "bedroom-ac"}
        app.state.mqtt._client = SimpleNamespace(publish=lambda *args, **kwargs: SimpleNamespace(rc=0),
                                                 disconnect=lambda: None, loop_stop=lambda: None)
        response = client.post("/api/ai/recommendations/living-room-lamp/apply", json={"takeover_priority": True})
        assert response.status_code == 202
        assert set(app.state.schedule.view()["manual_holds"]) == {"living-room-lamp", "bedroom-ac"}
        assert app.state.schedule.is_held("living-room-lamp")
        assert client.post("/api/ai/recommendations/living-room-lamp/apply", json={"takeover_priority": True}).status_code == 409
        with state._lock:
            state._rooms["living-room"]["received_at_utc"] = (datetime.now(timezone.utc) - timedelta(seconds=20)).isoformat()
        assert client.post("/api/ai/recommendations/living-room-lamp/apply", json={"takeover_priority": True}).status_code == 409


def test_offline_device_sensor_and_ai_actions_are_rejected_without_publication():
    state = RuntimeState()
    app = create_app(MqttConfig(), state)
    app.state.advisor._model = StubModel()
    app.state.advisor._reason = None
    published = []
    with TestClient(app) as client:
        app.state.mqtt._client = SimpleNamespace(
            publish=lambda *args, **kwargs: published.append(args) or SimpleNamespace(rc=0),
            disconnect=lambda: None, loop_stop=lambda: None)
        app.state.mqtt._set_status("connected")
        app.state.mqtt._confirmed_subscriptions.add(SENSOR_ACK_TOPIC)
        for room in ("living-room", "bedroom", "kitchen"):
            row = sample(room, mode="simulation")
            if room == "living-room":
                row["devices"][0]["is_on"] = True
                row["light_lux"] = row["raw_sensors"]["light_lux"] = 500.0
            state.receive_telemetry(Telemetry.model_validate(row))
        assert any(item["device_id"] == "living-room-lamp"
                   for item in client.get("/api/ai/recommendations").json()["recommendations"])
        with state._lock:
            state._rooms["living-room"]["received_at_utc"] = (
                datetime.now(timezone.utc) - timedelta(seconds=20)).isoformat()
        assert client.post("/api/commands", json={"device_id": "living-room-lamp", "is_on": False}).status_code == 409
        assert client.post("/api/simulation/commands", json={
            "operation": "set", "room_id": "living-room", "sensor": "light_lux", "value": 200}).status_code == 409
        assert client.post("/api/ai/recommendations/living-room-lamp/apply").status_code == 409
        assert published == []
        app.state.mqtt._set_status("disconnected")
        assert client.post("/api/commands", json={"device_id": "living-room-lamp", "is_on": False}).status_code == 503
        assert client.post("/api/simulation/commands", json={
            "operation": "clear", "room_id": "living-room", "sensor": "light_lux"}).status_code == 503
        assert client.post("/api/ai/recommendations/living-room-lamp/apply").status_code == 409
        assert published == []


def test_v2_device_command_requires_confirmed_simulation_mode():
    state = RuntimeState()
    app = create_app(MqttConfig(), state)
    published = []
    with TestClient(app) as client:
        app.state.mqtt._client = SimpleNamespace(
            publish=lambda *args, **kwargs: published.append(args) or SimpleNamespace(rc=0),
            disconnect=lambda: None, loop_stop=lambda: None)
        app.state.mqtt._set_status("connected")
        for room in ("living-room", "bedroom", "kitchen"):
            state.receive_telemetry(Telemetry.model_validate(sample(room, mode="live")))
        assert client.post("/api/commands", json={"device_id": "living-room-lamp", "is_on": True}).status_code == 409
        assert published == []
        for room in ("living-room", "bedroom", "kitchen"):
            row = sample(room, mode="simulation")
            row["sequence"] = 4
            row["uptime_ms"] = 10000
            state.receive_telemetry(Telemetry.model_validate(row))
        assert client.post("/api/commands", json={"device_id": "living-room-lamp", "is_on": True}).status_code == 202
        assert len(published) == 1


def test_restored_snapshot_cannot_authorize_device_or_ai_action(tmp_path):
    path = tmp_path / "latest-telemetry.json"
    RuntimeState(path).receive_telemetry(advisor_sample(on=True))
    state = RuntimeState(path)
    app = create_app(MqttConfig(), state)
    app.state.advisor._model = StubModel()
    app.state.advisor._reason = None
    with TestClient(app) as client:
        app.state.mqtt._client = SimpleNamespace(publish=lambda *args, **kwargs: SimpleNamespace(rc=0),
                                                 disconnect=lambda: None, loop_stop=lambda: None)
        app.state.mqtt._set_status("connected")
        assert client.post("/api/commands", json={"device_id": "living-room-lamp", "is_on": False}).status_code == 409
        assessments = client.get("/api/ai/recommendations").json()["assessments"]
        lamp = next(item for item in assessments if item["device_id"] == "living-room-lamp")
        assert lamp["status"] == "skipped" and lamp["reason"] == "Telemetri sesi ini belum tersedia"
        assert client.post("/api/ai/recommendations/living-room-lamp/apply").status_code == 409
