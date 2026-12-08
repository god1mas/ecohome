"""Validated local daily schedule contracts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

from app.schemas.messaging import DEVICE_IDS


class ScheduleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)
    time: str = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    devices: dict[str, StrictBool] = Field(min_length=1, max_length=6)
    enabled: StrictBool = True

    @model_validator(mode="after")
    def exact_device_ids(self):
        if not set(self.devices).issubset(DEVICE_IDS):
            raise ValueError("unknown device in schedule")
        return self


class SchedulePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=80)
    time: str | None = Field(default=None, pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    devices: dict[str, StrictBool] | None = Field(default=None, min_length=1, max_length=6)
    enabled: StrictBool | None = None

    @model_validator(mode="after")
    def valid_patch(self):
        if not self.model_fields_set or all(getattr(self, key) is None for key in self.model_fields_set) or \
                (self.devices is not None and not set(self.devices).issubset(DEVICE_IDS)):
            raise ValueError("schedule patch is empty or has unknown device")
        return self


class ScheduleSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    live_enabled: StrictBool


class ScheduleEnabled(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool
