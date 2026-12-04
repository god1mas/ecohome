"""Validated Phase 05 energy and automation API contracts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

from app.schemas.messaging import DEVICE_IDS


class TariffUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    tariff_rp_per_kwh: float = Field(ge=0, le=1_000_000)


class AutomationRules(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    lamp_on_lux_below: float = Field(default=200, ge=0, le=100_000)
    lamp_off_lux_above: float = Field(default=400, ge=0, le=100_000)
    cooling_on_c_at_least: float = Field(default=30, ge=-40, le=80)
    cooling_off_c_at_most: float = Field(default=26, ge=-40, le=80)
    cooldown_seconds: int = Field(default=30, ge=5, le=3600)

    @model_validator(mode="after")
    def valid_hysteresis(self):
        if self.lamp_off_lux_above <= self.lamp_on_lux_below:
            raise ValueError("lamp OFF threshold must exceed ON threshold")
        if self.cooling_off_c_at_most >= self.cooling_on_c_at_least:
            raise ValueError("cooling OFF threshold must be below ON threshold")
        return self


class AutomationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1] = 1
    enabled: StrictBool = False
    modes: dict[str, Literal["manual", "automatic"]] = Field(
        default_factory=lambda: {device: "manual" for device in sorted(DEVICE_IDS)})
    rules: AutomationRules = Field(default_factory=AutomationRules)

    @model_validator(mode="after")
    def exact_devices(self):
        if set(self.modes) != DEVICE_IDS:
            raise ValueError("automation modes must include exactly six device IDs")
        return self


class AutomationModeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["manual", "automatic"]


class TariffSettings(TariffUpdate):
    schema_version: Literal[1]
    is_simulation_tariff: Literal[True]


class EnergySummary(BaseModel):
    estimated: Literal[True]
    timezone: Literal["Asia/Jakarta"]
    date: str
    tariff_rp_per_kwh: float
    current_power_w: float | None
    power_coverage: Literal["complete", "partial", "none"]
    fresh_rooms: int
    today_kwh: float
    today_cost_rp: float
    unknown_device_seconds: float
    unknown_intervals: int
    unresolved_restart_rooms: int
    persistence: Literal["ok", "error", "disabled"]


class HistoryPoint(BaseModel):
    bucket_start: str
    energy_kwh: float
    cost_rp: float


class EnergyHistory(BaseModel):
    period: Literal["hourly", "daily"]
    timezone: Literal["Asia/Jakarta"]
    estimated: Literal[True]
    points: list[HistoryPoint]


class DeviceBreakdown(BaseModel):
    device_id: str
    room_id: str
    rated_power_w: int
    is_on: bool | None
    current_power_w: int | None
    today_duration_seconds: float
    today_kwh: float
    today_cost_rp: float


class RoomBreakdown(BaseModel):
    room_id: str
    current_power_w: int | None
    today_kwh: float
    today_cost_rp: float


class EnergyBreakdown(BaseModel):
    devices: list[DeviceBreakdown]
    rooms: list[RoomBreakdown]


class AutomationView(AutomationConfig):
    pending_devices: list[str]
    persistence: Literal["ok", "error", "disabled"]


class ActivityEvent(BaseModel):
    id: str
    at_utc: str
    kind: str
    message: str
    device_id: str | None
    command_id: str | None


class ActivityResponse(BaseModel):
    events: list[ActivityEvent]
