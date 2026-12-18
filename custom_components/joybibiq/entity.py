"""Common entity metadata."""
from homeassistant.const import CONF_ADDRESS
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN

class JoybibiqEntity(CoordinatorEntity):
    _attr_has_entity_name = True
    def __init__(self, entry, key):
        self.transport, coordinator = entry.runtime_data
        super().__init__(coordinator)
        address = entry.data[CONF_ADDRESS]
        self._attr_unique_id = f"{address}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, address)}, name=entry.title, manufacturer="Joybibiq")
