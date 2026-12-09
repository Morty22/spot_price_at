"""Strom Spot AT: Austrian day-ahead spot price with supplier markup, grid fee and SNAP."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_change

from .const import (
    CONF_GRID_NORMAL_GROSS_CT,
    CONF_GRID_SNAP_GROSS_CT,
    CONF_MARKUP_NET_CT,
    CONF_VAT_PERCENT,
    LEGACY_GRID_NORMAL_GROSS_EUR,
    LEGACY_GRID_SNAP_GROSS_EUR,
    LEGACY_MARKUP_NET_EUR,
    LEGACY_VAT,
)
from .coordinator import SpotPriceConfigEntry, SpotPriceCoordinator, SpotPriceRuntimeData

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.NUMBER, Platform.SENSOR, Platform.BINARY_SENSOR]

_LEGACY_TO_CT = {
    LEGACY_MARKUP_NET_EUR: CONF_MARKUP_NET_CT,
    LEGACY_GRID_NORMAL_GROSS_EUR: CONF_GRID_NORMAL_GROSS_CT,
    LEGACY_GRID_SNAP_GROSS_EUR: CONF_GRID_SNAP_GROSS_CT,
    LEGACY_VAT: CONF_VAT_PERCENT,
}


async def async_setup_entry(hass: HomeAssistant, entry: SpotPriceConfigEntry) -> bool:
    """Set up Strom Spot AT from a config entry."""
    coordinator = SpotPriceCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = SpotPriceRuntimeData(coordinator=coordinator)

    @callback
    def _slot_changed(_now) -> None:
        # Prices change every 15 min; refresh entity states exactly at the slot boundary.
        coordinator.async_update_listeners()

    entry.async_on_unload(
        async_track_time_change(hass, _slot_changed, minute=[0, 15, 30, 45], second=1)
    )
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: SpotPriceConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: SpotPriceConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _convert_legacy(values: dict[str, Any]) -> dict[str, Any]:
    """Convert EUR/kWh and VAT fraction (<= v3) to ct/kWh and VAT percent (v4)."""
    new = dict(values)
    for old_key, new_key in _LEGACY_TO_CT.items():
        if old_key in new:
            value = new.pop(old_key)
            if value is not None:
                new[new_key] = round(float(value) * 100, 4)
    return new


async def async_migrate_entry(hass: HomeAssistant, entry: SpotPriceConfigEntry) -> bool:
    """Migrate old config entries."""
    if entry.version > 4:
        return False
    if entry.version < 4:
        _LOGGER.info("Migrating Strom Spot AT config entry from version %s to 4", entry.version)
        hass.config_entries.async_update_entry(
            entry,
            data=_convert_legacy(dict(entry.data)),
            options=_convert_legacy(dict(entry.options)),
            version=4,
        )
    return True
