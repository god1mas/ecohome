"""Monitor reports connection and command states without secrets."""

from fastapi.testclient import TestClient
from app.core.mqtt_config import MqttConfig
from app.main import create_app
from app.services.state import RuntimeState


def test_monitor_unconfigured_and_bounded_commands():
    state = RuntimeState()
    for index in range(25):
        state.register_command(f"test-{index}", "kitchen-fan", bool(index % 2))
    app = create_app(MqttConfig(), state)
    with TestClient(app) as client:
        response = client.get("/api/monitor")
        assert response.status_code == 200
        data = response.json()
        assert data["mqtt"]["connection"] == "unconfigured"
        assert len(data["rooms"]) == 3
        assert all(room["fresh"] is False for room in data["rooms"])
        assert len(data["commands"]["device_commands"]) == 20
        assert data["commands"]["device_commands"][0]["command_id"] == "test-24"
        assert "password" not in response.text.lower()
