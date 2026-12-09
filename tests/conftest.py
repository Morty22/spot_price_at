"""Shared fixtures."""

from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import patch

import pytest

from custom_components.spot_price_at.api import TZ, PricePoint


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


def make_points(start: datetime, count: int = 96 * 3, base: float = 0.10) -> list[PricePoint]:
    """15-min slots with a simple increasing price, net EUR/kWh."""
    pts = []
    for i in range(count):
        s = start + timedelta(minutes=15 * i)
        pts.append(PricePoint(start=s, end=s + timedelta(minutes=15), spot_eur_kwh_net=base + (i % 96) * 0.001))
    return pts


@pytest.fixture
def mock_prices():
    now = datetime.now(TZ)
    start = datetime.combine(now.date(), datetime.min.time(), TZ) - timedelta(days=1)
    points = make_points(start)
    with patch(
        "custom_components.spot_price_at.api.EntsoeClient.async_get_prices",
        return_value=points,
    ):
        yield points
