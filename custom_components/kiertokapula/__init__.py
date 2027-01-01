"""The Kiertokapula integration."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .api import KiertokapulaApi
from .const import CARD_FILE, CARD_URL, DOMAIN
from .coordinator import (
    KiertokapulaConfigEntry,
    KiertokapulaCoordinator,
    location_store,
    move_store,
)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CALENDAR,
    Platform.EVENT,
    Platform.SENSOR,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the bundled dashboard card and load it on every dashboard."""
    card_path = Path(__file__).parent / "frontend" / CARD_FILE
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(card_path), cache_headers=False)]
    )
    if "frontend" in hass.config.components:
        integration = await async_get_integration(hass, DOMAIN)
        # The version query makes browsers load the new card after an update.
        add_extra_js_url(hass, f"{CARD_URL}?v={integration.version or 'dev'}")
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: KiertokapulaConfigEntry
) -> bool:
    """Set up an account from a config entry."""
    api = KiertokapulaApi(
        async_get_clientsession(hass),
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
    )
    coordinator = KiertokapulaCoordinator(hass, entry, api)
    await coordinator.async_load_saved()
    # A slow or broken portal must not hold up the start of Home Assistant, nor hide the
    # days that are already known. Only a new account is waited for.
    in_background = bool(coordinator.data) or hass.state is not CoreState.running
    if not in_background:
        await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    @callback
    def _midnight(now: datetime) -> None:
        """Move on to the new day from the known dates, without a request."""
        coordinator.async_update_listeners()

    entry.async_on_unload(
        async_track_time_change(hass, _midnight, hour=0, minute=0, second=1)
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if in_background:
        entry.async_create_background_task(
            hass, coordinator.async_refresh(), f"{DOMAIN} first refresh"
        )
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: KiertokapulaConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(
    hass: HomeAssistant, entry: KiertokapulaConfigEntry
) -> None:
    """Remove the saved data with the account."""
    await move_store(hass, entry.entry_id).async_remove()
    await location_store(hass, entry.entry_id).async_remove()
