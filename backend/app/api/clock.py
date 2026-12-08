"""Local virtual-clock API, gated by ESP32-confirmed simulation mode."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, model_validator

from app.api.simulation import current_state

router = APIRouter(prefix="/clock", tags=["clock"])


class ClockControl(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["play", "pause", "reset", "seek", "speed"]
    at: datetime | None = None
    speed: Literal[1, 10, 60, 120] | None = None

    @model_validator(mode="after")
    def valid_shape(self):
        if self.action == "seek":
            if self.at is None or self.at.tzinfo is None or self.speed is not None:
                raise ValueError("seek requires a timezone-aware timestamp only")
        elif self.action == "speed":
            if self.speed is None or self.at is not None:
                raise ValueError("speed requires a supported multiplier only")
        elif self.at is not None or self.speed is not None:
            raise ValueError("action cannot include extra parameters")
        return self


@router.get("")
def get_clock(request: Request):
    simulation = current_state(request)
    mode = simulation["mode"]
    ready = simulation["confirmed"] and simulation["mqtt_connected"]
    return request.app.state.clock.snapshot(mode, ready)


@router.post("")
def control_clock(command: ClockControl, request: Request):
    simulation = current_state(request)
    if not simulation["mqtt_connected"] or not simulation["confirmed"] or simulation["mode"] != "simulation":
        raise HTTPException(status_code=409, detail="Fresh ESP32-confirmed simulation mode is required")
    try:
        request.app.state.clock.control(command.action, at=command.at, speed=command.speed)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return request.app.state.clock.snapshot("simulation", True)
