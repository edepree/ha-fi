"""Test the example automations with simulated readings."""

from collections.abc import AsyncIterator
import pathlib
import re

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml_dict

from .conftest import setup

EXAMPLES = pathlib.Path(__file__).parents[1] / "examples"

BATTERY = "sensor.rex_battery"
CHARGING = "binary_sensor.rex_charging"
LAST_CONNECTION = "sensor.rex_last_connection"
LOST_MODE = "binary_sensor.rex_lost_mode"


@pytest.fixture
async def sent(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> AsyncIterator[list[ServiceCall]]:
    """Record notifications, and stop the timers of the automation afterwards."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2026-10-09 10:00:00+00:00")

    yield async_mock_service(hass, "ntfy", "publish")

    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


async def start(hass: HomeAssistant, example: str) -> None:
    """Load an example automation."""
    config = load_yaml_dict(str(EXAMPLES / example))
    assert await async_setup_component(hass, "automation", {"automation": [config]})
    await hass.async_block_till_done()


async def change(hass: HomeAssistant, entity_id: str, value: str) -> None:
    """Change the state of an entity."""
    attributes = {}
    if entity_id == BATTERY:
        attributes = {"device_class": "battery", "unit_of_measurement": "%"}
    elif entity_id == CHARGING:
        attributes = {"device_class": "battery_charging"}

    hass.states.async_set(entity_id, value, attributes)
    await hass.async_block_till_done()


async def move_to(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, moment: str
) -> None:
    """Move to one second past a minute, such as "2026-10-09 14:00"."""
    freezer.move_to(f"{moment}:01+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


@pytest.mark.usefixtures("fi")
async def test_entities_exist(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test that the examples use entity IDs that exist."""
    await setup(hass, entry)

    used = set()
    for path in EXAMPLES.glob("*.yaml"):
        used.update(re.findall(r"(?:binary_)?sensor\.\w+", path.read_text()))

    assert used == {BATTERY, CHARGING, LAST_CONNECTION, LOST_MODE}
    for entity_id in used:
        assert hass.states.get(entity_id) is not None


async def test_battery_low(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, sent: list[ServiceCall]
) -> None:
    """Test the battery alert and its reminders."""
    await change(hass, BATTERY, "50")
    await change(hass, CHARGING, "off")
    await start(hass, "battery_low.yaml")

    await change(hass, BATTERY, "39")
    assert len(sent) == 1
    assert sent[0].data["message"] == "Rex's collar battery is 39%."
    assert sent[0].data["sequence_id"] == "rex-battery-low"

    await change(hass, BATTERY, "38")
    await change(hass, BATTERY, "unavailable")
    await change(hass, BATTERY, "37")
    assert len(sent) == 1

    await move_to(hass, freezer, "2026-10-09 18:00")
    assert len(sent) == 2

    await change(hass, CHARGING, "on")
    await move_to(hass, freezer, "2026-10-10 08:00")
    assert len(sent) == 2

    await change(hass, CHARGING, "off")
    await move_to(hass, freezer, "2026-10-10 18:00")
    assert len(sent) == 3

    # not every collar reports whether it charges
    await change(hass, CHARGING, "unknown")
    await move_to(hass, freezer, "2026-10-11 08:00")
    assert len(sent) == 4


async def test_collar_offline(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, sent: list[ServiceCall]
) -> None:
    """Test the offline alert, also after an outage."""
    last_seen = "2026-10-09T09:55:00+00:00"
    await change(hass, LAST_CONNECTION, last_seen)
    await start(hass, "collar_offline.yaml")

    await move_to(hass, freezer, "2026-10-09 10:50")
    assert len(sent) == 0

    await move_to(hass, freezer, "2026-10-09 10:56")
    assert len(sent) == 1
    assert sent[0].data["message"] == "Last connection 1 hour ago."
    assert sent[0].data["priority"] == 4
    assert sent[0].data["sequence_id"] == "rex-collar-offline"

    await change(hass, LAST_CONNECTION, "unavailable")
    await move_to(hass, freezer, "2026-10-09 12:56")
    assert len(sent) == 1

    await change(hass, LAST_CONNECTION, last_seen)
    assert len(sent) == 2

    await move_to(hass, freezer, "2026-10-09 20:00")
    assert len(sent) == 2

    await move_to(hass, freezer, "2026-10-10 08:00")
    assert len(sent) == 3


async def test_lost_mode(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, sent: list[ServiceCall]
) -> None:
    """Test the lost mode alert, also after an outage."""
    await change(hass, LOST_MODE, "off")
    await start(hass, "lost_mode.yaml")

    await move_to(hass, freezer, "2026-10-10 03:00")
    await change(hass, LOST_MODE, "on")
    assert len(sent) == 1
    assert sent[0].data["priority"] == 5
    assert sent[0].data["sequence_id"] == "rex-lost-mode"

    await change(hass, LOST_MODE, "unavailable")
    await change(hass, LOST_MODE, "on")
    assert len(sent) == 2
