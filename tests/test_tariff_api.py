"""Pure unit tests: tariff math and ENTSO-E parsing."""

from datetime import datetime

from custom_components.spot_price_at.api import TZ, PricePoint, parse_prices
from custom_components.spot_price_at.tariff import Tariff

XML = """<?xml version="1.0" encoding="UTF-8"?>
<Publication_MarketDocument xmlns="urn:iec62325.351:tc57wg16:451-3:publicationdocument:7:3">
 <TimeSeries><Period>
  <timeInterval><start>2026-12-08T23:00Z</start><end>2026-12-09T00:00Z</end></timeInterval>
  <resolution>PT15M</resolution>
  <Point><position>1</position><price.amount>100.00</price.amount></Point>
  <Point><position>3</position><price.amount>120.50</price.amount></Point>
 </Period></TimeSeries>
</Publication_MarketDocument>"""


def test_parse_fills_compressed_positions():
    pts = parse_prices(XML)
    assert len(pts) == 4  # positions 2 and 4 are omitted (A03) and must be filled
    assert [round(p.spot_eur_kwh_net, 5) for p in pts] == [0.1, 0.1, 0.1205, 0.1205]
    assert pts[0].start.isoformat() == "2026-12-09T00:00:00+01:00"


def test_tariff_steirerstrom_values():
    t = Tariff.from_config({"markup_net_ct_kwh": 1.2, "grid_normal_gross_ct_kwh": 9.976, "vat_percent": 20})
    p = PricePoint(datetime(2026, 12, 9, 13, 15, tzinfo=TZ), datetime(2026, 12, 9, 13, 30, tzinfo=TZ), 0.34996)
    assert round(t.energy_gross(p), 5) == round((0.34996 + 0.012) * 1.2, 5)  # 0.434352
    assert round(t.total(p), 5) == round((0.34996 + 0.012) * 1.2 + 0.09976, 5)
    assert t.is_snap(p.start) is False  # December


def test_snap_window_and_invalid_day():
    t = Tariff.from_config({"snap_end_month": 6, "snap_end_day": 31})  # 31.06. does not exist -> clamp
    assert t.is_snap(datetime(2026, 5, 10, 12, 0, tzinfo=TZ))
    assert not t.is_snap(datetime(2026, 5, 10, 16, 0, tzinfo=TZ))
    assert not t.is_snap(datetime(2026, 7, 1, 12, 0, tzinfo=TZ))
    assert t.snap_rule == "01.04.-31.06., 10:00-16:00"
