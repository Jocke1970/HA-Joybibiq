"""Opt-in experimental target temperature control."""
from homeassistant.components.number import NumberEntity, NumberDeviceClass, NumberMode
from homeassistant.const import UnitOfTemperature, EntityCategory
from homeassistant.exceptions import HomeAssistantError
from .entity import JoybibiqEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([TargetNumber(entry, "target_setting")])


class TargetNumber(JoybibiqEntity, NumberEntity):
    _attr_entity_registry_enabled_default = False
    _attr_entity_category = EntityCategory.CONFIG
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX

    @property
    def available(self):
        return super().available and self.transport.target_write_available

    @property
    def native_value(self):
        p = self.transport.state.probe
        return p.target_c if p is not None and self.transport.probe_available else None

    async def async_set_native_value(self, value):
        try:
            native = float(value)
            rounded = round(native)
            if abs(native - rounded) > 1e-6:
                raise ValueError("Whole Celsius degrees only")
            await self.transport.set_target(rounded)
        except Exception as err:
            raise HomeAssistantError("Target not confirmed by Joybibiq: " + type(err).__name__) from err
        self.async_write_ha_state()
