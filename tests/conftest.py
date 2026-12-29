"""Fixtures for Kiertokapula tests. The data is made up in the form of the portal."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any

from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.kiertokapula.const import API_URL, DOMAIN

CUSTOMER = "94-0000001-00"
USERNAME = "Testaaja"
SECRET = "salainen-sana"
PORTAL: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "portal.json").read_text(encoding="utf-8")
)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Enable custom integrations."""


@pytest.fixture(autouse=True)
def frozen_today(freezer) -> None:
    """Run every test on 23 December 2026, at noon in Helsinki."""
    freezer.move_to("2026-12-23 10:00:00+00:00")


@pytest.fixture(autouse=True)
async def finnish_home(hass: HomeAssistant) -> None:
    """Use the Finnish time zone and language."""
    await hass.config.async_set_time_zone("Europe/Helsinki")
    hass.config.language = "fi"


@pytest.fixture
def portal() -> dict[str, Any]:
    """Return the portal data, which a test may change."""
    return deepcopy(PORTAL)


def mock_portal(mock: AiohttpClientMocker, portal: dict[str, Any]) -> None:
    """Answer like the portal."""
    mock.clear_requests()
    mock.post(f"{API_URL}/Users/login", json={"token": "test-token"})
    mock.get(f"{API_URL}/Customers/emptying-infos", json=portal["emptying_infos"])
    for info in portal["emptying_infos"]:
        customer = info["id"]
        contracts = [
            {**contract, "customerId": customer} for contract in portal["contracts"]
        ]
        mock.get(
            f"{API_URL}/Customers/emptying-infos/{customer}/contracts", json=contracts
        )
        for position, details in portal["details"].items():
            mock.get(
                f"{API_URL}/Customers/contracts/{customer}/{position}", json=details
            )


@pytest.fixture
def mock_api(aioclient_mock: AiohttpClientMocker, portal) -> AiohttpClientMocker:
    """Mock the portal with the saved data."""
    mock_portal(aioclient_mock, portal)
    return aioclient_mock


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """Return a config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Kiertokapula",
        unique_id=USERNAME.casefold(),
        data={CONF_USERNAME: USERNAME, CONF_PASSWORD: SECRET},
    )


@pytest.fixture
async def setup_integration(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: AiohttpClientMocker
) -> MockConfigEntry:
    """Set up the integration."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


@pytest.fixture(autouse=True)
def no_response_decoding_in_event_loop(monkeypatch):
    """Fail every test that decodes a response with response.text() or response.json().

    Both run in the event loop: read the bytes and decode them in an executor job.
    """

    async def fail(*args, **kwargs):
        raise AssertionError("response decoded in the event loop; use response.read()")

    monkeypatch.setattr(AiohttpClientMockResponse, "text", fail)
    monkeypatch.setattr(AiohttpClientMockResponse, "json", fail)
