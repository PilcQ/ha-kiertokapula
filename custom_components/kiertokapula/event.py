"""Event for emptying days that Kiertokapula has moved."""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.start import async_at_started

from .coordinator import KiertokapulaConfigEntry, KiertokapulaCoordinator
from .entity import KiertokapulaEntity, bin_name

PARALLEL_UPDATES = 0

EVENT_MOVED = "moved"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KiertokapulaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the events."""
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        new = [key for key in coordinator.data if key not in known]
        known.update(new)
        if new:
            async_add_entities(EmptyingMovedEvent(coordinator, key) for key in new)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class EmptyingMovedEvent(KiertokapulaEntity, EventEntity):
    """Tells the old and the new day of all emptyings moved in one update."""

    _attr_icon = "mdi:calendar-arrow-right"
    _attr_event_types = [EVENT_MOVED]

    def __init__(self, coordinator: KiertokapulaCoordinator, location_id: str) -> None:
        """Initialize the event."""
        super().__init__(coordinator, location_id, "emptying_moved")
        self._started = False

    async def async_added_to_hass(self) -> None:
        """Wait for the start: before it no automation hears the event."""
        await super().async_added_to_hass()

        @callback
        def _on_started(hass: HomeAssistant) -> None:
            self._started = True
            if self._take_moves():
                self.async_write_ha_state()

        self.async_on_remove(async_at_started(self.hass, _on_started))

    @callback
    def _handle_coordinator_update(self) -> None:
        """Fire the event for new moves."""
        if self._started:
            self._take_moves()
        super()._handle_coordinator_update()

    def _take_moves(self) -> bool:
        """Set the event from the moves of this place. Return false without them."""
        waiting = self.coordinator.new_moves
        mine = [item for item in waiting if item[0] == self._location_id]
        if not mine:
            return False
        self.coordinator.new_moves = [item for item in waiting if item not in mine]
        moves: list[dict[str, Any]] = [
            {
                "name": bin_name(self.hass, item),
                "waste_type": item.waste_type,
                "from": move.old.isoformat(),
                "to": move.new.isoformat(),
            }
            for _, item, move in sorted(mine, key=lambda row: row[2].new)
        ]
        self._trigger_event(EVENT_MOVED, {"moves": moves})
        return True
