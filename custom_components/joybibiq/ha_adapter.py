"""Resolve the current connectable HA Bluetooth route on each attempt."""
class HAClient:
    def __init__(self, hass, address, callback):
        self.hass = hass
        self.address = address
        self.callback = callback
        self.client = None

    @property
    def is_connected(self):
        return self.client is not None and self.client.is_connected

    async def connect(self):
        from bleak import BleakClient
        from bleak_retry_connector import establish_connection
        from homeassistant.components import bluetooth
        device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        if device is None:
            raise RuntimeError("No connectable Bluetooth route")
        self.client = await establish_connection(
            BleakClient, device, self.address,
            disconnected_callback=self.callback, max_attempts=1,
        )

    async def start_notify(self, uuid, callback):
        await self.client.start_notify(uuid, callback)

    async def stop_notify(self, uuid):
        await self.client.stop_notify(uuid)

    async def disconnect(self):
        if self.client is not None:
            await self.client.disconnect()

def client_factory(hass, address):
    return lambda callback: HAClient(hass, address, callback)

def advertisement_rssi(hass, address):
    from homeassistant.components import bluetooth
    info = bluetooth.async_last_service_info(hass, address, connectable=True)
    return info.rssi if info is not None else None
