"""Show whether BJ's fuel station is scheduled to be open."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import BjsConfigEntry
from .hours import FuelHoursEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BjsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([FuelStationOpenSensor(entry, "station_open")])


class FuelStationOpenSensor(FuelHoursEntity, BinarySensorEntity):
    """Report the open state from the station's published weekly hours."""

    _attr_device_class = BinarySensorDeviceClass.OPENING

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.status[0]