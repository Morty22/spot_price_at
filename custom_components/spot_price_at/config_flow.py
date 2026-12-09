"""Config and options flow for Strom Spot AT."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import EntsoeAuthError, EntsoeClient, EntsoeError
from .const import (
    CONF_API_TOKEN,
    CONF_GRID_NORMAL_GROSS_CT,
    CONF_GRID_SNAP_GROSS_CT,
    CONF_MARKUP_NET_CT,
    CONF_PROVIDER_NAME,
    CONF_SNAP_ENABLED,
    CONF_SNAP_END_DAY,
    CONF_SNAP_END_HOUR,
    CONF_SNAP_END_MONTH,
    CONF_SNAP_START_DAY,
    CONF_SNAP_START_HOUR,
    CONF_SNAP_START_MONTH,
    CONF_VAT_PERCENT,
    DEFAULT_GRID_NORMAL_GROSS_CT,
    DEFAULT_GRID_SNAP_GROSS_CT,
    DEFAULT_MARKUP_NET_CT,
    DEFAULT_NAME,
    DEFAULT_PROVIDER_NAME,
    DEFAULT_SNAP_ENABLED,
    DEFAULT_SNAP_END_DAY,
    DEFAULT_SNAP_END_HOUR,
    DEFAULT_SNAP_END_MONTH,
    DEFAULT_SNAP_START_DAY,
    DEFAULT_SNAP_START_HOUR,
    DEFAULT_SNAP_START_MONTH,
    DEFAULT_VAT_PERCENT,
    DOMAIN,
)

_TOKEN_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _ct_selector() -> NumberSelector:
    # Box input (never a slider), ct/kWh with 3 decimals, e.g. 9.976
    return NumberSelector(
        NumberSelectorConfig(
            mode=NumberSelectorMode.BOX, step=0.001, min=0, max=200, unit_of_measurement="ct/kWh"
        )
    )


def _int_selector(min_val: int, max_val: int) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(mode=NumberSelectorMode.BOX, step=1, min=min_val, max=max_val)
    )


def _tariff_schema(d: Mapping[str, Any]) -> dict:
    return {
        vol.Optional(
            CONF_PROVIDER_NAME, default=d.get(CONF_PROVIDER_NAME, DEFAULT_PROVIDER_NAME)
        ): TextSelector(),
        vol.Required(
            CONF_MARKUP_NET_CT, default=d.get(CONF_MARKUP_NET_CT, DEFAULT_MARKUP_NET_CT)
        ): _ct_selector(),
        vol.Required(
            CONF_GRID_NORMAL_GROSS_CT,
            default=d.get(CONF_GRID_NORMAL_GROSS_CT, DEFAULT_GRID_NORMAL_GROSS_CT),
        ): _ct_selector(),
        vol.Required(
            CONF_GRID_SNAP_GROSS_CT,
            default=d.get(CONF_GRID_SNAP_GROSS_CT, DEFAULT_GRID_SNAP_GROSS_CT),
        ): _ct_selector(),
        vol.Required(
            CONF_VAT_PERCENT, default=d.get(CONF_VAT_PERCENT, DEFAULT_VAT_PERCENT)
        ): NumberSelector(
            NumberSelectorConfig(
                mode=NumberSelectorMode.BOX, step=0.1, min=0, max=100, unit_of_measurement="%"
            )
        ),
        vol.Required(
            CONF_SNAP_ENABLED, default=d.get(CONF_SNAP_ENABLED, DEFAULT_SNAP_ENABLED)
        ): BooleanSelector(),
        vol.Required(
            CONF_SNAP_START_MONTH, default=d.get(CONF_SNAP_START_MONTH, DEFAULT_SNAP_START_MONTH)
        ): _int_selector(1, 12),
        vol.Required(
            CONF_SNAP_START_DAY, default=d.get(CONF_SNAP_START_DAY, DEFAULT_SNAP_START_DAY)
        ): _int_selector(1, 31),
        vol.Required(
            CONF_SNAP_END_MONTH, default=d.get(CONF_SNAP_END_MONTH, DEFAULT_SNAP_END_MONTH)
        ): _int_selector(1, 12),
        vol.Required(
            CONF_SNAP_END_DAY, default=d.get(CONF_SNAP_END_DAY, DEFAULT_SNAP_END_DAY)
        ): _int_selector(1, 31),
        vol.Required(
            CONF_SNAP_START_HOUR, default=d.get(CONF_SNAP_START_HOUR, DEFAULT_SNAP_START_HOUR)
        ): _int_selector(0, 23),
        vol.Required(
            CONF_SNAP_END_HOUR, default=d.get(CONF_SNAP_END_HOUR, DEFAULT_SNAP_END_HOUR)
        ): _int_selector(1, 24),
    }


async def _validate_token(hass: HomeAssistant, token: str) -> str | None:
    """Return an error key or None if the token works."""
    client = EntsoeClient(async_get_clientsession(hass), token)
    try:
        await client.async_get_prices(force=True)
    except EntsoeAuthError:
        return "invalid_auth"
    except EntsoeError:
        return "cannot_connect"
    return None


class SpotPriceAtConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup."""

    VERSION = 4

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        errors: dict[str, str] = {}
        if user_input is not None:
            user_input = dict(user_input)
            user_input[CONF_API_TOKEN] = user_input[CONF_API_TOKEN].strip()
            if error := await _validate_token(self.hass, user_input[CONF_API_TOKEN]):
                errors["base"] = error
            else:
                name = user_input.pop(CONF_NAME)
                return self.async_create_entry(title=name, data=user_input)

        defaults = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)): TextSelector(),
                vol.Required(CONF_API_TOKEN, default=defaults.get(CONF_API_TOKEN, "")): _TOKEN_SELECTOR,
                **_tariff_schema(defaults),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            token = user_input[CONF_API_TOKEN].strip()
            if error := await _validate_token(self.hass, token):
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    self._get_reauth_entry(), data_updates={CONF_API_TOKEN: token}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_TOKEN): _TOKEN_SELECTOR}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> SpotPriceAtOptionsFlow:
        # HA injects config_entry into the options flow itself; do not pass or set it.
        return SpotPriceAtOptionsFlow()


class SpotPriceAtOptionsFlow(OptionsFlow):
    """Change tariff values (e.g. after a supplier change) without re-adding the integration."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        errors: dict[str, str] = {}

        if user_input is not None:
            user_input = dict(user_input)
            name = user_input.pop(CONF_NAME)
            token = (user_input.pop(CONF_API_TOKEN, "") or "").strip()
            new_data = dict(entry.data)
            if token and token != entry.data.get(CONF_API_TOKEN):
                if error := await _validate_token(self.hass, token):
                    errors["base"] = error
                else:
                    new_data[CONF_API_TOKEN] = token
            if not errors:
                self.hass.config_entries.async_update_entry(entry, title=name, data=new_data)
                # Saving options triggers a reload of the entry.
                return self.async_create_entry(data=user_input)

        defaults = {**entry.data, **entry.options}
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=entry.title): TextSelector(),
                # Leave empty to keep the stored token.
                vol.Optional(CONF_API_TOKEN, default=""): _TOKEN_SELECTOR,
                **_tariff_schema(defaults),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
