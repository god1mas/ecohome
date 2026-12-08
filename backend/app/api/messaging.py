"""Minimal Phase 03 MQTT inspection and command entry points."""

from fastapi import APIRouter, HTTPException, Request

from app.schemas.messaging import CommandRequest, ROOM_DEVICES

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


@router.get("/monitor")
def monitor(request: Request):
    """Live diagnostics; MQTT connectivity is distinct from fresh ESP32 telemetry."""
    rooms = request.app.state.runtime.rooms()
    return {"mqtt": request.app.state.mqtt.diagnostics(),
            "websocket_clients": request.app.state.events.client_count,
            "rooms": [{"room_id": room["room_id"], "fresh": room["fresh"],
                       "age_seconds": room["age_seconds"],
                       "received_at_utc": room["telemetry"].get("received_at_utc") if room["telemetry"] else None,
                       "sequence": room["telemetry"].get("sequence") if room["telemetry"] else None,
                       "sensor_mode": room["telemetry"].get("sensor_mode") if room["telemetry"] else None,
                       "sensor_sources": room["telemetry"].get("sensor_sources") if room["telemetry"] else None}
                      for room in rooms],
            "commands": request.app.state.runtime.command_monitor(),
            "activity": request.app.state.energy.activity(20)}


@router.post("/commands", status_code=202)
def send_command(command: CommandRequest, request: Request):
    with request.app.state.schedule._lock:
        if request.app.state.mqtt.status != "connected":
            raise HTTPException(status_code=503, detail="MQTT is not connected")
        room_id = next(room_id for room_id, devices in ROOM_DEVICES.items()
                       if any(device_id == command.device_id for device_id, _ in devices))
        room = next(room for room in request.app.state.runtime.rooms() if room["room_id"] == room_id)
        if (not room["fresh"] or room_id not in request.app.state.runtime.session_rooms() or
                not room["telemetry"] or room["telemetry"].get("wifi_connected") is not True):
            raise HTTPException(status_code=409, detail="Fresh ESP32 telemetry is required for this device")
        if (room["telemetry"].get("schema_version") == 2 and
                request.app.state.runtime.confirmed_sensor_mode() != "simulation"):
            raise HTTPException(status_code=409, detail="Confirmed Simulation Mode is required")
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
