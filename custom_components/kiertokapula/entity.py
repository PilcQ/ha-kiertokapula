"""Base entities for the Kiertokapula integration."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import Bin, Location
from .const import ATTRIBUTION, DOMAIN, PORTAL_URL, WASTE_ICONS, WASTE_NAMES
from .coordinator import KiertokapulaCoordinator, today


def bin_name(hass: HomeAssistant, item: Bin) -> str:
    """Return a short name, such as Sekajäte 240 l."""
    language = (hass.config.language or "")[:2]
    names = WASTE_NAMES.get(language, WASTE_NAMES["en"])
    if (name := names.get(item.waste_type)) is None:
        # The product name is the best there is, and it often contains the size.
        return item.product.capitalize() or item.size
    return f"{name} {item.size}".strip()


class KiertokapulaEntity(CoordinatorEntity[KiertokapulaCoordinator]):
    """Common entity for one place."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(
        self, coordinator: KiertokapulaCoordinator, location_id: str, key: str
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._location_id = location_id
        self._attr_unique_id = f"{entry.entry_id}_{location_id}_{key}"
        self._attr_translation_key = key
        # The street is needed only to tell several places apart.
        street = coordinator.data[location_id].street
        several = len(coordinator.data) > 1
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{location_id}")},
            entry_type=DeviceEntryType.SERVICE,
            manufacturer="Kiertokapula Oy",
            name=f"Kiertokapula {street or location_id}" if several else "Kiertokapula",
            configuration_url=PORTAL_URL,
        )

    @property
    def location(self) -> Location | None:
        """Return the place, or None if it has left the account."""
        return self.coordinator.data.get(self._location_id)

    @property
    def bins(self) -> tuple[Bin, ...]:
        """Return the bins of the place."""
        return self.location.bins if self.location else ()

    @property
    def available(self) -> bool:
        """Stay available through an outage while the fetched dates still hold."""
        if self.location is None:
            return False
        return super().available or any(b.upcoming(today()) for b in self.bins)


class KiertokapulaBinEntity(KiertokapulaEntity):
    """Common entity for one bin."""

    def __init__(
        self,
        coordinator: KiertokapulaCoordinator,
        location_id: str,
        item: Bin,
        key: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, location_id, key)
        self._bin_key = item.key
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{item.key}_{key}"
        self._attr_translation_placeholders = {"bin": bin_name(coordinator.hass, item)}
        self._attr_icon = WASTE_ICONS[item.waste_type]

    @property
    def bin(self) -> Bin | None:
        """Return the bin, or None if its contract has ended."""
        return next((b for b in self.bins if b.key == self._bin_key), None)

    @property
    def available(self) -> bool:
        """Return false when the contract has ended."""
        return super().available and self.bin is not None
