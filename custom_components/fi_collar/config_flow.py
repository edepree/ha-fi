"""Config flow for the Fi Collar integration."""

from collections.abc import Mapping
import logging
from typing import Any, override

import probatio

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .client import FiAuthError, FiClient, FiError
from .const import CONF_POLL_MINUTES, DEFAULT_POLL_MINUTES, DOMAIN

_LOGGER = logging.getLogger(__name__)

EMAIL_FIELD = TextSelector(
    TextSelectorConfig(type=TextSelectorType.EMAIL, autocomplete="username")
)
PASSWORD_FIELD = TextSelector(
    TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="current-password")
)

SIGN_IN_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_EMAIL): EMAIL_FIELD,
        probatio.Required(CONF_PASSWORD): PASSWORD_FIELD,
    }
)

NEW_PASSWORD_SCHEMA = probatio.Schema(
    {probatio.Required(CONF_PASSWORD): PASSWORD_FIELD}
)

# at most half of the 60 minutes in examples/collar_offline.yaml, or the time between
# two polls looks like a lost connection
MINUTES_FIELD = NumberSelector(
    NumberSelectorConfig(
        min=1,
        max=30,
        step=1,
        mode=NumberSelectorMode.BOX,
        unit_of_measurement="minutes",
    )
)
OPTIONS_SCHEMA = probatio.Schema(
    {
        probatio.Required(
            CONF_POLL_MINUTES, default=DEFAULT_POLL_MINUTES
        ): MINUTES_FIELD,
    }
)


async def _sign_in_error(hass: HomeAssistant, email: str, password: str) -> str | None:
    """Try the credentials once, and return the error to show if they fail."""
    session = async_create_clientsession(hass, auto_cleanup=False)
    client = FiClient(email, password, session)

    try:
        await client.fetch_pets()
    except FiAuthError:
        return "invalid_auth"
    except FiError as err:
        _LOGGER.warning("Cannot sign in to Fi: %s", err)
        return "cannot_connect"
    finally:
        session.detach()

    return None


class FiConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow."""

    @staticmethod
    @callback
    @override
    def async_get_options_flow(config_entry: ConfigEntry) -> FiOptionsFlow:
        """Create the options flow."""
        return FiOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the email and password."""
        errors = {}

        if user_input is not None:
            email = user_input[CONF_EMAIL].strip().lower()
            password = user_input[CONF_PASSWORD]

            await self.async_set_unique_id(email)
            self._abort_if_unique_id_configured()

            error = await _sign_in_error(self.hass, email, password)
            if error is None:
                return self.async_create_entry(
                    title=email, data={CONF_EMAIL: email, CONF_PASSWORD: password}
                )
            errors["base"] = error

        schema = self.add_suggested_values_to_schema(SIGN_IN_SCHEMA, user_input)
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start when Fi rejected the stored password."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the new password of the same account."""
        entry = self._get_reauth_entry()
        email = entry.data[CONF_EMAIL]
        errors = {}

        if user_input is not None:
            password = user_input[CONF_PASSWORD]

            error = await _sign_in_error(self.hass, email, password)
            if error is None:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORD: password}
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=NEW_PASSWORD_SCHEMA,
            description_placeholders={"email": email},
            errors=errors,
        )


class FiOptionsFlow(OptionsFlowWithReload):
    """Handle the options flow."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the polling interval."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        schema = self.add_suggested_values_to_schema(
            OPTIONS_SCHEMA, self.config_entry.options
        )
        return self.async_show_form(step_id="init", data_schema=schema)
