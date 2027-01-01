"""Minimal async client for the Fi (tryfi.com) API."""

from dataclasses import dataclass
from datetime import datetime
import json
import logging
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

BASE_URL = "https://api.tryfi.com"
TIMEOUT = aiohttp.ClientTimeout(total=30)
# Apollo's CSRF guard rejects GETs without a non-simple content type
GRAPHQL_HEADERS = {"content-type": "application/json"}
# __typename is the connection type, which is only there for diagnostics
STATUS_QUERY = (
    "query { currentUser { userHouseholds { household { pets { id name device { info "
    "operationParams { mode } lastConnectionState { __typename date } "
    "} } } } } }"
)


class FiError(Exception):
    """The Fi API returned an error or an unexpected response."""


class FiAuthError(FiError):
    """Fi rejected the login or the session."""


@dataclass(frozen=True)
class PetStatus:
    """The current status of a collared pet."""

    pet_id: str
    name: str
    battery_percent: int
    charging: bool | None
    last_connection: datetime
    lost_mode: bool


def _parse_fi_date(value: str) -> datetime:
    """Parse a Fi timestamp such as "2026-10-09T14:02:00.000Z"."""
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError(f"date without timezone: {value!r}")

    return parsed


def _parse_charging(info: dict[str, Any]) -> bool | None:
    """Return if a collar is charging, or None if it does not report this."""
    if "isCharging" in info:
        return info["isCharging"] is True

    # some collars have this power chip; chargeState was only seen on the charger
    power_chip = info.get("max77658Info")
    if power_chip:
        return "chargeState" in power_chip

    return None


def _parse_pet(pet: dict[str, Any]) -> PetStatus:
    """Parse one collared pet."""
    device = pet["device"]
    info = device["info"]
    connection = device["lastConnectionState"]

    return PetStatus(
        pet_id=pet["id"],
        name=pet["name"],
        battery_percent=round(float(info["batteryPercent"])),
        charging=_parse_charging(info),
        last_connection=_parse_fi_date(connection["date"]),
        lost_mode=device["operationParams"]["mode"] == "LOST_DOG",
    )


def _parse_pets(data: dict[str, Any]) -> dict[str, PetStatus]:
    """Parse all collared pets, except those with unexpected device data."""
    pets = {}
    for household in data["currentUser"]["userHouseholds"]:
        for pet in household["household"]["pets"]:
            if not pet.get("device"):
                continue

            try:
                status = _parse_pet(pet)
            except (KeyError, TypeError, ValueError, AttributeError) as err:
                _LOGGER.warning(
                    "Skipping pet %r: unexpected device data (%r)", pet.get("name"), err
                )
                continue

            pets[status.pet_id] = status

    return pets


def _decode_info(node: dict[str, Any]) -> dict[str, Any]:
    """Decode the device info that Fi sometimes sends as a JSON string.

    A string that cannot be decoded becomes None, so that it never reaches
    diagnostics unredacted.
    """
    info = node.get("info")
    if isinstance(info, str):
        try:
            node["info"] = json.loads(info)
        except ValueError:
            node["info"] = None

    return node


class FiClient:
    """Client for one Fi account."""

    def __init__(
        self, email: str, password: str, session: aiohttp.ClientSession
    ) -> None:
        """Initialize the client.

        Args:
            session: Keeps the login cookie of Fi, so do not share it.
        """
        self._email = email
        self._password = password
        self._session = session
        self._logged_in = False
        self._rejected = False
        self.last_response: Any = None

    async def fetch_pets(self) -> dict[str, PetStatus]:
        """Fetch the status of every readable collar, by pet ID.

        Raises:
            FiAuthError: Fi rejected the login. This client does not log in again.
            FiError: Fi cannot be reached, or returned an error or an unexpected
                response.
        """
        # repeated logins could lock the account; a new password gets a new client
        if self._rejected:
            raise FiAuthError("Fi rejected the last login")

        try:
            body = await self._query_logged_in()
        except FiAuthError:
            self._rejected = True
            raise
        except (aiohttp.ClientError, TimeoutError) as err:
            # only the type, because the details can include the session cookie
            raise FiError(f"Cannot reach Fi ({type(err).__name__})") from err

        try:
            return _parse_pets(body["data"])
        except (KeyError, TypeError, AttributeError) as err:
            raise FiError(f"Unexpected Fi response shape: {err!r}") from err

    async def _query_logged_in(self) -> dict[str, Any]:
        """Query Fi, with a new login if the session expired."""
        if not self._logged_in:
            await self._login()

        try:
            return await self._query()
        except FiAuthError:
            _LOGGER.debug("Fi session expired; logging in again")
            await self._login()
            return await self._query()

    async def _login(self) -> None:
        """Log in to Fi."""
        credentials = {"email": self._email, "password": self._password}
        async with self._session.post(
            f"{BASE_URL}/auth/login", data=credentials, timeout=TIMEOUT
        ) as response:
            status = response.status
            text = await response.text()

        # an outage must not look like a rejected password
        if status == 429 or status >= 500:
            raise FiError(f"Fi login is unavailable (HTTP {status})")

        if status >= 400 or _has_login_error(text):
            raise FiAuthError(f"Fi login failed (HTTP {status})")

        self._logged_in = True
        _LOGGER.debug("Logged in to Fi")

    async def _query(self) -> dict[str, Any]:
        """Query the status of all pets."""
        self.last_response = None

        params = {"query": STATUS_QUERY}
        async with self._session.get(
            f"{BASE_URL}/graphql",
            params=params,
            headers=GRAPHQL_HEADERS,
            timeout=TIMEOUT,
        ) as response:
            text = await response.text()

        # keep the answer for diagnostics before the checks, because a changed API can
        # answer with an HTTP error
        try:
            body = json.loads(text, object_hook=_decode_info)
        except ValueError:
            body = None
        self.last_response = body

        if response.status in {401, 403}:
            raise FiAuthError(f"Fi rejected the session (HTTP {response.status})")

        if isinstance(body, dict) and body.get("errors"):
            errors = str(body["errors"])
            if "unauth" in errors.lower():
                raise FiAuthError("Fi rejected the session")
            raise FiError(f"Fi GraphQL error: {errors}")

        if response.status >= 400:
            raise FiError(f"Fi query failed (HTTP {response.status})")

        if not isinstance(body, dict):
            raise FiError("Unexpected Fi response shape: not a JSON object")

        return body


def _has_login_error(text: str) -> bool:
    """Return if a login answer has an error, which can come with HTTP 200."""
    try:
        body = json.loads(text)
    except ValueError:
        return False

    return isinstance(body, dict) and "error" in body
