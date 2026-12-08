"""Phase 03 latest-sample state and one bounded, atomic local snapshot."""

import json
import logging
import os
import tempfile
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Callable

from app.schemas.messaging import CommandAck, ROOM_DEVICES, SensorAck, SensorCommandRequest, Telemetry

log = logging.getLogger(__name__)
FRESH_AFTER_SECONDS = 15


class RuntimeState:
    def __init__(self, snapshot_path: Path | None = None):
        self._lock = Lock()
        self._rooms: dict[str, dict] = {}
        self._session_rooms: set[str] = set()
        self._acks: OrderedDict[str, dict] = OrderedDict()
        self._commands: OrderedDict[str, tuple[str, bool]] = OrderedDict()
        self._command_sent_at: dict[str, datetime] = {}
        self._sensor_commands: OrderedDict[str, SensorCommandRequest] = OrderedDict()
        self._sensor_acks: OrderedDict[str, dict] = OrderedDict()
        self._snapshot_path = snapshot_path
        self._persistence_status = "disabled" if snapshot_path is None else "ok"
        self._listener: Callable[[dict], None] | None = None
        self._telemetry_handler: Callable[[dict], None] | None = None
        self._ack_handler: Callable[[dict], None] | None = None
        if snapshot_path is not None and snapshot_path.is_file():
            self._load_snapshot()

    def _load_snapshot(self):
        try:
            payload = json.loads(self._snapshot_path.read_text(encoding="utf-8"))
            if payload["schema_version"] != 1 or not isinstance(payload["rooms"], list):
                raise ValueError("wrong snapshot shape")
            restored = {}
            for record in payload["rooms"]:
                received = datetime.fromisoformat(record["received_at_utc"])
                if received.tzinfo is None:
                    raise ValueError("snapshot timestamp lacks timezone")
                sample = Telemetry.model_validate({k: v for k, v in record.items() if k != "received_at_utc"})
                restored[sample.room_id] = {**sample.model_dump(mode="json"),
                                            "received_at_utc": received.astimezone(timezone.utc).isoformat()}
            self._rooms = restored
        except (OSError, ValueError, KeyError, TypeError):
            self._persistence_status = "error"
            log.warning("Ignoring invalid local telemetry snapshot")

    def set_listener(self, listener: Callable[[dict], None] | None):
        with self._lock:
            self._listener = listener

    @property
    def runtime_dir(self) -> Path | None:
        return self._snapshot_path.parent if self._snapshot_path is not None else None

    def set_processors(self, telemetry: Callable[[dict], None] | None,
                       acknowledgement: Callable[[dict], None] | None):
        with self._lock:
            self._telemetry_handler = telemetry
            self._ack_handler = acknowledgement

    @property
    def persistence_status(self) -> str:
        with self._lock:
            return self._persistence_status

    def _write_snapshot(self, records: list[dict]):
        if self._snapshot_path is None:
            return
        target = self._snapshot_path
        temporary = None
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent,
                                             prefix="latest-", suffix=".tmp", delete=False) as file:
                temporary = Path(file.name)
                json.dump({"schema_version": 1, "rooms": records}, file,
                          separators=(",", ":"), allow_nan=False)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, target)
            self._persistence_status = "ok"
        except OSError:
            self._persistence_status = "error"
            log.warning("Could not persist local telemetry snapshot")
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def receive_telemetry(self, sample: Telemetry):
        record = sample.model_dump(mode="json")
        with self._lock:
            current = self._rooms.get(sample.room_id)
            if current and (current["sequence"], current["uptime_ms"]) == (sample.sequence, sample.uptime_ms):
                return False
            record["received_at_utc"] = datetime.now(timezone.utc).isoformat()
            self._rooms[sample.room_id] = record
            self._session_rooms.add(sample.room_id)
            self._write_snapshot([self._rooms[room].copy() for room in ROOM_DEVICES if room in self._rooms])
            listener = self._listener
            processor = self._telemetry_handler
        if listener is not None:
            listener(record.copy())
        if processor is not None:
            processor(record.copy())
        return True

    def latest(self) -> list[dict]:
        with self._lock:
            return [self._rooms[room].copy() for room in ROOM_DEVICES if room in self._rooms]

    def rooms(self) -> list[dict]:
        now = datetime.now(timezone.utc)
        with self._lock:
            result = []
            for room_id in ROOM_DEVICES:
                sample = self._rooms.get(room_id)
                age = (now - datetime.fromisoformat(sample["received_at_utc"])).total_seconds() if sample else None
                result.append({"room_id": room_id, "fresh": age is not None and 0 <= age <= FRESH_AFTER_SECONDS,
                               "age_seconds": max(0, round(age, 1)) if age is not None else None,
                               "telemetry": sample.copy() if sample else None})
            return result

    def confirmed_sensor_mode(self) -> str:
        rooms = self.rooms()
        with self._lock:
            if self._session_rooms != set(ROOM_DEVICES):
                return "unknown"
        if not all(room["fresh"] and room["telemetry"] and
                   room["telemetry"].get("schema_version") == 2 for room in rooms):
            return "unknown"
        modes = {room["telemetry"].get("sensor_mode") for room in rooms}
        return next(iter(modes)) if len(modes) == 1 else "unknown"

    def session_rooms(self) -> set[str]:
        with self._lock:
            return self._session_rooms.copy()

    def register_command(self, command_id: str, device_id: str, is_on: bool):
        with self._lock:
            self._commands[command_id] = (device_id, is_on)
            self._command_sent_at[command_id] = datetime.now(timezone.utc)
            while len(self._commands) > 100:
                old_id, _ = self._commands.popitem(last=False)
                self._acks.pop(old_id, None)
                self._command_sent_at.pop(old_id, None)

    def drop_command(self, command_id: str):
        with self._lock:
            self._commands.pop(command_id, None)
            self._command_sent_at.pop(command_id, None)

    def receive_ack(self, ack: CommandAck) -> bool:
        command_id = str(ack.command_id)
        with self._lock:
            if self._commands.get(command_id) != (ack.device_id, ack.is_on):
                return False
            record = ack.model_dump(mode="json")
            record["received_at_utc"] = datetime.now(timezone.utc).isoformat()
            self._acks[command_id] = record
            processor = self._ack_handler
        if processor is not None:
            processor(record.copy())
        return True

    def ack(self, command_id: str) -> dict | None:
        with self._lock:
            record = self._acks.get(command_id)
            return record.copy() if record else None

    def register_sensor_command(self, command_id: str, command: SensorCommandRequest):
        with self._lock:
            self._sensor_commands[command_id] = command
            while len(self._sensor_commands) > 100:
                old_id, _ = self._sensor_commands.popitem(last=False)
                self._sensor_acks.pop(old_id, None)

    def drop_sensor_command(self, command_id: str):
        with self._lock:
            self._sensor_commands.pop(command_id, None)

    def receive_sensor_ack(self, ack: SensorAck) -> bool:
        command_id = str(ack.command_id)
        with self._lock:
            expected = self._sensor_commands.get(command_id)
            if expected is None or expected.operation != ack.operation or \
                    (expected.room_id or "") != ack.room_id or (expected.sensor or "") != ack.sensor or \
                    (expected.operation == "mode" and expected.mode != ack.mode):
                return False
            record = ack.model_dump(mode="json")
            record["received_at_utc"] = datetime.now(timezone.utc).isoformat()
            self._sensor_acks[command_id] = record
            return True

    def sensor_ack(self, command_id: str) -> dict | None:
        with self._lock:
            record = self._sensor_acks.get(command_id)
            return record.copy() if record else None

    def command_monitor(self) -> dict:
        """Bounded public diagnostics: identifiers and outcomes, never broker credentials."""
        with self._lock:
            now = datetime.now(timezone.utc)
            devices = [{"command_id": ident, "device_id": device, "is_on": desired,
                        "status": ("confirmed" if self._acks[ident]["ok"] else "rejected") if ident in self._acks else
                                  "timeout" if (now - self._command_sent_at[ident]).total_seconds() >= 15 else "pending",
                        "ack_at_utc": self._acks[ident]["received_at_utc"] if ident in self._acks else None}
                       for ident, (device, desired) in list(self._commands.items())[-20:]]
            sensors = [{"command_id": ident, "operation": command.operation,
                        "room_id": command.room_id, "sensor": command.sensor,
                        "status": ("confirmed" if self._sensor_acks[ident]["ok"] else "rejected") if ident in self._sensor_acks else "pending",
                        "ack_at_utc": self._sensor_acks[ident]["received_at_utc"] if ident in self._sensor_acks else None}
                       for ident, command in list(self._sensor_commands.items())[-20:]]
            return {"device_commands": list(reversed(devices)), "sensor_commands": list(reversed(sensors))}
