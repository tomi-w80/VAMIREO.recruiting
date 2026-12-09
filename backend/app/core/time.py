"""Zeitfunktionen: intern UTC, fachlich Europe/Berlin."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")


def utcnow() -> datetime:
    return datetime.now(UTC)


def to_berlin(value: datetime) -> datetime:
    return value.astimezone(BERLIN)


def berlin_today():
    return utcnow().astimezone(BERLIN).date()


def add_business_days(start: datetime, days: int) -> datetime:
    """Addiert Werktage (Mo–Fr) in Europe/Berlin und liefert das Tagesende als UTC-Zeitpunkt.

    Feiertage werden ab Phase 3 (Feiertagsverwaltung) berücksichtigt.
    """
    day = start.astimezone(BERLIN).date()
    remaining = days
    while remaining > 0:
        day += timedelta(days=1)
        if day.weekday() < 5:
            remaining -= 1
    return datetime.combine(day, time(23, 59, 59), tzinfo=BERLIN).astimezone(UTC)


def end_of_day_berlin(day: date) -> datetime:
    return datetime.combine(day, time(23, 59, 59, 999999), tzinfo=BERLIN).astimezone(UTC)


def format_berlin(value: datetime, with_time: bool = True) -> str:
    local = value.astimezone(BERLIN)
    return local.strftime("%d.%m.%Y %H:%M") if with_time else local.strftime("%d.%m.%Y")
