"""Numeric price sensors for the three fuel grades."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import FUEL_ENTITY_PICTURE, FUEL_GRADES, FUEL_PRICE_UNIT, Fuel
from .coordinator import BjsConfigEntry, BjsGasPriceCoordinator
from .hours import FuelHoursEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BjsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one sensor for each fuel grade."""
    async_add_entities(
        FuelPriceSensor(entry.runtime_data, fuel)
        for fuel in FUEL_GRADES
    )
    async_add_entities(
        [FuelTimeSensor(entry, "next_opening", 1), FuelTimeSensor(entry, "next_closing", 2)]
    )


class FuelPriceSensor(CoordinatorEntity[BjsGasPriceCoordinator], SensorEntity):
    """Show a station's published price for one grade."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = FUEL_PRICE_UNIT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 3
    _attr_icon = "mdi:gas-station"
    _attr_entity_picture = FUEL_ENTITY_PICTURE

    def __init__(
        self, coordinator: BjsGasPriceCoordinator, fuel: Fuel
    ) -> None:
        super().__init__(coordinator)
        station = coordinator.data
        self._fuel = fuel
        self._attr_translation_key = fuel
        self._attr_unique_id = f"{station.club_id}_{fuel}"
        self._attr_device_info = coordinator.station_device_info

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def native_value(self) -> Decimal | None:
        return getattr(self.coordinator.data, self._fuel)

class FuelTimeSensor(FuelHoursEntity, SensorEntity):
    """Report the next opening or closing from the published schedule."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, entry: BjsConfigEntry, key: str, status_index: Literal[1, 2]) -> None:
        super().__init__(entry, key)
        self._status_index = status_index

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.status[self._status_index]
