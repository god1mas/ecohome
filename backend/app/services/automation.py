"""Opt-in, conservative rules that publish only through the existing MQTT bridge."""

import logging
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Callable

from pydantic import ValidationError

from app.schemas.energy import AutomationConfig
from app.schemas.messaging import CommandRequest, DEVICE_IDS
from app.services.energy import EnergyService, atomic_json, utc

log = logging.getLogger(__name__)
ACK_TIMEOUT_SECONDS = 15


class AutomationService:
    def __init__(self, directory: Path | None, energy: EnergyService,
                 publish: Callable[[CommandRequest], str | None],
                 mqtt_connected: Callable[[], bool]):
        self._lock = RLock()
        self._path = directory / "automation.json" if directory is not None else None
        self._energy = energy
        self._publish = publish
        self._mqtt_connected = mqtt_connected
        self._config = AutomationConfig()
        self._pending: dict[str, tuple[str, bool, datetime, str]] = {}
        self._superseded: dict[str, tuple[str, bool, datetime, str]] = {}
        self._last_command: dict[str, datetime] = {}
        self._schedule_guard: Callable[[str], bool] = lambda _device: False
        self.persistence_status = "disabled" if self._path is None else "ok"
        if self._path is not None and self._path.exists():
            try:
                self._config = AutomationConfig.model_validate_json(self._path.read_text(encoding="utf-8"))
            except (OSError, ValueError, ValidationError):
                self.persistence_status = "error"
                log.warning("Ignoring invalid local automation settings")

    def _save(self) -> None:
        if self._path is None:
            return
        try:
            atomic_json(self._path, self._config.model_dump(mode="json"))
            self.persistence_status = "ok"
        except OSError:
            self.persistence_status = "error"
            log.warning("Could not persist local automation settings")

    def set_schedule_guard(self, guard: Callable[[str], bool]) -> None:
        self._schedule_guard = guard

    def config(self) -> dict:
        with self._lock:
            self._expire_pending(datetime.now(timezone.utc))
            return {**self._config.model_dump(mode="json"),
                    "pending_devices": sorted(self._pending),
                    "persistence": self.persistence_status}

    def update(self, config: AutomationConfig) -> dict:
        with self._lock:
            self._config = config
            self._save()
            self._energy.log_activity("automation_settings", "Pengaturan otomasi diperbarui")
            return self.config()

    def set_mode(self, device_id: str, mode: str) -> dict:
        if device_id not in DEVICE_IDS:
            raise ValueError("unknown device")
        with self._lock:
            self._config.modes[device_id] = mode
            self._save()
            self._energy.log_activity("automation_mode", f"Mode {device_id}: {mode}", device_id)
            return self.config()

    def manual_override(self, device_id: str) -> None:
        with self._lock:
            if self._config.modes[device_id] != "manual":
                self._config.modes[device_id] = "manual"
                self._save()
                self._energy.log_activity("manual_override", "Perintah manual menonaktifkan mode otomatis", device_id)

    def note_manual(self, command_id: str, device_id: str, is_on: bool) -> None:
        with self._lock:
            old = self._pending.get(device_id)
            if old is not None:
                self._superseded[old[0]] = (device_id, old[1], old[2], old[3])
            self._pending[device_id] = (command_id, is_on, datetime.now(timezone.utc), "manual")
            self._energy.log_activity("manual_published", "Perintah manual dipublikasikan", device_id, command_id)

    def _expire_pending(self, now: datetime) -> None:
        for device, (command_id, _desired, sent, origin) in list(self._pending.items()):
            if (now - sent).total_seconds() >= ACK_TIMEOUT_SECONDS:
                self._pending.pop(device, None)
                self._energy.log_activity("command_timeout", f"{origin} command tidak mendapat ack", device, command_id)
        for command_id, (device, _desired, sent, origin) in list(self._superseded.items()):
            if (now - sent).total_seconds() >= ACK_TIMEOUT_SECONDS:
                self._superseded.pop(command_id, None)
                self._energy.log_activity("command_timeout", f"{origin} command yang diganti tidak mendapat ack", device, command_id)

    def on_ack(self, ack: dict) -> None:
        with self._lock:
            device = ack["device_id"]
            pending = self._pending.get(device)
            if pending is not None and pending[0] == ack["command_id"] and pending[1] == ack["is_on"]:
                self._pending.pop(device, None)
            else:
                superseded = self._superseded.get(ack["command_id"])
                if superseded is None or superseded[:2] != (device, ack["is_on"]):
                    return
                self._superseded.pop(ack["command_id"], None)
            kind = "command_confirmed" if ack["ok"] else "command_rejected"
            self._energy.log_activity(kind, "ESP32 mengonfirmasi perintah" if ack["ok"] else
                                      "ESP32 menolak perintah", device, ack["command_id"])

    def evaluate(self, record: dict) -> None:
        now = datetime.now(timezone.utc)
        stamp = utc(record["received_at_utc"])
        with self._lock:
            self._expire_pending(now)
            if (not self._config.enabled or not self._mqtt_connected() or
                not 0 <= (now - stamp).total_seconds() <= 15):
                return
            rules = self._config.rules
            room = record["room_id"]
            for device in record["devices"]:
                device_id = device["device_id"]
                if self._config.modes[device_id] != "automatic" or device_id in self._pending or self._schedule_guard(device_id):
                    continue
                last = self._last_command.get(device_id)
                if last is not None and (now - last).total_seconds() < rules.cooldown_seconds:
                    continue
                desired = None
                reason = None
                if device_id.endswith("-lamp"):
                    lux = record["light_lux"]
                    if lux is not None and record["motion_detected"] is True and lux < rules.lamp_on_lux_below and not device["is_on"]:
                        desired, reason = True, "Gerakan dan cahaya rendah"
                    elif lux is not None and lux > rules.lamp_off_lux_above and device["is_on"]:
                        desired, reason = False, "Cahaya tinggi"
                else:
                    temp = record["temperature_c"]
                    if temp is not None and record["motion_detected"] is True and temp >= rules.cooling_on_c_at_least and not device["is_on"]:
                        desired, reason = True, "Gerakan dan suhu tinggi"
                    elif temp is not None and temp <= rules.cooling_off_c_at_most and device["is_on"]:
                        desired, reason = False, "Suhu rendah"
                if desired is None:
                    continue
                command_id = self._publish(CommandRequest(device_id=device_id, is_on=desired))
                if command_id is None:
                    self._energy.log_activity("automation_suspended", "MQTT tidak tersedia saat keputusan", device_id)
                    continue
                self._pending[device_id] = (command_id, desired, now, "automatic")
                self._last_command[device_id] = now
                self._energy.log_activity("automation_published", reason, device_id, command_id)
