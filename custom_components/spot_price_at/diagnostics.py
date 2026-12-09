"""Diagnostics for Strom Spot AT (token redacted)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import CONF_API_TOKEN
from .coordinator import SpotPriceConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SpotPriceConfigEntry
) -> dict[str, Any]:
    coordinator = entry.runtime_data.coordinator
    points = coordinator.points
    return {
        "entry": {
            "version": entry.version,
            "data": async_redact_data(dict(entry.data), {CONF_API_TOKEN}),
            "options": dict(entry.options),
        },
        "tariff": asdict(coordinator.tariff),
        "feed_in_ct_kwh": entry.runtime_data.feed_in_ct_kwh,
        "prices": {
            "count": len(points),
            "first_slot": points[0].start.isoformat() if points else None,
            "last_slot": points[-1].end.isoformat() if points else None,
            "last_update_success": coordinator.last_update_success,
        },
    }
