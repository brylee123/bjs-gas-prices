"""Test configuration and sensor recovery against Home Assistant Core."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

from aiohttp.test_utils import TestClient, TestServer
from bjs_gas_price_client import (
    Club,
    ClubState,
    FuelHours,
    GasPriceClient,
    StationConnectionError,
    StationPrices,
)
from homeassistant import loader
from homeassistant.bootstrap import async_from_config_dict
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    ATTR_ENTITY_PICTURE,
    ATTR_UNIT_OF_MEASUREMENT,
    CONF_NAME,
    CONF_URL,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry
from homeassistant.helpers.event import async_track_state_change_event

from custom_components.bjs_gas_prices.const import CONF_CLUB, CONF_STATE, DOMAIN
from custom_components.bjs_gas_prices.recorder import async_custom_equivalent_units

CLUB_URL = "https://www.bjs.com/cl/east-rutherford/0008/"
CLUB = Club("8", "East Rutherford")
CLUB_WITHOUT_FUEL = Club("99", "Club without fuel")
STATION = StationPrices(
    CLUB.number, "BJ's East Rutherford", Decimal("3.459"), Decimal("4.299"), Decimal("5.379")
)
SCHEDULE = FuelHours(
    ZoneInfo("America/New_York"),
    tuple((day, time(6, 30), time(22)) for day in range(7)),
)


class TestBjsGasPrices(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        config_dir = Path(self.enterContext(TemporaryDirectory()))
        components = Path(__file__).resolve().parents[1] / "custom_components"
        (config_dir / "custom_components").symlink_to(components, target_is_directory=True)

        self.hass = HomeAssistant(str(config_dir))
        self.hass.config.skip_pip = True
        loader.async_setup(self.hass)
        # BJ's requests are mocked, so the test instance can use aiohttp's default resolver.
        self.enterContext(
            patch(
                "homeassistant.helpers.aiohttp_client._async_get_or_create_resolver",
                return_value=None,
            )
        )
        with patch.multiple(
            "homeassistant.bootstrap",
            DEFAULT_INTEGRATIONS={"sensor", "binary_sensor"},
            STAGE_1_INTEGRATIONS=set(),
        ):
            self.assertIs(await async_from_config_dict({}, self.hass), self.hass)
        self.addAsyncCleanup(self.hass.async_stop)
        await self.hass.async_start()
        self.flow = self.hass.config_entries.flow
        self.get_station = self.enterContext(
            patch.object(GasPriceClient, "async_get_station", return_value=STATION)
        )
        self.get_hours = self.enterContext(
            patch.object(GasPriceClient, "async_get_fuel_hours", return_value=SCHEDULE)
        )

    async def start_flow(self, method):
        result = await self.flow.async_init(DOMAIN, context={"source": "user"})
        self.assertEqual(result["menu_options"], ["browse", "url"])
        return await self.flow.async_configure(result["flow_id"], {"next_step_id": method})

    def entity_id(self, platform, key, club_number=CLUB.number):
        entity_id = entity_registry.async_get(self.hass).async_get_entity_id(
            platform, DOMAIN, f"{club_number}_{key}"
        )
        self.assertIsNotNone(entity_id)
        return entity_id

    async def test_setup_by_url(self):
        form = await self.start_flow("url")
        self.assertEqual(form["step_id"], "url")
        result = await self.flow.async_configure(
            form["flow_id"], {CONF_URL: "https://example.org/cl/east-rutherford/0008/"}
        )
        self.assertEqual(result["errors"], {CONF_URL: "invalid_url"})
        self.get_station.assert_not_called()

        station = replace(STATION, club_id="265", name="BJ's Fort Worth")
        self.get_station.return_value = station
        expected_url = "https://www.bjs.com/cl/fort%20worth/0265/"
        result = await self.flow.async_configure(
            form["flow_id"], {CONF_URL: "https://bjs.com/cl/fort%20worth/265?source=locator"}
        )
        self.assertEqual(result["type"], FlowResultType.CREATE_ENTRY)
        entry = result["result"]
        self.assertEqual(entry.unique_id, station.club_id)
        self.assertEqual(entry.data, {CONF_URL: expected_url})
        self.assertIs(entry.state, ConfigEntryState.LOADED)
        self.get_station.assert_awaited_with(expected_url)
        regular_id = self.entity_id("sensor", "regular", station.club_id)
        self.assertEqual(self.hass.states.get(regular_id).state, "3.459")
        price_ids = [
            self.entity_id("sensor", grade, station.club_id)
            for grade in ("regular", "premium", "diesel")
        ]
        picture_url = "/api/bjs_gas_prices/brand/icon.png"
        for entity_id in price_ids:
            attributes = self.hass.states.get(entity_id).attributes
            self.assertEqual(attributes[ATTR_UNIT_OF_MEASUREMENT], "USD/gallon")
            self.assertEqual(attributes[ATTR_ENTITY_PICTURE], picture_url)

        icon_path = (
            Path(__file__).resolve().parents[1] / "custom_components" / DOMAIN / "brand" / "icon.png"
        )
        icon = await self.hass.async_add_executor_job(icon_path.read_bytes)
        async with TestClient(TestServer(self.hass.http.app)) as client:
            async with client.get(picture_url) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(response.content_type, "image/png")
                self.assertEqual(await response.read(), icon)

        self.assertEqual(
            async_custom_equivalent_units(self.hass),
            {entity_id: {"USD/gal": "USD/gallon"} for entity_id in price_ids},
        )

    async def test_setup_by_state_and_club(self):
        clubs = (CLUB, CLUB_WITHOUT_FUEL)
        with (
            patch.object(
                GasPriceClient,
                "async_get_club_directory",
                return_value=(ClubState("NJ", "New Jersey", clubs),),
            ),
            patch.object(
                GasPriceClient, "async_filter_fuel_clubs", return_value=((CLUB,), True)
            ) as filter_clubs,
            patch.object(
                GasPriceClient, "async_get_club_prices", return_value=STATION
            ) as get_prices,
        ):
            form = await self.start_flow("browse")
            self.assertEqual(form["step_id"], "browse")
            result = await self.flow.async_configure(form["flow_id"], {CONF_STATE: "NJ"})
            self.assertEqual(result["step_id"], "club")
            selector = next(iter(result["data_schema"].schema.values()))
            self.assertEqual(
                selector.config["options"], [{"value": "8", "label": "East Rutherford (#0008)"}]
            )

            result = await self.flow.async_configure(form["flow_id"], {CONF_CLUB: CLUB.number})
            self.assertEqual(result["type"], FlowResultType.CREATE_ENTRY)
            entry = result["result"]
            self.assertEqual(entry.unique_id, CLUB.number)
            self.assertEqual(entry.data, {CONF_CLUB: CLUB.number, CONF_NAME: CLUB.name})
            self.assertIs(entry.state, ConfigEntryState.LOADED)
            filter_clubs.assert_awaited_once_with(clubs)
            get_prices.assert_awaited_with(CLUB.number, CLUB.name)

        url_form = await self.start_flow("url")
        result = await self.flow.async_configure(url_form["flow_id"], {CONF_URL: CLUB_URL})
        self.assertEqual(result["type"], FlowResultType.ABORT)
        self.assertEqual(result["reason"], "already_configured")

    async def test_hours_recover_after_startup_failure(self):
        allow_retry_result = asyncio.Event()

        async def fetch_hours(*args, **kwargs):
            if self.get_hours.await_count == 1:
                raise StationConnectionError("Temporary outage")
            await allow_retry_result.wait()
            return SCHEDULE

        self.get_hours.side_effect = fetch_hours
        self.enterContext(patch(f"custom_components.{DOMAIN}.hours._FIRST_RETRY_SECONDS", 1))
        form = await self.start_flow("url")
        result = await self.flow.async_configure(form["flow_id"], {CONF_URL: CLUB_URL})
        self.assertEqual(result["type"], FlowResultType.CREATE_ENTRY)
        entry = result["result"]
        self.assertIs(entry.state, ConfigEntryState.LOADED)
        await self.hass.async_block_till_done()
        hours = entry.runtime_data.hours
        self.assertFalse(hours.last_update_success)
        self.assertEqual(hours.last_exception.retry_after, 1)

        open_id = self.entity_id("binary_sensor", "station_open")
        opening_id = self.entity_id("sensor", "next_opening")
        closing_id = self.entity_id("sensor", "next_closing")
        regular_id = self.entity_id("sensor", "regular")
        for entity_id in (open_id, opening_id, closing_id):
            self.assertEqual(self.hass.states.get(entity_id).state, STATE_UNAVAILABLE)
        self.assertEqual(self.hass.states.get(regular_id).state, "3.459")

        recovered = asyncio.Event()

        @callback
        def on_open_state_changed(event):
            recovered.set()

        unsubscribe = async_track_state_change_event(self.hass, open_id, on_open_state_changed)
        before_retry = datetime.now(UTC)
        try:
            allow_retry_result.set()
            await asyncio.wait_for(recovered.wait(), timeout=10)
        finally:
            unsubscribe()
        await self.hass.async_block_till_done()

        self.assertEqual(self.get_hours.await_count, 2)
        self.get_hours.assert_awaited_with(CLUB.number, url=CLUB_URL, name=None)
        self.assertTrue(hours.last_update_success)
        self.assertIs(hours.data, SCHEDULE)
        self.assertIs(entry.state, ConfigEntryState.LOADED)
        self.assertEqual(self.hass.states.get(regular_id).state, "3.459")
        self.assertIn(self.hass.states.get(open_id).state, (STATE_ON, STATE_OFF))
        for entity_id in (opening_id, closing_id):
            next_transition = datetime.fromisoformat(self.hass.states.get(entity_id).state)
            self.assertGreater(next_transition, before_retry)
        self.assertEqual(hours.update_interval, timedelta(days=1))
