"""Bounded WebSocket fan-out from the Paho callback thread to FastAPI's loop."""

import asyncio


class TelemetryEvents:
    def __init__(self):
        self._loop: asyncio.AbstractEventLoop | None = None
        self._clients: set[asyncio.Queue] = set()

    def bind(self):
        self._loop = asyncio.get_running_loop()

    def unbind(self):
        self._loop = None
        self._clients.clear()

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=3)
        self._clients.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue):
        self._clients.discard(queue)

    @property
    def client_count(self) -> int:
        return len(self._clients)

    def publish(self, sample: dict):
        loop = self._loop
        if loop is None:
            return
        try:
            loop.call_soon_threadsafe(self._fan_out, sample)
        except RuntimeError:
            pass  # Server shutdown closed the loop.

    def _fan_out(self, sample: dict):
        for queue in tuple(self._clients):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait({"type": "telemetry", "room": sample})
