"""Coordinate BJ's fuel schedule and notify entities at transitions."""

from datetime import datetime, timedelta
import logging

from bjs_gas_price_client import FuelHours, GasPriceClient, GasPriceError

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME, CONF_URL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN

_FIRST_RETRY_SECONDS = 30
_MAX_RETRY_SECONDS = 3600


class FuelHoursCoordinator(DataUpdateCoordinator[FuelHours]):
    """Fetch the schedule daily and update entity states at opening and closing."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            logging.getLogger(__name__),
            config_entry=entry,
            name=f"{DOMAIN} fuel hours",
            update_interval=timedelta(days=1),
            always_update=False,
        )
        self._client = GasPriceClient(async_get_clientsession(hass))
        self._club_id = entry.unique_id
        self._url = entry.data.get(CONF_URL)
        self._club_name = entry.data.get(CONF_NAME)
        self._cancel_transition = None
        self._retry_seconds = _FIRST_RETRY_SECONDS
        entry.async_on_unload(self._async_cancel_transition)

    @property
    def status(self) -> tuple[bool | None, datetime | None, datetime | None]:
        """Return the station's current status and next scheduled changes."""
        if self.data is None:
            return None, None, None
        return self.data.status_at(dt_util.utcnow())

    async def _async_update_data(self) -> FuelHours:
        assert self._club_id is not None
        try:
            hours = await self._client.async_get_fuel_hours(
                self._club_id, url=self._url, name=self._club_name
            )
        except GasPriceError as err:
            retry_seconds = self._retry_seconds
            self._retry_seconds = min(retry_seconds * 2, _MAX_RETRY_SECONDS)
            raise UpdateFailed(str(err), retry_after=retry_seconds) from err

        self._retry_seconds = _FIRST_RETRY_SECONDS
        self._async_schedule_transition(hours)
        return hours

    @callback
    def _async_cancel_transition(self) -> None:
        if self._cancel_transition is not None:
            self._cancel_transition()
            self._cancel_transition = None

    @callback
    def _async_schedule_transition(self, hours: FuelHours) -> None:
        self._async_cancel_transition()
        _, opening, closing = hours.status_at(dt_util.utcnow())
        times = [value for value in (opening, closing) if value is not None]
        if times:
            self._cancel_transition = async_track_point_in_utc_time(
                self.hass, self._async_transition, min(times)
            )

    @callback
    def _async_transition(self, now: datetime) -> None:
        self._cancel_transition = None
        self._async_schedule_transition(self.data)
        self.async_update_listeners()


class FuelHoursEntity(CoordinatorEntity[FuelHoursCoordinator]):
    """A schedule entity on the device shared with the price sensors."""

    _attr_has_entity_name = True

    def __init__(self, entry: ConfigEntry, key: str) -> None:
        super().__init__(entry.runtime_data.hours)
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_device_info = entry.runtime_data.station_device_info

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data is not None