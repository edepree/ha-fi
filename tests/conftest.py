"""A scripted Fi API, shared by all tests."""

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
    load_json_object_fixture,
)
from pytest_homeassistant.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.fi_collar.const import DOMAIN
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant


def households() -> dict[str, Any]:
    """Return an answer with all pets."""
    return load_json_object_fixture("households.json")


def pets_in(body: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the pets in a Fi answer."""
    return body["data"]["currentUser"]["userHouseholds"][0]["household"]["pets"]


def rex_with(**device: Any) -> dict[str, Any]:
    """Return an answer in which Rex has other device data."""
    body = households()
    pets_in(body)[0]["device"].update(device)
    return body


class FakeFi:
    """Serve the replies, each a status and a JSON body. The last one repeats."""

    def __init__(self, mocker: AiohttpClientMocker) -> None:
        """Register the fake endpoints."""
        self.login_reply: tuple[int, Any] = (200, {"userId": "u1", "sessionId": "s1"})
        self.replies: list[tuple[int, Any]] = [(200, households())]
        self.error: Exception | None = None
        self.logins = 0
        mocker.post("https://api.tryfi.com/auth/login", side_effect=self._login)
        mocker.get("https://api.tryfi.com/graphql", side_effect=self._graphql)

    async def _login(
        self, method: str, url: Any, _data: Any
    ) -> AiohttpClientMockResponse:
        """Answer a login."""
        self.logins += 1
        return self._respond(method, url, self.login_reply)

    async def _graphql(
        self, method: str, url: Any, _data: Any
    ) -> AiohttpClientMockResponse:
        """Answer a query with the next reply."""
        reply = self.replies[0]
        if len(self.replies) > 1:
            self.replies.pop(0)
        return self._respond(method, url, reply)

    def _respond(
        self, method: str, url: Any, reply: tuple[int, Any]
    ) -> AiohttpClientMockResponse:
        """Return the reply, or raise the error if there is one."""
        status, body = reply
        return AiohttpClientMockResponse(
            method, url, status=status, json=body, exc=self.error
        )


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Use a temporary directory, because automations write blueprints to it."""
    return hass_tmp_config_dir


@pytest.fixture
def fi(aioclient_mock: AiohttpClientMocker) -> FakeFi:
    """Return the fake Fi."""
    return FakeFi(aioclient_mock)


@pytest.fixture
def entry() -> MockConfigEntry:
    """Return a config entry for a Fi account."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="me@example.com",
        unique_id="me@example.com",
        data={CONF_EMAIL: "me@example.com", CONF_PASSWORD: "pw"},
    )


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set up the config entry."""
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def state(hass: HomeAssistant, entity_id: str) -> str | None:
    """Return the state of an entity, or None if it does not exist."""
    found = hass.states.get(entity_id)
    if found is None:
        return None
    return found.state


async def poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Move past the next poll. The extra minute covers the coordinator's jitter."""
    freezer.tick(timedelta(minutes=16))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
