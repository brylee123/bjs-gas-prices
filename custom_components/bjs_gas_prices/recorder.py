"""Keep existing fuel price statistics when the display unit changes."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, FUEL_GRADES, FUEL_PRICE_UNIT


@callback
def async_custom_equivalent_units(
    hass: HomeAssistant,
) -> dict[str, dict[str | None, str]]:
    """Treat the old and current units as the same price per US gallon."""
    registry = er.async_get(hass)
    return {
        entity_id: {"USD/gal": FUEL_PRICE_UNIT}
        for entry in hass.config_entries.async_entries(DOMAIN)
        for grade in FUEL_GRADES
        if (entity_id := registry.async_get_entity_id(
            Platform.SENSOR, DOMAIN, f"{entry.unique_id}_{grade}"
        )) is not None
    }
