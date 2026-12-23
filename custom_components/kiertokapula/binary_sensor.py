"""Emptying today and tomorrow binary sensors."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Bin
from .coordinator import KiertokapulaConfigEntry, KiertokapulaCoordinator, today
from .entity import KiertokapulaEntity, bin_name

PARALLEL_UPDATES = 0

# Entity key and the number of days from today.
BINARY_SENSORS = (("emptying_today", 0), ("emptying_tomorrow", 1))


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KiertokapulaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        new = [key for key in coordinator.data if key not in known]
        known.update(new)
        if new:
            async_add_entities(
                EmptyingBinarySensor(coordinator, location_id, key, offset)
                for location_id in new
                for key, offset in BINARY_SENSORS
            )

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class EmptyingBinarySensor(KiertokapulaEntity, BinarySensorEntity):
    """On when a bin is emptied on the day."""

    _attr_icon = "mdi:truck-check"

    def __init__(
        self,
        coordinator: KiertokapulaCoordinator,
        location_id: str,
        key: str,
        offset: int,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, location_id, key)
        self._offset = timedelta(days=offset)

    def _bins_of_day(self) -> list[Bin]:
        day = today() + self._offset
        return [item for item in self.bins if day in item.dates]

    @property
    def is_on(self) -> bool | None:
        """Return true on an emptying day, None when no dates are known."""
        if not any(item.upcoming(today()) for item in self.bins):
            return None
        return bool(self._bins_of_day())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the bins to be emptied."""
        return {"bins": [bin_name(self.hass, item) for item in self._bins_of_day()]}
