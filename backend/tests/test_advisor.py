"""Phase 06 tests separate synthetic generation, model loading and mocked actions."""

import hashlib
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import joblib
import pandas as pd
from fastapi.testclient import TestClient
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeClassifier

from app.core.mqtt_config import MqttConfig
from app.main import create_app
from app.ml.features import FEATURES, from_telemetry
from app.schemas.energy import AutomationConfig
from app.schemas.messaging import CommandAck, ROOM_DEVICES, Telemetry
from app.services.advisor import AdvisorService
from app.services.automation import AutomationService
from app.services.energy import EnergyService
from app.services.state import RuntimeState

ROOT = Path(__file__).resolve().parents[2]


def sample(room="living-room", sequence=1, on=False, lux=500, temp=24, humidity=40, motion=True):
    return Telemetry.model_validate({"schema_version": 1, "message_type": "telemetry",
                                     "node_id": "ecohome-esp32-01", "room_id": room,
                                     "sequence": sequence, "uptime_ms": sequence * 5000,
                                     "wifi_connected": True, "temperature_c": temp,
                                     "humidity_pct": humidity, "light_lux": lux,
                                     "motion_detected": motion,
                                     "devices": [{"device_id": device, "rated_power_w": watts,
                                                  "is_on": on if device.endswith("-lamp") else False}
                                                 for device, watts in ROOM_DEVICES[room]]})


class StubModel:
    classes_ = [0, 1]
    def predict(self, frame):
        row = frame.iloc[0]
        return [int(row.device_kind == "lamp" and row.is_on == 1 and row.light_lux >= 450)]
    def predict_proba(self, frame):
        label = self.predict(frame)[0]
        return [[1 - label, label]]


def test_synthetic_generation_is_reproducible_and_grouped():
    source = ROOT / "ml/training/generate.py"
    spec = importlib.util.spec_from_file_location("ecohome_generator_test", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    first, second = module.generate(), module.generate()
    assert first == second
    assert len(first) == 10_000
    assert len({row["scenario_id"] for row in first}) == 2500
    assert {row["source"] for row in first} == {"synthetic"}
    assert set(row["label"] for row in first) == {0, 1}
    assert all(row["label"] == 0 for row in first if not row["is_on"])
    assert all(row["label"] == module.label(row["device_kind"], row["is_on"], row["temperature_c"],
                                           row["humidity_pct"], row["light_lux"]) for row in first)
    assert set(FEATURES).issubset(first[0])


def test_local_model_artifact_checksum_and_incompatibility(tmp_path):
    frame = pd.DataFrame([
        {"device_kind": kind, "is_on": on, "temperature_c": temp, "humidity_pct": 40,
         "light_lux": lux, "motion_detected": 1}
        for kind, on, temp, lux in (("lamp", 0, 24, 500), ("lamp", 1, 24, 500),
                                    ("lamp", 1, 24, 100), ("ac", 1, 20, 100))])
    labels = [0, 1, 0, 1]
    model = Pipeline([("preprocess", ColumnTransformer([
        ("kind", OneHotEncoder(categories=[["lamp", "ac", "fan"]], handle_unknown="error", sparse_output=False), ["device_kind"]),
        ("numeric", "passthrough", list(FEATURES[1:]))])),
        ("tree", DecisionTreeClassifier(max_depth=3, random_state=6))])
    model.fit(frame[list(FEATURES)], labels)
    path = tmp_path / "decision-tree.joblib"
    joblib.dump(model, path)
    import sklearn
    metadata = {"schema_version": 1, "source": "synthetic", "model_type": "DecisionTreeClassifier",
                "features": list(FEATURES), "sklearn_version": sklearn.__version__,
                "artifact_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    (tmp_path / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    state = RuntimeState()
    energy = EnergyService(None)
    automation = AutomationService(None, energy, lambda _: None, lambda: True)
    mqtt = SimpleNamespace(status="connected")
    loaded = AdvisorService(None, tmp_path, state, mqtt, energy, automation)
    assert loaded.model_info()["status"] == "available"
    metadata["features"] = ["unavailable_feature"]
    (tmp_path / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    invalid = AdvisorService(None, tmp_path, state, mqtt, energy, automation)
    assert invalid.model_info()["status"] == "unavailable"


def test_recommendation_lifecycle_and_freshness(tmp_path):
    state = RuntimeState(tmp_path / "latest-telemetry.json")
    app = create_app(MqttConfig(), state)
    app.state.advisor._model = StubModel()  # Explicit test double; production never falls back.
    app.state.advisor._reason = None
    with TestClient(app) as client:
        app.state.mqtt._client = SimpleNamespace(publish=lambda *args, **kwargs: SimpleNamespace(rc=0),
                                                 disconnect=lambda: None, loop_stop=lambda: None)
        app.state.mqtt._set_status("connected")
        state.receive_telemetry(sample(on=True))
        response = client.get("/api/ai/recommendations")
        assert response.status_code == 200
        item = next(row for row in response.json()["recommendations"] if row["device_id"] == "living-room-lamp")
        assert item["potential_power_reduction_w"] == 12
        assert item["hypothetical_one_hour_kwh"] == 0.012
        assert item["hypothetical_one_hour_cost_rp"] == 18
        automatic = AutomationConfig(enabled=True)
        automatic.modes["living-room-lamp"] = "automatic"
        app.state.automation.update(automatic)
        blocked = client.get("/api/ai/recommendations").json()["recommendations"]
        assert next(row for row in blocked if row["device_id"] == "living-room-lamp")["actionable"] is False
        assert client.post("/api/ai/recommendations/living-room-lamp/apply").status_code == 409
        app.state.automation.update(AutomationConfig())
        applied = client.post("/api/ai/recommendations/living-room-lamp/apply")
        assert applied.status_code == 202
        command_id = applied.json()["command_id"]
        assert client.post("/api/ai/recommendations/living-room-lamp/apply").status_code == 409
        state.receive_ack(CommandAck.model_validate({"schema_version": 1, "message_type": "command_ack",
                                                     "node_id": "ecohome-esp32-01", "command_id": command_id,
                                                     "device_id": "living-room-lamp", "is_on": False, "ok": True}))
        assert client.get("/api/ai/history").json()["decisions"][0]["status"] == "confirmed"
        dismissed = client.post("/api/ai/recommendations/living-room-lamp/dismiss")
        assert dismissed.status_code == 200
        assert client.get("/api/ai/recommendations").json()["recommendations"] == []
        assert client.get("/api/ai/history").json()["decisions"][0]["status"] == "dismissed"
        restored = AdvisorService(tmp_path, tmp_path / "missing-model", state, app.state.mqtt,
                                  app.state.energy, app.state.automation)
        assert restored.history(10)["decisions"][0]["status"] == "dismissed"
        assert "living-room-lamp" in restored._dismissed
        state.receive_telemetry(sample(sequence=4, on=False))
        client.get("/api/ai/recommendations")  # OFF clears dismissal.
        state.receive_telemetry(sample(sequence=7, on=True, lux=None))
        assessment = next(row for row in client.get("/api/ai/recommendations").json()["assessments"]
                          if row["device_id"] == "living-room-lamp")
        assert assessment["status"] == "skipped"
        assert client.post("/api/ai/recommendations/living-room-lamp/apply").status_code == 409
        state.receive_telemetry(sample(sequence=10, on=True))
        with state._lock:
            state._rooms["living-room"]["received_at_utc"] = (datetime.now(timezone.utc) - timedelta(seconds=20)).isoformat()
        assert client.get("/api/ai/recommendations").json()["fresh_rooms"] == 0
        assert client.post("/api/ai/recommendations/living-room-lamp/apply").status_code == 409
        app.state.mqtt._set_status("disconnected")
        assert all(row["status"] == "skipped" for row in client.get("/api/ai/recommendations").json()["assessments"])
    assert (tmp_path / "recommendation-history.json").is_file()
