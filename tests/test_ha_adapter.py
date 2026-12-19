"""HA Bluetooth API contract tests without a live HA instance."""
import asyncio
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from custom_components.joybibiq.ha_adapter import HAClientFactory


class HAAdapterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = 100.0
        self.info = None
        self.device = None
        self.callback = None
        self.unsubscribe = Mock()

        def register(hass, callback, matcher, mode):
            self.assertEqual(matcher, {"address": "device", "connectable": True})
            self.assertEqual(mode, "active")
            self.callback = callback
            return self.unsubscribe

        bluetooth = SimpleNamespace(
            async_last_service_info=lambda *a, **kw: self.info,
            async_ble_device_from_address=lambda *a, **kw: self.device,
            async_register_callback=register,
            BluetoothScanningMode=SimpleNamespace(ACTIVE="active"),
        )
        ha = ModuleType("homeassistant")
        components = ModuleType("homeassistant.components")
        components.bluetooth = bluetooth
        core = ModuleType("homeassistant.core")
        core.callback = lambda fn: fn
        retry = ModuleType("bleak_retry_connector")
        retry.BleakClientWithServiceCache = object()
        retry.establish_connection = AsyncMock(return_value=SimpleNamespace(is_connected=True))
        self.retry = retry
        self.modules = patch.dict(sys.modules, {
            "homeassistant": ha,
            "homeassistant.components": components,
            "homeassistant.core": core,
            "bleak_retry_connector": retry,
        })
        self.modules.start()
        self.addCleanup(self.modules.stop)
        self.factory = HAClientFactory(
            object(), "device", clock=lambda: self.now, poll_interval=.005,
        )

    def advertise(self, timestamp, device="route-a", source="AA:BB:CC:DD:EE:FF", callback=True):
        self.info = SimpleNamespace(time=timestamp, rssi=-43, source=source)
        self.device = device
        if callback and self.callback:
            self.callback(self.info, None)

    async def test_stale_advertisement_and_missing_route_do_not_connect(self):
        self.advertise(50)
        task = asyncio.create_task(self.factory.wait_for_device())
        try:
            await asyncio.sleep(.02)
            self.assertFalse(task.done())
            self.advertise(100, device=None)
            await asyncio.sleep(.02)
            self.assertFalse(task.done())
            self.device = "route-a"  # route appeared without a new callback
            await asyncio.wait_for(task, .2)
            self.unsubscribe.assert_called_once()
            self.retry.establish_connection.assert_not_called()
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def test_failed_attempt_requires_fresh_advertisement_and_resolves_again(self):
        self.advertise(100)
        cb = Mock()
        await self.factory.wait_for_device()
        self.retry.establish_connection.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            await self.factory(cb).connect()
        task = asyncio.create_task(self.factory.wait_for_device())
        try:
            await asyncio.sleep(.02)
            self.assertFalse(task.done())
            # Repeated identical adverts may update HA's cache without a callback.
            self.now = 101
            self.advertise(101, "route-b", callback=False)
            await asyncio.wait_for(task, .2)
            self.device = "route-c"  # HA reselects its best route before connect
            self.retry.establish_connection.side_effect = None
            client = self.factory(cb)
            await client.connect()
            self.retry.establish_connection.assert_awaited_with(
                self.retry.BleakClientWithServiceCache, "route-c", "device",
                disconnected_callback=cb, max_attempts=1,
            )
            self.assertTrue(client.is_connected)
            self.assertEqual(self.unsubscribe.call_count, 2)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def test_wait_cancellation_unsubscribes(self):
        task = asyncio.create_task(self.factory.wait_for_device())
        await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.unsubscribe.assert_called_once()

    async def test_diagnostics_anonymize_scanner_source(self):
        self.advertise(99)
        await self.factory(Mock()).connect()
        self.advertise(100, source="11:22:33:44:55:66")
        diag = self.factory.diagnostics()
        self.assertEqual(diag["latest_connectable_advertisement"]["age_seconds"], 0)
        self.assertEqual(diag["last_attempt_advertisement"]["age_seconds"], 1)
        self.assertNotEqual(diag["latest_connectable_advertisement"]["source"],
                            diag["last_attempt_advertisement"]["source"])
        self.assertNotIn("AA:BB", str(diag))
        self.assertNotIn("11:22", str(diag))
