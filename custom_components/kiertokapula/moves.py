"""Find the emptying days that Kiertokapula has moved.

The portal does not tell about moves, so the dates are compared with the ones of
the previous update.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Any

from .api import Bin, Move

# For a bin whose emptying interval is not known.
DEFAULT_LIMIT = 3


@dataclass(slots=True, frozen=True)
class KnownBin:
    """What was known of a bin after an update."""

    dates: tuple[date, ...]
    moves: tuple[Move, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        """Return the data in the form that is saved."""
        return {
            "dates": [day.isoformat() for day in self.dates],
            "moves": [[m.old.isoformat(), m.new.isoformat()] for m in self.moves],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> KnownBin:
        """Return the saved data."""
        return cls(
            tuple(date.fromisoformat(day) for day in data["dates"]),
            tuple(
                Move(date.fromisoformat(old), date.fromisoformat(new))
                for old, new in data["moves"]
            ),
        )


def move_limit(item: Bin, day: date) -> int:
    """Return how many days an emptying can move and still be the same emptying.

    It is half of the emptying interval: beyond that another emptying is nearer.
    """
    if (interval := item.interval(day)) is None:
        return DEFAULT_LIMIT
    return max(1, interval.weeks * 7 // max(1, interval.times_per_week) // 2)


def apply_moves(
    dates: Iterable[date], moves: Iterable[Move], following: date | None, today: date
) -> tuple[date, ...]:
    """Return the dates without the old days of moved emptyings.

    The portal may leave the old day among the planned ones, and it must not
    come back from there.
    """
    days = set(dates)
    for move in moves:
        if move.old != following and (move.old <= today or move.new == following):
            days.discard(move.old)
            if move.new <= today:
                days.add(move.new)
    return tuple(sorted(days))


def find_moves(
    old: Iterable[date], new: Iterable[date], item: Bin, today: date
) -> list[Move]:
    """Pair each day that has disappeared with the nearest new day."""
    old_days = {day for day in old if day >= today}
    new_days = {day for day in new if day >= today}
    removed = old_days - new_days
    added = new_days - old_days
    if (following := item.next_emptying) is not None and following in added:
        # The list of contracts is ahead: the old day may still be planned.
        stale = [
            day
            for day in old_days
            if (day == today or following not in item.details.planned)
            and abs((following - day).days) <= move_limit(item, day)
        ]
        if stale and not removed.intersection(stale):
            removed.add(min(stale, key=lambda day: abs((following - day).days)))
    moves = []
    for day in sorted(removed):
        limit = move_limit(item, day)
        near = [other for other in added if abs((other - day).days) <= limit]
        if near:
            nearest = min(near, key=lambda other: (abs((other - day).days), other))
            added.remove(nearest)
            moves.append(Move(day, nearest))
    return moves


def merge_moves(
    known: Iterable[Move], found: Iterable[Move], oldest: date
) -> tuple[Move, ...]:
    """Add the found moves to the known ones, from the original day to the newest."""
    moves = {move.new: move for move in known if move.new >= oldest}
    # Take all old ones out first: a day may be both left and taken into use.
    originals = [(moves.pop(move.old, move).old, move.new) for move in found]
    for original, new in originals:
        if original != new:  # Otherwise the emptying is back on its original day.
            moves[new] = Move(original, new)
    return tuple(sorted(moves.values(), key=lambda move: move.new))


def update_bin(
    item: Bin, known: KnownBin | None, today: date, history: timedelta
) -> tuple[Bin, list[Move]]:
    """Return the bin with its moves, and the moves found now."""
    if known is None:
        return item, []
    following = item.next_emptying
    dates = item.dates
    if not item.details.planned and following is not None:
        # Only the next day was received: the later days still hold.
        dates = (*dates, *(day for day in known.dates if day > following))
    dates = apply_moves(dates, known.moves, following, today)
    # Pausing the emptyings changes the days too, but it is the customer's choice.
    found = [] if item.is_paused(today) else find_moves(known.dates, dates, item, today)
    moves = merge_moves(known.moves, found, today - history)
    dates = apply_moves(dates, moves, following, today)
    return replace(item, dates=dates, moves=moves), found
