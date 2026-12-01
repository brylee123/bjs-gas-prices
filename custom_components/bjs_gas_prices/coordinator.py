"""Coordinate a single station refresh for all fuel sensors."""

from __future__ import annotations

import logging

from bjs_gas_price_client import GasPriceClient, GasPriceError, StationPrices

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_CLUB, DOMAIN, UPDATE_INTERVAL
from .hours import FuelHoursCoordinator

type BjsConfigEntry = ConfigEntry[BjsGasPriceCoordinator]


class BjsGasPriceCoordinator(DataUpdateCoordinator[StationPrices]):
    """Fetch a station's prices once per update interval."""

    def __init__(self, hass: HomeAssistant, entry: BjsConfigEntry) -> None:
        super().__init__(
            hass,
            logging.getLogger(__name__),
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
            always_update=False,
        )
        self._data = entry.data
        self._club_id = entry.unique_id
        self._client = GasPriceClient(async_get_clientsession(hass))
        self.hours = FuelHoursCoordinator(hass, entry)

    @property
    def station_device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self.data.club_id)},
            name=self.data.name,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=self._data.get(CONF_URL)
            or "https://www.bjs.com/clubLocatorDetail/",
        )

    async def _async_update_data(self) -> StationPrices:
        """Refresh all prices and reject a station identity change."""
        try:
            if CONF_URL in self._data:
                station = await self._client.async_get_station(self._data[CONF_URL])
            else:
                station = await self._client.async_get_club_prices(
                    self._data[CONF_CLUB], self._data[CONF_NAME]
                )
        except GasPriceError as err:
            raise UpdateFailed(str(err)) from err
        if station.club_id != self._club_id:
            raise UpdateFailed("The station club number has changed")
        return station
