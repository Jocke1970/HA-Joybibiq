"""APK wire format and non-optimistic, single-session write confirmation."""
import asyncio
import unittest
from functools import reduce
from operator import xor
from custom_components.joybibiq.protocol import decode, encode_target, encode_sound
from custom_components.joybibiq.transport import Transport
from test_transport import FakeClient, frame


class ProtocolWriteTests(unittest.TestCase):
    def test_target_exact_bytes(self):
        p = decode(frame("01 46 9e 03 7f 44"))
        actual = encode_target(p, 65)
        self.assertEqual(actual[:9], bytes.fromhex("cc aa 0a 01 46 18 00 73 40"))
        self.assertEqual(reduce(xor, actual, 0), 0)
        for value in (-1, 101, 65.5, True):
            with self.assertRaises(ValueError):
                encode_target(p, value)

    def test_sound_preserves_timer_and_unit(self):
        p = decode(frame("0f 01 2c 78 01 01"))
        self.assertEqual(encode_sound(p, True)[:9], bytes.fromhex("cc aa 0a 0f 01 2c 00 03 00"))
        for flags in ("04", "08", "40", "80"):
            with self.assertRaises(ValueError):
                encode_sound(decode(frame(f"0f 01 2c 78 {flags} 01")), True)

    def test_disconnected_or_unreceived_probe_rejected(self):
        for flags in ("00", "0c", "84"):
            with self.assertRaises(ValueError):
                encode_target(decode(frame(f"01 46 9e 00 7f {flags}")), 65)


class WriteClient(FakeClient):
    supports_write = True

    async def start_notify(self, uuid, callback):
        self.notify = callback
        self.writes = []
        self.reply = None
        await super().start_notify(uuid, callback)

    async def write(self, data):
        self.writes.append(data)
        if self.reply:
            self.notify(None, self.reply)


class TransportWriteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = WriteClient()
        self.now = 100
        self.transport = Transport(lambda cb: self.client, clock=lambda: self.now)
        await self.transport.start()
        self.addAsyncCleanup(self.transport.stop)
        for _ in range(100):
            if self.transport.write_available:
                break
            await asyncio.sleep(.001)
        self.assertTrue(self.transport.write_available)

    async def test_target_and_sound_confirm_by_packet(self):
        self.client.reply = frame("01 52 80 00 73 04")
        await self.transport.set_target(65)
        self.assertEqual(self.transport.state.probe.target_c, 65)
        self.assertEqual(len(self.client.writes), 1)
        await self.transport.set_target(65)
        self.assertEqual(len(self.client.writes), 1)
        self.client.reply = frame("0f 01 2c 7d 00 01")
        await self.transport.set_sound(False)
        self.assertFalse(self.transport.state.base.sound_enabled)

    async def test_no_optimistic_update_or_retry_on_timeout(self):
        self.client.reply = frame("01 52 80 00 7d 04")
        with self.assertRaises(TimeoutError):
            await self.transport._write("probe", 65, encode_target,
                                        lambda p: p.target_c == 65,
                                        lambda: self.transport.target_write_available, timeout=.02)
        self.assertEqual(self.transport.state.probe.target_c, 75)
        self.assertEqual(len(self.client.writes), 1)

    async def test_invalid_checksum_cannot_confirm(self):
        reply = frame("01 52 80 00 73 04")
        self.client.reply = reply[:-1] + bytes([reply[-1] ^ 1])
        with self.assertRaises(TimeoutError):
            await self.transport._write("probe", 65, encode_target,
                                        lambda p: p.target_c == 65,
                                        lambda: self.transport.target_write_available, timeout=.02)
        self.assertEqual(self.transport.state.probe.target_c, 75)

    async def test_stale_and_missing_characteristic_do_not_write(self):
        self.client.supports_write = False
        with self.assertRaises(ConnectionError):
            await self.transport.set_target(65)
        self.client.supports_write = True
        self.now += 16
        with self.assertRaises(ConnectionError):
            await self.transport.set_sound(False)
        self.assertEqual(self.client.writes, [])

    async def test_disconnect_during_confirmation(self):
        task = asyncio.create_task(self.transport.set_target(65))
        for _ in range(100):
            if self.client.writes:
                break
            await asyncio.sleep(.001)
        await self.transport.stop()
        with self.assertRaises(ConnectionError):
            await asyncio.wait_for(task, .2)
        self.assertEqual(len(self.client.writes), 1)


class AdapterWriteTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_service_characteristic_and_response(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, Mock
        from custom_components.joybibiq.ha_adapter import HAClient
        from custom_components.joybibiq.transport import SERVICE_UUID, WRITE_UUID
        adapter = HAClient(None, None)
        char = SimpleNamespace(properties=["write"])
        service = SimpleNamespace(get_characteristic=Mock(return_value=char))
        adapter.client = SimpleNamespace(is_connected=True,
                                         services=SimpleNamespace(get_service=Mock(return_value=service)),
                                         write_gatt_char=AsyncMock())
        self.assertTrue(adapter.supports_write)
        await adapter.write(b"test")
        adapter.client.services.get_service.assert_called_with(SERVICE_UUID)
        service.get_characteristic.assert_called_with(WRITE_UUID)
        adapter.client.write_gatt_char.assert_awaited_once_with(char, b"test", response=True)
        char.properties = ["write-without-response"]
        await adapter.write(b"test2")
        adapter.client.write_gatt_char.assert_awaited_with(char, b"test2", response=False)
        char.properties = ["read"]
        self.assertFalse(adapter.supports_write)
        with self.assertRaises(ConnectionError):
            await adapter.write(b"test3")
