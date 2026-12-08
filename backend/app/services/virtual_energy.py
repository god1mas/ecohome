"""Separate conservative virtual-time energy ledger for confirmed ESP32 simulation telemetry."""

import csv
import math
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from threading import RLock

from app.services.clock import WIB
from app.services.energy import DEVICE_POWER, DEVICE_ROOM, ENERGY_FIELDS, atomic_csv, utc


class VirtualEnergyService:
    def __init__(self, directory: Path | None, tariff):
        self.path = directory / "virtual-energy-hourly.csv" if directory else None
        self.tariff = tariff
        self._lock = RLock()
        self._hourly: dict[tuple[str, str], float] = {}
        self._last: dict[str, dict] = {}
        self.persistence_status = "disabled" if self.path is None else "ok"
        if self.path and self.path.is_file():
            try:
                with self.path.open(newline="", encoding="utf-8") as file:
                    for row in csv.DictReader(file):
                        device = row["device_id"]
                        duration = float(row["duration_seconds"])
                        energy = float(row["energy_kwh"])
                        stamp = datetime.fromisoformat(row["bucket_start"])
                        if (device not in DEVICE_POWER or row["room_id"] != DEVICE_ROOM[device] or
                            stamp.tzinfo is None or not math.isfinite(duration) or duration < 0 or
                            not math.isfinite(energy) or not math.isclose(energy, DEVICE_POWER[device] * duration / 3_600_000,
                                                                    rel_tol=1e-7, abs_tol=1e-9)):
                            raise ValueError("invalid virtual energy CSV")
                        self._hourly[(stamp.astimezone(WIB).isoformat(), device)] = duration
            except (OSError, ValueError, KeyError, TypeError):
                self.persistence_status = "error"
        # No last sample is restored: restart gaps are never counted.

    def interrupt(self):
        with self._lock:
            self._last.clear()

    def _persist(self):
        if self.path is None:
            return
        try:
            rows = [{"bucket_start": bucket, "room_id": DEVICE_ROOM[device], "device_id": device,
                     "duration_seconds": format(seconds, ".9f"),
                     "energy_kwh": format(DEVICE_POWER[device] * seconds / 3_600_000, ".12f")}
                    for (bucket, device), seconds in sorted(self._hourly.items())]
            atomic_csv(self.path, ENERGY_FIELDS, rows)
            self.persistence_status = "ok"
        except OSError:
            self.persistence_status = "error"

    def _add(self, device: str, start: datetime, end: datetime):
        cursor = start.astimezone(WIB)
        finish = end.astimezone(WIB)
        while cursor < finish:
            bucket = cursor.replace(minute=0, second=0, microsecond=0)
            end_segment = min(finish, bucket + timedelta(hours=1))
            key = (bucket.isoformat(), device)
            self._hourly[key] = self._hourly.get(key, 0) + (end_segment - cursor).total_seconds()
            cursor = end_segment

    def ingest(self, record: dict, clock: dict):
        with self._lock:
            if (record.get("sensor_mode") != "simulation" or clock["mode"] != "simulation" or
                    not clock["ready"] or not clock["playing"]):
                self._last.clear()
                return
            room = record["room_id"]
            current = {"sequence": record["sequence"], "uptime_ms": record["uptime_ms"],
                       "received": utc(record["received_at_utc"]), "virtual": datetime.fromisoformat(clock["now"]),
                       "epoch": clock["epoch"], "speed": clock["speed"],
                       "states": {item["device_id"]: item["is_on"] for item in record["devices"]}}
            previous = self._last.get(room)
            if previous and previous["sequence"] == current["sequence"] and previous["uptime_ms"] == current["uptime_ms"]:
                return
            self._last[room] = current
            if previous is None or previous["epoch"] != current["epoch"] or previous["speed"] != current["speed"]:
                return
            actual = (current["received"] - previous["received"]).total_seconds()
            virtual = (current["virtual"] - previous["virtual"]).total_seconds()
            if (actual <= 0 or actual > 15 or virtual <= 0 or virtual > actual * current["speed"] * 1.1 + 1 or
                    current["sequence"] - previous["sequence"] != 3 or current["uptime_ms"] <= previous["uptime_ms"]):
                return
            changed = False
            for device, state in current["states"].items():
                if state and previous["states"].get(device) is True:
                    self._add(device, previous["virtual"], current["virtual"])
                    changed = True
            if changed:
                # Bound disk use even after repeated date jumps.
                if len(self._hourly) > 336 * 6:
                    keep = sorted({key[0] for key in self._hourly})[-336:]
                    self._hourly = {key: value for key, value in self._hourly.items() if key[0] in keep}
                self._persist()

    def view(self, clock: dict, rooms: list[dict], mqtt_connected: bool, period="hourly", limit=48) -> dict:
        with self._lock:
            day = clock.get("virtual_now", clock["now"])[:10]
            tariff = self.tariff()["tariff_rp_per_kwh"]
            known = {}
            if clock["mode"] == "simulation" and clock["ready"] and mqtt_connected:
                for room in rooms:
                    sample = room["telemetry"]
                    if room["fresh"] and sample and sample.get("sensor_mode") == "simulation":
                        known.update({item["device_id"]: item["is_on"] for item in sample["devices"]})
            devices = []
            for device, power in DEVICE_POWER.items():
                duration = sum(value for (bucket, ident), value in self._hourly.items() if ident == device and bucket[:10] == day)
                kwh = power * duration / 3_600_000
                devices.append({"device_id": device, "room_id": DEVICE_ROOM[device], "rated_power_w": power,
                                "is_on": known.get(device), "current_power_w": power if known.get(device) else 0 if device in known else None,
                                "today_duration_seconds": round(duration, 3), "today_kwh": round(kwh, 12),
                                "today_cost_rp": round(kwh * tariff, 3)})
            room_rows = []
            for room in ("living-room", "bedroom", "kitchen"):
                items = [item for item in devices if item["room_id"] == room]
                powers = [item["current_power_w"] for item in items]
                room_rows.append({"room_id": room, "current_power_w": sum(powers) if all(p is not None for p in powers) else None,
                                  "today_kwh": round(sum(item["today_kwh"] for item in items), 12),
                                  "today_cost_rp": round(sum(item["today_cost_rp"] for item in items), 3)})
            totals = defaultdict(float)
            for (bucket, device), seconds in self._hourly.items():
                key = bucket if period == "hourly" else bucket[:10] + "T00:00:00+07:00"
                totals[key] += DEVICE_POWER[device] * seconds / 3_600_000
            history = [{"bucket_start": key, "energy_kwh": round(value, 9), "cost_rp": round(value * tariff, 3)}
                       for key, value in sorted(totals.items())[-limit:]]
            fresh = len(known) // 2
            power = sum(item["current_power_w"] or 0 for item in devices)
            total_kwh = sum(item["today_kwh"] for item in devices)
            return {"mode": "simulation", "clock": clock,
                    "summary": {"estimated": True, "timezone": "Asia/Jakarta", "date": day,
                                "tariff_rp_per_kwh": tariff, "current_power_w": power if fresh else None,
                                "power_coverage": "complete" if fresh == 3 else "partial" if fresh else "none",
                                "fresh_rooms": fresh, "today_kwh": round(total_kwh, 12),
                                "today_cost_rp": round(total_kwh * tariff, 3),
                                # Excluded intervals are deliberately not measured; zero would imply none occurred.
                                "unknown_device_seconds": None, "unknown_intervals": None,
                                "unresolved_restart_rooms": None,
                                "persistence": self.persistence_status},
                    "breakdown": {"devices": devices, "rooms": room_rows},
                    "history": {"period": period, "timezone": "Asia/Jakarta", "estimated": True, "points": history}}
