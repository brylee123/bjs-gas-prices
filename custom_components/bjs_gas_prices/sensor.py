"""Numeric price sensors for the three fuel grades."""

from decimal import Decimal
from typing import Literal

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import BjsConfigEntry, BjsGasPriceCoordinator

type Fuel = Literal["regular", "premium", "diesel"]
_FUELS: tuple[Fuel, ...] = ("regular", "premium", "diesel")
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BjsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one sensor for each fuel grade."""
    async_add_entities(
        FuelPriceSensor(entry.runtime_data, entry.data.get(CONF_URL), fuel)
        for fuel in _FUELS
    )


class FuelPriceSensor(CoordinatorEntity[BjsGasPriceCoordinator], SensorEntity):
    """Show a station's published price for one grade."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = "USD/gal"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 3
    _attr_icon = "mdi:gas-station"

    def __init__(
        self, coordinator: BjsGasPriceCoordinator, url: str | None, fuel: Fuel
    ) -> None:
        super().__init__(coordinator)
        station = coordinator.data
        self._fuel = fuel
        self._attr_translation_key = fuel
        self._attr_unique_id = f"{station.club_id}_{fuel}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, station.club_id)},
            name=station.name,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=url or "https://www.bjs.com/clubLocatorDetail/",
        )

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def native_value(self) -> Decimal | None:
        return getattr(self.coordinator.data, self._fuel)
