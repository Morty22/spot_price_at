"""Price sensors for Strom Spot AT."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import TZ, PricePoint
from .const import ATTR_PRICES, PRICE_SLOTS_IN_ATTRIBUTE, SIGNAL_FEED_IN_UPDATED
from .coordinator import SpotPriceConfigEntry, SpotPriceCoordinator
from .entity import device_info

UNIT = "EUR/kWh"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SpotPriceConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    entities: list[SensorEntity] = [
        TotalPriceSensor(coordinator),
        SpotPriceSensor(coordinator),
        EnergyGrossPriceSensor(coordinator),
        GridFeeSensor(coordinator),
        CheapestNextHourSensor(coordinator),
        FeedInPriceSensor(entry),
    ]
    for day_offset, day_key, day_label in ((0, "today", "Heute"), (1, "tomorrow", "Morgen")):
        for agg, agg_key, agg_label in ((min, "min", "günstigster"), (max, "max", "teuerster")):
            entities.append(
                DayAggregateSensor(coordinator, day_offset, day_key, day_label, agg, agg_key, agg_label)
            )
    async_add_entities(entities)


class PriceSensor(CoordinatorEntity[SpotPriceCoordinator], SensorEntity):
    """Base class: unique IDs are kept identical to version 0.3 so entity IDs stay stable."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = UNIT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:cash"

    def __init__(self, coordinator: SpotPriceCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = device_info(coordinator.config_entry)

    @property
    def tariff(self):
        return self.coordinator.tariff

    def _slot_attrs(self) -> dict[str, Any]:
        p = self.coordinator.current_point()
        if p is None:
            return {}
        return {"slot_start": p.start.isoformat(), "slot_end": p.end.isoformat()}


class _CurrentSlotSensor(PriceSensor):
    """Sensor whose value is derived from the current 15 min slot."""

    _value_fn: Callable[[Any, PricePoint], float]

    @property
    def native_value(self) -> float | None:
        p = self.coordinator.current_point()
        return round(self._value_fn(self.tariff, p), 5) if p else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._slot_attrs()


class TotalPriceSensor(_CurrentSlotSensor):
    """Total price incl. grid fee. Carries the price list used by charts and templates."""

    _attr_unique_id = "spot_current_total_price"
    _attr_name = "Aktueller Gesamtpreis"
    # The 96-slot list is large; keep it in the state but out of the recorder database.
    _unrecorded_attributes = frozenset({ATTR_PRICES, "data_points_loaded", "snap_rule"})

    @staticmethod
    def _value_fn(tariff, p):
        return tariff.total(p)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        tariff = self.tariff
        p = self.coordinator.current_point()
        attrs: dict[str, Any] = {
            ATTR_PRICES: [
                tariff.as_dict(x) for x in self.coordinator.upcoming()[:PRICE_SLOTS_IN_ATTRIBUTE]
            ],
            "data_points_loaded": len(self.coordinator.points),
            "snap_rule": tariff.snap_rule,
            "markup_net_eur_kwh": round(tariff.markup_net, 6),
            "vat": round(tariff.vat, 4),
        }
        if p:
            attrs.update(self._slot_attrs())
            attrs["snap_active"] = tariff.is_snap(p.start)
        return attrs


class SpotPriceSensor(_CurrentSlotSensor):
    _attr_unique_id = "spot_current_spot_price"
    _attr_name = "Aktueller Spotpreis netto"

    @staticmethod
    def _value_fn(tariff, p):
        return p.spot_eur_kwh_net


class EnergyGrossPriceSensor(_CurrentSlotSensor):
    _attr_unique_id = "spot_current_energy_gross_price"
    _attr_name = "Aktueller Energiepreis brutto"

    @staticmethod
    def _value_fn(tariff, p):
        return tariff.energy_gross(p)


class GridFeeSensor(PriceSensor):
    _attr_unique_id = "spot_current_grid_fee"
    _attr_name = "Aktuelle Netzgebühr brutto"
    _attr_icon = "mdi:transmission-tower"

    @property
    def native_value(self) -> float:
        return round(self.tariff.grid_fee(datetime.now(TZ)), 5)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"snap_active": self.tariff.is_snap(datetime.now(TZ)), "snap_rule": self.tariff.snap_rule}


class DayAggregateSensor(PriceSensor):
    """Cheapest / most expensive total price of today or tomorrow."""

    def __init__(self, coordinator, day_offset, day_key, day_label, agg, agg_key, agg_label) -> None:
        super().__init__(coordinator)
        self._day_offset = day_offset
        self._agg = agg
        self._attr_unique_id = f"spot_{day_key}_{agg_key}_total_price"
        self._attr_name = f"{day_label} {agg_label} Gesamtpreis"

    def _best(self) -> PricePoint | None:
        day = datetime.now(TZ).date() + timedelta(days=self._day_offset)
        points = self.coordinator.points_on(day)
        if not points:
            return None
        return self._agg(points, key=self.tariff.total)

    @property
    def native_value(self) -> float | None:
        p = self._best()
        return round(self.tariff.total(p), 5) if p else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        p = self._best()
        return {"slot_start": p.start.isoformat(), "slot_end": p.end.isoformat()} if p else {}


class CheapestNextHourSensor(PriceSensor):
    """Cheapest block of 4 consecutive 15 min slots starting from now."""

    _attr_unique_id = "spot_cheapest_next_hour"
    _attr_name = "Günstigste nächste Stunde"
    _attr_icon = "mdi:clock-check-outline"
    SLOTS = 4

    def _best_block(self) -> dict[str, Any] | None:
        now = datetime.now(TZ)
        points = [p for p in self.coordinator.points if p.start >= now]
        tariff = self.tariff
        best: dict[str, Any] | None = None
        for i in range(len(points) - self.SLOTS + 1):
            block = points[i : i + self.SLOTS]
            if any(block[j].end != block[j + 1].start for j in range(self.SLOTS - 1)):
                continue
            avg = sum(tariff.total(p) for p in block) / self.SLOTS
            if best is None or avg < best["avg"]:
                best = {"start": block[0].start, "end": block[-1].end, "avg": avg}
        return best

    @property
    def native_value(self) -> float | None:
        best = self._best_block()
        return round(best["avg"], 5) if best else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        best = self._best_block()
        if not best:
            return {}
        return {"best_block_start": best["start"].isoformat(), "best_block_end": best["end"].isoformat()}


class FeedInPriceSensor(SensorEntity):
    """Feed-in price in EUR/kWh, from the 'OeMAG Marktpreis' number (ct/kWh).

    Meant as the export price entity of the Home Assistant energy dashboard.
    """

    _attr_has_entity_name = True
    _attr_unique_id = "spot_feed_in_price"
    _attr_name = "Aktueller Einspeisepreis"
    _attr_native_unit_of_measurement = UNIT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:solar-power"
    _attr_should_poll = False

    def __init__(self, entry: SpotPriceConfigEntry) -> None:
        self._entry = entry
        self._attr_device_info = device_info(entry)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_FEED_IN_UPDATED.format(entry_id=self._entry.entry_id),
                self._handle_update,
            )
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    @property
    def native_value(self) -> float | None:
        ct = self._entry.runtime_data.feed_in_ct_kwh
        return None if ct is None else round(ct / 100, 5)
