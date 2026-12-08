"""Phase 05 accounting and automation tests use validated samples, not Wokwi."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.mqtt_config import MqttConfig
from app.main import create_app
from app.schemas.energy import AutomationConfig
from app.schemas.messaging import DEVICE_IDS, ROOM_DEVICES, Telemetry
from app.services.automation import AutomationService
from app.services.energy import EnergyService, WIB
from app.services.state import RuntimeState


def sample(room="living-room", *, sequence=1, uptime_ms=5000, on=None,
           lux=500.0, temp=24.0, motion=False):
    on = on or {}
    return Telemetry.model_validate({
        "schema_version": 1, "message_type": "telemetry", "node_id": "ecohome-esp32-01",
        "room_id": room, "sequence": sequence, "uptime_ms": uptime_ms,
        "wifi_connected": True, "temperature_c": temp, "humidity_pct": 40,
        "light_lux": lux, "motion_detected": motion,
        "devices": [{"device_id": device, "rated_power_w": power,
                     "is_on": on.get(device, False)}
                    for device, power in ROOM_DEVICES[room]],
    })


def record(room="living-room", *, at=None, **kwargs):
    result = sample(room, **kwargs).model_dump(mode="json")
    result["received_at_utc"] = at.isoformat()
    return result


def today_noon():
    return datetime.now(WIB).replace(hour=12, minute=0, second=0, microsecond=0).astimezone(timezone.utc)


def test_all_six_devices_are_1329_watts():
    state = RuntimeState()
    for room in ROOM_DEVICES:
        state.receive_telemetry(sample(room, on={device: True for device, _ in ROOM_DEVICES[room]}))
    service = EnergyService(None)
    assert service.summary(state.rooms(), True)["current_power_w"] == 1329
    assert [row["current_power_w"] for row in service.breakdown(state.rooms(), True)["rooms"]] == [762, 512, 55]
    assert service.summary(state.rooms(), False)["current_power_w"] is None


def test_one_hour_750_w_and_cost():
    service = EnergyService(None)
    start = today_noon()
    for index in range(721):
        service.ingest(record(at=start + timedelta(seconds=index * 5),
                              sequence=index * 3 + 1, uptime_ms=(index + 1) * 5000,
                              on={"living-room-ac": True}))
    rows = service.breakdown([], False)["devices"]
    ac = next(row for row in rows if row["device_id"] == "living-room-ac")
    assert ac["today_duration_seconds"] == 3600
    assert ac["today_kwh"] == 0.75
    assert ac["today_cost_rp"] == 1125
    assert service.history("hourly", 24)["points"][-1]["energy_kwh"] == 0.75
    assert service.history("daily", 14)["points"][-1]["energy_kwh"] == 0.75


def test_duplicate_transition_and_offline_gap_are_not_counted():
    service = EnergyService(None)
    start = today_noon()
    def add(seconds, sequence, on):
        service.ingest(record(at=start + timedelta(seconds=seconds), sequence=sequence * 3 - 2,
                              uptime_ms=5000 + seconds * 1000,
                              on={"living-room-lamp": on}))
    add(0, 1, True)
    add(5, 2, True)
    add(5, 2, True)  # duplicate message
    add(10, 3, False)  # unknown transition interval
    add(15, 4, True)  # unknown transition interval
    add(20, 5, True)
    add(60, 6, True)  # offline gap: both room devices unknown
    lamp = next(row for row in service.breakdown([], False)["devices"] if row["device_id"] == "living-room-lamp")
    assert lamp["today_duration_seconds"] == 10
    assert lamp["today_kwh"] == pytest.approx(12 * 10 / 3_600_000)
    summary = service.summary([], False)
    assert summary["unknown_intervals"] == 4
    assert summary["unknown_device_seconds"] == 90  # 5 + 5 transitions, 40 * 2 gap


def test_missed_room_sample_and_short_mqtt_disconnect_break_continuity():
    service = EnergyService(None)
    start = today_noon()
    for seconds, sequence in ((0, 1), (5, 4), (15, 10)):
        service.ingest(record(at=start + timedelta(seconds=seconds), sequence=sequence,
                              uptime_ms=5000 + seconds * 1000,
                              on={"living-room-ac": True}))
    service.mark_disconnected()
    for seconds, sequence in ((20, 13), (25, 16)):
        service.ingest(record(at=start + timedelta(seconds=seconds), sequence=sequence,
                              uptime_ms=5000 + seconds * 1000,
                              on={"living-room-ac": True}))
    ac = next(row for row in service.breakdown([], False)["devices"]
              if row["device_id"] == "living-room-ac")
    assert ac["today_duration_seconds"] == 10
    assert service.summary([], False)["unknown_device_seconds"] == 30  # 10s and 5s, two devices


def test_restart_recovery_and_bounded_files(tmp_path):
    start = today_noon()
    first = EnergyService(tmp_path)
    first.ingest(record(at=start, sequence=1, uptime_ms=5000, on={"living-room-ac": True}))
    first.ingest(record(at=start + timedelta(seconds=5), sequence=4, uptime_ms=10000,
                        on={"living-room-ac": True}))
    first.set_tariff(2000)
    first.log_activity("test", "Local activity")
    restored = EnergyService(tmp_path)
    assert restored.tariff()["tariff_rp_per_kwh"] == 2000
    assert restored.summary([], False)["unresolved_restart_rooms"] == 1
    restored.ingest(record(at=start + timedelta(seconds=10), sequence=7, uptime_ms=15000,
                           on={"living-room-ac": True}))
    restored.ingest(record(at=start + timedelta(seconds=15), sequence=10, uptime_ms=20000,
                           on={"living-room-ac": True}))
    ac = next(row for row in restored.breakdown([], False)["devices"] if row["device_id"] == "living-room-ac")
    assert ac["today_duration_seconds"] == 10  # restart gap was not counted
    assert restored.summary([], False)["unknown_device_seconds"] == 10
    assert restored.activity()[0]["message"] == "Local activity"
    assert {file.name for file in tmp_path.iterdir()} >= {
        "energy-hourly.csv", "device-usage.csv", "energy-meta.json",
        "energy-settings.json", "activity.json",
    }


def test_automation_rules_pending_cooldown_and_manual_override():
    energy = EnergyService(None)
    published = []
    connected = True
    def publish(command):
        published.append((command.device_id, command.is_on))
        return f"command-{len(published)}"
    auto = AutomationService(None, energy, publish, lambda: connected)
    fresh = record(at=datetime.now(timezone.utc), sequence=1, uptime_ms=5000,
                   lux=100, temp=31, motion=True)
    auto.evaluate(fresh)
    assert published == []  # disabled by default
    config = AutomationConfig(enabled=True,
                              modes={device: "automatic" for devices in ROOM_DEVICES.values()
                                     for device, _ in devices})
    auto.update(config)
    auto.evaluate(fresh)
    assert published == [("living-room-lamp", True), ("living-room-ac", True)]
    auto.evaluate(fresh)
    assert len(published) == 2  # pending and cooldown prevent repeats
    auto.on_ack({"command_id": "command-1", "device_id": "living-room-lamp",
                 "is_on": True, "ok": True})
    assert energy.activity()[0]["kind"] == "command_confirmed"
    auto.manual_override("living-room-lamp")
    assert auto.config()["modes"]["living-room-lamp"] == "manual"
    assert any(item["kind"] == "manual_override" for item in energy.activity())
    connected = False
    auto.evaluate(record(at=datetime.now(timezone.utc), sequence=2, uptime_ms=10000,
                         lux=500, temp=25, motion=False,
                         on={"living-room-lamp": True, "living-room-ac": True}))
    assert len(published) == 2
    connected = True
    stale = record(at=datetime.now(timezone.utc) - timedelta(seconds=20), sequence=3,
                   uptime_ms=15000, lux=500, temp=25, motion=False,
                   on={"living-room-lamp": True, "living-room-ac": True})
    auto.evaluate(stale)
    assert len(published) == 2


def test_no_motion_alone_never_turns_off_and_superseded_ack_is_logged():
    energy = EnergyService(None)
    sent = []
    def publish(command):
        sent.append((command.device_id, command.is_on))
        return f"id-{len(sent)}"
    auto = AutomationService(None, energy, publish, lambda: True)
    auto.update(AutomationConfig(enabled=True, modes={device: "automatic" for device in DEVICE_IDS}))
    auto.evaluate(record(at=datetime.now(timezone.utc), sequence=1, uptime_ms=5000,
                         lux=300, temp=28, motion=False,
                         on={"living-room-lamp": True, "living-room-ac": True}))
    assert sent == []
    auto.evaluate(record(at=datetime.now(timezone.utc), sequence=2, uptime_ms=10000,
                         lux=100, temp=31, motion=True))
    assert len(sent) == 2
    auto.manual_override("living-room-lamp")
    auto.note_manual("manual-1", "living-room-lamp", False)
    auto.on_ack({"command_id": "id-1", "device_id": "living-room-lamp", "is_on": True, "ok": True})
    auto.on_ack({"command_id": "manual-1", "device_id": "living-room-lamp", "is_on": False, "ok": True})
    confirmed = {item["command_id"] for item in energy.activity() if item["kind"] == "command_confirmed"}
    assert confirmed == {"id-1", "manual-1"}
    auto.on_ack({"command_id": "id-2", "device_id": "living-room-ac", "is_on": True, "ok": True})
    auto.evaluate(record(at=datetime.now(timezone.utc), sequence=3, uptime_ms=15000,
                         lux=100, temp=31, motion=True))
    assert len(sent) == 2  # cooldown after acknowledged command


def test_energy_api_validation_and_manual_command_mode(tmp_path):
    state = RuntimeState(tmp_path / "latest-telemetry.json")
    app = create_app(MqttConfig(), state)
    with TestClient(app) as client:
        assert client.get("/api/energy/summary").json()["today_kwh"] == 0
        assert client.get("/api/energy/history").json()["points"] == []
        assert len(client.get("/api/energy/breakdown").json()["devices"]) == 6
        assert client.put("/api/energy/settings", json={"tariff_rp_per_kwh": -1}).status_code == 422
        assert client.put("/api/energy/settings", json={"tariff_rp_per_kwh": 1750}).json()["is_simulation_tariff"]
        config = client.get("/api/automation").json()
        assert config["enabled"] is False
        config["enabled"] = True
        config["modes"]["living-room-lamp"] = "automatic"
        config.pop("pending_devices")
        config.pop("persistence")
        assert client.put("/api/automation", json=config).status_code == 200
        assert client.put("/api/automation/devices/unknown", json={"mode": "automatic"}).status_code == 404
        app.state.mqtt._client = SimpleNamespace(publish=lambda *args, **kwargs: SimpleNamespace(rc=0),
                                                 disconnect=lambda: None, loop_stop=lambda: None)
        app.state.mqtt._set_status("connected")
        state.receive_telemetry(sample())
        sent = client.post("/api/commands", json={"device_id": "living-room-lamp", "is_on": True})
        assert sent.status_code == 202
        assert client.get("/api/automation").json()["modes"]["living-room-lamp"] == "manual"
        assert any(event["kind"] == "manual_override" for event in client.get("/api/activity").json()["events"])
    assert (tmp_path / "automation.json").is_file()
