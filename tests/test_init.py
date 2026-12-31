"""Test setup, polling and outages."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .conftest import FakeFi, poll, setup, state


@pytest.mark.usefixtures("fi")
async def test_load_and_unload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test loading and unloading the entry."""
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.update_interval == timedelta(minutes=15)

    await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_outage_and_recovery(
    hass: HomeAssistant,
    fi: FakeFi,
    entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that entities recover after an outage."""
    await setup(hass, entry)

    fi.error = TimeoutError()
    await poll(hass, freezer)
    assert state(hass, "sensor.rex_battery") == "unavailable"
    assert not hass.config_entries.flow.async_progress()

    fi.error = None
    await poll(hass, freezer)
    assert state(hass, "sensor.rex_battery") == "37"


async def test_login_outage_at_startup(
    hass: HomeAssistant, fi: FakeFi, entry: MockConfigEntry
) -> None:
    """Test that setup is retried without asking for a password."""
    fi.login_reply = (503, {})

    await setup(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert not hass.config_entries.flow.async_progress()


async def test_rejected_password_stops_polling(
    hass: HomeAssistant,
    fi: FakeFi,
    entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test that a rejected password stops polling."""
    await setup(hass, entry)

    fi.replies = [(401, None)]
    fi.login_reply = (401, {})
    await poll(hass, freezer)
    prompts = hass.config_entries.flow.async_progress()
    assert len(prompts) == 1

    logins = fi.logins
    await poll(hass, freezer)
    await poll(hass, freezer)
    assert fi.logins == logins
