"""Constants for the Kiertokapula integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "kiertokapula"

PORTAL_URL: Final = "https://asiakasnetti.kiertokapula.fi"
API_URL: Final = f"{PORTAL_URL}/api/customers"
# Identifies Kiertokapula in the shared customer portal. It is public, not a secret.
TENANT_ID: Final = "493c3a57-70d8-4515-aa94-05dd1185b986"
API_TIMEOUT: Final = 30

# Emptying dates change rarely.
UPDATE_INTERVAL: Final = timedelta(hours=12)
RETRY_INTERVAL: Final = timedelta(hours=1)
# While there is nothing to show yet.
FIRST_RETRY_INTERVAL: Final = timedelta(minutes=5)

# How much of the past is kept for the calendar and the card.
HISTORY: Final = timedelta(days=366)

STORAGE_VERSION: Final = 1

ATTRIBUTION: Final = "Tiedot: Kiertokapula Oy (asiakasnetti.kiertokapula.fi)"

CARD_FILE: Final = "kiertokapula-card.js"
CARD_URL: Final = f"/{DOMAIN}/{CARD_FILE}"

# Waste type: words that tell it in a Finnish product name, in the order of checking.
WASTE_TYPES: Final[dict[str, tuple[str, ...]]] = {
    "multi": ("monilokero",),
    "mixed": ("sekajäte", "polttokelpoinen", "kuivajäte"),
    "bio": ("biojäte", "bio"),
    "cardboard": ("kartonki", "pahvi"),
    "plastic": ("muovi",),
    "glass": ("lasi",),
    "metal": ("metalli",),
    "paper": ("paperi",),
    "energy": ("energiajäte",),
    "garden": ("puutarha", "risu"),
    "sludge": ("liete", "saostus", "umpisäiliö", "umpikaivo"),
}

WASTE_ICONS: Final[dict[str, str]] = {
    "multi": "mdi:view-grid",
    "bio": "mdi:food-apple",
    "cardboard": "mdi:package-variant",
    "plastic": "mdi:bottle-soda-classic",
    "glass": "mdi:glass-fragile",
    "metal": "mdi:screw-machine-flat-top",
    "paper": "mdi:newspaper-variant",
    "energy": "mdi:fire",
    "garden": "mdi:leaf",
    "sludge": "mdi:water-pump",
    "mixed": "mdi:trash-can",
    "other": "mdi:trash-can-outline",
}

WASTE_NAMES: Final[dict[str, dict[str, str]]] = {
    "fi": {
        "multi": "Monilokeroastia",
        "bio": "Biojäte",
        "cardboard": "Kartonki",
        "plastic": "Muovipakkaukset",
        "glass": "Lasi",
        "metal": "Metalli",
        "paper": "Paperi",
        "energy": "Energiajäte",
        "garden": "Puutarhajäte",
        "sludge": "Liete",
        "mixed": "Sekajäte",
    },
    "en": {
        "multi": "Multi-compartment bin",
        "bio": "Bio waste",
        "cardboard": "Cardboard",
        "plastic": "Plastic packaging",
        "glass": "Glass",
        "metal": "Metal",
        "paper": "Paper",
        "energy": "Energy waste",
        "garden": "Garden waste",
        "sludge": "Sludge",
        "mixed": "Mixed waste",
    },
}
