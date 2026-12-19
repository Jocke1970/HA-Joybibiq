"""Bluetooth connectivity and packet status flags."""
from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from homeassistant.const import EntityCategory
from .entity import JoybibiqEntity

PROBE_FLAGS = ("connected", "low_battery", "high_temperature", "received")
BASE_FLAGS = ("alarm", "sound_enabled", "timer_enabled", "study_mode")


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ConnectedSensor(entry, "connected"),
                        *(PacketFlagSensor(entry, prefix, flag)
                          for prefix in ("probe", "probe2") for flag in PROBE_FLAGS),
                        *(PacketFlagSensor(entry, "base", flag) for flag in BASE_FLAGS)])


class ConnectedSensor(JoybibiqEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self):
        return self.transport.state.connected


class PacketFlagSensor(JoybibiqEntity, BinarySensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry, prefix, flag):
        super().__init__(entry, f"{prefix}_{flag}")
        self.prefix = prefix
        self.flag = flag
        if prefix == "probe2" or flag in ("received", "study_mode", "sound_enabled", "timer_enabled"):
            self._attr_entity_registry_enabled_default = False
        if flag == "connected":
            self._attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
        elif flag == "low_battery":
            self._attr_device_class = BinarySensorDeviceClass.BATTERY
        elif flag in ("high_temperature", "alarm"):
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def available(self):
        return super().available and getattr(self.transport, self.prefix + "_available")

    @property
    def is_on(self):
        packet = getattr(self.transport.state, self.prefix)
        if packet is None:
            return None
        if self.flag == "connected":
            return not packet.no_signal
        return getattr(packet, self.flag)
