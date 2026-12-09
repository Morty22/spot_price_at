"""Tariff calculation: spot + supplier markup + VAT + grid fee (incl. SNAP)."""

from __future__ import annotations

import calendar
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from .api import PricePoint
from .const import (
    CONF_GRID_NORMAL_GROSS_CT,
    CONF_GRID_SNAP_GROSS_CT,
    CONF_MARKUP_NET_CT,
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
    DEFAULT_SNAP_ENABLED,
    DEFAULT_SNAP_END_DAY,
    DEFAULT_SNAP_END_HOUR,
    DEFAULT_SNAP_END_MONTH,
    DEFAULT_SNAP_START_DAY,
    DEFAULT_SNAP_START_HOUR,
    DEFAULT_SNAP_START_MONTH,
    DEFAULT_VAT_PERCENT,
)


@dataclass(frozen=True)
class Tariff:
    """All tariff parameters, prices stored in EUR/kWh internally."""

    markup_net: float
    grid_normal_gross: float
    grid_snap_gross: float
    vat: float
    snap_enabled: bool
    snap_start: tuple[int, int]  # (month, day)
    snap_end: tuple[int, int]
    snap_start_hour: int
    snap_end_hour: int

    @classmethod
    def from_config(cls, config: Mapping[str, Any]) -> Tariff:
        """Build a tariff from merged config entry data and options."""

        def num(key: str, default: float) -> float:
            value = config.get(key, default)
            return float(default if value is None else value)

        return cls(
            markup_net=num(CONF_MARKUP_NET_CT, DEFAULT_MARKUP_NET_CT) / 100,
            grid_normal_gross=num(CONF_GRID_NORMAL_GROSS_CT, DEFAULT_GRID_NORMAL_GROSS_CT) / 100,
            grid_snap_gross=num(CONF_GRID_SNAP_GROSS_CT, DEFAULT_GRID_SNAP_GROSS_CT) / 100,
            vat=num(CONF_VAT_PERCENT, DEFAULT_VAT_PERCENT) / 100,
            snap_enabled=bool(config.get(CONF_SNAP_ENABLED, DEFAULT_SNAP_ENABLED)),
            snap_start=(
                int(num(CONF_SNAP_START_MONTH, DEFAULT_SNAP_START_MONTH)),
                int(num(CONF_SNAP_START_DAY, DEFAULT_SNAP_START_DAY)),
            ),
            snap_end=(
                int(num(CONF_SNAP_END_MONTH, DEFAULT_SNAP_END_MONTH)),
                int(num(CONF_SNAP_END_DAY, DEFAULT_SNAP_END_DAY)),
            ),
            snap_start_hour=int(num(CONF_SNAP_START_HOUR, DEFAULT_SNAP_START_HOUR)),
            snap_end_hour=int(num(CONF_SNAP_END_HOUR, DEFAULT_SNAP_END_HOUR)),
        )

    @property
    def snap_rule(self) -> str:
        """Human readable SNAP rule, e.g. '01.04.-30.09., 10:00-16:00'."""
        if not self.snap_enabled:
            return "deaktiviert"
        (sm, sd), (em, ed) = self.snap_start, self.snap_end
        return (
            f"{sd:02d}.{sm:02d}.-{ed:02d}.{em:02d}., "
            f"{self.snap_start_hour:02d}:00-{self.snap_end_hour:02d}:00"
        )

    def is_snap(self, when: datetime) -> bool:
        """Return True if the reduced SNAP grid fee applies at ``when``."""
        if not self.snap_enabled:
            return False
        start = _safe_date(when.year, *self.snap_start)
        end = _safe_date(when.year, *self.snap_end)
        day = when.date()
        in_range = start <= day <= end if start <= end else (day >= start or day <= end)
        return in_range and self.snap_start_hour <= when.hour < self.snap_end_hour

    def grid_fee(self, when: datetime) -> float:
        """Grid fee in EUR/kWh gross."""
        return self.grid_snap_gross if self.is_snap(when) else self.grid_normal_gross

    def energy_gross(self, point: PricePoint) -> float:
        """Energy price (spot + markup) incl. VAT in EUR/kWh."""
        return (point.spot_eur_kwh_net + self.markup_net) * (1 + self.vat)

    def total(self, point: PricePoint) -> float:
        """Total price incl. grid fee in EUR/kWh."""
        return self.energy_gross(point) + self.grid_fee(point.start)

    def as_dict(self, point: PricePoint) -> dict[str, Any]:
        """Serialise one slot for the prices attribute."""
        return {
            "start": point.start.isoformat(),
            "end": point.end.isoformat(),
            "spot_net_eur_kwh": round(point.spot_eur_kwh_net, 6),
            "energy_gross_eur_kwh": round(self.energy_gross(point), 6),
            "grid_gross_eur_kwh": round(self.grid_fee(point.start), 6),
            "total_gross_eur_kwh": round(self.total(point), 6),
            "snap_active": self.is_snap(point.start),
        }


def _safe_date(year: int, month: int, day: int) -> date:
    """Build a date, clamping the day to the month length (e.g. 31.06. -> 30.06.)."""
    month = min(max(month, 1), 12)
    return date(year, month, min(max(day, 1), calendar.monthrange(year, month)[1]))
