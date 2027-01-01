"""Data update coordinator for the Kiertokapula integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    Bin,
    KiertokapulaApi,
    KiertokapulaAuthError,
    KiertokapulaError,
    Location,
    Move,
)
from .const import (
    DOMAIN,
    FIRST_RETRY_INTERVAL,
    HISTORY,
    RETRY_INTERVAL,
    STORAGE_VERSION,
    UPDATE_INTERVAL,
)
from .moves import KnownBin, update_bin
from .saved import locations_as_dict, locations_from_dict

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
        # Moves that the event entity has not told yet: place, bin and move.
        self.new_moves: list[tuple[str, Bin, Move]] = []
        self._known: dict[str, KnownBin] = {}
        self._store = move_store(hass, entry.entry_id)
        self._location_store = location_store(hass, entry.entry_id)
        # Platforms can be set up before the first answer.
        self.data = {}

    async def async_load_saved(self) -> None:
        """Load what was known before the restart, without asking the portal."""
        self._known = await self._async_load(self._store, _known_from_dict)
        self.data = await self._async_load(self._location_store, locations_from_dict)

    async def _async_load[T](
        self,
        store: Store[dict[str, Any]],
        parse: Callable[[dict[str, Any]], dict[str, T]],
    ) -> dict[str, T]:
        """Load a file. A broken one must not stop the setup: the data is fetched again."""
        try:
            data = await store.async_load()
            return await self.hass.async_add_executor_job(parse, data or {})
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Saved data could not be read: %s", type(err).__name__)
            return {}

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
                retry_after=(
                    RETRY_INTERVAL if self.data else FIRST_RETRY_INTERVAL
                ).total_seconds(),
            ) from err
        return await self._async_find_moves(locations)

    async def _async_find_moves(self, locations: list[Location]) -> dict[str, Location]:
        """Compare the days with the known ones and save the new ones."""
        result = {}
        # A bin missing from one answer keeps its days.
        known = dict(self._known)
        for location in locations:
            bins = []
            for received in location.bins:
                item, found = update_bin(
                    received, self._known.get(received.key), today(), HISTORY
                )
                bins.append(item)
                known[item.key] = KnownBin(tuple(item.upcoming(today())), item.moves)
                self.new_moves.extend((location.id, item, move) for move in found)
            result[location.id] = replace(location, bins=tuple(bins))
        if known != self._known:
            self._known = known
            await self._store.async_save(
                {key: item.as_dict() for key, item in known.items()}
            )
        if result != self.data:
            await self._location_store.async_save(locations_as_dict(result))
        return result


def _known_from_dict(data: dict[str, Any]) -> dict[str, KnownBin]:
    return {key: KnownBin.from_dict(item) for key, item in data.items()}


def move_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Return the file of the known days."""
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")


def location_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Return the file of the last successful answer."""
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.locations")


def today() -> date:
    """Return the current day at home."""
    return dt_util.now().date()
