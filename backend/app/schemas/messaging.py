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


SensorName = Literal["temperature_c", "humidity_pct", "light_lux", "motion_detected"]
RoomName = Literal["living-room", "bedroom", "kitchen"]


class SensorReadings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    temperature_c: float | None = Field(ge=-40, le=80)
    humidity_pct: float | None = Field(ge=0, le=100)
    light_lux: float | None = Field(ge=0)
    motion_detected: StrictBool | None


class SensorSources(BaseModel):
    model_config = ConfigDict(extra="forbid")
    temperature_c: Literal["raw", "override"]
    humidity_pct: Literal["raw", "override"]
    light_lux: Literal["raw", "override"]
    motion_detected: Literal["raw", "override"]


class Telemetry(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    schema_version: Literal[1, 2]
    message_type: Literal["telemetry"]
    node_id: Literal["ecohome-esp32-01"]
    room_id: RoomName
    sequence: int = Field(gt=0, le=4294967295)
    uptime_ms: int = Field(ge=0, le=4294967295)
    wifi_connected: StrictBool
    temperature_c: float | None = Field(ge=-40, le=80)
    humidity_pct: float | None = Field(ge=0, le=100)
    light_lux: float | None = Field(ge=0)
    motion_detected: StrictBool | None
    devices: list[DeviceState] = Field(min_length=2, max_length=2)
    sensor_mode: Literal["live", "simulation"] | None = None
    raw_sensors: SensorReadings | None = None
    sensor_sources: SensorSources | None = None

    @model_validator(mode="after")
    def valid_devices(self):
        expected = ROOM_DEVICES[self.room_id]
        actual = tuple((d.device_id, d.rated_power_w) for d in self.devices)
        if actual != expected:
            raise ValueError("devices must match room IDs and nominal powers")
        if self.schema_version == 2:
            if self.sensor_mode is None or self.raw_sensors is None or self.sensor_sources is None:
                raise ValueError("v2 telemetry requires sensor mode, raw readings and sources")
            for name in SensorReadings.model_fields:
                source = getattr(self.sensor_sources, name)
                if source == "override" and self.sensor_mode != "simulation":
                    raise ValueError("live telemetry cannot contain overrides")
                if source == "raw" and getattr(self, name) != getattr(self.raw_sensors, name):
                    raise ValueError("effective raw reading differs from raw sensor")
        elif self.sensor_mode is not None or self.raw_sensors is not None or self.sensor_sources is not None:
            raise ValueError("v1 telemetry cannot claim v2 sensor metadata")
        return self


class SensorCommandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    operation: Literal["mode", "set", "clear"]
    mode: Literal["live", "simulation"] | None = None
    room_id: RoomName | None = None
    sensor: SensorName | None = None
    value: float | StrictBool | None = None

    @model_validator(mode="after")
    def valid_operation(self):
        if self.operation == "mode":
            if self.mode is None or self.room_id is not None or self.sensor is not None or self.value is not None:
                raise ValueError("mode operation requires only mode")
            return self
        if self.mode is not None or self.room_id is None or self.sensor is None:
            raise ValueError("sensor operation requires room_id and sensor")
        if self.operation == "clear":
            if self.value is not None:
                raise ValueError("clear operation cannot include value")
            return self
        value = self.value
        if self.sensor == "motion_detected":
            if type(value) is not bool:
                raise ValueError("motion override must be boolean")
        elif type(value) not in (int, float) or value is None:
            raise ValueError("numeric sensor override required")
        else:
            limits = {"temperature_c": (-40, 80), "humidity_pct": (0, 100), "light_lux": (0, 100000)}
            low, high = limits[self.sensor]
            if not low <= value <= high:
                raise ValueError("sensor override outside supported range")
        return self


class SensorAck(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[2]
    message_type: Literal["sensor_ack"]
    node_id: Literal["ecohome-esp32-01"]
    command_id: UUID
    operation: Literal["mode", "set", "clear"]
    room_id: RoomName | Literal[""]
    sensor: SensorName | Literal[""]
    mode: Literal["live", "simulation"]
    ok: StrictBool
    error: Literal["invalid_request", "live_mode"] | None = None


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
