"""Data update coordinator for the Kiertokapula integration."""

from __future__ import annotations

from datetime import date
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    Bin,
    KiertokapulaApi,
    KiertokapulaAuthError,
    KiertokapulaError,
    Location,
)
from .const import DOMAIN, HISTORY, RETRY_INTERVAL, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)

type KiertokapulaConfigEntry = ConfigEntry[KiertokapulaCoordinator]


class KiertokapulaCoordinator(DataUpdateCoordinator[dict[str, Location]]):
    """Fetch the bins of one account."""

    config_entry: KiertokapulaConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: KiertokapulaConfigEntry,
        api: KiertokapulaApi,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.api = api

    @property
    def bins(self) -> dict[str, Bin]:
        """Return all bins by their key."""
        return {b.key: b for loc in (self.data or {}).values() for b in loc.bins}

    async def _async_update_data(self) -> dict[str, Location]:
        """Fetch the places and the bins."""
        try:
            locations = await self.api.async_get_locations(today(), HISTORY, self.bins)
        except KiertokapulaAuthError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except KiertokapulaError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
                retry_after=RETRY_INTERVAL.total_seconds(),
            ) from err
        return {location.id: location for location in locations}


def today() -> date:
    """Return the current day at home."""
    return dt_util.now().date()
