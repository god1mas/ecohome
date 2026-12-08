"""Bounded local recurring schedules and explicit priority release."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.schemas.messaging import DEVICE_IDS
from app.schemas.schedule import ScheduleEnabled, ScheduleInput, SchedulePatch, ScheduleSettings

router = APIRouter(prefix="/schedules", tags=["schedules"])


class ManualDuration(BaseModel):
    minutes: int = Field(ge=0, le=1440)  # 0 means persistent until explicit release.


@router.get("")
def list_schedules(request: Request):
    return request.app.state.schedule.view()


@router.post("", status_code=201)
def create_schedule(value: ScheduleInput, request: Request):
    try:
        result = request.app.state.schedule.create(value)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if request.app.state.schedule.persistence_status == "error":
        raise HTTPException(status_code=500, detail="Could not save schedule")
    return result


@router.put("/settings")
def update_settings(value: ScheduleSettings, request: Request):
    request.app.state.schedule.set_live(value.live_enabled)
    if request.app.state.schedule.persistence_status == "error":
        raise HTTPException(status_code=500, detail="Could not save schedule settings")
    return request.app.state.schedule.view()


@router.put("/manual-duration")
def manual_duration(value: ManualDuration, request: Request):
    request.app.state.schedule.set_manual_duration(value.minutes)
    return request.app.state.schedule.view()


@router.put("/{schedule_id}/enabled")
def enable_schedule(schedule_id: str, value: ScheduleEnabled, request: Request):
    result = request.app.state.schedule.update(schedule_id, SchedulePatch(enabled=value.enabled))
    if result is None:
        raise HTTPException(status_code=404, detail="Unknown schedule")
    return result


@router.put("/{schedule_id}")
def update_schedule(schedule_id: str, value: SchedulePatch, request: Request):
    result = request.app.state.schedule.update(schedule_id, value)
    if result is None:
        raise HTTPException(status_code=404, detail="Unknown schedule")
    return result


@router.delete("/{schedule_id}", status_code=204)
def delete_schedule(schedule_id: str, request: Request):
    if not request.app.state.schedule.delete(schedule_id):
        raise HTTPException(status_code=404, detail="Unknown schedule")


@router.post("/release/{device_id}")
def release_override(device_id: str, request: Request):
    if device_id not in DEVICE_IDS:
        raise HTTPException(status_code=404, detail="Unknown device")
    request.app.state.schedule.release(device_id)
    return request.app.state.schedule.view()


@router.post("/release-all")
def release_all(request: Request):
    request.app.state.schedule.release_all()
    return request.app.state.schedule.view()
