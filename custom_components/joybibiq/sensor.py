"""Temperature, battery and diagnostic sensors."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfTemperature, EntityCategory
from .entity import JoybibiqEntity

PROBE_FIELDS = ("temperature", "target_temperature", "raw_5", "battery_value",
                "battery_status", "estimated_voltage")
BASE_FIELDS = ("raw_6", "battery_value", "battery_status", "estimated_voltage",
               "timer_value", "probe_count")
COUNTERS = ("invalid_frames", "checksum_errors", "valid_frames", "connection_attempts", "sessions")
KEYS = ("probe_temperature", "target_temperature", "temperature_unit", "rssi",
        "probe_raw_5", "base_raw_6", *COUNTERS,
        *(f"probe_{f}" for f in PROBE_FIELDS[3:]),
        *(f"probe2_{f}" for f in PROBE_FIELDS),
        *(f"base_{f}" for f in BASE_FIELDS[1:]))


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([JoybibiqSensor(entry, key) for key in KEYS])


class JoybibiqSensor(JoybibiqEntity, SensorEntity):
    def __init__(self, entry, key):
        super().__init__(entry, key)
        self.key = key
        self.address = entry.data["address"]
        if (key.startswith("probe2_") or key.endswith(("_raw_5", "_raw_6", "_battery_value", "_estimated_voltage"))
                or key in ("valid_frames", "connection_attempts", "sessions", "checksum_errors",
                           "base_timer_value", "base_probe_count")):
            self._attr_entity_registry_enabled_default = False
        if key == "rssi":
            self._attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
            self._attr_native_unit_of_measurement = "dBm"
        if key in ("probe_temperature", "target_temperature", "probe2_temperature", "probe2_target_temperature"):
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
            if key in ("probe_temperature", "probe2_temperature"):
                self._attr_state_class = SensorStateClass.MEASUREMENT
        else:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if key.endswith("_battery_status"):
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = ["full", "half", "low", "alarm"]
        elif key.endswith("_estimated_voltage"):
            self._attr_device_class = SensorDeviceClass.VOLTAGE
            self._attr_native_unit_of_measurement = "V"
            self._attr_state_class = SensorStateClass.MEASUREMENT

    def _packet_field(self):
        if self.key == "target_temperature":
            return "probe", "target_temperature"
        if self.key == "temperature_unit":
            return "base", "fahrenheit"
        for prefix in ("probe2", "probe", "base"):
            if self.key.startswith(prefix + "_"):
                return prefix, self.key[len(prefix) + 1:]
        return None, None

    @property
    def available(self):
        if not super().available:
            return False
        prefix, field = self._packet_field()
        if prefix:
            packet = getattr(self.transport.state, prefix)
            if packet is None or not getattr(self.transport, prefix + "_available"):
                return False
            if prefix.startswith("probe"):
                if field == "temperature" and packet.no_signal:
                    return False
                if field in ("battery_value", "battery_status", "estimated_voltage") and not packet.received:
                    return False
            return self.native_value is not None
        if self.key == "rssi":
            return self.transport.state.connected and self.native_value is not None
        return True

    @property
    def native_value(self):
        state = self.transport.state
        prefix, field = self._packet_field()
        if prefix:
            packet = getattr(state, prefix)
            if packet is None:
                return None
            if field == "fahrenheit":
                return "F" if packet.fahrenheit else "C"
            if field == "temperature":
                return None if packet.no_signal else packet.temperature_c
            if field == "target_temperature":
                return packet.target_c
            if field in ("raw_5", "raw_6"):
                return packet.battery_raw
            return getattr(packet, field)
        if self.key == "rssi":
            from .ha_adapter import advertisement_rssi
            return advertisement_rssi(self.hass, self.address)
        return getattr(state, self.key)
