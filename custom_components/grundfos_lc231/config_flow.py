"""Manual MAC config flow; avoid auto-discovering other Grundfos models."""
import re
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import bluetooth
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import callback
from .const import DOMAIN, CONF_INTERVAL, DEFAULT_INTERVAL, MIN_INTERVAL, MAX_INTERVAL


def _interval(default):
    return {vol.Required(CONF_INTERVAL, default=default):
            vol.All(vol.Coerce(int), vol.Range(min=MIN_INTERVAL, max=MAX_INTERVAL))}


class LC231ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip().upper()
            if not re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", address):
                errors[CONF_ADDRESS] = "invalid_address"
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                if bluetooth.async_ble_device_from_address(self.hass, address, connectable=True) is None:
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title="Grundfos LC231",
                        data={CONF_ADDRESS: address, CONF_INTERVAL: user_input[CONF_INTERVAL]},
                    )
        fields = {vol.Required(CONF_ADDRESS, default=(user_input or {}).get(CONF_ADDRESS, "")): str}
        fields.update(_interval((user_input or {}).get(CONF_INTERVAL, DEFAULT_INTERVAL)))
        return self.async_show_form(step_id="user", data_schema=vol.Schema(fields), errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return LC231OptionsFlow()


class LC231OptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        default = self.config_entry.options.get(
            CONF_INTERVAL, self.config_entry.data.get(CONF_INTERVAL, DEFAULT_INTERVAL))
        return self.async_show_form(step_id="init", data_schema=vol.Schema(_interval(default)))
