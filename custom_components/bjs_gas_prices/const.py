"""Constants for BJ's Gas Prices."""

from datetime import timedelta
from typing import Literal

DOMAIN = "bjs_gas_prices"
UPDATE_INTERVAL = timedelta(hours=1)

CONF_CLUB = "club"
CONF_STATE = "state"

type Fuel = Literal["regular", "premium", "diesel"]
FUEL_GRADES: tuple[Fuel, ...] = ("regular", "premium", "diesel")
FUEL_PRICE_UNIT = "USD/gallon"
FUEL_ENTITY_PICTURE = f"/api/{DOMAIN}/brand/icon.png"
