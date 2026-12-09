"""Constants for Strom Spot AT."""

from __future__ import annotations

DOMAIN = "spot_price_at"

# Config entry keys (config entry version 4: all prices in ct/kWh, VAT in percent)
CONF_PROVIDER_NAME = "provider_name"
CONF_API_TOKEN = "api_token"
CONF_MARKUP_NET_CT = "markup_net_ct_kwh"
CONF_GRID_NORMAL_GROSS_CT = "grid_normal_gross_ct_kwh"
CONF_GRID_SNAP_GROSS_CT = "grid_snap_gross_ct_kwh"
CONF_VAT_PERCENT = "vat_percent"
CONF_SNAP_ENABLED = "snap_enabled"
CONF_SNAP_START_MONTH = "snap_start_month"
CONF_SNAP_START_DAY = "snap_start_day"
CONF_SNAP_END_MONTH = "snap_end_month"
CONF_SNAP_END_DAY = "snap_end_day"
CONF_SNAP_START_HOUR = "snap_start_hour"
CONF_SNAP_END_HOUR = "snap_end_hour"

# Legacy keys (config entry version <= 3: prices in EUR/kWh, VAT as fraction)
LEGACY_MARKUP_NET_EUR = "markup_net_eur_kwh"
LEGACY_GRID_NORMAL_GROSS_EUR = "grid_normal_gross_eur_kwh"
LEGACY_GRID_SNAP_GROSS_EUR = "grid_snap_gross_eur_kwh"
LEGACY_VAT = "vat"

DEFAULT_NAME = "Strom Spot AT"
DEFAULT_PROVIDER_NAME = ""
DEFAULT_MARKUP_NET_CT = 1.2  # Lieferanten-Aufschlag netto, z. B. Energie Steiermark SteirerStrom Spot
DEFAULT_GRID_NORMAL_GROSS_CT = 9.976  # Netzgebühr brutto, Beispiel Energienetze Steiermark
DEFAULT_GRID_SNAP_GROSS_CT = 8.216  # SNAP-Netzgebühr brutto
DEFAULT_VAT_PERCENT = 20.0
DEFAULT_SNAP_ENABLED = True
DEFAULT_SNAP_START_MONTH = 4
DEFAULT_SNAP_START_DAY = 1
DEFAULT_SNAP_END_MONTH = 9
DEFAULT_SNAP_END_DAY = 30
DEFAULT_SNAP_START_HOUR = 10
DEFAULT_SNAP_END_HOUR = 16

BIDDING_ZONE_AT = "10YAT-APG------L"
TIMEZONE = "Europe/Vienna"

ATTR_PRICES = "prices_next_24h"
PRICE_SLOTS_IN_ATTRIBUTE = 96  # 24 h at 15 min resolution

SIGNAL_FEED_IN_UPDATED = f"{DOMAIN}_feed_in_updated_{{entry_id}}"
