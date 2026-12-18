"""Temperature and diagnostic sensors."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfTemperature, EntityCategory
from .entity import JoybibiqEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([JoybibiqSensor(entry, key) for key in ("probe_temperature", "target_temperature", "temperature_unit", "invalid_frames", "rssi")])

class JoybibiqSensor(JoybibiqEntity, SensorEntity):
    def __init__(self, entry, key):
        super().__init__(entry, key)
        self.key = key
        self.address = entry.data['address']
        if key == 'rssi':
            self._attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
            self._attr_native_unit_of_measurement = 'dBm'
        if key in ("probe_temperature", "target_temperature"):
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
            if key == "probe_temperature":
                self._attr_state_class = SensorStateClass.MEASUREMENT
        else:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self):
        if self.key in ("probe_temperature", "target_temperature"):
            return super().available and self.transport.probe_available
        if self.key == "temperature_unit":
            return super().available and self.transport.base_available
        if self.key == "rssi":
            return super().available and self.transport.state.connected and self.native_value is not None
        return super().available

    @property
    def native_value(self):
        state = self.transport.state
        if self.key == "probe_temperature":
            return state.probe.temperature_c if state.probe else None
        if self.key == "target_temperature":
            return state.probe.target_c if state.probe else None
        if self.key == "temperature_unit":
            return ("F" if state.base.fahrenheit else "C") if state.base else None
        if self.key == 'rssi':
            from .ha_adapter import advertisement_rssi
            return advertisement_rssi(self.hass, self.address)
        return state.invalid_frames
