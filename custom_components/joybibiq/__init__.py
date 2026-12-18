"""Joybibiq integration lifecycle."""
from datetime import timedelta
import logging
from .const import DOMAIN, PLATFORMS
from .transport import Transport

LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass, entry):
    from bleak import BleakClient
    from homeassistant.components import bluetooth
    from homeassistant.const import CONF_ADDRESS
    from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
    address = entry.data[CONF_ADDRESS]
    def factory(callback):
        device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
        if device is None:
            raise RuntimeError("Bluetooth device not currently available")
        return BleakClient(device, disconnected_callback=callback)
    transport = Transport(factory)
    async def update():
        return transport.state
    coordinator = DataUpdateCoordinator(hass, LOGGER, name=DOMAIN, update_method=update, update_interval=timedelta(seconds=2))
    coordinator.async_set_updated_data(transport.state)
    entry.runtime_data = (transport, coordinator)
    await transport.start()
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        await transport.stop()
        raise
    return True

async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data[0].stop()
    return True
