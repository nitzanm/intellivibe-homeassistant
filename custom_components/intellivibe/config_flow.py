"""Config flow for Pentair IntelliVibe."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD
from pyintellivibe import IntelliVibeAuthError, IntelliVibeClient
from pypentair import Pentair

from .const import (
    CONF_ACCESS_TOKEN,
    CONF_ID_TOKEN,
    CONF_REFRESH_TOKEN,
    CONF_USERNAME,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {vol.Required(CONF_USERNAME): str, vol.Required(CONF_PASSWORD): str}
)


class IntelliVibeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for IntelliVibe."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Collect credentials and validate by logging in."""
        errors: dict[str, str] = {}
        if user_input is not None:
            username = user_input[CONF_USERNAME]
            await self.async_set_unique_id(username.lower())
            self._abort_if_unique_id_configured()

            pentair = Pentair(username=username)
            client = IntelliVibeClient(pentair)
            try:
                await self.hass.async_add_executor_job(
                    client.authenticate, user_input[CONF_PASSWORD]
                )
            except IntelliVibeAuthError:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected error authenticating with Pentair")
                errors["base"] = "unknown"
            else:
                tokens = await self.hass.async_add_executor_job(pentair.get_tokens)
                # Store tokens, not the password.
                return self.async_create_entry(
                    title=username,
                    data={
                        CONF_USERNAME: username,
                        CONF_ACCESS_TOKEN: tokens.get("access_token"),
                        CONF_ID_TOKEN: tokens.get("id_token"),
                        CONF_REFRESH_TOKEN: tokens.get("refresh_token"),
                    },
                )

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_SCHEMA, errors=errors
        )
