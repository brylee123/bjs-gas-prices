"""Track BJ's gas prices from a station page."""

from pathlib import Path
from urllib.parse import urlsplit

from bjs_gas_price_client import InvalidStationURL, normalize_station_url

from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, FUEL_ENTITY_PICTURE
from .coordinator import BjsConfigEntry, BjsGasPriceCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the bundled logo for all station price entities."""
    icon_path = Path(__file__).with_name("brand") / "icon.png"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(FUEL_ENTITY_PICTURE, str(icon_path), cache_headers=True)]
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: BjsConfigEntry) -> bool:
    """Fetch the first update and set up the station sensors."""
    coordinator = BjsGasPriceCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, _PLATFORMS)
    entry.async_create_background_task(
        hass, coordinator.hours.async_refresh(), "BJ's fuel hours first refresh"
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BjsConfigEntry) -> bool:
    """Unload the sensors for a station."""
    return await hass.config_entries.async_unload_platforms(entry, _PLATFORMS)

async def async_migrate_entry(hass: HomeAssistant, entry: BjsConfigEntry) -> bool:
    """Move existing preview entries to the official BJ's endpoint."""
    if entry.version != 1 or not entry.unique_id:
        return False
    club_id = entry.unique_id
    slug = urlsplit(entry.data[CONF_URL]).path.rstrip("/").rsplit("/", 1)[-1]
    try:
        url = normalize_station_url(f"https://www.bjs.com/cl/{slug}/{club_id}/")
    except InvalidStationURL:
        return False
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_URL: url}, version=2
    )
    return True
