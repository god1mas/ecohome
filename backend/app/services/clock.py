"""Backend-authoritative, restart-safe Jakarta virtual clock."""

import json
import os
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock

WIB = timezone(timedelta(hours=7), name="Asia/Jakarta")
SPEEDS = (1, 10, 60, 120)


class VirtualClock:
    def __init__(self, path: Path | None = None, monotonic=time.monotonic):
        self.path = path
        self.monotonic = monotonic
        self.lock = Lock()
        self.virtual = datetime.now(WIB)
        self.speed = 1
        self.playing = False
        self.epoch = 0
        self.last_tick = monotonic()
        self.last_saved = self.last_tick
        if path and path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                parsed = datetime.fromisoformat(data["virtual_at"])
                if parsed.tzinfo is None or data["speed"] not in SPEEDS:
                    raise ValueError("invalid clock state")
                self.virtual = parsed.astimezone(WIB)
                self.speed = data["speed"]
                self.epoch = max(0, int(data["epoch"])) + 1
                # Restart must never silently replay time or scheduled actions.
                self.playing = False
            except (OSError, ValueError, KeyError, TypeError):
                self.virtual = datetime.now(WIB)

    def _save(self):
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=self.path.parent,
                                             prefix="clock-", suffix=".tmp", delete=False) as file:
                temporary = Path(file.name)
                json.dump({"schema_version": 1, "virtual_at": self.virtual.isoformat(),
                           "speed": self.speed, "epoch": self.epoch}, file, separators=(",", ":"))
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self.path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def _tick(self, ready: bool):
        now = self.monotonic()
        elapsed = max(0.0, now - self.last_tick)
        self.last_tick = now
        if not ready:
            if self.playing:
                self.playing = False
                self.epoch += 1
                self._save()
            return
        if self.playing and elapsed > 0:
            # A long unobserved gap is unknown, not fictitious virtual runtime.
            if elapsed > 2.5:
                self.playing = False
                self.epoch += 1
                self._save()
            else:
                self.virtual += timedelta(seconds=elapsed * self.speed)
                if now - self.last_saved >= 5:
                    self._save()
                    self.last_saved = now

    def snapshot(self, mode: str, ready: bool) -> dict:
        with self.lock:
            self._tick(ready and mode == "simulation")
            actual = datetime.now(WIB)
            return {"mode": mode, "ready": ready, "now": (self.virtual if mode == "simulation" else actual).isoformat(),
                    "actual_now": actual.isoformat(), "virtual_now": self.virtual.isoformat(),
                    "speed": self.speed, "playing": self.playing if mode == "simulation" else False,
                    "epoch": self.epoch, "timezone": "Asia/Jakarta",
                    "source": "virtual" if mode == "simulation" else "actual" if mode == "live" else "unconfirmed"}

    def control(self, action: str, *, at: datetime | None = None, speed: int | None = None) -> dict:
        with self.lock:
            self._tick(True)
            if action == "play":
                self.playing = True
            elif action == "pause":
                self.playing = False
            elif action == "reset":
                self.virtual = datetime.now(WIB)
                self.playing = False
                self.epoch += 1
            elif action == "seek" and at is not None and at.tzinfo is not None:
                self.virtual = at.astimezone(WIB)
                self.epoch += 1
            elif action == "speed" and speed in SPEEDS:
                self.speed = speed
            else:
                raise ValueError("invalid clock control")
            self.last_tick = self.monotonic()
            self._save()
            return {"virtual_at": self.virtual.isoformat(), "speed": self.speed,
                    "playing": self.playing, "epoch": self.epoch}
