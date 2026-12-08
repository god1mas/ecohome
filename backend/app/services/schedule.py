"""Ack-tracked daily scheduling with no catch-up after discontinuities."""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4

from app.schemas.messaging import CommandRequest, DEVICE_IDS
from app.schemas.schedule import ScheduleInput, SchedulePatch
from app.services.clock import WIB
from app.services.energy import EnergyService, atomic_json

DEFAULTS = (
    ("AC kamar mati pagi", "05:00", {"bedroom-ac": False}),
    ("Semua lampu mati pagi", "06:00", {"living-room-lamp": False, "bedroom-lamp": False, "kitchen-lamp": False}),
    ("Semua lampu menyala sore", "18:00", {"living-room-lamp": True, "bedroom-lamp": True, "kitchen-lamp": True}),
    ("AC kamar menyala malam", "21:00", {"bedroom-ac": True}),
    ("Lampu tamu dan dapur mati", "22:00", {"living-room-lamp": False, "kitchen-lamp": False}),
)


class ScheduleService:
    def __init__(self, directory: Path | None, energy: EnergyService, publish):
        self._lock = RLock()
        self.path = directory / "schedules.json" if directory else None
        self.energy = energy
        self.publish = publish
        self.live_enabled = False
        self.schedules = [{"id": str(uuid4()), **ScheduleInput(name=name, time=at, devices=devices).model_dump()}
                          for name, at, devices in DEFAULTS]
        self.manual_holds: set[str] = set()
        self.manual_hold_minutes = 30
        self.manual_expires_at: dict[str, str | None] = {}
        self.schedule_holds: set[str] = set()
        self.last_runs: dict[str, str] = {}
        self.pending: dict[str, tuple[str, str, bool, datetime]] = {}
        self.last_at: datetime | None = None
        self.last_epoch: int | None = None
        self.last_mode: str | None = None
        self.persistence_status = "disabled" if self.path is None else "ok"
        if self.path and self.path.is_file():
            try:
                import json
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if data["schema_version"] != 1 or len(data["schedules"]) > 100:
                    raise ValueError("invalid schedule file")
                loaded = []
                for entry in data["schedules"]:
                    import uuid
                    uuid.UUID(entry["id"])
                    loaded.append({"id": entry["id"], **ScheduleInput.model_validate({k: v for k, v in entry.items() if k != "id"}).model_dump()})
                self.schedules = loaded
                self.live_enabled = type(data["live_enabled"]) is bool and data["live_enabled"]
                self.manual_holds = set(data.get("manual_holds", [])) & DEVICE_IDS
                minutes = data.get("manual_hold_minutes", 30)
                self.manual_hold_minutes = minutes if type(minutes) is int and 0 <= minutes <= 1440 else 30
                saved_expiry = data.get("manual_expires_at", {})
                for device_id in self.manual_holds:
                    value = saved_expiry.get(device_id, "legacy") if isinstance(saved_expiry, dict) else "legacy"
                    if value == "legacy":
                        value = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
                    if value is not None:
                        parsed = datetime.fromisoformat(value)
                        if parsed.tzinfo is None:
                            raise ValueError("naive hold expiry")
                    self.manual_expires_at[device_id] = value
                self.schedule_holds = set(data.get("schedule_holds", [])) & DEVICE_IDS
                self.last_runs = {k: v for k, v in data.get("last_runs", {}).items() if len(k) < 100 and len(v) < 20}
            except (OSError, ValueError, KeyError, TypeError):
                self.persistence_status = "error"

    def _save(self):
        if self.path is None:
            return
        try:
            atomic_json(self.path, {"schema_version": 1, "live_enabled": self.live_enabled,
                                    "schedules": self.schedules, "manual_holds": sorted(self.manual_holds),
                                    "manual_hold_minutes": self.manual_hold_minutes,
                                    "manual_expires_at": self.manual_expires_at,
                                    "schedule_holds": sorted(self.schedule_holds), "last_runs": self.last_runs})
            self.persistence_status = "ok"
        except OSError:
            self.persistence_status = "error"

    def view(self) -> dict:
        with self._lock:
            self._expire_holds()
            return {"live_enabled": self.live_enabled, "schedules": list(self.schedules),
                    "manual_holds": sorted(self.manual_holds), "schedule_holds": sorted(self.schedule_holds),
                    "manual_hold_minutes": self.manual_hold_minutes,
                    "manual_expires_at": self.manual_expires_at.copy(),
                    "pending": [{"command_id": ident, "schedule_id": item[0], "device_id": item[1]}
                                for ident, item in self.pending.items()], "persistence": self.persistence_status}

    def create(self, data: ScheduleInput) -> dict:
        with self._lock:
            if len(self.schedules) >= 100:
                raise ValueError("schedule limit reached")
            entry = {"id": str(uuid4()), **data.model_dump()}
            self.schedules.append(entry)
            self._save()
            return entry

    def update(self, ident: str, data: SchedulePatch) -> dict | None:
        with self._lock:
            for entry in self.schedules:
                if entry["id"] == ident:
                    entry.update(data.model_dump(exclude_unset=True, exclude_none=True))
                    self._save()
                    return entry.copy()
            return None

    def delete(self, ident: str) -> bool:
        with self._lock:
            before = len(self.schedules)
            self.schedules = [item for item in self.schedules if item["id"] != ident]
            if len(self.schedules) == before:
                return False
            self._save()
            return True

    def set_live(self, enabled: bool):
        with self._lock:
            self.live_enabled = enabled
            self.last_at = None  # Enabling never replays an earlier time.
            self._save()

    def is_held(self, device_id: str) -> bool:
        with self._lock:
            self._expire_holds()
            return device_id in self.manual_holds or device_id in self.schedule_holds

    def _expire_holds(self):
        now = datetime.now(timezone.utc)
        expired = [device for device, at in self.manual_expires_at.items()
                   if at is not None and datetime.fromisoformat(at) <= now]
        for device in expired:
            self.manual_holds.discard(device)
            self.manual_expires_at.pop(device, None)
            self.energy.log_activity("manual_expired", "Prioritas manual berakhir; perangkat tidak diubah", device)
        if expired:
            self._save()

    def set_manual_duration(self, minutes: int):
        with self._lock:
            if type(minutes) is not int or not 0 <= minutes <= 1440:
                raise ValueError("manual duration must be 0..1440 minutes")
            self.manual_hold_minutes = minutes
            self._save()

    def manual_override(self, device_id: str):
        with self._lock:
            self.manual_holds.add(device_id)
            self.manual_expires_at[device_id] = ((datetime.now(timezone.utc) + timedelta(minutes=self.manual_hold_minutes)).isoformat()
                                                  if self.manual_hold_minutes else None)
            self.schedule_holds.discard(device_id)
            self._save()

    def release(self, device_id: str):
        with self._lock:
            self.manual_holds.discard(device_id)
            self.manual_expires_at.pop(device_id, None)
            self.schedule_holds.discard(device_id)
            self._save()

    def release_all(self):
        with self._lock:
            self.manual_holds.clear()
            self.manual_expires_at.clear()
            self.schedule_holds.clear()
            self._save()

    def tick(self, clock: dict, rooms: list[dict], mqtt_connected: bool):
        with self._lock:
            self._expire_holds()
            now_utc = datetime.now(timezone.utc)
            for ident, (schedule_id, device_id, desired, sent) in list(self.pending.items()):
                if (now_utc - sent).total_seconds() > 15:
                    self.pending.pop(ident, None)
                    self.energy.log_activity("schedule_timeout", "Ack jadwal tidak diterima", device_id, ident)
            mode = clock["mode"]
            ready = clock["ready"] and mqtt_connected and all(room["fresh"] for room in rooms)
            active = ready and mode == "simulation" and clock["playing"]
            current = datetime.fromisoformat(clock["now"]).astimezone(WIB)
            previous = self.last_at
            same = self.last_mode == mode and self.last_epoch == clock["epoch"]
            self.last_at, self.last_mode, self.last_epoch = current if active else None, mode, clock["epoch"]
            if not active or not same or previous is None:
                return
            elapsed = (current - previous).total_seconds()
            if elapsed <= 0 or elapsed > max(120, clock["speed"] * 3):
                return
            days = [previous.date()]
            if current.date() != previous.date():
                days.append(current.date())
            pending_devices = {entry[1] for entry in self.pending.values()}
            for entry in self.schedules:
                if not entry["enabled"]:
                    continue
                hour, minute = map(int, entry["time"].split(":"))
                for day in days:
                    due = datetime(day.year, day.month, day.day, hour, minute, tzinfo=WIB)
                    key = day.isoformat() + ":" + entry["id"]
                    if not previous < due <= current or key in self.last_runs:
                        continue
                    self.last_runs[key] = due.isoformat()
                    self.last_runs = {k: v for k, v in self.last_runs.items()
                                      if k[:10] >= (day - timedelta(days=14)).isoformat()}
                    self._save()
                    for device_id, desired in entry["devices"].items():
                        room = next((r for r in rooms if any(d["device_id"] == device_id for d in (r["telemetry"] or {}).get("devices", []))), None)
                        reason = ("prioritas manual aktif" if device_id in self.manual_holds else
                                  "perintah lain menunggu ack" if device_id in pending_devices else
                                  "telemetri ruang tidak segar" if room is None or not room["fresh"] else None)
                        if reason:
                            self.energy.log_activity("schedule_skipped", f"{entry['name']} dilewati: {reason}", device_id)
                            continue
                        command_id = self.publish(CommandRequest(device_id=device_id, is_on=desired))
                        if command_id is None:
                            self.energy.log_activity("schedule_failed", "MQTT menolak publikasi jadwal", device_id)
                            continue
                        self.schedule_holds.add(device_id)
                        self.pending[command_id] = (entry["id"], device_id, desired, now_utc)
                        pending_devices.add(device_id)
                        self.energy.log_activity("schedule_published", entry["name"], device_id, command_id)
                    self._save()

    def on_ack(self, ack: dict):
        with self._lock:
            item = self.pending.pop(ack["command_id"], None)
            if item is None or item[1:3] != (ack["device_id"], ack["is_on"]):
                return
            kind = "schedule_confirmed" if ack["ok"] else "schedule_rejected"
            self.energy.log_activity(kind, "ESP32 mengonfirmasi jadwal" if ack["ok"] else "ESP32 menolak jadwal",
                                     ack["device_id"], ack["command_id"])
            if not ack["ok"]:
                self.schedule_holds.discard(ack["device_id"])
            self._save()
