"""Resolve a fresh, connectable HA Bluetooth route for every session."""
import asyncio
import time
from .transport import SERVICE_UUID, WRITE_UUID

ADVERTISEMENT_MAX_AGE = 30.0
ADVERTISEMENT_POLL_INTERVAL = 2.0


class HAClientFactory:
    """One advertisement gate per config entry, shared across reconnects."""

    def __init__(self, hass, address, *, clock=time.monotonic,
                 max_age=ADVERTISEMENT_MAX_AGE, poll_interval=ADVERTISEMENT_POLL_INTERVAL):
        self.hass = hass
        self.address = address
        self.clock = clock
        self.max_age = max_age
        self.poll_interval = poll_interval
        self.last_attempt_time = None
        self.last_attempt_info = None
        self._sources = {}

    def _latest(self):
        from homeassistant.components import bluetooth
        return bluetooth.async_last_service_info(
            self.hass, self.address, connectable=True
        )

    def _fresh_candidate(self):
        from homeassistant.components import bluetooth
        info = self._latest()
        if info is None or self.clock() - info.time > self.max_age:
            return None
        if self.last_attempt_time is not None and info.time <= self.last_attempt_time:
            return None
        device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        return (info, device) if device is not None else None

    async def wait_for_device(self):
        from homeassistant.components import bluetooth
        from homeassistant.core import callback

        changed = asyncio.Event()

        @callback
        def on_advertisement(_info, _change):
            changed.set()

        unsubscribe = bluetooth.async_register_callback(
            self.hass, on_advertisement,
            {"address": self.address, "connectable": True},
            bluetooth.BluetoothScanningMode.ACTIVE,
        )
        try:
            while True:
                changed.clear()
                if self._fresh_candidate() is not None:
                    return
                # HA deduplicates unchanged advertisements; the cache still
                # needs to be checked even if no callback is delivered.
                try:
                    await asyncio.wait_for(changed.wait(), self.poll_interval)
                except asyncio.TimeoutError:
                    pass
        finally:
            unsubscribe()

    def __call__(self, callback):
        return HAClient(self, callback)

    def _source_label(self, info):
        # Source can be a scanner MAC. Never include it in exported diagnostics.
        source = info.source
        if source not in self._sources:
            self._sources[source] = f"scanner_{len(self._sources) + 1}"
        return self._sources[source]

    def _describe(self, info):
        if info is None:
            return None
        return {
            "age_seconds": round(max(0.0, self.clock() - info.time), 1),
            "rssi": info.rssi,
            "source": self._source_label(info),
        }

    def diagnostics(self):
        return {
            "latest_connectable_advertisement": self._describe(self._latest()),
            "last_attempt_advertisement": self._describe(self.last_attempt_info),
        }


class HAClient:
    def __init__(self, factory, callback):
        self.factory = factory
        self.callback = callback
        self.client = None

    @property
    def is_connected(self):
        return self.client is not None and self.client.is_connected

    async def connect(self):
        from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

        # Resolve again immediately before connecting; never keep a BLEDevice
        # from a previous session or pin an adapter/proxy.
        candidate = self.factory._fresh_candidate()
        if candidate is None:
            raise ConnectionError("No fresh connectable Bluetooth route")
        info, device = candidate
        self.factory.last_attempt_time = info.time
        self.factory.last_attempt_info = info
        self.client = await establish_connection(
            BleakClientWithServiceCache, device, self.factory.address,
            disconnected_callback=self.callback, max_attempts=1,
        )

    def _write_characteristic(self):
        if not self.is_connected:
            return None
        try:
            service = self.client.services.get_service(SERVICE_UUID)
            char = service.get_characteristic(WRITE_UUID) if service else None
            return char if char and ("write" in char.properties or "write-without-response" in char.properties) else None
        except Exception:
            return None

    @property
    def supports_write(self):
        return self._write_characteristic() is not None

    async def write(self, data):
        char = self._write_characteristic()
        if char is None:
            raise ConnectionError("Verified write characteristic missing")
        await self.client.write_gatt_char(char, data, response="write" in char.properties)

    async def start_notify(self, uuid, callback):
        await self.client.start_notify(uuid, callback)

    async def stop_notify(self, uuid):
        await self.client.stop_notify(uuid)

    async def disconnect(self):
        if self.client is not None:
            await self.client.disconnect()


def client_factory(hass, address):
    return HAClientFactory(hass, address)


def advertisement_rssi(hass, address):
    from homeassistant.components import bluetooth
    info = bluetooth.async_last_service_info(hass, address, connectable=True)
    return info.rssi if info is not None else None

