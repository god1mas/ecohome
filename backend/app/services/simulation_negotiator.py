"""Bounded, ESP32-acknowledged transition to the sole application sensor mode."""

import time

from app.schemas.messaging import SensorCommandRequest


class SimulationNegotiator:
    def __init__(self, runtime, mqtt, monotonic=time.monotonic):
        self.runtime, self.mqtt, self.monotonic = runtime, mqtt, monotonic
        self.command_id: str | None = None
        self.sent_at = 0.0
        self.next_attempt = 0.0
        self.attempts = 0
        self.acknowledged = False
        self.status = "waiting_for_esp32"

    def tick(self):
        now = self.monotonic()
        rooms = self.runtime.rooms()
        ready = self.mqtt.sensor_control_ready and self.runtime.session_rooms() == {"living-room", "bedroom", "kitchen"} and len(rooms) == 3 and all(
            room["fresh"] and room["telemetry"] and room["telemetry"].get("schema_version") == 2
            for room in rooms)
        if not ready:
            self.command_id = None
            self.acknowledged = False
            self.attempts = 0
            self.next_attempt = now
            self.status = "waiting_for_esp32"
            return
        if self.runtime.confirmed_sensor_mode() == "simulation":
            self.command_id = None
            self.acknowledged = False
            self.attempts = 0
            self.status = "confirmed"
            return
        if self.command_id:
            ack = self.runtime.sensor_ack(self.command_id)
            if ack and ack["operation"] == "mode" and ack["mode"] == "simulation":
                if not ack["ok"]:
                    self.command_id = None
                    self.acknowledged = False
                    self.next_attempt = now + 5
                    self.status = "rejected"
                else:
                    self.acknowledged = True
                    self.status = "awaiting_telemetry"
            if self.command_id and now - self.sent_at < 15:
                return
            self.command_id = None
            self.acknowledged = False
            self.next_attempt = now + 5
            self.status = "retry_wait"
        if now < self.next_attempt:
            return
        if self.attempts >= 3:
            self.attempts = 0
            self.next_attempt = now + 30
            self.status = "backoff"
            return
        command_id = self.mqtt.publish_sensor_command(SensorCommandRequest(operation="mode", mode="simulation"))
        if command_id:
            self.command_id = command_id
            self.sent_at = now
            self.attempts += 1
            self.status = "awaiting_ack"
        else:
            self.next_attempt = now + 5
            self.status = "publish_failed"

    def view(self):
        return {"status": self.status, "attempts": self.attempts,
                "acknowledged": self.acknowledged,
                "command_id": self.command_id}
