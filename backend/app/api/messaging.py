"""Minimal Phase 03 MQTT inspection and command entry points."""

from fastapi import APIRouter, HTTPException, Request

from app.schemas.messaging import CommandRequest

router = APIRouter(tags=["messaging"])


@router.get("/status")
def status(request: Request):
    rooms = request.app.state.runtime.rooms()
    return {"service": "ecohome-api", "mqtt": request.app.state.mqtt.diagnostics(),
            "fresh_rooms": sum(room["fresh"] for room in rooms),
            "rooms_with_telemetry": sum(room["telemetry"] is not None for room in rooms),
            "persistence": request.app.state.runtime.persistence_status,
            "websocket_clients": request.app.state.events.client_count}


@router.get("/rooms")
def rooms(request: Request):
    return {"rooms": request.app.state.runtime.rooms()}


@router.get("/telemetry/latest")
def latest(request: Request):
    return {"rooms": request.app.state.runtime.latest()}


@router.post("/commands", status_code=202)
def send_command(command: CommandRequest, request: Request):
    command_id = request.app.state.mqtt.publish_command(command)
    if command_id is None:
        raise HTTPException(status_code=503, detail="MQTT is not connected")
    request.app.state.automation.manual_override(command.device_id)
    request.app.state.schedule.manual_override(command.device_id)
    request.app.state.automation.note_manual(command_id, command.device_id, command.is_on)
    return {"command_id": command_id, "status": "published", "device_id": command.device_id,
            "is_on": command.is_on}


@router.get("/commands/{command_id}")
def command_ack(command_id: str, request: Request):
    ack = request.app.state.runtime.ack(command_id)
    if ack is None:
        raise HTTPException(status_code=404, detail="No acknowledgement received")
    return ack
