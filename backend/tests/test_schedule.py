"""Deterministic crossing, dedupe, priority and API checks; no live ESP32 implied."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.mqtt_config import MqttConfig
from app.main import create_app
from app.schemas.schedule import ScheduleInput
from app.services.energy import EnergyService
from app.services.schedule import ScheduleService
from app.services.state import RuntimeState


def clock(at, *, epoch=0, ready=True, playing=True, speed=60, mode="simulation"):
    return {"now": at, "epoch": epoch, "ready": ready, "playing": playing, "speed": speed, "mode": mode}


def rooms():
    return [{"room_id": room, "fresh": True,
             "telemetry": {"devices": [{"device_id": device} for device in devices]}}
            for room, devices in (("living-room", ("living-room-lamp", "living-room-ac")),
                                  ("bedroom", ("bedroom-lamp", "bedroom-ac")),
                                  ("kitchen", ("kitchen-lamp", "kitchen-fan")))]


def test_crossing_multi_device_ack_dedup_and_manual_priority(tmp_path):
    published = []
    def publish(request):
        ident = str(uuid4())
        published.append((ident, request.device_id, request.is_on))
        return ident
    service = ScheduleService(tmp_path, EnergyService(None), publish)
    service.schedules = [item for item in service.schedules if item["time"] == "18:00"]
    service.tick(clock("2026-12-08T17:59:00+07:00"), rooms(), True)
    service.tick(clock("2026-12-08T18:01:00+07:00"), rooms(), True)
    assert len(published) == 3 and all(desired for _, _, desired in published)
    assert service.is_held("living-room-lamp")
    service.on_ack({"command_id": published[0][0], "device_id": published[0][1], "is_on": True, "ok": True})
    assert len(service.view()["pending"]) == 2
    service.tick(clock("2026-12-08T18:01:01+07:00"), rooms(), True)
    assert len(published) == 3
    service.manual_override("living-room-lamp")
    assert "living-room-lamp" in service.view()["manual_holds"]
    service.release("living-room-lamp")
    assert not service.is_held("living-room-lamp")
    restored = ScheduleService(tmp_path, EnergyService(None), publish)
    assert restored.view()["schedule_holds"] == service.view()["schedule_holds"]
    assert restored.view()["live_enabled"] is False


def test_midnight_jump_offline_and_restart_never_replay(tmp_path):
    published = []
    def publish(command):
        published.append(command.device_id)
        return str(uuid4())
    service = ScheduleService(tmp_path, EnergyService(None), publish)
    service.schedules = [service.create(ScheduleInput(name="Tengah malam", time="00:00",
                                                     devices={"kitchen-fan": True}))]
    service.tick(clock("2026-12-08T23:59:00+07:00"), rooms(), True)
    service.tick(clock("2026-12-09T00:01:00+07:00"), rooms(), True)
    assert published == ["kitchen-fan"]
    service.tick(clock("2026-12-09T00:02:00+07:00", ready=False), rooms(), False)
    service.tick(clock("2026-12-09T00:03:00+07:00", epoch=1), rooms(), True)
    service.tick(clock("2026-12-09T00:04:00+07:00", epoch=1), rooms(), True)
    assert published == ["kitchen-fan"]
    restarted = ScheduleService(tmp_path, EnergyService(None), publish)
    restarted.tick(clock("2026-12-09T00:00:30+07:00", epoch=3), rooms(), True)
    assert published == ["kitchen-fan"]


def test_schedule_crud_and_live_default_off():
    app = create_app(MqttConfig(), RuntimeState())
    with TestClient(app) as client:
        result = client.get("/api/schedules")
        assert result.status_code == 200 and len(result.json()["schedules"]) == 5
        assert result.json()["live_enabled"] is False
        payload = {"name": "Uji", "time": "12:30", "devices": {"kitchen-fan": True}, "enabled": True}
        created = client.post("/api/schedules", json=payload)
        assert created.status_code == 201
        ident = created.json()["id"]
        assert client.put(f"/api/schedules/{ident}", json={"time": "13:00"}).json()["time"] == "13:00"
        assert client.put(f"/api/schedules/{ident}/enabled", json={"enabled": False}).json()["enabled"] is False
        assert client.post("/api/schedules", json={**payload, "devices": {"unknown": True}}).status_code == 422
        assert client.put("/api/schedules/settings", json={"live_enabled": True}).json()["live_enabled"] is True
        assert client.post("/api/schedules/release/kitchen-fan").status_code == 200
        assert client.delete(f"/api/schedules/{ident}").status_code == 204
        assert client.delete(f"/api/schedules/{ident}").status_code == 404
