"""Tests for the config flow."""

from __future__ import annotations

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest

from custom_components.kiertokapula.const import API_URL, DOMAIN

from .conftest import SECRET, USERNAME, mock_portal

LOGIN = f"{API_URL}/Users/login"
INPUT = {CONF_USERNAME: f" {USERNAME} ", CONF_PASSWORD: SECRET}


async def _start(hass: HomeAssistant):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )


async def test_user(hass: HomeAssistant, mock_api) -> None:
    """Test adding an account."""
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_USERNAME: USERNAME, CONF_PASSWORD: SECRET}
    assert USERNAME not in result["title"]


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        ({"status": 401}, "invalid_auth"),
        ({"status": 503}, "cannot_connect"),
        ({"exc": TimeoutError()}, "cannot_connect"),
        ({"exc": RuntimeError()}, "unknown"),
    ],
)
async def test_errors_and_recovery(
    hass: HomeAssistant, aioclient_mock, portal, answer, error
) -> None:
    """Test each error, and that the form works after it."""
    aioclient_mock.post(LOGIN, **answer)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["errors"] == {"base": error}
    mock_portal(aioclient_mock, portal)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_same_account_only_once(hass: HomeAssistant, setup_integration) -> None:
    """Test that the username is compared without case."""
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**INPUT, CONF_USERNAME: USERNAME.upper()}
    )
    assert result["reason"] == "already_configured"


async def test_reconfigure_keeps_entities(
    hass: HomeAssistant, setup_integration
) -> None:
    """Test changing the username."""
    before = set(hass.states.async_entity_ids())
    result = await setup_integration.start_reconfigure_flow(hass)
    assert SECRET not in str(result["data_schema"].schema)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_USERNAME: "Uusi", CONF_PASSWORD: "toinen"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert setup_integration.data == {CONF_USERNAME: "Uusi", CONF_PASSWORD: "toinen"}
    assert setup_integration.unique_id == "uusi"
    assert set(hass.states.async_entity_ids()) == before


async def test_reauth(hass: HomeAssistant, setup_integration, aioclient_mock, portal):
    """Test giving a new password, first a wrong one."""
    aioclient_mock.clear_requests()
    aioclient_mock.post(LOGIN, status=401)
    result = await setup_integration.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PASSWORD: "väärä"}
    )
    assert result["errors"] == {"base": "invalid_auth"}
    mock_portal(aioclient_mock, portal)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PASSWORD: "uusi"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert setup_integration.data == {CONF_USERNAME: USERNAME, CONF_PASSWORD: "uusi"}
