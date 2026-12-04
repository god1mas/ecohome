import pytest
from fastapi.testclient import TestClient

from app.core.config import frontend_origin
from app.core.mqtt_config import MqttConfig
from app.main import create_app
from app.services.state import RuntimeState

app = create_app(MqttConfig(), RuntimeState())


def test_health_contract():
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {
        "status": "ok", "service": "ecohome-api", "version": "0.1.0", "mqtt": "unconfigured"
    }


def test_local_frontend_preflight():
    with TestClient(app) as client:
        response = client.options("/api/health", headers={
            "Origin": frontend_origin(), "Access-Control-Request-Method": "GET"
        })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == frontend_origin()


def test_other_origin_is_not_allowed():
    with TestClient(app) as client:
        response = client.options("/api/health", headers={
            "Origin": "https://example.com", "Access-Control-Request-Method": "GET"
        })
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("origin", ["*", "https://example.com", "http://0.0.0.0:5173"])
def test_nonlocal_cors_configuration_rejected(monkeypatch, origin):
    monkeypatch.setenv("ECOHOME_FRONTEND_ORIGIN", origin)
    with pytest.raises(ValueError):
        frontend_origin()
