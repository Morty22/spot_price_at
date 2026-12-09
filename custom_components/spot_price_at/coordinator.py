"""Data update coordinator and runtime data for Strom Spot AT."""

from __future__ import annotations

import logging
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TZ, EntsoeAuthError, EntsoeClient, EntsoeError, PricePoint
from .const import CONF_API_TOKEN, DOMAIN
from .tariff import Tariff

_LOGGER = logging.getLogger(__name__)

UPDATE_INTERVAL = timedelta(minutes=5)


@dataclass
class SpotPriceRuntimeData:
    """Objects shared by all platforms of one config entry."""

    coordinator: SpotPriceCoordinator
    feed_in_ct_kwh: float | None = None
    unsubscribers: list = field(default_factory=list)


type SpotPriceConfigEntry = ConfigEntry[SpotPriceRuntimeData]


class SpotPriceCoordinator(DataUpdateCoordinator[list[PricePoint]]):
    """Fetches ENTSO-E prices and holds the tariff of the config entry."""

    config_entry: SpotPriceConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SpotPriceConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = EntsoeClient(async_get_clientsession(hass), entry.data[CONF_API_TOKEN])
        self.tariff = Tariff.from_config({**entry.data, **entry.options})

    async def _async_update_data(self) -> list[PricePoint]:
        try:
            return await self.client.async_get_prices()
        except EntsoeAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except EntsoeError as err:
            raise UpdateFailed(str(err)) from err

    # Helpers used by the entities -------------------------------------------------

    @property
    def points(self) -> list[PricePoint]:
        return self.data or []

    def point_at(self, when: datetime) -> PricePoint | None:
        """Return the slot containing ``when``."""
        points = self.points
        idx = bisect_right([p.start for p in points], when) - 1
        if idx >= 0 and points[idx].start <= when < points[idx].end:
            return points[idx]
        return None

    def current_point(self) -> PricePoint | None:
        return self.point_at(datetime.now(TZ))

    def upcoming(self) -> list[PricePoint]:
        now = datetime.now(TZ)
        return [p for p in self.points if p.end > now]

    def points_on(self, day: date) -> list[PricePoint]:
        return [p for p in self.points if p.start.date() == day]
