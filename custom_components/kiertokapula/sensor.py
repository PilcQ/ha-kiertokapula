"""Emptying sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import CURRENCY_EURO, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Bin
from .coordinator import KiertokapulaConfigEntry, KiertokapulaCoordinator, today
from .entity import KiertokapulaBinEntity, KiertokapulaEntity, bin_name

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class BinSensorDescription(SensorEntityDescription):
    """Describes a sensor of one bin."""

    value: Callable[[Bin, date], date | float | None]


BIN_SENSORS = (
    BinSensorDescription(
        key="bin_next",
        device_class=SensorDeviceClass.DATE,
        value=lambda item, day: next(iter(item.upcoming(day)), None),
    ),
    BinSensorDescription(
        key="bin_previous",
        device_class=SensorDeviceClass.DATE,
        value=lambda item, day: next(reversed(item.past(day)), None),
    ),
    BinSensorDescription(
        key="bin_price",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement=CURRENCY_EURO,
        suggested_display_precision=2,
        entity_registry_enabled_default=False,
        value=lambda item, day: item.details.price,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KiertokapulaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors, and later those of new bins."""
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        entities: list[SensorEntity] = []
        for location in coordinator.data.values():
            if location.id not in known:
                known.add(location.id)
                entities.append(NextEmptyingSensor(coordinator, location.id))
                entities.append(DaysUntilSensor(coordinator, location.id))
            for item in location.bins:
                if (key := f"{location.id} {item.key}") not in known:
                    known.add(key)
                    entities.extend(
                        BinSensor(coordinator, location.id, item, description)
                        for description in BIN_SENSORS
                    )
        if entities:
            async_add_entities(entities)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


def _next_day(bins: tuple[Bin, ...], day: date) -> date | None:
    return min((d for item in bins for d in item.upcoming(day)), default=None)


def _iso(days: list[date] | tuple[date, ...]) -> list[str]:
    return [day.isoformat() for day in days]


def bin_attributes(hass: HomeAssistant, item: Bin, day: date) -> dict[str, Any]:
    """Return what the dashboard card and templates need of a bin."""
    interval = item.interval(day)
    past = item.past(day)
    return {
        "name": bin_name(hass, item),
        "product": item.product,
        "waste_type": item.waste_type,
        "size": item.size,
        "amount": item.amount,
        "dates": _iso(item.upcoming(day)),
        "previous_date": past[-1].isoformat() if past else None,
        "past_dates": _iso(past),
        "missed_dates": _iso(item.details.missed),
        "moved_dates": [
            {"from": move.old.isoformat(), "to": move.new.isoformat()}
            for move in item.moved(day)
        ],
        "interval_weeks": interval.weeks if interval else None,
        "times_per_week": interval.times_per_week if interval else None,
        "paused": item.is_paused(day),
        "paused_from": item.paused_from.isoformat() if item.paused_from else None,
        "paused_to": item.paused_to.isoformat() if item.paused_to else None,
        "price": item.details.price,
    }


class NextEmptyingSensor(KiertokapulaEntity, SensorEntity):
    """The day on which some bin is emptied next."""

    _attr_device_class = SensorDeviceClass.DATE
    _attr_icon = "mdi:truck"
    _unrecorded_attributes = frozenset({"bins"})

    def __init__(self, coordinator: KiertokapulaCoordinator, location_id: str) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, location_id, "next_emptying")

    @property
    def native_value(self) -> date | None:
        """Return the date."""
        return _next_day(self.bins, today())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the bins emptied then, and all bins."""
        day = today()
        following = self.native_value
        return {
            "next_bins": [
                bin_name(self.hass, item)
                for item in self.bins
                if following is not None and following in item.dates
            ],
            "bins": [bin_attributes(self.hass, item, day) for item in self.bins],
        }


class DaysUntilSensor(KiertokapulaEntity, SensorEntity):
    """The number of days until the next emptying."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.DAYS
    _attr_suggested_display_precision = 0
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator: KiertokapulaCoordinator, location_id: str) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, location_id, "days_until")

    @property
    def native_value(self) -> int | None:
        """Return the number of days, 0 = today."""
        following = _next_day(self.bins, today())
        return (following - today()).days if following else None


class BinSensor(KiertokapulaBinEntity, SensorEntity):
    """A sensor of one bin."""

    entity_description: BinSensorDescription

    def __init__(
        self,
        coordinator: KiertokapulaCoordinator,
        location_id: str,
        item: Bin,
        description: BinSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, location_id, item, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> date | float | None:
        """Return the value."""
        item = self.bin
        return self.entity_description.value(item, today()) if item else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the details with the next date only."""
        item = self.bin
        if item is None or self.entity_description.key != "bin_next":
            return None
        attributes = bin_attributes(self.hass, item, today())
        for name in ("name", "past_dates", "previous_date", "price"):
            del attributes[name]
        return attributes
