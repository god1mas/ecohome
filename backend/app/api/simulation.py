"""ESP32-confirmed simulation controls; no local sensor fabrication."""

from fastapi import APIRouter, HTTPException, Request

from app.schemas.messaging import SensorCommandRequest

router = APIRouter(prefix="/simulation", tags=["simulation"])


def current_state(request: Request) -> dict:
    rooms = request.app.state.runtime.rooms()
    modes = {room["telemetry"].get("sensor_mode") for room in rooms
             if room["fresh"] and room["telemetry"] and room["telemetry"].get("schema_version") == 2}
    confirmed = len(modes) == 1 and all(room["fresh"] and room["telemetry"] and
                                        room["telemetry"].get("schema_version") == 2 for room in rooms)
    return {"mode": next(iter(modes)) if confirmed else "unknown", "confirmed": confirmed,
            "mqtt_connected": request.app.state.mqtt.status == "connected",
            "rooms": [{"room_id": room["room_id"], "fresh": room["fresh"],
                       "sensor_mode": room["telemetry"].get("sensor_mode") if room["telemetry"] else None,
                       "raw_sensors": room["telemetry"].get("raw_sensors") if room["telemetry"] else None,
                       "sensor_sources": room["telemetry"].get("sensor_sources") if room["telemetry"] else None,
                       "received_at_utc": room["telemetry"].get("received_at_utc") if room["telemetry"] else None}
                      for room in rooms]}


@router.get("/state")
def simulation_state(request: Request):
    return current_state(request)


@router.post("/commands", status_code=202)
def sensor_command(command: SensorCommandRequest, request: Request):
    state = current_state(request)
    if not state["mqtt_connected"] or not request.app.state.mqtt.sensor_control_ready:
        raise HTTPException(status_code=503, detail="MQTT sensor acknowledgements are not subscribed")
    if not state["confirmed"]:
        raise HTTPException(status_code=409, detail="Fresh v2 ESP32 telemetry is required")
    if command.operation != "mode" and state["mode"] != "simulation":
        raise HTTPException(status_code=409, detail="Sensor overrides require confirmed simulation mode")
    if command.room_id and not next(room for room in state["rooms"] if room["room_id"] == command.room_id)["fresh"]:
        raise HTTPException(status_code=409, detail="Room telemetry is stale")
    command_id = request.app.state.mqtt.publish_sensor_command(command)
    if command_id is None:
        raise HTTPException(status_code=503, detail="MQTT publish failed")
    return {"command_id": command_id, "status": "published", **command.model_dump(exclude_none=True)}


@router.get("/commands/{command_id}")
def sensor_command_ack(command_id: str, request: Request):
    ack = request.app.state.runtime.sensor_ack(command_id)
    if ack is None:
        raise HTTPException(status_code=404, detail="No matching ESP32 acknowledgement received")
    return ack
