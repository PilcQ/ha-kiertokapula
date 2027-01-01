"""The last successful answer in the form that is saved on the disk."""

from __future__ import annotations

from dataclasses import asdict
from datetime import date
from typing import Any

from .api import Bin, Details, Interval, Location, Move


def _plain(value: Any) -> Any:
    """Return the value with lists and texts in place of tuples and dates."""
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def locations_as_dict(locations: dict[str, Location]) -> dict[str, Any]:
    """Return the places in the form that is saved."""
    return {key: _plain(asdict(location)) for key, location in locations.items()}


def locations_from_dict(data: dict[str, Any]) -> dict[str, Location]:
    """Return the saved places."""
    return {
        key: Location(item["id"], item["street"], tuple(map(_bin, item["bins"])))
        for key, item in data.items()
    }


def _day(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _days(values: list[str]) -> tuple[date, ...]:
    return tuple(date.fromisoformat(value) for value in values)


def _bin(data: dict[str, Any]) -> Bin:
    details = data["details"]
    return Bin(
        **{
            **data,
            "next_emptying": _day(data["next_emptying"]),
            "paused_from": _day(data["paused_from"]),
            "paused_to": _day(data["paused_to"]),
            "intervals": tuple(Interval(**item) for item in data["intervals"]),
            "details": Details(
                planned=_days(details["planned"]),
                emptied=_days(details["emptied"]),
                missed=_days(details["missed"]),
                price=details["price"],
            ),
            "dates": _days(data["dates"]),
            "moves": tuple(
                Move(date.fromisoformat(move["old"]), date.fromisoformat(move["new"]))
                for move in data["moves"]
            ),
        }
    )
