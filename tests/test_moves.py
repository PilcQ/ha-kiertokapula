"""Tests for emptying days that Kiertokapula has moved."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from homeassistant.core import CoreState, HomeAssistant
from homeassistant.setup import async_setup_component
import pytest

from custom_components.kiertokapula.api import Bin, Details, Interval, Move, merge_dates
from custom_components.kiertokapula.const import DOMAIN
from custom_components.kiertokapula.moves import KnownBin, update_bin

from .conftest import mock_portal

EVENT = "event.kiertokapula_siirtynyt_tyhjennyspaiva"
NEXT = "sensor.kiertokapula_seuraava_tyhjennys"
MIXED = "sensor.kiertokapula_sekajate_240_l"
TODAY = date(2026, 12, 23)
HISTORY = timedelta(days=366)


def _day(text: str) -> date:
    return date.fromisoformat(text)


def _days(*texts: str) -> tuple[date, ...]:
    return tuple(_day(text) for text in texts)


def _bin(
    following: str | None, planned: tuple[date, ...], today: date, **values: Any
) -> Bin:
    """Return a bin as the client gives it."""
    details = Details(planned=planned)
    day = _day(following) if following else None
    return Bin(
        **{
            "customer_id": "1",
            "position": "2",
            "product": "SEKAJÄTE",
            "waste_type": "mixed",
            "size": "240 l",
            "amount": 1,
            "next_emptying": day,
            "paused_from": None,
            "paused_to": None,
            "intervals": (Interval(1, 53, values.pop("weeks", 4), 1),),
            "details": details,
            "dates": merge_dates(day, details, today),
            **values,
        }
    )


OLD = _days("2026-12-29", "2027-01-26", "2027-02-23")


@pytest.mark.parametrize(
    ("following", "planned", "moves"),
    [
        # Nothing changed, or a new day came to the end of the list.
        ("2026-12-29", OLD, []),
        ("2026-12-29", (*OLD, _day("2027-03-23")), []),
        # Only the list of contracts knows the new day.
        ("2026-12-30", OLD, [("2026-12-29", "2026-12-30")]),
        # Moved earlier, and a later day moved.
        ("2026-12-28", OLD, [("2026-12-29", "2026-12-28")]),
        (
            "2026-12-29",
            _days("2026-12-29", "2027-01-27", "2027-02-23"),
            [("2027-01-26", "2027-01-27")],
        ),
        # A cancelled emptying is not a move.
        ("2027-01-26", OLD[1:], []),
    ],
)
def test_find_moves(following, planned, moves) -> None:
    """Test what counts as a move."""
    item, found = update_bin(
        _bin(following, planned, TODAY), KnownBin(OLD), TODAY, HISTORY
    )
    expected = [Move(_day(old), _day(new)) for old, new in moves]
    assert found == expected
    assert list(item.moves) == expected
    assert not {move.old for move in expected}.intersection(item.dates)


def test_first_update_and_pause_are_quiet() -> None:
    """Test that a move needs something to compare with, and that a pause is not one."""
    moved = _bin("2026-12-30", (), TODAY)
    assert update_bin(moved, None, TODAY, HISTORY) == (moved, [])
    paused = _bin("2026-12-30", (), TODAY, paused_from=TODAY)
    assert update_bin(paused, KnownBin(OLD), TODAY, HISTORY)[1] == []


def test_weekly_bin_does_not_move_to_the_next_week() -> None:
    """Test that the emptying of the next week is not taken for a move."""
    known = KnownBin(_days("2026-12-23"))
    item = _bin("2026-12-30", (), TODAY, weeks=1)
    assert update_bin(item, known, TODAY, HISTORY)[1] == []


def test_move_noticed_on_the_old_day() -> None:
    """Test a move on the day itself, while the old day is still planned."""
    day = _day("2026-12-29")
    item, found = update_bin(_bin("2026-12-30", OLD, day), KnownBin(OLD), day, HISTORY)
    assert found == [Move(day, _day("2026-12-30"))]
    assert item.upcoming(day)[0] == _day("2026-12-30")


def test_old_day_does_not_come_back() -> None:
    """Test that the planned old day is not shown when it arrives or has passed."""
    new = _day("2026-12-30")
    known = KnownBin((new, *OLD[1:]), (Move(OLD[0], new),))
    item, found = update_bin(_bin("2026-12-30", OLD, OLD[0]), known, OLD[0], HISTORY)
    assert (found, item.upcoming(OLD[0])) == ([], [new, *OLD[1:]])
    later = _day("2027-01-02")
    known = KnownBin(OLD[1:], (Move(OLD[0], new),))
    item, found = update_bin(_bin("2027-01-26", OLD, later), known, later, HISTORY)
    assert (found, item.past(later), item.moved(later)) == ([], [new], [])


def test_moved_again_and_back() -> None:
    """Test that the original day is remembered, and that a return ends the move."""
    known = KnownBin(
        _days("2026-12-30", "2027-01-26"),
        (Move(_day("2026-12-29"), _day("2026-12-30")),),
    )
    item, found = update_bin(_bin("2026-12-31", OLD, TODAY), known, TODAY, HISTORY)
    assert found == [Move(_day("2026-12-30"), _day("2026-12-31"))]
    assert item.moves == (Move(_day("2026-12-29"), _day("2026-12-31")),)
    item, found = update_bin(_bin("2026-12-29", OLD, TODAY), known, TODAY, HISTORY)
    assert found == [Move(_day("2026-12-30"), _day("2026-12-29"))]
    assert item.moves == ()


def test_every_day_moves() -> None:
    """Test a new emptying weekday."""
    new = tuple(day + timedelta(days=1) for day in OLD)
    item, found = update_bin(
        _bin(new[0].isoformat(), new, TODAY), KnownBin(OLD), TODAY, HISTORY
    )
    assert found == [Move(a, b) for a, b in zip(OLD, new, strict=True)]


def _move_next(portal: dict[str, Any], day: str) -> None:
    portal["contracts"][1]["nextEmptying"] = f"{day}T00:00:00"


async def test_event_and_attributes(
    hass: HomeAssistant, setup_integration, aioclient_mock, portal
) -> None:
    """Test that a move is told once and stays in the attributes."""
    assert hass.states.get(EVENT).state == "unknown"
    _move_next(portal, "2026-12-30")
    mock_portal(aioclient_mock, portal)
    await setup_integration.runtime_data.async_refresh()
    await hass.async_block_till_done()
    state = hass.states.get(EVENT)
    assert state.attributes["event_type"] == "moved"
    assert state.attributes["moves"] == [
        {
            "name": "Sekajäte 240 l",
            "waste_type": "mixed",
            "from": "2026-12-29",
            "to": "2026-12-30",
        }
    ]
    moved = [{"from": "2026-12-29", "to": "2026-12-30"}]
    assert hass.states.get(MIXED).attributes["moved_dates"] == moved
    assert hass.states.get(NEXT).attributes["bins"][0]["moved_dates"] == moved
    await setup_integration.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(EVENT).state == state.state
    assert hass.states.get(MIXED).attributes["moved_dates"] == moved


async def test_move_during_restart(
    hass: HomeAssistant, setup_integration, aioclient_mock, portal
) -> None:
    """Test that a move is found after a restart, and told when all is running."""
    assert await hass.config_entries.async_unload(setup_integration.entry_id)
    _move_next(portal, "2026-12-30")
    mock_portal(aioclient_mock, portal)
    hass.set_state(CoreState.starting)
    assert await hass.config_entries.async_setup(setup_integration.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(EVENT).state == "unknown"
    hass.set_state(CoreState.running)
    hass.bus.async_fire("homeassistant_started")
    await hass.async_block_till_done()
    assert hass.states.get(EVENT).attributes["moves"][0]["to"] == "2026-12-30"


async def test_short_answer_keeps_later_days(
    hass: HomeAssistant, setup_integration, aioclient_mock, portal
) -> None:
    """Test a restart while the page of the contract does not answer."""
    assert await hass.config_entries.async_unload(setup_integration.entry_id)
    portal["details"] = {"2": {}, "3": {}, "4": {}}
    mock_portal(aioclient_mock, portal)
    assert await hass.config_entries.async_setup(setup_integration.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(hass.states.get(MIXED).attributes["dates"]) == 3


async def test_saved_days_are_removed_with_the_account(
    hass: HomeAssistant, setup_integration, hass_storage
) -> None:
    """Test that nothing is left behind."""
    assert await async_setup_component(hass, DOMAIN, {})
    key = f"{DOMAIN}.{setup_integration.entry_id}"
    assert key in hass_storage
    await hass.config_entries.async_remove(setup_integration.entry_id)
    assert key not in hass_storage
