"""Virtual energy tests are fixture-based, not live Wokwi measurements."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.mqtt_config import MqttConfig
from app.main import create_app
from app.schemas.messaging import Telemetry
from app.services.energy import EnergyService
from app.services.state import RuntimeState
from app.services.virtual_energy import VirtualEnergyService


def sample(at, sequence, on=True, room="living-room"):
    return {"schema_version": 2, "message_type": "telemetry", "node_id": "ecohome-esp32-01",
            "room_id": room, "sequence": sequence, "uptime_ms": sequence * 1000,
            "wifi_connected": True, "temperature_c": 31.0, "humidity_pct": 40.0,
            "light_lux": 100.0, "motion_detected": True, "sensor_mode": "simulation",
            "raw_sensors": {"temperature_c": 24.0, "humidity_pct": 40.0,
                            "light_lux": 100.0, "motion_detected": True},
            "sensor_sources": {"temperature_c": "override", "humidity_pct": "raw",
                               "light_lux": "raw", "motion_detected": "raw"},
            "devices": [{"device_id": "living-room-lamp", "rated_power_w": 12, "is_on": False},
                        {"device_id": "living-room-ac", "rated_power_w": 750, "is_on": on}],
            "received_at_utc": at.astimezone(timezone.utc).isoformat()}


def clock(at, epoch=1, speed=120, playing=True):
    return {"mode": "simulation", "ready": True, "now": at.isoformat(), "actual_now": at.isoformat(),
            "speed": speed, "playing": playing, "epoch": epoch, "timezone": "Asia/Jakarta", "source": "virtual"}


def test_acceleration_duplicate_transition_pause_jump_and_restart(tmp_path):
    live = EnergyService(tmp_path)
    virtual = VirtualEnergyService(tmp_path, live.tariff)
    start = datetime(2026, 12, 8, 12, tzinfo=timezone(timedelta(hours=7)))
    received = datetime(2026, 12, 8, 5, tzinfo=timezone.utc)
    virtual.ingest(sample(received, 1), clock(start))
    virtual.ingest(sample(received + timedelta(seconds=5), 4), clock(start + timedelta(minutes=10)))
    virtual.ingest(sample(received + timedelta(seconds=5), 4), clock(start + timedelta(minutes=10)))
    view = virtual.view(clock(start + timedelta(minutes=10)), [], False)
    assert view["summary"]["unknown_intervals"] is None
    assert view["summary"]["unknown_device_seconds"] is None
    ac = next(row for row in view["breakdown"]["devices"] if row["device_id"] == "living-room-ac")
    assert ac["today_duration_seconds"] == 600
    assert ac["today_kwh"] == pytest.approx(.125)
    assert ac["today_cost_rp"] == 187.5
    virtual.ingest(sample(received + timedelta(seconds=10), 7, False), clock(start + timedelta(minutes=20)))
    virtual.ingest(sample(received + timedelta(seconds=15), 10), clock(start + timedelta(minutes=30), playing=False))
    virtual.ingest(sample(received + timedelta(seconds=20), 13), clock(start + timedelta(hours=3), epoch=2))
    virtual.ingest(sample(received + timedelta(seconds=25), 16), clock(start + timedelta(hours=3, minutes=10), epoch=2))
    view = virtual.view(clock(start + timedelta(hours=3, minutes=10), epoch=2), [], False)
    ac = next(row for row in view["breakdown"]["devices"] if row["device_id"] == "living-room-ac")
    assert ac["today_duration_seconds"] == 1200
    assert live.history("hourly", 24)["points"] == []
    restored = VirtualEnergyService(tmp_path, live.tariff)
    restored.ingest(sample(received + timedelta(seconds=30), 19), clock(start + timedelta(hours=3, minutes=20), epoch=2))
    assert restored.view(clock(start + timedelta(hours=3, minutes=20), epoch=2), [], False)["summary"]["today_kwh"] == pytest.approx(.25)
    assert (tmp_path / "virtual-energy-hourly.csv").is_file()
    assert not (tmp_path / "energy-hourly.csv").exists()


def test_live_energy_api_does_not_show_simulation_current_power():
    state = RuntimeState()
    app = create_app(MqttConfig(), state)
    sample_data = sample(datetime.now(timezone.utc), 1)
    state.receive_telemetry(Telemetry.model_validate({k: v for k, v in sample_data.items() if k != "received_at_utc"}))
    app.state.mqtt._set_status("connected")
    with TestClient(app) as client:
        response = client.get("/api/energy/summary")
        assert response.status_code == 200
        assert response.json()["current_power_w"] is None
        assert response.json()["fresh_rooms"] == 0
        assert client.get("/api/energy/virtual").status_code == 200


def test_connection_interruption_and_clock_jump_do_not_backfill_energy(tmp_path):
    virtual = VirtualEnergyService(tmp_path, EnergyService(None).tariff)
    start = datetime(2026, 12, 8, 12, tzinfo=timezone(timedelta(hours=7)))
    received = datetime(2026, 12, 8, 5, tzinfo=timezone.utc)
    virtual.ingest(sample(received, 1), clock(start))
    virtual.ingest(sample(received + timedelta(seconds=5), 4), clock(start + timedelta(minutes=10)))
    virtual.interrupt()  # MQTT loss clears the prior endpoint of any would-be interval.
    virtual.ingest(sample(received + timedelta(seconds=60), 7), clock(start + timedelta(hours=1)))
    virtual.ingest(sample(received + timedelta(seconds=65), 10), clock(start + timedelta(hours=1, minutes=10)))
    virtual.ingest(sample(received + timedelta(seconds=70), 13), clock(start + timedelta(hours=5), epoch=2))
    virtual.ingest(sample(received + timedelta(seconds=75), 16), clock(start + timedelta(hours=5, minutes=10), epoch=2))
    view = virtual.view(clock(start + timedelta(hours=5, minutes=10), epoch=2), [], False)
    device = next(row for row in view["breakdown"]["devices"] if row["device_id"] == "living-room-ac")
    assert device["today_duration_seconds"] == 1800  # Only three known ten-minute spans.
    assert device["today_kwh"] == pytest.approx(0.375)
