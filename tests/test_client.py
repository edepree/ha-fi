"""Test the Fi client."""

from datetime import UTC, datetime
from typing import Any

import pytest

from custom_components.fi_collar import client
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .conftest import FakeFi, households, rex_with


@pytest.fixture
def fi_client(hass: HomeAssistant, fi: FakeFi) -> client.FiClient:
    """Return a client for the fake Fi."""
    return client.FiClient("me@example.com", "s3cret", async_create_clientsession(hass))


async def test_reads_collars(fi_client: client.FiClient) -> None:
    """Test reading the status of all collars."""
    pets = await fi_client.fetch_pets()

    assert set(pets) == {"pet-rex", "pet-bella"}
    assert pets["pet-rex"] == client.PetStatus(
        pet_id="pet-rex",
        name="Rex",
        battery_percent=37,
        charging=None,
        last_connection=datetime(2026, 10, 9, 14, 2, tzinfo=UTC),
        lost_mode=False,
    )
    assert pets["pet-bella"].charging is True
    assert pets["pet-bella"].lost_mode is True


@pytest.mark.parametrize(
    ("charging_info", "expected"),
    [
        ({"isCharging": True}, True),
        ({"isCharging": False}, False),
        ({"max77658Info": {"chargeState": "CHARGE_STATE_FAST_CHARGE_CC"}}, True),
        ({"max77658Info": {"currentUa": -368}}, False),
        ({"max77658Info": None}, None),
        ({}, None),
    ],
)
async def test_charging(
    fi: FakeFi,
    fi_client: client.FiClient,
    charging_info: dict[str, Any],
    expected: bool | None,
) -> None:
    """Test the ways in which collars report charging, or do not."""
    info = {"batteryPercent": 37, **charging_info}
    fi.replies = [(200, rex_with(info=info))]

    pets = await fi_client.fetch_pets()

    assert pets["pet-rex"].charging is expected


async def test_info_as_json_string(fi: FakeFi, fi_client: client.FiClient) -> None:
    """Test device info that arrives as a JSON string."""
    fi.replies = [(200, rex_with(info='{"batteryPercent": 40.6, "ssid": "home"}'))]

    pets = await fi_client.fetch_pets()

    assert pets["pet-rex"].battery_percent == 41
    assert fi_client.last_response == rex_with(
        info={"batteryPercent": 40.6, "ssid": "home"}
    )


async def test_info_as_broken_json(fi: FakeFi, fi_client: client.FiClient) -> None:
    """Test that undecodable device info is dropped."""
    fi.replies = [(200, rex_with(info='{"ssid": "home'))]

    pets = await fi_client.fetch_pets()

    assert set(pets) == {"pet-bella"}
    assert "home" not in str(fi_client.last_response)


@pytest.mark.parametrize(
    "expired",
    [(401, None), (200, {"errors": [{"message": "Unauthorized"}]})],
    ids=["http-401", "graphql-error"],
)
async def test_expired_session_logs_in_again(
    fi: FakeFi, fi_client: client.FiClient, expired: tuple[int, Any]
) -> None:
    """Test that a session is used until it expires."""
    fi.replies = [(200, households()), expired, (200, households())]

    await fi_client.fetch_pets()
    assert fi.logins == 1

    pets = await fi_client.fetch_pets()

    assert len(pets) == 2
    assert fi.logins == 2


async def test_rejected_query_is_kept_for_diagnostics(
    fi: FakeFi, fi_client: client.FiClient
) -> None:
    """Test that an answer with an HTTP error is kept."""
    removed_field = {
        "errors": [{"message": 'Cannot query field "info" on type "Device".'}]
    }
    fi.replies = [(200, households()), (400, removed_field)]
    await fi_client.fetch_pets()

    with pytest.raises(client.FiError, match="Cannot query field"):
        await fi_client.fetch_pets()

    assert fi_client.last_response == removed_field


@pytest.mark.parametrize(
    ("login_reply", "expected_logins"),
    [((401, {}), 1), ((200, {"error": {"message": "bad"}}), 1), ((200, {}), 2)],
    ids=["http-401", "error-body", "session-rejected"],
)
async def test_no_login_after_rejection(
    fi: FakeFi,
    fi_client: client.FiClient,
    login_reply: tuple[int, Any],
    expected_logins: int,
) -> None:
    """Test that a client never logs in again after a rejection."""
    fi.login_reply = login_reply
    fi.replies = [(401, None)]

    for _ in range(3):
        with pytest.raises(client.FiAuthError):
            await fi_client.fetch_pets()

    assert fi.logins == expected_logins
