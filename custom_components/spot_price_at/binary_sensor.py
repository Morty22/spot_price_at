"""SNAP binary sensor for Strom Spot AT."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import TZ
from .coordinator import SpotPriceConfigEntry, SpotPriceCoordinator
from .entity import device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SpotPriceConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([SnapActiveBinarySensor(entry.runtime_data.coordinator)])


class SnapActiveBinarySensor(CoordinatorEntity[SpotPriceCoordinator], BinarySensorEntity):
    """On while the reduced SNAP grid fee applies."""

    _attr_has_entity_name = True
    _attr_unique_id = "spot_snap_active"
    _attr_name = "SNAP aktiv"
    _attr_icon = "mdi:weather-sunny"

    def __init__(self, coordinator: SpotPriceCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = device_info(coordinator.config_entry)

    @property
    def is_on(self) -> bool:
        return self.coordinator.tariff.is_snap(datetime.now(TZ))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"snap_rule": self.coordinator.tariff.snap_rule}
