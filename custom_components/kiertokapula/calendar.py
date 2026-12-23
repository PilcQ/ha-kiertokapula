"""Emptying calendar."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import Bin
from .coordinator import KiertokapulaConfigEntry, KiertokapulaCoordinator, today
from .entity import KiertokapulaEntity, bin_name

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KiertokapulaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the calendars."""
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        new = [key for key in coordinator.data if key not in known]
        known.update(new)
        if new:
            async_add_entities(EmptyingCalendar(coordinator, key) for key in new)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class EmptyingCalendar(KiertokapulaEntity, CalendarEntity):
    """An all-day event for each emptying of each bin."""

    _attr_icon = "mdi:calendar-refresh"

    def __init__(self, coordinator: KiertokapulaCoordinator, location_id: str) -> None:
        """Initialize the calendar."""
        super().__init__(coordinator, location_id, "emptyings")

    def _event(self, day: date, item: Bin) -> CalendarEvent:
        return CalendarEvent(
            start=day,
            end=day + timedelta(days=1),
            summary=bin_name(self.hass, item),
            description=item.product,
            uid=f"{item.key}_{day.isoformat()}",
        )

    @property
    def event(self) -> CalendarEvent | None:
        """Return today's or the next emptying."""
        coming = [(d, i) for i, b in enumerate(self.bins) for d in b.upcoming(today())]
        if not coming:
            return None
        day, index = min(coming)
        return self._event(day, self.bins[index])

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return the past and coming emptyings within a range."""
        events = [
            (day, index)
            for index, item in enumerate(self.bins)
            for day in {*item.past(today()), *item.upcoming(today())}
            if dt_util.start_of_local_day(day) < end_date
            and dt_util.start_of_local_day(day + timedelta(days=1)) > start_date
        ]
        return [self._event(day, self.bins[index]) for day, index in sorted(events)]
