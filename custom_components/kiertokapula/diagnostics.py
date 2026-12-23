"""Diagnostics for the Kiertokapula integration."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import KiertokapulaConfigEntry, today


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: KiertokapulaConfigEntry
) -> dict[str, Any]:
    """Return diagnostics without the account, customer numbers and addresses."""
    coordinator = entry.runtime_data
    error = coordinator.last_exception
    day = today()
    return {
        "last_update_success": coordinator.last_update_success,
        "last_exception": type(error).__name__ if error else None,
        "locations": [
            [
                {
                    "product": item.product,
                    "waste_type": item.waste_type,
                    "size": item.size,
                    "next_emptying": (
                        item.next_emptying.isoformat() if item.next_emptying else None
                    ),
                    "upcoming": len(item.upcoming(day)),
                    "planned": len(item.details.planned),
                    "past": len(item.past(day)),
                    "emptied": len(item.details.emptied),
                    "missed": len(item.details.missed),
                    "moved": len(item.moves),
                    "has_price": item.details.price is not None,
                    "paused": item.is_paused(day),
                }
                for item in location.bins
            ]
            for location in (coordinator.data or {}).values()
        ],
    }
