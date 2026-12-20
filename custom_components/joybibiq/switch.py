"""Opt-in experimental sound control."""
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError
from .entity import JoybibiqEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([SoundSwitch(entry, "sound_setting")])


class SoundSwitch(JoybibiqEntity, SwitchEntity):
    _attr_entity_registry_enabled_default = False
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:volume-high"

    @property
    def available(self):
        return super().available and self.transport.sound_write_available

    @property
    def is_on(self):
        p = self.transport.state.base
        return p.sound_enabled if p is not None and self.transport.base_available else None

    async def _set(self, enabled):
        try:
            await self.transport.set_sound(enabled)
        except Exception as err:
            raise HomeAssistantError("Sound not confirmed by Joybibiq: " + type(err).__name__) from err
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs):
        await self._set(True)

    async def async_turn_off(self, **kwargs):
        await self._set(False)
