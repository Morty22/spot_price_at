"""Small ENTSO-E day-ahead client for the Austrian bidding zone."""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import aiohttp

from .const import BIDDING_ZONE_AT, TIMEZONE

_LOGGER = logging.getLogger(__name__)

ENTSOE_URL = "https://web-api.tp.entsoe.eu/api"
NS = {"ns": "urn:iec62325.351:tc57wg16:451-3:publicationdocument:7:3"}
TZ = ZoneInfo(TIMEZONE)
UTC = ZoneInfo("UTC")


class EntsoeError(Exception):
    """Generic ENTSO-E error."""


class EntsoeAuthError(EntsoeError):
    """The security token was rejected."""


@dataclass(frozen=True)
class PricePoint:
    """One market time unit with its net spot price."""

    start: datetime
    end: datetime
    spot_eur_kwh_net: float


class EntsoeClient:
    """Fetch day-ahead prices from ENTSO-E and convert EUR/MWh to EUR/kWh.

    Supports PT15M, PT30M and PT60M resolutions. Results are cached so the
    coordinator can poll often without hammering the ENTSO-E API.
    """

    def __init__(self, session: aiohttp.ClientSession, token: str) -> None:
        self._session = session
        self._token = token.strip()
        self._cache: list[PricePoint] | None = None
        self._last_fetch: datetime | None = None

    async def async_get_prices(self, *, force: bool = False) -> list[PricePoint]:
        """Return prices from yesterday until the day after tomorrow."""
        now = datetime.now(TZ)
        if not force and self._cache and self._last_fetch:
            age = now - self._last_fetch
            has_future = any(p.start > now + timedelta(hours=12) for p in self._cache)
            if age < timedelta(minutes=30) or (age < timedelta(hours=6) and has_future):
                return self._cache

        start = datetime.combine(now.date(), datetime.min.time(), TZ) - timedelta(days=1)
        end = start + timedelta(days=4)
        params = {
            "securityToken": self._token,
            "documentType": "A44",
            "in_Domain": BIDDING_ZONE_AT,
            "out_Domain": BIDDING_ZONE_AT,
            "periodStart": start.astimezone(UTC).strftime("%Y%m%d%H%M"),
            "periodEnd": end.astimezone(UTC).strftime("%Y%m%d%H%M"),
        }
        try:
            async with self._session.get(
                ENTSOE_URL, params=params, timeout=aiohttp.ClientTimeout(total=30)
            ) as resp:
                text = await resp.text()
                if resp.status == 401:
                    raise EntsoeAuthError("ENTSO-E rejected the security token")
                if resp.status >= 400:
                    raise EntsoeError(f"ENTSO-E returned HTTP {resp.status}: {text[:200]}")
        except (aiohttp.ClientError, TimeoutError) as err:
            if self._cache:
                _LOGGER.warning("ENTSO-E not reachable, using cached prices: %s", err)
                return self._cache
            raise EntsoeError(f"ENTSO-E not reachable: {err}") from err

        prices = parse_prices(text)
        if not prices:
            _LOGGER.warning("ENTSO-E returned no prices. Response starts with: %s", text[:300])
            if self._cache:
                return self._cache
            raise EntsoeError("ENTSO-E returned no prices")

        self._cache = prices
        self._last_fetch = now
        return prices


def parse_prices(xml_text: str) -> list[PricePoint]:
    """Parse an ENTSO-E A44 publication document."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as err:
        raise EntsoeError(f"Invalid XML from ENTSO-E: {err}") from err

    points: dict[datetime, PricePoint] = {}
    for period in root.findall(".//ns:Period", NS):
        start_text = period.findtext("ns:timeInterval/ns:start", namespaces=NS)
        end_text = period.findtext("ns:timeInterval/ns:end", namespaces=NS)
        resolution = period.findtext("ns:resolution", namespaces=NS)
        if not start_text or not resolution:
            continue
        period_start = _parse_time(start_text)
        period_end = _parse_time(end_text) if end_text else None
        step = _resolution_to_timedelta(resolution)

        raw: dict[int, float] = {}
        for point in period.findall("ns:Point", NS):
            pos_text = point.findtext("ns:position", namespaces=NS)
            price_text = point.findtext("ns:price.amount", namespaces=NS)
            if pos_text and price_text is not None:
                raw[int(pos_text)] = float(price_text)
        if not raw:
            continue

        # ENTSO-E omits positions whose price equals the previous one (curve type A03).
        last_pos = max(raw)
        if period_end is not None:
            last_pos = max(last_pos, int((period_end - period_start) / step))
        price = raw[min(raw)]
        for pos in range(min(raw), last_pos + 1):
            price = raw.get(pos, price)
            start = period_start + (pos - 1) * step
            points[start] = PricePoint(
                start=start.astimezone(TZ),
                end=(start + step).astimezone(TZ),
                spot_eur_kwh_net=price / 1000.0,
            )
    return [points[k] for k in sorted(points)]


def _parse_time(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value).astimezone(UTC)


def _resolution_to_timedelta(value: str) -> timedelta:
    if value == "PT15M":
        return timedelta(minutes=15)
    if value == "PT30M":
        return timedelta(minutes=30)
    if value in ("PT60M", "PT1H"):
        return timedelta(hours=1)
    raise EntsoeError(f"Unsupported ENTSO-E resolution: {value}")
