"""Test the entities."""

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.core import HomeAssistant

from .conftest import FakeFi, households, poll, rex_with, setup, state

REX_ENTITIES = [
    "sensor.rex_battery",
    "sensor.rex_last_connection",
    "binary_sensor.rex_charging",
    "binary_sensor.rex_lost_mode",
]


@pytest.mark.usefixtures("fi")
async def test_states(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test the states of all entities."""
    await setup(hass, entry)

    assert state(hass, "sensor.rex_battery") == "37"
    assert state(hass, "sensor.rex_last_connection") == "2026-10-09T14:02:00+00:00"
    assert state(hass, "binary_sensor.rex_charging") == "unknown"
    assert state(hass, "binary_sensor.rex_lost_mode") == "off"

    assert state(hass, "sensor.bella_battery") == "80"
    assert state(hass, "binary_sensor.bella_charging") == "on"
    assert state(hass, "binary_sensor.bella_lost_mode") == "on"

    # examples/battery_low.yaml only works with these device classes
    battery = hass.states.get("sensor.rex_battery")
    assert battery is not None
    assert battery.attributes["device_class"] == "battery"

    charging = hass.states.get("binary_sensor.rex_charging")
    assert charging is not None
    assert charging.attributes["device_class"] == "battery_charging"


async def test_unreadable_collar(
    hass: HomeAssistant,
    fi: FakeFi,
    entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test a collar that is unreadable at startup, and again later."""
    unreadable = (200, rex_with(info=None))
    fi.replies = [unreadable, (200, households()), unreadable]

    await setup(hass, entry)
    for entity_id in REX_ENTITIES:
        assert state(hass, entity_id) is None
    assert state(hass, "sensor.bella_battery") == "80"

    await poll(hass, freezer)
    for entity_id in REX_ENTITIES:
        assert state(hass, entity_id) not in {None, "unavailable"}

    await poll(hass, freezer)
    for entity_id in REX_ENTITIES:
        assert state(hass, entity_id) == "unavailable"
    assert state(hass, "sensor.bella_battery") == "80"
