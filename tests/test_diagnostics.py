"""Test the diagnostics."""

from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.diagnostics import get_diagnostics_for_config_entry
from pytest_homeassistant.typing import ClientSessionGenerator

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .conftest import FakeFi, rex_with, setup


async def test_diagnostics_are_redacted(
    hass: HomeAssistant,
    fi: FakeFi,
    entry: MockConfigEntry,
    hass_client: ClientSessionGenerator,
) -> None:
    """Test that diagnostics hold no personal data."""
    info = (
        '{"batteryPercent": 37, "ssid": "home-wifi", "wifiNetworkNames": ["cafe-wifi"]}'
    )
    fi.replies = [(200, rex_with(info=info))]
    await setup(hass, entry)

    result = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    text = str(result)
    for private in [
        "home-wifi",
        "cafe-wifi",
        "Rex",
        "pet-rex",
        "me@example.com",
    ]:
        assert private not in text
    assert "'batteryPercent': 37" in text


async def test_diagnostics_after_failed_setup(
    hass: HomeAssistant,
    fi: FakeFi,
    entry: MockConfigEntry,
    hass_client: ClientSessionGenerator,
) -> None:
    """Test diagnostics after Fi changed its API."""
    changed = {"data": {"renamed": 1}}
    fi.replies = [(200, changed)]
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY

    result = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    assert result["last_response"] == changed
