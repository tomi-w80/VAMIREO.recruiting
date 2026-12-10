"""Arbeitstage und Feiertage (DB-02). Fristen und Eskalationen zählen Mo–Fr ohne Feiertage."""

from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import time as t
from app.models import Holiday


def holidays(db: Session, around: datetime | None = None, span_days: int = 400) -> frozenset[date]:
    """Feiertage im Umfeld eines Zeitpunkts (Standard: heute ± gut ein Jahr)."""
    center = (around or t.utcnow()).astimezone(t.BERLIN).date()
    rows = db.execute(
        select(Holiday.date).where(
            Holiday.date >= center - timedelta(days=span_days), Holiday.date <= center + timedelta(days=span_days)
        )
    ).scalars()
    return frozenset(rows)


def add_business_days(db: Session, start: datetime, days: int) -> datetime:
    return t.add_business_days(start, days, holidays(db, start))


def business_days_between(db: Session, start: datetime, end: datetime) -> int:
    return t.business_days_between(start, end, holidays(db, start))
