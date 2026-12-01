"""Set up a station from BJ's directory or a club URL."""

from bjs_gas_price_client import (
    Club,
    ClubState,
    GasPriceClient,
    GasPriceError,
    InvalidStationURL,
    StationConnectionError,
    StationDataError,
    normalize_station_url,
)
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_NAME, CONF_URL
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import CONF_CLUB, CONF_STATE, DOMAIN

_URL_SCHEMA = vol.Schema(
    {vol.Required(CONF_URL): TextSelector(TextSelectorConfig(type=TextSelectorType.URL))}
)


def _dropdown(options: list[SelectOptionDict]) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
    )


class BjsGasPricesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Validate a station before creating its config entry."""

    VERSION = 2

    def __init__(self) -> None:
        self._states: dict[str, ClubState] = {}
        self._state: ClubState | None = None
        self._fuel_clubs: tuple[Club, ...] = ()
        self._all_clubs_checked = False

    async def async_step_user(
        self, user_input: dict[str, str] | None = None
    ) -> ConfigFlowResult:
        return self.async_show_menu(step_id="user", menu_options=["browse", "url"])

    async def async_step_browse(
        self, user_input: dict[str, str] | None = None
    ) -> ConfigFlowResult:
        if not self._states:
            try:
                client = GasPriceClient(async_get_clientsession(self.hass))
                directory = await client.async_get_club_directory()
            except GasPriceError:
                return await self.async_step_directory_unavailable()
            self._states = {state.code: state for state in directory}

        if user_input is not None:
            self._state = self._states[user_input[CONF_STATE]]
            client = GasPriceClient(async_get_clientsession(self.hass))
            self._fuel_clubs, self._all_clubs_checked = await client.async_filter_fuel_clubs(
                self._state.clubs
            )
            if not self._fuel_clubs:
                if not self._all_clubs_checked:
                    return await self.async_step_directory_unavailable()
                return await self.async_step_no_fuel_clubs()
            return await self.async_step_club()

        options = [
            SelectOptionDict(value=state.code, label=state.name)
            for state in sorted(self._states.values(), key=lambda state: state.name)
        ]
        return self.async_show_form(
            step_id="browse",
            data_schema=vol.Schema({vol.Required(CONF_STATE): _dropdown(options)}),
        )

    async def async_step_directory_unavailable(self) -> ConfigFlowResult:
        """Offer a retry or URL entry when the locator cannot be loaded."""
        return self.async_show_menu(
            step_id="directory_unavailable", menu_options=["browse", "url"]
        )

    async def async_step_no_fuel_clubs(self) -> ConfigFlowResult:
        """Offer another state or URL when a state has no listed fuel prices."""
        return self.async_show_menu(
            step_id="no_fuel_clubs", menu_options=["browse", "url"]
        )

    async def async_step_club(
        self, user_input: dict[str, str] | None = None
    ) -> ConfigFlowResult:
        state = self._state
        assert state is not None
        clubs = {club.number: club for club in self._fuel_clubs}
        errors = {}
        if user_input is not None:
            club = clubs[user_input[CONF_CLUB]]
            result, errors = await self._async_validate(
                {CONF_CLUB: club.number, CONF_NAME: club.name}, CONF_CLUB
            )
            if result is not None:
                return result

        options = [
            SelectOptionDict(value=club.number, label=f"{club.name} (#{int(club.number):04d})")
            for club in sorted(clubs.values(), key=lambda club: club.name.casefold())
        ]
        return self.async_show_form(
            step_id="club" if self._all_clubs_checked else "club_partial",
            data_schema=vol.Schema({vol.Required(CONF_CLUB): _dropdown(options)}),
            description_placeholders={"state": state.name},
            errors=errors,
        )

    async def async_step_club_partial(
        self, user_input: dict[str, str] | None = None
    ) -> ConfigFlowResult:
        """Accept a club selection from a partial lookup."""
        return await self.async_step_club(user_input)

    async def async_step_url(
        self, user_input: dict[str, str] | None = None
    ) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            result, errors = await self._async_validate(user_input, CONF_URL)
            if result is not None:
                return result
        return self.async_show_form(
            step_id="url",
            data_schema=self.add_suggested_values_to_schema(_URL_SCHEMA, user_input),
            description_placeholders={"example_url": "https://www.bjs.com/cl/east-rutherford/0008/"},
            errors=errors,
        )

    async def _async_validate(
        self, data: dict[str, str], field: str
    ) -> tuple[ConfigFlowResult | None, dict[str, str]]:
        client = GasPriceClient(async_get_clientsession(self.hass))
        try:
            if CONF_URL in data:
                url = normalize_station_url(data[CONF_URL])
                station = await client.async_get_station(url)
                data = {CONF_URL: url}
            else:
                station = await client.async_get_club_prices(data[CONF_CLUB], data[CONF_NAME])
        except InvalidStationURL:
            return None, {field: "invalid_url"}
        except StationDataError:
            return None, {field: "no_prices"}
        except StationConnectionError:
            return None, {"base": "cannot_connect"}

        await self.async_set_unique_id(station.club_id)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=station.name, data=data), {}