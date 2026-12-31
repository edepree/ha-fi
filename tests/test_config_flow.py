"""Test the config flow."""

from datetime import timedelta
from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.fi_collar.const import DOMAIN
from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import FakeFi, setup


async def sign_in(hass: HomeAssistant, email: str) -> Any:
    """Submit the sign-in form."""
    form = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert form["type"] is FlowResultType.FORM

    credentials = {CONF_EMAIL: email, CONF_PASSWORD: "pw"}
    return await hass.config_entries.flow.async_configure(form["flow_id"], credentials)


async def test_sign_in(hass: HomeAssistant, fi: FakeFi) -> None:
    """Test signing in."""
    result = await sign_in(hass, " Me@Example.com ")

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "me@example.com"
    assert result["data"] == {CONF_EMAIL: "me@example.com", CONF_PASSWORD: "pw"}
    assert fi.logins == 2  # one to check the password, one to load the entry


@pytest.mark.parametrize(
    ("login_reply", "expected"),
    [((401, {}), "invalid_auth"), ((503, {}), "cannot_connect")],
    ids=["rejected", "outage"],
)
async def test_sign_in_errors(
    hass: HomeAssistant, fi: FakeFi, login_reply: tuple[int, Any], expected: str
) -> None:
    """Test that errors are shown and can be recovered from."""
    fi.login_reply = login_reply

    result = await sign_in(hass, "me@example.com")

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected}

    fi.login_reply = (200, {})
    credentials = {CONF_EMAIL: "me@example.com", CONF_PASSWORD: "pw"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], credentials
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_same_account_twice(
    hass: HomeAssistant, fi: FakeFi, entry: MockConfigEntry
) -> None:
    """Test that an account cannot be added twice."""
    entry.add_to_hass(hass)

    result = await sign_in(hass, "ME@example.com ")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert fi.logins == 0


async def test_new_password(
    hass: HomeAssistant, fi: FakeFi, entry: MockConfigEntry
) -> None:
    """Test entering a new password."""
    await setup(hass, entry)
    logins = fi.logins

    form = await entry.start_reauth_flow(hass)
    assert form["step_id"] == "reauth_confirm"
    placeholders = form["description_placeholders"]
    assert placeholders is not None
    assert placeholders["email"] == "me@example.com"

    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {CONF_PASSWORD: "new"}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data == {CONF_EMAIL: "me@example.com", CONF_PASSWORD: "new"}
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    assert fi.logins == logins + 2  # one to check the password, one after the reload


@pytest.mark.usefixtures("fi")
async def test_polling_interval(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test changing the polling interval."""
    await setup(hass, entry)

    form = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        form["flow_id"], {"poll_minutes": 5}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {"poll_minutes": 5}
    assert entry.runtime_data.update_interval == timedelta(minutes=5)
