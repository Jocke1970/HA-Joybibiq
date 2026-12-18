"""Configure a Joybibiq device."""
import re
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_ADDRESS
from .const import DOMAIN

class JoybibiqConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip().upper()
            if re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", address):
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Joybibiq " + address[-5:], data={CONF_ADDRESS: address})
            errors[CONF_ADDRESS] = "invalid_address"
        return self.async_show_form(step_id="user", data_schema=vol.Schema({vol.Required(CONF_ADDRESS): str}), errors=errors)

    async def async_step_bluetooth(self, discovery_info):
        self.address = discovery_info.address.upper()
        await self.async_set_unique_id(self.address)
        self._abort_if_unique_id_configured()
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="Joybibiq " + self.address[-5:], data={CONF_ADDRESS: self.address})
        return self.async_show_form(step_id="bluetooth_confirm")
