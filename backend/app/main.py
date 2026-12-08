"""Local API and optional MQTT bridge. Missing local credentials leave MQTT off."""

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.messaging import router as messaging_router
from app.api.energy import router as energy_router
from app.api.advisor import router as advisor_router
from app.api.simulation import router as simulation_router
from app.api.clock import router as clock_router
from app.api.schedule import router as schedule_router
from app.core.config import frontend_origin
from app.core.mqtt_config import MqttConfig, ROOT, mqtt_config
from app.mqtt.bridge import MqttBridge
from app.services.events import TelemetryEvents
from app.services.state import RuntimeState
from app.services.energy import EnergyService
from app.services.automation import AutomationService
from app.services.advisor import AdvisorService
from app.services.clock import VirtualClock
from app.services.schedule import ScheduleService
from app.services.virtual_energy import VirtualEnergyService
from app.services.simulation_negotiator import SimulationNegotiator

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.events.bind()
    app.state.runtime.set_listener(app.state.events.publish)
    app.state.mqtt.start()
    async def tick_clock():
        while True:
            app.state.simulation_negotiator.tick()
            mode = app.state.runtime.confirmed_sensor_mode()
            connected = app.state.mqtt.status == "connected"
            snapshot = app.state.clock.snapshot(mode, mode != "unknown" and connected)
            if not (snapshot["mode"] == "simulation" and snapshot["ready"] and snapshot["playing"]):
                app.state.virtual_energy.interrupt()
            app.state.schedule.tick(snapshot, app.state.runtime.rooms(), connected)
            await asyncio.sleep(1)
    clock_task = asyncio.create_task(tick_clock())
    try:
        yield
    finally:
        clock_task.cancel()
        await asyncio.gather(clock_task, return_exceptions=True)
        app.state.mqtt.stop()
        app.state.runtime.set_listener(None)
        app.state.events.unbind()


def create_app(config: MqttConfig | None = None, state: RuntimeState | None = None) -> FastAPI:
    api = FastAPI(title="EcoHome API", version="0.1.0", lifespan=lifespan)
    api.state.runtime = state if state is not None else RuntimeState(ROOT / "data/runtime/latest-telemetry.json")
    api.state.events = TelemetryEvents()
    api.state.mqtt = MqttBridge(config if config is not None else mqtt_config(), api.state.runtime)
    api.state.simulation_negotiator = SimulationNegotiator(api.state.runtime, api.state.mqtt)
    api.state.energy = EnergyService(api.state.runtime.runtime_dir)
    api.state.virtual_energy = VirtualEnergyService(api.state.runtime.runtime_dir, api.state.energy.tariff)
    api.state.clock = VirtualClock(api.state.runtime.runtime_dir / "virtual-clock.json" if api.state.runtime.runtime_dir else None)
    def on_disconnect():
        api.state.energy.mark_disconnected()
        api.state.virtual_energy.interrupt()
    api.state.mqtt.on_disconnect = on_disconnect
    api.state.automation = AutomationService(
        api.state.runtime.runtime_dir, api.state.energy,
        api.state.mqtt.publish_command, lambda: api.state.mqtt.status == "connected")
    api.state.schedule = ScheduleService(api.state.runtime.runtime_dir, api.state.energy, api.state.mqtt.publish_command)
    api.state.automation.set_schedule_guard(api.state.schedule.is_held)
    api.state.advisor = AdvisorService(api.state.runtime.runtime_dir, ROOT / "ml/models",
                                       api.state.runtime, api.state.mqtt, api.state.energy, api.state.automation,
                                       api.state.schedule)
    def process_telemetry(record: dict) -> None:
        if record.get("sensor_mode") == "simulation":
            api.state.energy.mark_disconnected()
            mode = api.state.runtime.confirmed_sensor_mode()
            snapshot = api.state.clock.snapshot(mode, mode == "simulation" and api.state.mqtt.status == "connected")
            api.state.virtual_energy.ingest(record, snapshot)
        else:
            api.state.virtual_energy.interrupt()
            api.state.energy.ingest(record)
        api.state.automation.evaluate(record)
    def process_ack(record: dict) -> None:
        api.state.automation.on_ack(record)
        api.state.schedule.on_ack(record)
        api.state.advisor.on_ack(record)
    api.state.runtime.set_processors(process_telemetry, process_ack)
    api.add_middleware(
        CORSMiddleware,
        allow_origins=[frontend_origin()],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )
    api.include_router(health_router, prefix="/api")
    api.include_router(messaging_router, prefix="/api")
    api.include_router(energy_router, prefix="/api")
    api.include_router(advisor_router, prefix="/api")
    api.include_router(simulation_router, prefix="/api")
    api.include_router(clock_router, prefix="/api")
    api.include_router(schedule_router, prefix="/api")

    @api.websocket("/ws/telemetry")
    async def telemetry_socket(websocket: WebSocket):
        origin = websocket.headers.get("origin")
        if origin and origin != frontend_origin():
            await websocket.close(code=1008)
            return
        await websocket.accept()
        queue = api.state.events.subscribe()
        await websocket.send_json({"type": "snapshot", "rooms": api.state.runtime.latest()})
        try:
            while True:
                incoming = asyncio.create_task(websocket.receive_text())
                outgoing = asyncio.create_task(queue.get())
                try:
                    done, _ = await asyncio.wait((incoming, outgoing), return_when=asyncio.FIRST_COMPLETED)
                    if incoming in done:
                        incoming.result()  # Detect disconnect; ignore text heartbeats.
                    if outgoing in done:
                        await websocket.send_json(outgoing.result())
                finally:
                    for task in (incoming, outgoing):
                        if not task.done():
                            task.cancel()
                    await asyncio.gather(incoming, outgoing, return_exceptions=True)
        except (WebSocketDisconnect, asyncio.CancelledError):
            pass
        finally:
            api.state.events.unsubscribe(queue)

    return api


app = create_app()
