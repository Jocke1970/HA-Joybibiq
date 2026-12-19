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
