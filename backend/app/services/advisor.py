"""Advisory-only local Decision Tree inference and bounded decision history."""

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4

import joblib
import pandas as pd
import sklearn
from sklearn.pipeline import Pipeline

from app.ml.features import FEATURES, from_telemetry
from app.schemas.advisor import Decision
from app.schemas.messaging import CommandRequest, ROOM_DEVICES
from app.services.energy import atomic_json

log = logging.getLogger(__name__)
MAX_DECISIONS = 500
TIMEOUT_SECONDS = 15
DEVICE_POWER = {device: watts for pairs in ROOM_DEVICES.values() for device, watts in pairs}


class AdvisorError(Exception):
    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = detail


class AdvisorService:
    def __init__(self, directory: Path | None, model_dir: Path, state, mqtt, energy, automation, schedule=None):
        self._lock = RLock()
        self._path = directory / "recommendation-history.json" if directory is not None else None
        self._state, self._mqtt, self._energy, self._automation = state, mqtt, energy, automation
        self._schedule = schedule
        self._model = None
        self._metadata = None
        self._reason = "Model lokal belum dilatih."
        self._decisions = []
        self._dismissed = set()
        self.persistence_status = "disabled" if self._path is None else "ok"
        if self._path is not None and self._path.exists():
            try:
                payload = json.loads(self._path.read_text(encoding="utf-8"))
                if payload["schema_version"] != 1 or not isinstance(payload["decisions"], list):
                    raise ValueError("Invalid history")
                self._decisions = []
                for row in payload["decisions"][-MAX_DECISIONS:]:
                    parsed = Decision.model_validate(row).model_dump(mode="json")
                    if datetime.fromisoformat(parsed["at_utc"]).tzinfo is None:
                        raise ValueError("History timestamp lacks timezone")
                    self._decisions.append(parsed)
                self._dismissed = set(payload["dismissed"]) & set(DEVICE_POWER)
                for row in self._decisions:
                    if row["status"] == "published":
                        row["status"] = "unknown_after_restart"
                self._save()
            except (OSError, ValueError, KeyError, TypeError):
                self.persistence_status = "error"
                log.warning("Could not restore recommendation history")
        try:
            artifact = model_dir / "decision-tree.joblib"
            meta = json.loads((model_dir / "metadata.json").read_text(encoding="utf-8"))
            if (meta["schema_version"] != 1 or meta["source"] != "synthetic" or
                meta["model_type"] != "DecisionTreeClassifier" or
                meta["features"] != list(FEATURES) or meta["sklearn_version"] != sklearn.__version__ or
                hashlib.sha256(artifact.read_bytes()).hexdigest() != meta["artifact_sha256"]):
                raise ValueError("Incompatible model metadata or checksum")
            model = joblib.load(artifact)  # Only a locally generated, checksum-matched artifact is trusted.
            if not isinstance(model, Pipeline) or list(model.classes_) != [0, 1] or not hasattr(model, "predict_proba"):
                raise ValueError("Incompatible model pipeline")
            probe = pd.DataFrame([{"device_kind": "lamp", "is_on": 0, "temperature_c": 24,
                                   "humidity_pct": 40, "light_lux": 500, "motion_detected": 0}],
                                 columns=list(FEATURES))
            if len(model.predict(probe)) != 1 or len(model.predict_proba(probe)[0]) != 2:
                raise ValueError("Incompatible model output")
            self._model, self._metadata, self._reason = model, meta, None
        except Exception as error:
            log.warning("AI model unavailable: %s", type(error).__name__)

    def _save(self):
        if self._path is None:
            return
        try:
            atomic_json(self._path, {"schema_version": 1, "decisions": self._decisions[-MAX_DECISIONS:],
                                     "dismissed": sorted(self._dismissed)})
            self.persistence_status = "ok"
        except OSError:
            self.persistence_status = "error"
            log.warning("Could not save recommendation history")

    def _expire(self):
        now = datetime.now(timezone.utc)
        changed = False
        for row in self._decisions:
            if row["status"] == "published" and (now - datetime.fromisoformat(row["at_utc"])).total_seconds() >= TIMEOUT_SECONDS:
                row["status"], row["detail"] = "timeout", "Ack ESP32 tidak diterima dalam 15 detik"
                changed = True
        if changed:
            self._save()

    def model_info(self):
        return {"status": "available" if self._model is not None else "unavailable",
                "reason": self._reason, "metadata": self._metadata}

    def _explanation(self, kind: str, features: dict) -> str:
        if kind == "lamp":
            observation = f"cahaya {features['light_lux']:.0f} lux"
        else:
            observation = f"suhu {features['temperature_c']:.1f}°C dan kelembapan {features['humidity_pct']:.0f}%"
        return (f"Model menandai potensi pemborosan saat perangkat menyala, dengan {observation}. "
                "Pertimbangkan mematikannya; ini saran, bukan tindakan otomatis.")

    def recommendations(self):
        with self._lock:
            self._expire()
            connected = self._mqtt.status == "connected"
            rooms = self._state.rooms()
            session_rooms = self._state.session_rooms()
            simulation_mode = self._state.confirmed_sensor_mode()
            assessments, recommendations = [], []
            automation = self._automation.config()
            pending = set(automation["pending_devices"])
            for room in rooms:
                sample = room["telemetry"]
                for device_id, watts in ROOM_DEVICES[room["room_id"]]:
                    reason = None
                    if self._model is None:
                        reason = "Model tidak tersedia"
                    elif not connected:
                        reason = "MQTT terputus"
                    elif not room["fresh"] or sample is None:
                        reason = "Telemetri tidak segar"
                    elif room["room_id"] not in session_rooms or sample.get("wifi_connected") is not True:
                        reason = "Telemetri sesi ini belum tersedia"
                    elif sample.get("schema_version") == 2 and simulation_mode != "simulation":
                        reason = "Mode Simulasi belum terkonfirmasi"
                    else:
                        device = next(item for item in sample["devices"] if item["device_id"] == device_id)
                        features = from_telemetry(sample, device)
                        if features is None:
                            reason = "Sensor yang diperlukan tidak valid"
                    if reason is not None:
                        assessments.append({"device_id": device_id, "room_id": room["room_id"],
                                            "status": "skipped", "reason": reason, "predicted_class": None,
                                            "model_score": None, "observations": None})
                        continue
                    frame = pd.DataFrame([features], columns=list(FEATURES))
                    prediction = int(self._model.predict(frame)[0])
                    classes = list(self._model.classes_)
                    score = float(self._model.predict_proba(frame)[0][classes.index(1)])
                    observations = {**features, "received_at_utc": sample["received_at_utc"],
                                    "rated_power_w": watts}
                    assessments.append({"device_id": device_id, "room_id": room["room_id"],
                                        "status": "predicted", "reason": None, "predicted_class": prediction,
                                        "model_score": score, "observations": observations})
                    if prediction == 0 or not device["is_on"]:
                        if device_id in self._dismissed:
                            self._dismissed.remove(device_id)
                            self._save()
                        continue
                    if device_id in self._dismissed:
                        continue
                    command_pending = any(row["device_id"] == device_id and row["status"] == "pending"
                                          for row in self._state.command_monitor()["device_commands"])
                    schedule_pending = self._schedule is not None and any(
                        row[1] == device_id for row in self._schedule.pending.values())
                    conflict = ("Perintah perangkat masih menunggu ack" if device_id in pending or command_pending or schedule_pending else
                                "Prioritas jadwal/manual aktif untuk perangkat ini" if self._schedule is not None and self._schedule.is_held(device_id) else
                                "Otomasi aktif untuk perangkat ini" if automation["enabled"] and
                                automation["modes"][device_id] == "automatic" else None)
                    kwh = watts / 1000
                    recommendations.append({"recommendation_id": device_id, "device_id": device_id,
                                            "room_id": room["room_id"], "predicted_class": 1,
                                            "model_score": score, "explanation": self._explanation(features["device_kind"], features),
                                            "proposed_is_on": False, "potential_power_reduction_w": watts,
                                            "hypothetical_one_hour_kwh": kwh,
                                            "hypothetical_one_hour_cost_rp": round(kwh * self._energy.tariff()["tariff_rp_per_kwh"], 3),
                                            "observations": observations, "actionable": conflict is None,
                                            "action_block_reason": conflict})
            return {"model_status": "available" if self._model is not None else "unavailable",
                    "mqtt_connected": connected, "fresh_rooms": sum(room["fresh"] for room in rooms) if connected else 0,
                    "assessments": assessments, "recommendations": recommendations}

    def _record(self, device_id: str, status: str, detail: str, command_id: str | None = None):
        row = {"id": str(uuid4()), "recommendation_id": device_id, "device_id": device_id,
               "at_utc": datetime.now(timezone.utc).isoformat(), "status": status,
               "command_id": command_id, "detail": detail}
        self._decisions.append(row)
        self._decisions = self._decisions[-MAX_DECISIONS:]
        self._save()
        return row

    def apply(self, device_id: str, takeover: bool = False):
        with self._lock:
            # Serialize validation and publication with schedule ticks and priority changes.
            from contextlib import nullcontext
            with self._schedule._lock if self._schedule is not None else nullcontext():
                item = next((row for row in self.recommendations()["recommendations"]
                             if row["device_id"] == device_id), None)
                if item is None:
                    raise AdvisorError(409, "Rekomendasi tidak lagi berlaku atau data tidak segar")
                priority_only = item["action_block_reason"] == "Prioritas jadwal/manual aktif untuk perangkat ini"
                if not item["actionable"] and not (takeover and priority_only):
                    raise AdvisorError(409, item["action_block_reason"])
                if any(row["status"] == "published" and row["device_id"] == device_id for row in self._decisions):
                    raise AdvisorError(409, "Perintah rekomendasi masih menunggu ack")
                command_id = self._mqtt.publish_command(CommandRequest(device_id=device_id, is_on=False))
                if command_id is None:
                    raise AdvisorError(503, "MQTT tidak terhubung")
                # The previous hold is kept if publication fails. Only this device is replaced.
                self._automation.manual_override(device_id)
                if self._schedule is not None:
                    self._schedule.manual_override(device_id)
                self._automation.note_manual(command_id, device_id, False)
                self._record(device_id, "published", "Perintah OFF dipublikasikan; menunggu ack ESP32", command_id)
                early_ack = self._state.ack(command_id)
                if early_ack is not None:
                    self.on_ack(early_ack)
                return {"status": "published", "command_id": command_id, "device_id": device_id, "is_on": False}

    def dismiss(self, device_id: str):
        with self._lock:
            item = next((row for row in self.recommendations()["recommendations"]
                         if row["device_id"] == device_id), None)
            if item is None:
                raise AdvisorError(409, "Rekomendasi tidak lagi berlaku atau data tidak segar")
            self._dismissed.add(device_id)
            self._record(device_id, "dismissed", "Saran ditutup pengguna")
            return {"status": "dismissed", "recommendation_id": device_id}

    def on_ack(self, ack: dict):
        with self._lock:
            for row in reversed(self._decisions):
                if row["status"] == "published" and row["command_id"] == ack["command_id"] and row["device_id"] == ack["device_id"] and ack["is_on"] is False:
                    row["status"] = "confirmed" if ack["ok"] else "rejected"
                    row["detail"] = "ESP32 mengonfirmasi OFF" if ack["ok"] else "ESP32 menolak perintah"
                    self._save()
                    return

    def history(self, limit: int):
        with self._lock:
            self._expire()
            return {"decisions": [row.copy() for row in reversed(self._decisions[-limit:])],
                    "persistence": self.persistence_status}
