"""Estimated energy, opt-in automation and bounded local activity APIs."""

from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request

from app.schemas.energy import (
    ActivityResponse, AutomationConfig, AutomationModeUpdate, AutomationView,
    EnergyBreakdown, EnergyHistory, EnergySummary, TariffSettings, TariffUpdate,
)
from app.schemas.messaging import DEVICE_IDS

router = APIRouter(tags=["energy"])


@router.get("/energy/virtual")
def virtual_energy(request: Request, period: Literal["hourly", "daily"] = "hourly",
                   limit: int = Query(default=48, ge=1, le=336)):
    """Separate virtual-time estimates; never inserted into v1 live files."""
    mode = request.app.state.runtime.confirmed_sensor_mode()
    connected = request.app.state.mqtt.status == "connected"
    clock = request.app.state.clock.snapshot(mode, mode == "simulation" and connected)
    return request.app.state.virtual_energy.view(clock, request.app.state.runtime.rooms(), connected, period, limit)


def current_rooms(request: Request) -> tuple[list[dict], bool]:
    rooms = request.app.state.runtime.rooms()
    for room in rooms:
        if room["telemetry"] and room["telemetry"].get("sensor_mode") == "simulation":
            room["fresh"] = False
    return rooms, request.app.state.mqtt.status == "connected"


@router.get("/energy/summary", response_model=EnergySummary)
def summary(request: Request):
    """Today's WIB estimates and fresh-only current power."""
    rooms, mqtt = current_rooms(request)
    return request.app.state.energy.summary(rooms, mqtt)


@router.get("/energy/history", response_model=EnergyHistory)
def history(request: Request, period: Literal["hourly", "daily"] = "hourly",
            limit: int = Query(default=24, ge=1, le=336)):
    """Only buckets containing accounted energy; no fabricated zero buckets."""
    return request.app.state.energy.history(period, limit)


@router.get("/energy/breakdown", response_model=EnergyBreakdown)
def breakdown(request: Request):
    """Today's duration and energy for each exact device and room."""
    rooms, mqtt = current_rooms(request)
    return request.app.state.energy.breakdown(rooms, mqtt)


@router.get("/energy/settings", response_model=TariffSettings)
def settings(request: Request):
    return request.app.state.energy.tariff()


@router.put("/energy/settings", response_model=TariffSettings)
def update_settings(value: TariffUpdate, request: Request):
    result = request.app.state.energy.set_tariff(value.tariff_rp_per_kwh)
    if request.app.state.energy.persistence_status == "error":
        raise HTTPException(status_code=500, detail="Could not save local tariff")
    return result


@router.get("/automation", response_model=AutomationView)
def automation(request: Request):
    return request.app.state.automation.config()


@router.put("/automation", response_model=AutomationView)
def update_automation(value: AutomationConfig, request: Request):
    result = request.app.state.automation.update(value)
    if request.app.state.automation.persistence_status == "error":
        raise HTTPException(status_code=500, detail="Could not save local automation")
    return result


@router.put("/automation/devices/{device_id}", response_model=AutomationView)
def update_mode(device_id: str, value: AutomationModeUpdate, request: Request):
    if device_id not in DEVICE_IDS:
        raise HTTPException(status_code=404, detail="Unknown device")
    result = request.app.state.automation.set_mode(device_id, value.mode)
    if request.app.state.automation.persistence_status == "error":
        raise HTTPException(status_code=500, detail="Could not save local automation")
    return result


@router.get("/activity", response_model=ActivityResponse)
def activity(request: Request, limit: int = Query(default=30, ge=1, le=100)):
    return {"events": request.app.state.energy.activity(limit)}
