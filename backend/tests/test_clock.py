"""Deterministic virtual time and restart protections."""

from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.core.mqtt_config import MqttConfig
from app.main import create_app
from app.schemas.messaging import Telemetry
from app.services.clock import VirtualClock, WIB
from app.services.state import RuntimeState
from test_simulation import sample


def test_clock_acceleration_pause_midnight_seek_and_restart(tmp_path):
    seconds = [100.0]
    path = tmp_path / "virtual-clock.json"
    clock = VirtualClock(path, monotonic=lambda: seconds[0])
    start = datetime(2026, 12, 8, 23, 59, 30, tzinfo=WIB)
    clock.control("seek", at=start)
    clock.control("speed", speed=60)
    clock.control("play")
    seconds[0] += 1
    result = clock.snapshot("simulation", True)
    assert result["now"].startswith("2026-12-09T00:00:30")
    assert result["playing"] and result["source"] == "virtual"
    clock.control("pause")
    seconds[0] += 1
    assert clock.snapshot("simulation", True)["now"] == result["now"]
    clock.control("play")
    seconds[0] += 10  # Unknown unobserved interval is never accelerated.
    assert clock.snapshot("simulation", True)["playing"] is False
    previous = clock.snapshot("simulation", True)["now"]
    assert VirtualClock(path, monotonic=lambda: seconds[0]).snapshot("simulation", True)["now"] == previous
    assert VirtualClock(path, monotonic=lambda: seconds[0]).snapshot("simulation", True)["playing"] is False


def test_clock_pauses_on_mode_loss_and_never_replays_time(tmp_path):
    seconds = [10.0]
    clock = VirtualClock(tmp_path / "clock.json", monotonic=lambda: seconds[0])
    clock.control("speed", speed=120)
    clock.control("play")
    seconds[0] += 1
    running = clock.snapshot("simulation", True)
    seconds[0] += 1
    unknown = clock.snapshot("unknown", False)
    assert unknown["source"] == "unconfirmed" and not unknown["playing"]
    seconds[0] += 1
    resumed = clock.snapshot("simulation", True)
    assert not resumed["playing"]
    assert datetime.fromisoformat(resumed["now"]) - datetime.fromisoformat(running["now"]) <= timedelta(seconds=120)


def test_clock_api_requires_fresh_esp32_confirmed_simulation_mode():
    state = RuntimeState()
    app = create_app(MqttConfig(), state)
    with TestClient(app) as client:
        assert client.get("/api/clock").json()["source"] == "unconfirmed"
        assert client.post("/api/clock", json={"action": "play"}).status_code == 409
        assert client.post("/api/clock", json={"action": "speed", "speed": 7}).status_code == 422
        for room in ("living-room", "bedroom", "kitchen"):
            state.receive_telemetry(Telemetry.model_validate(sample(room, mode="simulation")))
        app.state.mqtt._set_status("connected")
        assert client.post("/api/clock", json={"action": "speed", "speed": 10}).status_code == 200
        assert client.post("/api/clock", json={"action": "seek", "at": "2026-12-08T05:50:00+07:00"}).status_code == 200
        assert client.post("/api/clock", json={"action": "play"}).json()["playing"] is True
