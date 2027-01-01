"""Tests for a portal that hangs, fails or answers nonsense, and for the saved data."""

from __future__ import annotations

import asyncio
import time

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.kiertokapula.const import API_URL, DOMAIN, FIRST_RETRY_INTERVAL

from .conftest import CUSTOMER, mock_portal

NEXT = "sensor.kiertokapula_seuraava_tyhjennys"
MIXED = "sensor.kiertokapula_sekajate_240_l"
LOGIN = f"{API_URL}/Users/login"
INFOS = f"{API_URL}/Customers/emptying-infos"


def _hang(aioclient_mock) -> tuple[asyncio.Event, asyncio.Event]:
    """Make the portal take the login request and not answer before the timeout."""
    asked, timeout = asyncio.Event(), asyncio.Event()

    async def wait(*args):
        asked.set()
        await timeout.wait()
        raise TimeoutError

    aioclient_mock.clear_requests()
    aioclient_mock.post(LOGIN, side_effect=wait)
    return asked, timeout


async def _finish(hass: HomeAssistant, coro) -> None:
    """Run to the end, or fail if it waits for the portal.

    The clock is frozen in the tests, so asyncio.timeout would never end.
    """
    task = hass.async_create_background_task(coro, "may not wait")
    for _ in range(300):
        await hass.loop.run_in_executor(None, time.sleep, 0.01)
        if task.done():
            break
    assert task.done(), "waits for the portal"
    assert await task


async def _setup(hass: HomeAssistant, entry) -> None:
    """Set up the entry. It may not wait for the portal."""
    await _finish(hass, hass.config_entries.async_setup(entry.entry_id))
    await hass.async_block_till_done()


async def test_restart_with_hanging_portal_shows_saved_days(
    hass: HomeAssistant, setup_integration, aioclient_mock
) -> None:
    """Test that a restart shows everything as before while the portal hangs."""
    before = {state.entity_id: state for state in hass.states.async_all()}
    data = setup_integration.runtime_data.data
    assert await hass.config_entries.async_unload(setup_integration.entry_id)
    asked, _ = _hang(aioclient_mock)

    await _setup(hass, setup_integration)
    assert setup_integration.state is ConfigEntryState.LOADED
    assert setup_integration.runtime_data.data == data
    assert asked.is_set()
    for entity_id, state in before.items():
        now = hass.states.get(entity_id)
        assert (now.state, now.attributes) == (state.state, state.attributes)
    # Unloading ends the hanging request.
    await _finish(hass, hass.config_entries.async_unload(setup_integration.entry_id))


async def test_start_without_saved_data_does_not_wait(
    hass: HomeAssistant, config_entry, aioclient_mock, portal
) -> None:
    """Test the first start after an update from a version that saved nothing."""
    hass.set_state(CoreState.not_running)
    _, timeout = _hang(aioclient_mock)
    config_entry.add_to_hass(hass)
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED
    assert hass.states.get(NEXT) is None

    # The failed request is tried again soon.
    mock_portal(aioclient_mock, portal)
    timeout.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(NEXT) is None
    async_fire_time_changed(hass, dt_util.utcnow() + FIRST_RETRY_INTERVAL * 1.1)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(NEXT).state == "2026-12-29"


async def test_saved_data_is_updated_in_background(
    hass: HomeAssistant, setup_integration, aioclient_mock, portal
) -> None:
    """Test that the new days replace the saved ones after a restart."""
    assert await hass.config_entries.async_unload(setup_integration.entry_id)
    portal["contracts"][1]["nextEmptying"] = "2026-12-30T00:00:00"
    mock_portal(aioclient_mock, portal)
    await _setup(hass, setup_integration)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(MIXED).state == "2026-12-30"


async def test_failed_update_does_not_touch_saved_data(
    hass: HomeAssistant, setup_integration, aioclient_mock, hass_storage
) -> None:
    """Test that only a successful answer is saved."""
    key = f"{DOMAIN}.{setup_integration.entry_id}.locations"
    saved = hass_storage[key]["data"]
    assert saved[CUSTOMER]["bins"]
    aioclient_mock.clear_requests()
    aioclient_mock.post(LOGIN, text="<html>")
    aioclient_mock.get(INFOS, text="<html>")
    await setup_integration.runtime_data.async_refresh()
    assert not setup_integration.runtime_data.last_update_success
    assert hass_storage[key]["data"] == saved
    assert hass.states.get(NEXT).state == "2026-12-29"


@pytest.mark.parametrize("suffix", ["", ".locations"])
async def test_broken_saved_data_does_not_stop_setup(
    hass: HomeAssistant, config_entry, mock_api, hass_storage, suffix
) -> None:
    """Test a file with unexpected contents."""
    key = f"{DOMAIN}.{config_entry.entry_id}{suffix}"
    hass_storage[key] = {"version": 1, "key": key, "data": {"x": {"odd": 1}}}
    config_entry.add_to_hass(hass)
    await _setup(hass, config_entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(NEXT).state == "2026-12-29"


async def test_hanging_contract_page_is_asked_once(
    hass: HomeAssistant, setup_integration, aioclient_mock, portal
) -> None:
    """Test that the bins do not each wait for their own timeout."""
    portal["details"] = {}
    mock_portal(aioclient_mock, portal)
    for position in (2, 3, 4):
        aioclient_mock.get(
            f"{API_URL}/Customers/contracts/{CUSTOMER}/{position}", exc=TimeoutError()
        )
    await setup_integration.runtime_data.async_refresh()
    assert setup_integration.runtime_data.last_update_success
    asked = [
        call for call in aioclient_mock.mock_calls if "/contracts/" in str(call[1])
    ]
    assert len(asked) == 1
    assert len(hass.states.get(MIXED).attributes["dates"]) == 3


async def test_removing_the_account_removes_saved_data(
    hass: HomeAssistant, setup_integration, hass_storage
) -> None:
    """Test that no file is left behind."""
    assert [key for key in hass_storage if key.startswith(DOMAIN)]
    await hass.config_entries.async_remove(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert not [key for key in hass_storage if key.startswith(DOMAIN)]
