"""Client for the Kiertokapula customer portal. It only reads."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
import json
import re
from typing import Any
from urllib.parse import quote
from zoneinfo import ZoneInfo

import aiohttp

from .const import API_TIMEOUT, API_URL, PORTAL_URL, TENANT_ID, WASTE_TYPES

SERVICE_STATUSES = ("Unspecified", "Approved")
# Loaded at import: the first use reads the time zone database from the disk.
HELSINKI = ZoneInfo("Europe/Helsinki")
FEE_WORDS = ("perusmaksu", "vuosimaksu", "ekomaksu")


class KiertokapulaError(Exception):
    """The data could not be fetched."""


class KiertokapulaConnectionError(KiertokapulaError):
    """The portal did not answer, or not in time."""


class KiertokapulaAuthError(KiertokapulaError):
    """The username or the password is wrong."""


@dataclass(slots=True, frozen=True)
class Interval:
    """How often a bin is emptied during a part of the year."""

    start_week: int
    end_week: int
    weeks: int
    times_per_week: int

    def covers(self, week: int) -> bool:
        """Return true if the ISO week belongs to this part of the year."""
        if self.start_week <= self.end_week:
            return self.start_week <= week <= self.end_week
        return week >= self.start_week or week <= self.end_week


@dataclass(slots=True, frozen=True)
class Move:
    """An emptying that was moved to another day."""

    old: date
    new: date


@dataclass(slots=True, frozen=True)
class Details:
    """What only the page of a single contract tells."""

    planned: tuple[date, ...] = ()
    emptied: tuple[date, ...] = ()
    missed: tuple[date, ...] = ()
    price: float | None = None


@dataclass(slots=True, frozen=True)
class Bin:
    """One waste bin, which is a contract in the portal."""

    customer_id: str
    position: str
    product: str
    waste_type: str
    size: str
    amount: int | float | None
    next_emptying: date | None
    paused_from: date | None
    paused_to: date | None
    intervals: tuple[Interval, ...] = ()
    details: Details = field(default_factory=Details)
    # All known emptying days, also past ones.
    dates: tuple[date, ...] = ()
    # Emptyings whose day Kiertokapula has changed.
    moves: tuple[Move, ...] = ()

    @property
    def key(self) -> str:
        """Return an ID that stays the same between updates."""
        return f"{self.customer_id}_{self.position}"

    def upcoming(self, today: date) -> list[date]:
        """Return the dates from today on."""
        return [day for day in self.dates if day >= today]

    def past(self, today: date) -> list[date]:
        """Return the emptying days before today, without the missed ones.

        Kiertokapula leaves done emptyings as planned, so these days tell the
        schedule. They do not prove that the bin was emptied.
        """
        return [d for d in self.dates if d < today and d not in self.details.missed]

    def moved(self, today: date) -> list[Move]:
        """Return the moves of the emptyings from today on."""
        return [move for move in self.moves if move.new in self.upcoming(today)]

    def is_paused(self, today: date) -> bool:
        """Return true while the emptyings are interrupted."""
        if self.paused_from is None and self.paused_to is None:
            return False
        started = self.paused_from is None or self.paused_from <= today
        return started and (self.paused_to is None or self.paused_to >= today)

    def interval(self, today: date) -> Interval | None:
        """Return the emptying interval of the current week."""
        week = today.isocalendar().week
        return next((i for i in self.intervals if i.covers(week)), None)


@dataclass(slots=True, frozen=True)
class Location:
    """A place with bins."""

    id: str
    street: str
    bins: tuple[Bin, ...]


class KiertokapulaApi:
    """Small async client for the customer portal."""

    def __init__(
        self, session: aiohttp.ClientSession, username: str, password: str
    ) -> None:
        """Initialize the client."""
        self._session = session
        self._username = username
        self._password = password
        self._token: str | None = None

    async def _async_request(self, method: str, path: str, **kwargs: Any) -> Any:
        """Send a request. Error texts must not contain IDs: they end up in the logs."""
        headers = {
            "Accept": "application/json",
            "Accept-Language": "fi",
            "Tenant-Id": TENANT_ID,
            "Origin": PORTAL_URL,
            "Referer": f"{PORTAL_URL}/",
        }
        if self._token:
            headers["Authorization"] = f"Vingo-e-services {self._token}"
        try:
            async with (
                asyncio.timeout(API_TIMEOUT),
                self._session.request(
                    method, f"{API_URL}/{path}", headers=headers, **kwargs
                ) as response,
            ):
                if response.status == 401:
                    raise KiertokapulaAuthError("HTTP 401")
                if response.status >= 400:
                    raise KiertokapulaError(f"HTTP {response.status}")
                body = await response.read()
                if not body.strip():
                    return None
                return await asyncio.to_thread(json.loads, body)
        except TimeoutError:
            raise KiertokapulaConnectionError("Timeout") from None
        except aiohttp.ClientError as err:
            raise KiertokapulaConnectionError(type(err).__name__) from None
        except ValueError as err:
            raise KiertokapulaError(type(err).__name__) from None

    async def async_login(self) -> None:
        """Get a new token."""
        self._token = None
        data = await self._async_request(
            "POST",
            "Users/login",
            json={"userName": self._username, "password": self._password},
        )
        token = data.get("token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not token:
            raise KiertokapulaError("No token in the response")
        self._token = token

    async def _async_get(self, path: str) -> Any:
        """Read data and log in again if the token has expired."""
        if self._token:
            try:
                return await self._async_request("GET", path)
            except KiertokapulaAuthError:
                pass
        await self.async_login()
        try:
            return await self._async_request("GET", path)
        except KiertokapulaAuthError as err:
            # The login was fine, so asking for the password again would not help.
            raise KiertokapulaError("New token was refused") from err

    async def async_get_locations(
        self, today: date, history: timedelta, previous: dict[str, Bin] | None = None
    ) -> list[Location]:
        """Return the places of the account with their bins."""
        infos = _as_list(await self._async_get("Customers/emptying-infos"))
        locations = []
        # Cleared when a contract page does not answer: the others would hang too.
        answers = True
        for info in infos:
            location_id = str(info.get("id") or info.get("customerId") or "")
            if not location_id:
                continue
            path = f"Customers/emptying-infos/{quote(location_id, safe='')}/contracts"
            contracts = _as_list(await self._async_get(path))
            bins = []
            for contract in contracts:
                parsed = parse_contract(contract, location_id, today)
                if parsed is None:
                    continue
                old = (previous or {}).get(parsed.key)
                details = None
                if answers:
                    try:
                        details = await self._async_get_details(parsed, today - history)
                    except KiertokapulaConnectionError:
                        answers = False
                if details is None:
                    details = old.details if old else Details()
                bins.append(
                    replace(
                        parsed,
                        details=details,
                        dates=merge_dates(parsed.next_emptying, details, today),
                    )
                )
            address = info.get("address")
            street = address.get("street") if isinstance(address, dict) else None
            locations.append(Location(location_id, str(street or ""), tuple(bins)))
        return locations

    async def _async_get_details(self, item: Bin, since: date) -> Details | None:
        """Return the details of a bin, or None: the next date is enough without them.

        Raises KiertokapulaConnectionError when the portal does not answer.
        """
        if not item.position:
            return None
        customer_id = quote(item.customer_id, safe="")
        path = f"Customers/contracts/{customer_id}/{quote(item.position, safe='')}"
        try:
            return parse_details(await self._async_get(path), since)
        except (KiertokapulaAuthError, KiertokapulaConnectionError):
            raise
        except KiertokapulaError:
            return None


def _as_list(data: Any) -> list[dict[str, Any]]:
    """Return the objects of a list response."""
    if data is None:
        return []
    if not isinstance(data, list):
        raise KiertokapulaError("Unexpected response")
    return [item for item in data if isinstance(item, dict)]


def parse_date(value: Any) -> date | None:
    """Return the Finnish calendar day of a timestamp.

    The contract list has local times without a zone, the details have UTC times:
    2026-12-30T22:00:00Z is 31 December.
    """
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        try:
            return datetime.strptime(value, "%d.%m.%Y").date()
        except ValueError:
            return None
    if moment.tzinfo is not None:
        moment = moment.astimezone(HELSINKI)
    return moment.date()


def waste_type(product: str) -> str:
    """Return the waste type from a product name."""
    name = product.casefold()
    for key, words in WASTE_TYPES.items():
        if any(word in name for word in words):
            return key
    return "other"


def _size(value: Any) -> str:
    """Return the size in one form: 240l, 240L and 240 L are all 240 l."""
    text = str(value or "").strip()
    if match := re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*[lL](?:\.|itraa)?", text):
        return f"{match[1]} l"
    return text


def _integer(value: Any) -> int:
    return int(value) if isinstance(value, (int, float)) else 0


def _intervals(value: Any) -> tuple[Interval, ...]:
    items = value if isinstance(value, list) else []
    result = (
        Interval(
            _integer(item.get("startWeek")),
            _integer(item.get("endWeek")),
            _integer(item.get("interval")),
            _integer(item.get("amountPerWeek")),
        )
        for item in items
        if isinstance(item, dict)
    )
    return tuple(item for item in result if item.weeks > 0)


def parse_contract(
    contract: dict[str, Any], location_id: str, today: date
) -> Bin | None:
    """Return a bin, or None for fees and for contracts not in force."""
    product = str(contract.get("name") or "").strip()
    next_emptying = parse_date(contract.get("nextEmptying"))
    size = _size(contract.get("size"))
    if any(word in product.casefold() for word in FEE_WORDS):
        return None
    if next_emptying is None and not size:
        return None
    if contract.get("status", "Unspecified") not in SERVICE_STATUSES:
        return None
    end = parse_date(contract.get("endDate"))
    if end is not None and end <= today:
        return None
    amount = contract.get("amount")
    if isinstance(amount, float) and amount.is_integer():
        amount = int(amount)
    position = contract.get("position")
    return Bin(
        customer_id=str(contract.get("customerId") or location_id).strip(),
        position="" if position is None else str(position),
        product=product,
        waste_type=waste_type(product),
        size=size,
        amount=amount if isinstance(amount, (int, float)) else None,
        next_emptying=next_emptying,
        paused_from=parse_date(contract.get("pausedFrom")),
        paused_to=parse_date(contract.get("pausedTo")),
        intervals=_intervals(contract.get("emptyingIntervals")),
    )


def merge_dates(
    following: date | None, details: Details, today: date
) -> tuple[date, ...]:
    """Return all emptying days of a bin.

    The next date of the contract list is the newest information, so planned
    days between today and it are left out. Today stays, because the list may
    already have moved on to the following emptying.
    """
    days = {*details.emptied, *details.planned}
    if following is not None:
        days = {d for d in days if d <= today or d > following} | {following}
    return tuple(sorted(days))


def parse_details(data: Any, since: date) -> Details:
    """Return the dates and the price from the page of a contract."""
    if not isinstance(data, dict):
        raise KiertokapulaError("Unexpected response")
    groups = data.get("allEmptyings")
    groups = groups if isinstance(groups, dict) else {}

    def days(name: str) -> tuple[date, ...]:
        items = groups.get(name)
        found = {
            parse_date(item.get("emptyingDate"))
            for item in (items if isinstance(items, list) else [])
            if isinstance(item, dict)
        }
        return tuple(sorted(d for d in found if d is not None and d >= since))

    price = data.get("price")
    total = price.get("totalPriceGross") if isinstance(price, dict) else None
    return Details(
        planned=days("Planned"),
        emptied=days("Successful"),
        missed=days("Missed"),
        # Zero means that the portal has no price, not that emptying is free.
        price=float(total) if isinstance(total, (int, float)) and total > 0 else None,
    )
