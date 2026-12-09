"""Zeitfunktionen: intern UTC, fachlich Europe/Berlin."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")


def utcnow() -> datetime:
    return datetime.now(UTC)


def to_berlin(value: datetime) -> datetime:
    return value.astimezone(BERLIN)


def berlin_today():
    return utcnow().astimezone(BERLIN).date()
