from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .bmr import BMRXMPP
from .const import (
    CONF_PASSWORD, CONF_SCAN_INTERVAL, CONF_USERNAME,
    DEFAULT_SCAN_INTERVAL, DOMAIN,
)


async def _validate_input(hass: HomeAssistant, username: str, password: str) -> None:
    def test_connection():
        client = BMRXMPP(username, password)
        try:
            client.connect()
            client.get_rooms()
        finally:
            client.disconnect()
    try:
        await hass.async_add_executor_job(test_connection)
    except Exception as err:
        raise CannotConnect from err


class CannotConnect(HomeAssistantError):
    """Unable to connect to BMR HC64."""


class BMRConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}

        if user_input is not None:
            username = user_input[CONF_USERNAME].strip()
            await self.async_set_unique_id(username.lower())

            if self._async_current_entries():
                return self.async_abort(reason="already_configured")

            try:
                await _validate_input(self.hass, username, user_input[CONF_PASSWORD])
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title="BMR HC64",
                    data={
                        CONF_USERNAME: username,
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                        CONF_SCAN_INTERVAL: user_input.get(
                            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                        ),
                    },
                )

        schema = vol.Schema({
            vol.Required(CONF_USERNAME): str,
            vol.Required(CONF_PASSWORD): vol.All(str, vol.Length(min=1)),
            vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL):
                vol.All(vol.Coerce(int), vol.Range(min=10, max=3600)),
        })

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )
