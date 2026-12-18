"""Read-only BLE notification transport with injectable client factory."""
import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Callable
from .protocol import decode, ProbeData, BaseData

LOGGER = logging.getLogger(__name__)
SERVICE_UUID = "01020304-0506-1000-8000-00805f9b34fb"
NOTIFY_UUID = "000084cf-f7e3-55b4-6c4c-9fd140100a17"

def matches_device(name, service_uuids=()):
    return (name or "").upper() == "JOYBIBIQ" or SERVICE_UUID in {
        str(uuid).lower() for uuid in service_uuids
    }

@dataclass
class Snapshot:
    probe: ProbeData | None = None
    base: BaseData | None = None
    probe_at: float | None = None
    base_at: float | None = None
    connected: bool = False
    invalid_frames: int = 0

class Transport:
    def __init__(self, client_factory, *, stale_after=15.0, clock=time.monotonic):
        self.factory = client_factory
        self.stale_after = stale_after
        self.clock = clock
        self.state = Snapshot()
        self._stop = asyncio.Event()
        self._task = None

    def fresh(self, timestamp):
        return self.state.connected and timestamp is not None and self.clock() - timestamp <= self.stale_after

    @property
    def probe_available(self):
        return self.fresh(self.state.probe_at)

    @property
    def base_available(self):
        return self.fresh(self.state.base_at)

    def notification(self, sender, data):
        if not self.state.connected:
            return
        try:
            packet = decode(bytes(data))
        except ValueError:
            self.state.invalid_frames += 1
            return
        if isinstance(packet, ProbeData):
            self.state.probe = packet
            self.state.probe_at = self.clock()
        elif isinstance(packet, BaseData):
            self.state.base = packet
            self.state.base_at = self.clock()

    async def start(self):
        if self._task is None or self._task.done():
            self._stop.clear()
            self._task = asyncio.create_task(self._run())

    async def stop(self):
        self._stop.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            finally:
                self._task = None

    async def _run(self):
        delay = 1.0
        while not self._stop.is_set():
            disconnected = asyncio.Event()
            loop = asyncio.get_running_loop()
            def on_disconnect(client, event=disconnected):
                loop.call_soon_threadsafe(event.set)
            client = None
            subscribed = False
            started = self.clock()
            try:
                client = self.factory(on_disconnect)
                await asyncio.wait_for(client.connect(), 20)
                self.state.probe_at = self.state.base_at = None
                self.state.connected = True
                def notify(sender, data, event=disconnected):
                    if not event.is_set():
                        self.notification(sender, data)
                await asyncio.wait_for(client.start_notify(NOTIFY_UUID, notify), 10)
                subscribed = True
                await disconnected.wait()
            except asyncio.CancelledError:
                raise
            except Exception:
                LOGGER.debug("BLE session failed", exc_info=True)
            finally:
                disconnected.set()
                self.state.connected = False
                if client is not None:
                    if subscribed and client.is_connected:
                        try:
                            await asyncio.wait_for(client.stop_notify(NOTIFY_UUID), 5)
                        except Exception:
                            LOGGER.debug("Stop notify failed", exc_info=True)
                    try:
                        await asyncio.wait_for(client.disconnect(), 5)
                    except Exception:
                        LOGGER.debug("Disconnect failed", exc_info=True)
            if self.clock() - started >= 30:
                delay = 1.0
            try:
                await asyncio.wait_for(self._stop.wait(), delay)
            except asyncio.TimeoutError:
                pass
            delay = min(delay * 2, 60.0)
