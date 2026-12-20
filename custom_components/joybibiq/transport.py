"""BLE notification transport with injectable client factory."""
import asyncio
import logging
import time
from dataclasses import dataclass
from .protocol import decode, ProbeData, BaseData, ChecksumError, encode_target, encode_sound

LOGGER = logging.getLogger(__name__)
SERVICE_UUID = "01020304-0506-1000-8000-00805f9b34fb"
WRITE_UUID = "000084cf-f7e3-55b4-6c4c-9fd140100a16"
NOTIFY_UUID = "000084cf-f7e3-55b4-6c4c-9fd140100a17"

def matches_device(name, service_uuids=()):
    return (name or "").upper() == "JOYBIBIQ" or SERVICE_UUID in {
        str(uuid).lower() for uuid in service_uuids
    }

@dataclass
class Snapshot:
    probe: ProbeData | None = None
    probe2: ProbeData | None = None
    base: BaseData | None = None
    probe_at: float | None = None
    probe2_at: float | None = None
    base_at: float | None = None
    connected: bool = False
    invalid_frames: int = 0
    checksum_errors: int = 0
    valid_frames: int = 0
    connection_attempts: int = 0
    sessions: int = 0
    last_valid_at: float | None = None
    last_error: str | None = None
    last_failure_phase: str | None = None
    phase: str = "STOPPED"
    retry_delay: float | None = None

class Transport:
    def __init__(self, client_factory, *, wait_for_device=None, stale_after=15.0,
                 clock=time.monotonic, silence_timeout=45.0,
                 connection_poll_interval=5.0, initial_backoff=1.0, max_backoff=60.0):
        self.factory = client_factory
        self.wait_for_device = wait_for_device
        self.connection_poll_interval = connection_poll_interval
        self.initial_backoff = initial_backoff
        self.max_backoff = max_backoff
        self.stale_after = stale_after
        self.clock = clock
        self.silence_timeout = silence_timeout
        self.state = Snapshot()
        self._stop = asyncio.Event()
        self._task = None
        self._client = None
        self._write_lock = asyncio.Lock()
        self._packet_event = asyncio.Event()

    def fresh(self, timestamp):
        return self.state.connected and timestamp is not None and self.clock() - timestamp <= self.stale_after

    @property
    def probe_available(self):
        return self.fresh(self.state.probe_at)

    @property
    def probe2_available(self):
        return self.fresh(self.state.probe2_at)

    @property
    def base_available(self):
        return self.fresh(self.state.base_at)

    def _notification(self, sender, data):
        try:
            packet = decode(bytes(data))
        except ChecksumError:
            self.state.checksum_errors += 1
            self.state.invalid_frames += 1
            return
        except ValueError:
            self.state.invalid_frames += 1
            return
        if self.state.last_valid_at is None:
            LOGGER.debug('First valid BLE frame received')
        self.state.valid_frames += 1
        self.state.last_valid_at = self.clock()
        if isinstance(packet, ProbeData):
            if packet.probe_id == 1:
                self.state.probe = packet
                self.state.probe_at = self.clock()
            else:
                self.state.probe2 = packet
                self.state.probe2_at = self.clock()
        elif isinstance(packet, BaseData):
            self.state.base = packet
            self.state.base_at = self.clock()
        self._packet_event.set()

    @property
    def write_available(self):
        return (self.state.connected and self._client is not None
                and self._client.is_connected and getattr(self._client, "supports_write", False))

    @property
    def target_write_available(self):
        p = self.state.probe
        return bool(self.write_available and self.probe_available and p is not None
                    and p.received and not p.no_signal and not p.status & 0x80)

    @property
    def sound_write_available(self):
        p = self.state.base
        return bool(self.write_available and self.base_available and p is not None
                    and not p.status & ~0x03)

    async def set_target(self, target):
        await self._write("probe", target, encode_target,
                          lambda p: p.target_c == target and p.food_type == 0 and p.received and not p.no_signal,
                          lambda: self.target_write_available)

    async def set_sound(self, enabled):
        await self._write("base", enabled, encode_sound,
                          lambda p: p.sound_enabled == enabled,
                          lambda: self.sound_write_available)

    async def _write(self, field, value, encoder, matches, available, timeout=8):
        # Never queue a user command across a BLE reconnect or replay automatically.
        client, session = self._client, self.state.sessions
        async with self._write_lock:
            if client is not self._client or session != self.state.sessions or not available():
                raise ConnectionError("No fresh writable BLE session")
            original = getattr(self.state, field)
            data = encoder(original, value)
            if matches(original):
                return
            await asyncio.wait_for(client.write(data), timeout)
            async def confirm():
                while True:
                    self._packet_event.clear()
                    if client is not self._client or session != self.state.sessions or not self.write_available:
                        raise ConnectionError("BLE disconnected before confirmation")
                    current = getattr(self.state, field)
                    if current is not original and getattr(self, field + "_available") and matches(current):
                        if field == "base" and (current.timer_value != original.timer_value
                                                or (current.status & ~2) != (original.status & ~2)):
                            raise ValueError("Unrelated dock settings changed; verify device")
                        return
                    await self._packet_event.wait()
            await asyncio.wait_for(confirm(), timeout)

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
        self.state.phase = "STOPPED"
        self.state.retry_delay = None

    async def _cleanup(self, client, subscribed):
        if subscribed and client.is_connected:
            try:
                await asyncio.wait_for(client.stop_notify(NOTIFY_UUID), 5)
            except Exception:
                LOGGER.debug("Stop notify failed", exc_info=True)
        try:
            await asyncio.wait_for(client.disconnect(), 5)
        except Exception:
            LOGGER.debug("Disconnect failed", exc_info=True)

    async def _run(self):
        delay = self.initial_backoff
        while not self._stop.is_set():
            disconnected = asyncio.Event()
            active = asyncio.Event()
            loop = asyncio.get_running_loop()

            def on_disconnect(_client, event=disconnected, armed=active):
                if armed.is_set():
                    loop.call_soon_threadsafe(event.set)

            client = None
            subscribed = False
            subscribed_at = None
            valid_at_start = self.state.valid_frames
            try:
                self.state.phase = "WAITING_FOR_DEVICE"
                self.state.retry_delay = None
                if self.wait_for_device is not None:
                    await self.wait_for_device()

                self.state.phase = "CONNECTING"
                self.state.connection_attempts += 1
                client = self.factory(on_disconnect)
                await asyncio.wait_for(client.connect(), 60)
                if not client.is_connected:
                    raise ConnectionError("Disconnected before subscription")
                self.state.phase = "SUBSCRIBING"
                self.state.probe_at = self.state.probe2_at = self.state.base_at = None
                self.state.last_valid_at = None
                active.set()

                def notify(sender, data, armed=active, session_client=client):
                    if armed.is_set() and session_client.is_connected:
                        self._notification(sender, data)

                LOGGER.debug("BLE connected; subscribing")
                await asyncio.wait_for(client.start_notify(NOTIFY_UUID, notify), 10)
                subscribed = True
                if not client.is_connected:
                    raise ConnectionError("Disconnected during subscription")
                self.state.sessions += 1
                self._client = client
                self.state.connected = True
                self.state.phase = "CONNECTED"
                subscribed_at = self.clock()
                LOGGER.debug("BLE notifications subscribed")

                while True:
                    if not client.is_connected:
                        raise ConnectionError("Bluetooth link lost")
                    # An earlier retry's callback may arrive after connect
                    # succeeds. Only treat it as link loss if the client agrees.
                    disconnected.clear()
                    try:
                        await asyncio.wait_for(
                            disconnected.wait(),
                            min(self.connection_poll_interval, self.silence_timeout),
                        )
                    except asyncio.TimeoutError:
                        pass
                    if not client.is_connected:
                        raise ConnectionError("Bluetooth link lost")
                    last = self.state.last_valid_at
                    if self.clock() - (last if last is not None else subscribed_at) >= self.silence_timeout:
                        raise TimeoutError("No valid notifications")
            except asyncio.CancelledError:
                raise
            except Exception as err:
                self.state.last_error = type(err).__name__
                self.state.last_failure_phase = self.state.phase
                LOGGER.debug("BLE session failed in %s", self.state.phase, exc_info=True)
            finally:
                active.clear()
                self._client = None
                self.state.connected = False
                self._packet_event.set()
                # Reset only after a genuinely useful, sustained subscription,
                # not after a slow failed connection attempt.
                if (subscribed_at is not None
                        and self.clock() - subscribed_at >= 30
                        and self.state.valid_frames > valid_at_start):
                    delay = self.initial_backoff
                if client is not None:
                    self.state.phase = "DISCONNECTING"
                    cleanup = asyncio.create_task(self._cleanup(client, subscribed))
                    try:
                        await asyncio.shield(cleanup)
                    except asyncio.CancelledError:
                        # Unload may arrive during an already-running cleanup.
                        # Wait for the bounded cleanup before ending this worker.
                        await cleanup
                        raise

            self.state.phase = "BACKOFF"
            self.state.retry_delay = delay
            try:
                await asyncio.wait_for(self._stop.wait(), delay)
            except asyncio.TimeoutError:
                pass
            delay = min(delay * 2, self.max_backoff)

