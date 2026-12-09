"""Config flow, options flow, migration and entities."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spot_price_at.api import EntsoeAuthError
from custom_components.spot_price_at.const import DOMAIN

LEGACY_DATA = {
    "provider_name": "",
    "api_token": "secret-token",
    "markup_net_eur_kwh": 0.029,
    "grid_normal_gross_eur_kwh": 0.09976,
    "grid_snap_gross_eur_kwh": 0.08216,
    "vat": 0.2,
    "snap_enabled": True,
    "snap_start_month": 4, "snap_start_day": 1, "snap_end_month": 9, "snap_end_day": 30,
    "snap_start_hour": 10, "snap_end_hour": 16,
}


async def _setup_legacy(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Strom Spot AT", data=LEGACY_DATA, version=3, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_migration_v3_to_v4_and_entities(hass: HomeAssistant, mock_prices) -> None:
    entry = await _setup_legacy(hass)
    assert entry.version == 4
    assert entry.data["markup_net_ct_kwh"] == 2.9
    assert entry.data["grid_normal_gross_ct_kwh"] == 9.976
    assert entry.data["vat_percent"] == 20.0
    assert "markup_net_eur_kwh" not in entry.data
    assert entry.data["api_token"] == "secret-token"

    total = hass.states.get("sensor.strom_spot_at_aktueller_gesamtpreis")
    assert total is not None and total.state not in ("unknown", "unavailable")
    assert len(total.attributes["prices_next_24h"]) == 96
    # The big list lives only on the total price sensor now
    assert "prices_next_24h" not in hass.states.get("sensor.strom_spot_at_aktuelle_netzgebuhr_brutto").attributes
    assert hass.states.get("binary_sensor.strom_spot_at_snap_aktiv") is not None
    assert hass.states.get("sensor.strom_spot_at_gunstigste_nachste_stunde").attributes.get("best_block_start")
    # unique IDs unchanged from 0.3.0
    reg = er.async_get(hass)
    assert reg.async_get_entity_id("sensor", DOMAIN, "spot_current_total_price") == "sensor.strom_spot_at_aktueller_gesamtpreis"


async def test_options_flow_opens_and_saves(hass: HomeAssistant, mock_prices) -> None:
    entry = await _setup_legacy(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM  # this raised an error in 0.3.0
    user_input = {
        "name": "Strom Spot AT", "api_token": "", "provider_name": "Energie Steiermark",
        "markup_net_ct_kwh": 1.2, "grid_normal_gross_ct_kwh": 9.976, "grid_snap_gross_ct_kwh": 8.216,
        "vat_percent": 20, "snap_enabled": True, "snap_start_month": 4, "snap_start_day": 1,
        "snap_end_month": 9, "snap_end_day": 30, "snap_start_hour": 10, "snap_end_hour": 16,
    }
    result = await hass.config_entries.options.async_configure(result["flow_id"], user_input)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["markup_net_ct_kwh"] == 1.2
    assert entry.data["api_token"] == "secret-token"  # empty field keeps token
    state = hass.states.get("sensor.strom_spot_at_aktueller_energiepreis_brutto")
    assert state.attributes.get("slot_start")
    total = hass.states.get("sensor.strom_spot_at_aktueller_gesamtpreis")
    assert total.attributes["markup_net_eur_kwh"] == 0.012


async def test_feed_in_number_drives_sensor(hass: HomeAssistant, mock_prices) -> None:
    await _setup_legacy(hass)
    assert hass.states.get("sensor.strom_spot_at_aktueller_einspeisepreis").state == "unknown"
    await hass.services.async_call(
        "number", "set_value",
        {"entity_id": "number.strom_spot_at_oemag_marktpreis", "value": 10.168}, blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.strom_spot_at_aktueller_einspeisepreis").state == "0.10168"


async def test_user_flow_and_invalid_token(hass: HomeAssistant, mock_prices) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    data = {"name": "Strom Spot AT", "api_token": "tok", "markup_net_ct_kwh": 1.2,
            "grid_normal_gross_ct_kwh": 9.976, "grid_snap_gross_ct_kwh": 8.216, "vat_percent": 20,
            "snap_enabled": True, "snap_start_month": 4, "snap_start_day": 1, "snap_end_month": 9,
            "snap_end_day": 30, "snap_start_hour": 10, "snap_end_hour": 16}
    with patch("custom_components.spot_price_at.api.EntsoeClient.async_get_prices", side_effect=EntsoeAuthError):
        bad = await hass.config_entries.flow.async_configure(result["flow_id"], data)
    assert bad["errors"] == {"base": "invalid_auth"}
    ok = await hass.config_entries.flow.async_configure(result["flow_id"], data)
    assert ok["type"] is FlowResultType.CREATE_ENTRY
    assert ok["data"]["markup_net_ct_kwh"] == 1.2
