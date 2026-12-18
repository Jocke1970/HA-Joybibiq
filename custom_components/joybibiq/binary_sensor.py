"""Bluetooth connectivity diagnostic."""
from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from homeassistant.const import EntityCategory
from .entity import JoybibiqEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ConnectedSensor(entry, "connected")])

class ConnectedSensor(JoybibiqEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self):
        return self.transport.state.connected
