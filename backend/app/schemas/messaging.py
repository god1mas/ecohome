"""Strict wire and API contracts shared conceptually with the ESP32."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

ROOM_DEVICES = {
    "living-room": (("living-room-lamp", 12), ("living-room-ac", 750)),
    "bedroom": (("bedroom-lamp", 12), ("bedroom-ac", 500)),
    "kitchen": (("kitchen-lamp", 10), ("kitchen-fan", 45)),
}
DEVICE_IDS = frozenset(device for pair in ROOM_DEVICES.values() for device, _ in pair)


class DeviceState(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: str
    rated_power_w: int
    is_on: StrictBool


class Telemetry(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    schema_version: Literal[1]
    message_type: Literal["telemetry"]
    node_id: Literal["ecohome-esp32-01"]
    room_id: Literal["living-room", "bedroom", "kitchen"]
    sequence: int = Field(gt=0, le=4294967295)
    uptime_ms: int = Field(ge=0, le=4294967295)
    wifi_connected: StrictBool
    temperature_c: float | None = Field(ge=-40, le=80)
    humidity_pct: float | None = Field(ge=0, le=100)
    light_lux: float | None = Field(ge=0)
    motion_detected: StrictBool | None
    devices: list[DeviceState] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def valid_devices(self):
        expected = ROOM_DEVICES[self.room_id]
        actual = tuple((d.device_id, d.rated_power_w) for d in self.devices)
        if actual != expected:
            raise ValueError("devices must match room IDs and nominal powers")
        return self


class CommandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: str
    is_on: StrictBool

    @model_validator(mode="after")
    def valid_device(self):
        if self.device_id not in DEVICE_IDS:
            raise ValueError("unknown device_id")
        return self


class CommandAck(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1]
    message_type: Literal["command_ack"]
    node_id: Literal["ecohome-esp32-01"]
    command_id: UUID
    device_id: str
    is_on: StrictBool
    ok: StrictBool

    @model_validator(mode="after")
    def valid_device(self):
        if self.device_id not in DEVICE_IDS:
            raise ValueError("unknown device_id")
        return self
