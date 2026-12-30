"""Tests for setup, entities, updates, the card and diagnostics."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import json
from pathlib import Path

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.kiertokapula.api import (
    Details,
    merge_dates,
    parse_date,
    waste_type,
)
from custom_components.kiertokapula.const import (
    API_URL,
    CARD_URL,
    DOMAIN,
    WASTE_ICONS,
    WASTE_NAMES,
    WASTE_TYPES,
)
from custom_components.kiertokapula.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import CUSTOMER, SECRET, USERNAME, mock_portal

NEXT = "sensor.kiertokapula_seuraava_tyhjennys"
DAYS = "sensor.kiertokapula_paivia_tyhjennykseen"
MIXED = "sensor.kiertokapula_sekajate_240_l"
MIXED_LAST = "sensor.kiertokapula_sekajate_240_l_edellinen_tyhjennyspaiva"
BIO = "sensor.kiertokapula_biojate_140_l"
CARDBOARD = "sensor.kiertokapula_kartonki_660_l"
TODAY = "binary_sensor.kiertokapula_tyhjennys_tanaan"
TOMORROW = "binary_sensor.kiertokapula_tyhjennys_huomenna"
CALENDAR = "calendar.kiertokapula_tyhjennykset"
ALL = (NEXT, DAYS, TODAY, TOMORROW)
LOGIN = f"{API_URL}/Users/login"
INFOS = f"{API_URL}/Customers/emptying-infos"


def _states(hass: HomeAssistant) -> list[str]:
    return [hass.states.get(entity_id).state for entity_id in ALL]


async def _go(hass: HomeAssistant, freezer: FrozenDateTimeFactory, at: str) -> None:
    freezer.move_to(at)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_states(hass: HomeAssistant, setup_integration) -> None:
    """Test the states and that only bins in force are included."""
    assert _states(hass) == ["2026-12-29", "6", "off", "off"]
    assert hass.states.get(MIXED).state == "2026-12-29"
    assert hass.states.get(MIXED_LAST).state == "2026-12-01"
    assert hass.states.get(BIO).state == "2026-12-29"
    assert hass.states.get(CARDBOARD).state == "unknown"
    assert hass.states.get(CALENDAR).state == "off"

    attributes = hass.states.get(NEXT).attributes
    assert attributes["next_bins"] == ["Sekajäte 240 l", "Biojäte 140 l"]
    mixed, bio, cardboard = attributes["bins"]
    assert mixed["dates"] == ["2026-12-29", "2027-01-26", "2027-05-18"]
    assert mixed["past_dates"] == ["2026-11-03", "2026-12-01"]
    assert (mixed["interval_weeks"], mixed["price"], mixed["amount"]) == (4, 8.31, 1)
    assert bio["missed_dates"] == ["2026-12-16"]
    assert bio["price"] is None
    assert (cardboard["paused"], cardboard["paused_to"]) == (True, "2027-02-01")
    assert "1234" not in json.dumps(attributes, default=str)


async def test_price_sensor_is_off_by_default(
    hass: HomeAssistant, setup_integration
) -> None:
    """Test that the price sensor waits to be turned on."""
    entry = er.async_get(hass).async_get(
        "sensor.kiertokapula_sekajate_240_l_tyhjennyksen_hinta"
    )
    assert entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION


async def test_days_change_at_midnight(
    hass: HomeAssistant, setup_integration, mock_api, freezer
) -> None:
    """Test the day before, the day itself and the day after, without a request."""
    setup_integration.runtime_data._unschedule_refresh()
    calls = mock_api.call_count
    await _go(hass, freezer, "2026-12-27 22:00:01+00:00")
    assert _states(hass) == ["2026-12-29", "1", "off", "on"]
    assert hass.states.get(TOMORROW).attributes["bins"] == [
        "Sekajäte 240 l",
        "Biojäte 140 l",
    ]
    await _go(hass, freezer, "2026-12-28 22:00:01+00:00")
    assert _states(hass) == ["2026-12-29", "0", "on", "off"]
    assert hass.states.get(CALENDAR).state == "on"
    await _go(hass, freezer, "2026-12-29 22:00:01+00:00")
    assert _states(hass) == ["2027-01-12", "13", "off", "off"]
    assert hass.states.get(MIXED).state == "2027-01-26"
    assert mock_api.call_count == calls


async def test_outage_keeps_known_dates_until_they_end(
    hass: HomeAssistant, setup_integration, aioclient_mock, freezer
) -> None:
    """Test an outage: the dates hold, then the entities become unavailable."""
    aioclient_mock.clear_requests()
    aioclient_mock.get(INFOS, status=503)
    aioclient_mock.post(LOGIN, status=503)
    await _go(hass, freezer, "2026-12-28 10:00:00+00:00")
    assert setup_integration.runtime_data.last_update_success is False
    assert _states(hass) == ["2026-12-29", "1", "off", "on"]
    await _go(hass, freezer, "2027-05-19 10:00:00+00:00")
    assert _states(hass) == ["unavailable"] * 4


async def test_next_date_is_enough(
    hass: HomeAssistant, config_entry, aioclient_mock, portal
) -> None:
    """Test that the integration works when the contract pages do not."""
    portal["details"] = {}
    mock_portal(aioclient_mock, portal)
    for position in (2, 3, 4):
        aioclient_mock.get(
            f"{API_URL}/Customers/contracts/{CUSTOMER}/{position}", status=404
        )
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(MIXED).attributes["dates"] == ["2026-12-29"]
    assert hass.states.get(MIXED_LAST).state == "unknown"


async def test_failing_contract_page_keeps_old_details(
    hass: HomeAssistant, setup_integration, aioclient_mock, portal
) -> None:
    """Test that a short failure does not wipe the later dates."""
    portal["details"] = {}
    mock_portal(aioclient_mock, portal)
    for position in (2, 3, 4):
        aioclient_mock.get(
            f"{API_URL}/Customers/contracts/{CUSTOMER}/{position}", status=500
        )
    await setup_integration.runtime_data.async_refresh()
    assert len(hass.states.get(MIXED).attributes["dates"]) == 3


async def test_new_and_ended_bins(
    hass: HomeAssistant, setup_integration, aioclient_mock, portal
) -> None:
    """Test a contract that ends and a new one that begins."""
    plastic = portal["contracts"][4]
    plastic["endDate"] = None
    portal["contracts"] = [portal["contracts"][1], plastic]
    portal["details"]["5"] = {}
    mock_portal(aioclient_mock, portal)
    await setup_integration.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.kiertokapula_muovipakkaukset_240_l").state == (
        "2026-12-30"
    )
    assert hass.states.get(BIO).state == "unavailable"


async def test_several_places(
    hass: HomeAssistant, config_entry, aioclient_mock, portal
) -> None:
    """Test that places are told apart by the street."""
    portal["emptying_infos"].append(
        {"id": "94-0000002-00", "address": {"street": "Mökkitie 2"}}
    )
    mock_portal(aioclient_mock, portal)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.kiertokapula_mokkitie_2_seuraava_tyhjennys")
    assert hass.states.get("sensor.kiertokapula_esimerkkikatu_1_seuraava_tyhjennys")


async def test_expired_token_logs_in_again(
    hass: HomeAssistant, setup_integration, aioclient_mock, portal
) -> None:
    """Test that an old token is replaced without asking the user."""
    api = setup_integration.runtime_data.api
    api._token = None
    await setup_integration.runtime_data.async_refresh()
    assert setup_integration.runtime_data.last_update_success
    assert api._token == "test-token"

    aioclient_mock.clear_requests()
    aioclient_mock.post(LOGIN, json={"token": "new-token"})
    aioclient_mock.get(INFOS, status=401)
    await setup_integration.runtime_data.async_refresh()
    assert api._token == "new-token"
    assert not setup_integration.runtime_data.last_update_success
    assert not hass.config_entries.flow.async_progress()


async def test_wrong_password_asks_to_log_in(
    hass: HomeAssistant, setup_integration, aioclient_mock
) -> None:
    """Test that a changed password starts the reauthentication."""
    aioclient_mock.clear_requests()
    aioclient_mock.get(INFOS, status=401)
    aioclient_mock.post(LOGIN, status=401)
    await setup_integration.runtime_data.async_refresh()
    await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == SOURCE_REAUTH


@pytest.mark.parametrize("body", [{"json": {}}, {"json": []}, {"text": "<html>"}])
async def test_setup_retry(
    hass: HomeAssistant, config_entry, aioclient_mock, body
) -> None:
    """Test an unexpected login answer."""
    aioclient_mock.post(LOGIN, **body)
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_unload(hass: HomeAssistant, setup_integration) -> None:
    """Test unloading."""
    assert await hass.config_entries.async_unload(setup_integration.entry_id)
    assert setup_integration.state is ConfigEntryState.NOT_LOADED


async def test_calendar_events(hass: HomeAssistant, setup_integration) -> None:
    """Test past and coming events. The end of the range is exclusive."""
    tz = dt_util.get_default_time_zone()
    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": CALENDAR,
            "start_date_time": datetime(2026, 12, 1, tzinfo=tz),
            "end_date_time": datetime(2027, 1, 12, tzinfo=tz),
        },
        blocking=True,
        return_response=True,
    )
    events = [(e["start"], e["summary"]) for e in result[CALENDAR]["events"]]
    assert events == [
        ("2026-12-01", "Sekajäte 240 l"),
        ("2026-12-02", "Biojäte 140 l"),
        ("2026-12-29", "Sekajäte 240 l"),
        ("2026-12-29", "Biojäte 140 l"),
    ]


async def test_diagnostics_has_no_personal_data(
    hass: HomeAssistant, setup_integration
) -> None:
    """Test the diagnostics."""
    text = json.dumps(await async_get_config_entry_diagnostics(hass, setup_integration))
    for private in (USERNAME, SECRET, CUSTOMER, "Esimerkkikatu", "Testi", "test-token"):
        assert private not in text
    assert "SEKAJÄTE 240L TYHJENNYS" in json.loads(text)["locations"][0][0]["product"]


async def test_card_is_served(hass: HomeAssistant, hass_client) -> None:
    """Test that the bundled card can be loaded."""
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client()
    response = await client.get(CARD_URL)
    assert response.status == 200
    assert "kiertokapula-card" in await response.text()


@pytest.mark.parametrize(
    ("value", "day"),
    [
        ("2026-12-30T22:00:00Z", date(2026, 12, 31)),
        ("2027-06-16T21:00:00Z", date(2027, 6, 17)),
        ("2026-11-05T00:00:00", date(2026, 11, 5)),
        ("29.12.2026", date(2026, 12, 29)),
        ("soon", None),
        (None, None),
    ],
)
def test_parse_date(value, day) -> None:
    """Test both date forms of the portal."""
    assert parse_date(value) == day


def test_parse_date_does_not_load_time_zone(monkeypatch) -> None:
    """Loading a time zone reads the disk, and parse_date runs in the event loop."""

    def fail(*args):
        raise AssertionError("time zone loaded in parse_date")

    monkeypatch.setattr("custom_components.kiertokapula.api.ZoneInfo", fail)
    assert parse_date("2026-12-30T22:00:00Z") == date(2026, 12, 31)


def test_merge_dates() -> None:
    """Test that the next date of the list wins, but today is not lost."""
    today = date(2026, 12, 29)
    details = Details(planned=(date(2026, 12, 1), today, date(2027, 1, 26)))
    assert merge_dates(date(2027, 1, 26), details, today) == details.planned
    moved = date(2027, 1, 27)
    assert merge_dates(moved, details, today) == (*details.planned[:2], moved)
    assert merge_dates(None, Details(), today) == ()


def test_waste_types() -> None:
    """Test the types, and that every type has a name and an icon everywhere."""
    assert waste_type("Jäteastia 240 l, sekajäte energiaksi") == "mixed"
    assert waste_type("MUOVIPAKKAUKSET 660L") == "plastic"
    assert waste_type("Jokin muu") == "other"
    card = (
        Path(__file__).parent.parent
        / "custom_components/kiertokapula/frontend/kiertokapula-card.js"
    ).read_text(encoding="utf-8")
    for key in WASTE_TYPES:
        assert key in WASTE_NAMES["fi"]
        assert key in WASTE_NAMES["en"]
        assert f'{key}: ["{WASTE_ICONS[key]}"' in card
