import asyncio
import unittest
from functools import reduce
from operator import xor
from custom_components.joybibiq.transport import Transport, matches_device, SERVICE_UUID, NOTIFY_UUID

def frame(payload):
    raw = bytes.fromhex("cc dd 0a " + payload)
    return raw + bytes([reduce(xor, raw, 0)])

class FakeClient:
    is_connected = False
    async def connect(self):
        self.is_connected = True
    async def start_notify(self, uuid, callback):
        assert uuid == NOTIFY_UUID
        callback(None, frame("01 52 80 00 7d 04"))
        callback(None, frame("0f 01 2c 7d 02 01"))
        callback(None, b"bad")
    async def stop_notify(self, uuid):
        pass
    async def disconnect(self):
        self.is_connected = False

class TransportTests(unittest.IsolatedAsyncioTestCase):
    def test_discovery(self):
        self.assertTrue(matches_device("joybibiq"))
        self.assertTrue(matches_device(None, [SERVICE_UUID.upper()]))
        self.assertFalse(matches_device("other"))

    async def test_session(self):
        now = [100.0]
        client = FakeClient()
        transport = Transport(lambda callback: client, clock=lambda: now[0])
        await transport.start()
        try:
            for _ in range(100):
                if transport.base_available:
                    break
                await asyncio.sleep(.001)
            self.assertTrue(transport.probe_available)
            self.assertTrue(transport.base_available)
            self.assertEqual(transport.state.probe.temperature_c, 32)
            self.assertEqual(transport.state.invalid_frames, 1)
            now[0] += 16
            self.assertFalse(transport.probe_available)
            self.assertFalse(transport.base_available)
        finally:
            await transport.stop()
        self.assertFalse(client.is_connected)
        self.assertFalse(transport.state.connected)

    async def test_silent_session(self):
        class Silent(FakeClient):
            async def start_notify(self, uuid, callback):
                pass
        client = Silent()
        transport = Transport(lambda callback: client, silence_timeout=.02)
        await transport.start()
        try:
            for _ in range(100):
                if transport.state.last_error:
                    break
                await asyncio.sleep(.005)
            self.assertEqual(transport.state.last_error, "TimeoutError")
            self.assertFalse(transport.probe_available)
            self.assertEqual(transport.state.sessions, 1)
        finally:
            await transport.stop()

    async def test_disconnect_during_connect(self):
        class Retrying(FakeClient):
            async def connect(self):
                self.callback(self)
                await asyncio.sleep(0)
                self.is_connected = True
        client = Retrying()
        def factory(callback):
            client.callback = callback
            return client
        transport = Transport(factory)
        await transport.start()
        try:
            for _ in range(100):
                if transport.state.sessions:
                    break
                await asyncio.sleep(.001)
            await asyncio.sleep(.02)
            self.assertTrue(transport.probe_available)
            self.assertTrue(client.is_connected)
            client.is_connected = False
            client.callback(client)
            for _ in range(100):
                if not transport.state.connected:
                    break
                await asyncio.sleep(.001)
            self.assertFalse(transport.state.connected)
        finally:
            await transport.stop()

    async def test_waiting_does_not_count_connection_attempt(self):
        ready = asyncio.Event()
        client = FakeClient()
        transport = Transport(lambda cb: client, wait_for_device=ready.wait)
        await transport.start()
        try:
            await asyncio.sleep(.01)
            self.assertEqual(transport.state.phase, "WAITING_FOR_DEVICE")
            self.assertEqual(transport.state.connection_attempts, 0)
            ready.set()
            for _ in range(100):
                if transport.state.connected:
                    break
                await asyncio.sleep(.001)
            self.assertEqual(transport.state.phase, "CONNECTED")
            self.assertEqual(transport.state.connection_attempts, 1)
        finally:
            await transport.stop()
        self.assertEqual(transport.state.phase, "STOPPED")

    async def test_delayed_callback_ignored_but_missing_callback_detected(self):
        client = FakeClient()
        def factory(cb):
            client.callback = cb
            return client
        transport = Transport(factory, connection_poll_interval=.01)
        await transport.start()
        try:
            for _ in range(100):
                if transport.state.connected:
                    break
                await asyncio.sleep(.001)
            client.callback(client)
            await asyncio.sleep(.03)
            self.assertTrue(transport.state.connected)
            client.is_connected = False
            for _ in range(100):
                if not transport.state.connected:
                    break
                await asyncio.sleep(.001)
            self.assertFalse(transport.state.connected)
            self.assertEqual(transport.state.last_error, "ConnectionError")
            self.assertEqual(transport.state.last_failure_phase, "CONNECTED")
        finally:
            await transport.stop()

    async def test_subscription_failure_does_not_mark_connected(self):
        class Failed(FakeClient):
            async def start_notify(self, uuid, callback):
                callback(None, frame("01 52 80 00 7d 04"))
                self.observed_connected = transport.state.connected
                raise RuntimeError("subscription failed")
        client = Failed()
        transport = Transport(lambda cb: client)
        await transport.start()
        try:
            for _ in range(100):
                if transport.state.last_error:
                    break
                await asyncio.sleep(.001)
            self.assertFalse(client.observed_connected)
            self.assertFalse(transport.probe_available)
            self.assertEqual(transport.state.sessions, 0)
            self.assertEqual(transport.state.last_failure_phase, "SUBSCRIBING")
        finally:
            await transport.stop()

    async def test_slow_failed_attempt_increases_backoff(self):
        now = [0.0]
        class Failed(FakeClient):
            async def connect(self):
                now[0] += 60
                raise TimeoutError
        transport = Transport(lambda cb: Failed(), clock=lambda: now[0],
                              initial_backoff=.01, max_backoff=.04)
        await transport.start()
        try:
            for _ in range(200):
                if transport.state.retry_delay == .04:
                    break
                await asyncio.sleep(.001)
            self.assertEqual(transport.state.retry_delay, .04)
            self.assertGreaterEqual(transport.state.connection_attempts, 3)
        finally:
            await transport.stop()

    async def test_old_session_notifications_are_ignored(self):
        clients = []
        class Capturing(FakeClient):
            async def start_notify(self, uuid, callback):
                self.notify = callback
                await super().start_notify(uuid, callback)
        def factory(cb):
            client = Capturing()
            clients.append(client)
            return client
        transport = Transport(factory, connection_poll_interval=.005, initial_backoff=.001)
        await transport.start()
        try:
            for _ in range(100):
                if transport.state.sessions == 1:
                    break
                await asyncio.sleep(.001)
            clients[0].is_connected = False
            for _ in range(100):
                if transport.state.sessions == 2:
                    break
                await asyncio.sleep(.001)
            self.assertEqual(transport.state.sessions, 2)
            before = transport.state.valid_frames
            clients[0].is_connected = True
            clients[0].notify(None, frame("01 52 80 00 7d 04"))
            self.assertEqual(transport.state.valid_frames, before)
        finally:
            await transport.stop()

    async def test_unload_during_cleanup_waits_for_disconnect(self):
        began_cleanup = asyncio.Event()
        finish_cleanup = asyncio.Event()
        class Failing(FakeClient):
            async def start_notify(self, uuid, callback):
                raise RuntimeError("subscription failed")
            async def disconnect(self):
                began_cleanup.set()
                await finish_cleanup.wait()
                self.is_connected = False
        client = Failing()
        transport = Transport(lambda cb: client)
        await transport.start()
        await asyncio.wait_for(began_cleanup.wait(), .2)
        stopping = asyncio.create_task(transport.stop())
        try:
            await asyncio.sleep(.01)
            self.assertFalse(stopping.done())
            self.assertTrue(client.is_connected)
        finally:
            finish_cleanup.set()
            await asyncio.wait_for(stopping, .2)
        self.assertFalse(client.is_connected)
        self.assertEqual(transport.state.phase, "STOPPED")


    def test_independent_probe_packets_and_checksum_diagnostics(self):
        now = [100.0]
        transport = Transport(lambda cb: None, clock=lambda: now[0])
        transport.state.connected = True
        first = frame("01 52 80 00 7d 04")
        second = frame("02 43 90 03 66 0c")
        transport._notification(None, first)
        now[0] += 10
        transport._notification(None, second)
        self.assertEqual(transport.state.probe.temperature_c, 32)
        self.assertEqual(transport.state.probe2.temperature_c, 17)
        self.assertTrue(transport.state.probe2.no_signal)
        self.assertTrue(transport.probe_available)
        self.assertTrue(transport.probe2_available)
        transport._notification(None, second[:-1] + bytes([second[-1] ^ 1]))
        transport._notification(None, b"bad")
        self.assertEqual(transport.state.checksum_errors, 1)
        self.assertEqual(transport.state.invalid_frames, 2)
        self.assertEqual(transport.state.valid_frames, 2)
        now[0] += 6
        self.assertFalse(transport.probe_available)
        self.assertTrue(transport.probe2_available)
