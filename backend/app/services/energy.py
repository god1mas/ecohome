"""Conservative estimated-energy ledger from validated backend-received telemetry."""

import csv
import json
import logging
import math
import os
import tempfile
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4

from app.schemas.messaging import ROOM_DEVICES, DEVICE_IDS

log = logging.getLogger(__name__)
WIB = timezone(timedelta(hours=7), name="WIB")
MAX_GAP_SECONDS = 15
RETENTION_DAYS = 14
MAX_USAGE = 2000
MAX_ACTIVITY = 500
DEFAULT_TARIFF = 1500.0
DEVICE_ROOM = {device: room for room, devices in ROOM_DEVICES.items() for device, _ in devices}
DEVICE_POWER = {device: watts for devices in ROOM_DEVICES.values() for device, watts in devices}
ENERGY_FIELDS = ("bucket_start", "room_id", "device_id", "duration_seconds", "energy_kwh")
USAGE_FIELDS = ("at_utc", "room_id", "device_id", "is_on", "reason", "sequence")


def atomic_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                         prefix=path.stem + "-", suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
            json.dump(payload, file, separators=(",", ":"), allow_nan=False)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def atomic_csv(path: Path, fields: tuple[str, ...], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=path.parent,
                                         prefix=path.stem + "-", suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("timestamp lacks timezone")
    return parsed.astimezone(timezone.utc)


class EnergyService:
    def __init__(self, directory: Path | None):
        self.directory = directory
        self._lock = RLock()
        self._hourly: dict[tuple[str, str], float] = {}
        self._usage: list[dict] = []
        self._activity: list[dict] = []
        self._last: dict[str, dict] = {}
        self._interrupted: set[str] = set()
        self._persisted_last_seen: dict[str, str] = {}
        self._unknown_device_seconds = 0.0
        self._unknown_intervals = 0
        self._tariff = DEFAULT_TARIFF
        self.persistence_status = "disabled" if directory is None else "ok"
        if directory is not None:
            self._load()

    def _path(self, name: str) -> Path:
        assert self.directory is not None
        return self.directory / name

    def _load(self) -> None:
        try:
            path = self._path("energy-hourly.csv")
            if path.exists():
                with path.open(newline="", encoding="utf-8") as file:
                    for row in csv.DictReader(file):
                        bucket = utc(row["bucket_start"]).astimezone(WIB).isoformat()
                        device = row["device_id"]
                        duration = float(row["duration_seconds"])
                        energy = float(row["energy_kwh"])
                        if (device not in DEVICE_IDS or row["room_id"] != DEVICE_ROOM[device] or
                            not math.isfinite(duration) or duration < 0 or
                            not math.isfinite(energy) or energy < 0 or
                            not math.isclose(energy, DEVICE_POWER[device] * duration / 3_600_000,
                                             rel_tol=1e-7, abs_tol=1e-9)):
                            raise ValueError("invalid energy CSV row")
                        self._hourly[(bucket, device)] = duration
            path = self._path("device-usage.csv")
            if path.exists():
                with path.open(newline="", encoding="utf-8") as file:
                    for row in csv.DictReader(file):
                        if (row["device_id"] not in DEVICE_IDS or
                            row["room_id"] != DEVICE_ROOM[row["device_id"]] or
                            row["is_on"] not in {"true", "false"}):
                            raise ValueError("invalid usage CSV row")
                        utc(row["at_utc"])
                        self._usage.append({**row, "is_on": row["is_on"] == "true",
                                            "sequence": int(row["sequence"])})
                self._usage = self._usage[-MAX_USAGE:]
            path = self._path("energy-meta.json")
            if path.exists():
                meta = json.loads(path.read_text(encoding="utf-8"))
                if meta["schema_version"] != 1:
                    raise ValueError("invalid energy meta version")
                self._unknown_device_seconds = float(meta["unknown_device_seconds"])
                self._unknown_intervals = int(meta["unknown_intervals"])
                if not math.isfinite(self._unknown_device_seconds) or self._unknown_device_seconds < 0 or self._unknown_intervals < 0:
                    raise ValueError("invalid energy meta counters")
                for room, stamp in meta["last_seen"].items():
                    if room not in ROOM_DEVICES:
                        raise ValueError("invalid room in energy meta")
                    utc(stamp)
                    self._persisted_last_seen[room] = stamp
            path = self._path("energy-settings.json")
            if path.exists():
                settings = json.loads(path.read_text(encoding="utf-8"))
                tariff = float(settings["tariff_rp_per_kwh"])
                if settings["schema_version"] != 1 or not math.isfinite(tariff) or not 0 <= tariff <= 1_000_000:
                    raise ValueError("invalid tariff")
                self._tariff = tariff
            path = self._path("activity.json")
            if path.exists():
                payload = json.loads(path.read_text(encoding="utf-8"))
                if payload["schema_version"] != 1 or not isinstance(payload["events"], list):
                    raise ValueError("invalid activity log")
                self._activity = payload["events"][-MAX_ACTIVITY:]
            self._prune(datetime.now(timezone.utc))
        except (OSError, ValueError, KeyError, TypeError, OverflowError):
            self.persistence_status = "error"
            log.warning("Could not restore one or more local energy files")

    def _save(self, energy=False, usage=False, meta=False, activity=False, settings=False) -> None:
        if self.directory is None:
            return
        try:
            if energy:
                rows = [{"bucket_start": bucket, "room_id": DEVICE_ROOM[device],
                         "device_id": device, "duration_seconds": format(duration, ".9f"),
                         "energy_kwh": format(DEVICE_POWER[device] * duration / 3_600_000, ".12f")}
                        for (bucket, device), duration in sorted(self._hourly.items())]
                atomic_csv(self._path("energy-hourly.csv"), ENERGY_FIELDS, rows)
            if usage:
                rows = [{**record, "is_on": str(record["is_on"]).lower()} for record in self._usage]
                atomic_csv(self._path("device-usage.csv"), USAGE_FIELDS, rows)
            if meta:
                atomic_json(self._path("energy-meta.json"), {
                    "schema_version": 1, "unknown_device_seconds": self._unknown_device_seconds,
                    "unknown_intervals": self._unknown_intervals,
                    "last_seen": {**self._persisted_last_seen,
                                  **{room: record["received_at_utc"] for room, record in self._last.items()}},
                })
            if activity:
                atomic_json(self._path("activity.json"), {"schema_version": 1, "events": self._activity})
            if settings:
                atomic_json(self._path("energy-settings.json"), {
                    "schema_version": 1, "tariff_rp_per_kwh": self._tariff})
            self.persistence_status = "ok"
        except OSError:
            self.persistence_status = "error"
            log.warning("Could not persist local energy data")

    def _prune(self, now: datetime) -> None:
        cutoff = (now.astimezone(WIB).date() - timedelta(days=RETENTION_DAYS - 1)).isoformat()
        self._hourly = {key: value for key, value in self._hourly.items() if key[0][:10] >= cutoff}
        self._usage = self._usage[-MAX_USAGE:]
        self._activity = self._activity[-MAX_ACTIVITY:]

    def _unknown(self, seconds: float, device_count: int) -> None:
        if seconds > 0:
            self._unknown_device_seconds += seconds * device_count
            self._unknown_intervals += device_count

    def _add_interval(self, device: str, start: datetime, end: datetime) -> None:
        cursor = start.astimezone(WIB)
        finish = end.astimezone(WIB)
        while cursor < finish:
            bucket = cursor.replace(minute=0, second=0, microsecond=0)
            next_hour = bucket + timedelta(hours=1)
            segment_end = min(finish, next_hour)
            self._hourly[(bucket.isoformat(), device)] = (
                self._hourly.get((bucket.isoformat(), device), 0.0) +
                (segment_end - cursor).total_seconds())
            cursor = segment_end

    def mark_disconnected(self) -> None:
        """Break continuity even when a broker outage is shorter than the sample gap limit."""
        with self._lock:
            self._interrupted.update(self._last)

    def ingest(self, record: dict) -> None:
        """Count only stable ON intervals between consecutive fresh samples."""
        room = record["room_id"]
        now = utc(record["received_at_utc"])
        with self._lock:
            previous = self._last.get(room)
            if previous and (previous["sequence"], previous["uptime_ms"]) == (record["sequence"], record["uptime_ms"]):
                return
            usage_changed = False
            latest_usage = {row["device_id"]: row["is_on"] for row in self._usage}
            for device in record["devices"]:
                if latest_usage.get(device["device_id"]) != device["is_on"]:
                    self._usage.append({"at_utc": now.isoformat(), "room_id": room,
                                        "device_id": device["device_id"], "is_on": device["is_on"],
                                        "reason": "observed_state", "sequence": record["sequence"]})
                    usage_changed = True
            self._usage = self._usage[-MAX_USAGE:]
            energy_changed = False
            if previous is None and room in self._persisted_last_seen:
                gap = (now - utc(self._persisted_last_seen.pop(room))).total_seconds()
                self._unknown(gap, 2)
            elif previous is not None:
                start = utc(previous["received_at_utc"])
                gap = (now - start).total_seconds()
                sequential = (record["sequence"] - previous["sequence"] == len(ROOM_DEVICES) and
                              record["uptime_ms"] > previous["uptime_ms"])
                if gap <= 0:
                    return
                if room in self._interrupted or gap > MAX_GAP_SECONDS or not sequential:
                    self._unknown(gap, 2)
                else:
                    old_devices = {item["device_id"]: item["is_on"] for item in previous["devices"]}
                    for device in record["devices"]:
                        old_on = old_devices[device["device_id"]]
                        if old_on != device["is_on"]:
                            self._unknown(gap, 1)
                        elif old_on:
                            self._add_interval(device["device_id"], start, now)
                            energy_changed = True
            self._interrupted.discard(room)
            self._last[room] = record.copy()
            self._prune(now)
            self._save(energy=energy_changed, usage=usage_changed, meta=True)

    def tariff(self) -> dict:
        with self._lock:
            return {"schema_version": 1, "tariff_rp_per_kwh": self._tariff,
                    "is_simulation_tariff": True}

    def set_tariff(self, value: float) -> dict:
        with self._lock:
            self._tariff = value
            self._save(settings=True)
            return self.tariff()

    def activity(self, limit: int = 50) -> list[dict]:
        with self._lock:
            return [event.copy() for event in reversed(self._activity[-limit:])]

    def log_activity(self, kind: str, message: str, device_id: str | None = None,
                     command_id: str | None = None) -> None:
        with self._lock:
            self._activity.append({"id": str(uuid4()), "at_utc": datetime.now(timezone.utc).isoformat(),
                                   "kind": kind, "message": message, "device_id": device_id,
                                   "command_id": command_id})
            self._prune(datetime.now(timezone.utc))
            self._save(activity=True)

    def _today(self) -> str:
        return datetime.now(timezone.utc).astimezone(WIB).date().isoformat()

    def breakdown(self, rooms: list[dict], mqtt_connected: bool) -> dict:
        with self._lock:
            self._prune(datetime.now(timezone.utc))
            today = self._today()
            known = {}
            for room in rooms:
                sample = room["telemetry"]
                if mqtt_connected and room["fresh"] and sample is not None:
                    known.update({device["device_id"]: device["is_on"] for device in sample["devices"]})
            devices = []
            for device, power in DEVICE_POWER.items():
                duration = sum(value for (bucket, name), value in self._hourly.items()
                               if name == device and bucket[:10] == today)
                energy = power * duration / 3_600_000
                devices.append({"device_id": device, "room_id": DEVICE_ROOM[device],
                                "rated_power_w": power,
                                "is_on": known.get(device),
                                "current_power_w": power if known.get(device) else 0 if device in known else None,
                                "today_duration_seconds": round(duration, 3),
                                "today_kwh": round(energy, 12),
                                "today_cost_rp": round(energy * self._tariff, 3)})
            room_rows = []
            for room in ROOM_DEVICES:
                members = [item for item in devices if item["room_id"] == room]
                powers = [item["current_power_w"] for item in members]
                room_rows.append({"room_id": room,
                                  "current_power_w": sum(powers) if all(value is not None for value in powers) else None,
                                  "today_kwh": round(sum(item["today_kwh"] for item in members), 12),
                                  "today_cost_rp": round(sum(item["today_cost_rp"] for item in members), 3)})
            return {"devices": devices, "rooms": room_rows}

    def summary(self, rooms: list[dict], mqtt_connected: bool) -> dict:
        breakdown = self.breakdown(rooms, mqtt_connected)
        fresh = sum(room["fresh"] for room in rooms) if mqtt_connected else 0
        powers = [room["current_power_w"] for room in breakdown["rooms"]]
        energy = sum(room["today_kwh"] for room in breakdown["rooms"])
        with self._lock:
            return {"estimated": True, "timezone": "Asia/Jakarta", "date": self._today(),
                    "tariff_rp_per_kwh": self._tariff,
                    "current_power_w": sum(value for value in powers if value is not None) if fresh else None,
                    "power_coverage": "complete" if fresh == 3 else "partial" if fresh else "none",
                    "fresh_rooms": fresh, "today_kwh": round(energy, 12),
                    "today_cost_rp": round(energy * self._tariff, 3),
                    "unknown_device_seconds": round(self._unknown_device_seconds, 3),
                    "unknown_intervals": self._unknown_intervals,
                    "unresolved_restart_rooms": len(self._persisted_last_seen),
                    "persistence": self.persistence_status}

    def history(self, period: str, limit: int) -> dict:
        with self._lock:
            self._prune(datetime.now(timezone.utc))
            totals = defaultdict(float)
            for (bucket, device), duration in self._hourly.items():
                key = bucket if period == "hourly" else bucket[:10] + "T00:00:00+07:00"
                totals[key] += DEVICE_POWER[device] * duration / 3_600_000
            rows = [{"bucket_start": key, "energy_kwh": round(value, 9),
                     "cost_rp": round(value * self._tariff, 3)}
                    for key, value in sorted(totals.items())[-limit:]]
            return {"period": period, "timezone": "Asia/Jakarta", "estimated": True, "points": rows}
