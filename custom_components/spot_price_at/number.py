"""Number entity for the monthly OeMAG market price (feed-in)."""

from __future__ import annotations

from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import SIGNAL_FEED_IN_UPDATED
from .coordinator import SpotPriceConfigEntry
from .entity import device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SpotPriceConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([FeedInMarketPriceNumber(entry)])


class FeedInMarketPriceNumber(RestoreNumber):
    """OeMAG market price in ct/kWh, set once a month by the user. Survives restarts."""

    _attr_has_entity_name = True
    _attr_unique_id = "spot_feed_in_market_price"
    _attr_name = "OeMAG Marktpreis"
    _attr_icon = "mdi:solar-power-variant"
    _attr_native_unit_of_measurement = "ct/kWh"
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 0.001
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry: SpotPriceConfigEntry) -> None:
        self._entry = entry
        self._attr_device_info = device_info(entry)
        self._attr_native_value = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_number_data()) is not None:
            if last.native_value is not None:
                self._publish(last.native_value)

    async def async_set_native_value(self, value: float) -> None:
        self._publish(value)
        self.async_write_ha_state()

    def _publish(self, value: float) -> None:
        self._attr_native_value = value
        self._entry.runtime_data.feed_in_ct_kwh = value
        async_dispatcher_send(
            self.hass, SIGNAL_FEED_IN_UPDATED.format(entry_id=self._entry.entry_id)
        )
