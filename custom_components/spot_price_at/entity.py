"""Shared entity helpers."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import CONF_PROVIDER_NAME, DOMAIN


def device_info(entry: ConfigEntry) -> DeviceInfo:
    """One device per config entry; all entities hang below it."""
    provider = {**entry.data, **entry.options}.get(CONF_PROVIDER_NAME) or ""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer=provider or "Eigener Tarif",
        model="ENTSO-E 15 min + Lieferant + Netz/SNAP",
        entry_type=DeviceEntryType.SERVICE,
    )
