# BJ’s Gas Prices for Home Assistant

[![Release](https://img.shields.io/github/v/release/brylee123/bjs-gas-prices)](https://github.com/brylee123/bjs-gas-prices/releases)
[![Validation](https://github.com/brylee123/bjs-gas-prices/actions/workflows/validate.yml/badge.svg)](https://github.com/brylee123/bjs-gas-prices/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Track BJ’s regular unleaded, premium, and diesel prices directly from the services used by the [official BJ’s gas page](https://www.bjs.com/gas). No BJ’s account or API key is needed.

## Requirements

- Home Assistant 2026.11.3 or newer.
- Internet access to BJ’s and PyPI. Home Assistant installs the [Python client](https://github.com/brylee123/bjs-gas-prices-client) automatically.

## Installation

### HACS

[![Add this repository to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=brylee123&repository=bjs-gas-prices&category=integration)

Add this repository as a **custom repository** in HACS with category **Integration**. Download **BJ’s Gas Prices**, then restart Home Assistant.

### Manual installation

Download a [release](https://github.com/brylee123/bjs-gas-prices/releases), copy `custom_components/bjs_gas_prices` into `/config/custom_components/`, and restart Home Assistant.

## Configuration

[![Add BJ’s Gas Prices to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=bjs_gas_prices)

Go to **Settings → Devices & services → Add integration → BJ’s Gas Prices**. Choose **Browse by state** and pick a club, or choose **Paste a club URL**. Use the [BJ’s Club Locator](https://www.bjs.com/clubLocatorDetail/) to find the club page. For another location, open the integration and select **Add entry**.

## Sensors and updates

Each club gets a device with numeric regular, premium, and diesel price sensors in USD per gallon. The display defaults to three decimal places. All three sensors refresh together once an hour. A grade without a published price is unavailable.

The **Fuel station open** binary sensor and the **Next opening** and **Next closing** timestamp sensors use the gas department’s posted weekly hours in the club’s time zone. The integration checks for schedule changes daily and updates the entities at opening and closing without waiting for a price refresh. When a schedule fetch fails, Home Assistant retries after 30 seconds, then backs off up to one hour. The hours entities remain unavailable until a schedule is verified. A successful fetch restores the normal daily schedule check. Holiday and temporary closures may differ from the weekly schedule.

## Troubleshooting and removal

The state picker lists clubs with at least one price published by BJ’s. If a club is missing or the lookup is unavailable, try its official club URL. BJ’s controls when prices are posted, so the time of a Home Assistant refresh can differ from the time of a price update.

To remove a station, delete its entry under **Devices & services**. To uninstall, remove the integration in HACS or remove its folder for a manual installation, then restart Home Assistant. Report issues on the [issue tracker](https://github.com/brylee123/bjs-gas-prices/issues).

## Disclaimer

This is an unofficial community project. It is not affiliated with, endorsed by, or sponsored by BJ’s Wholesale Club, Inc. Prices and hours are provided for reference and may differ from what the station posts.

The BJ’s Gas® logo is a trademark of BJ’s Wholesale Club, Inc. It is used as the Home Assistant integration icon to identify the fuel service. The source artwork is from [Brandon Cohen Design’s BJ’s Wholesale portfolio](https://brandoncohendesign.com/work/bjswholesale). The repository’s MIT license covers the code. The logo remains the property of its trademark owner.
