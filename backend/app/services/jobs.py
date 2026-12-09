"""Stellenverwaltung (ST-01) und Annahmeregel für Bewerbungen (AT-20)."""

import re
import secrets
import unicodedata
from datetime import datetime

from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict
from app.core.time import end_of_day_berlin, to_berlin, utcnow
from app.models import JobPosting, NumberRange
from app.services import audit

STATUS_LABELS = {
    "entwurf": "Entwurf",
    "geplant": "Geplant",
    "veroeffentlicht": "Veröffentlicht",
    "deaktiviert": "Deaktiviert",
    "abgelaufen": "Abgelaufen",
    "archiviert": "Archiviert",
}
CONTRACT_LABELS = {
    "unbefristet": "Unbefristet",
    "befristet": "Befristet",
    "minijob": "Minijob",
    "ausbildung": "Ausbildung",
    "sonstige": "Sonstige",
}
# Zulässige manuelle Statuswechsel: Aktion -> erlaubte Ausgangsstatus
ACTIONS: dict[str, tuple[str, ...]] = {
    "publish": ("entwurf", "geplant", "deaktiviert", "abgelaufen"),
    "schedule": ("entwurf", "deaktiviert", "abgelaufen"),
    "deactivate": ("geplant", "veroeffentlicht"),
    "archive": ("entwurf", "geplant", "veroeffentlicht", "deaktiviert", "abgelaufen"),
}


def _slugify(title: str) -> str:
    text = unicodedata.normalize("NFKD", title.replace("ß", "ss")).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:80].rstrip("-")
    return f"{slug or 'stelle'}-{secrets.token_hex(3)}"


def next_posting_number(db: Session) -> str:
    year = to_berlin(utcnow()).year
    value = db.execute(
        insert(NumberRange)
        .values(scope="job", year=year, last_value=1)
        .on_conflict_do_update(
            index_elements=[NumberRange.scope, NumberRange.year], set_={"last_value": NumberRange.last_value + 1}
        )
        .returning(NumberRange.last_value)
    ).scalar_one()
    return f"ST-{year}-{value:04d}"


def new_slug(db: Session, title: str) -> str:
    while True:
        slug = _slugify(title)
        if db.execute(select(JobPosting.id).where(JobPosting.public_slug == slug)).first() is None:
            return slug


def accepting_condition(now: datetime) -> ColumnElement[bool]:
    """SQL-Bedingung der Annahmeregel (docs/DATENMODELL.md §3.4)."""
    today = to_berlin(now).date()
    return and_(
        JobPosting.status == "veroeffentlicht",
        or_(JobPosting.publish_at.is_(None), JobPosting.publish_at <= now),
        or_(JobPosting.unpublish_at.is_(None), JobPosting.unpublish_at > now),
        or_(JobPosting.application_deadline.is_(None), JobPosting.application_deadline >= today),
    )


def is_accepting(job: JobPosting, now: datetime) -> bool:
    if job.status != "veroeffentlicht":
        return False
    if job.publish_at and job.publish_at > now:
        return False
    if job.unpublish_at and job.unpublish_at <= now:
        return False
    return not (job.application_deadline and now > end_of_day_berlin(job.application_deadline))


def check_dates(job: JobPosting) -> None:
    if job.publish_at and job.unpublish_at and job.unpublish_at <= job.publish_at:
        raise bad_request(
            "Das Ende der Veröffentlichung muss nach dem Beginn liegen.", {"unpublish_at": "Vor dem Beginn"}
        )


def change_status(db: Session, job: JobPosting, action: str, actor: audit.Actor, publish_at: datetime | None) -> None:
    if job.status not in ACTIONS[action]:
        raise conflict(f"Die Aktion ist im Status „{STATUS_LABELS[job.status]}“ nicht möglich.")
    now = utcnow()
    old = job.status
    if action in ("publish", "schedule"):
        if job.application_deadline and now > end_of_day_berlin(job.application_deadline):
            raise bad_request(
                "Die Bewerbungsfrist ist abgelaufen. Bitte passen Sie die Frist an.",
                {"application_deadline": "Abgelaufen"},
            )
        if job.unpublish_at and job.unpublish_at <= now:
            raise bad_request(
                "Das Ende der Veröffentlichung liegt in der Vergangenheit.", {"unpublish_at": "Vergangen"}
            )
    if action == "publish":
        job.status = "veroeffentlicht"
        job.publish_at = now
        job.published_at = now
    elif action == "schedule":
        if publish_at is None or publish_at <= now:
            raise bad_request("Bitte einen Zeitpunkt in der Zukunft angeben.", {"publish_at": "In der Zukunft angeben"})
        job.status = "geplant"
        job.publish_at = publish_at
        check_dates(job)
    elif action == "deactivate":
        job.status = "deaktiviert"
    elif action == "archive":
        job.status = "archiviert"
    audit.record(
        db,
        f"job.{action}",
        actor,
        object_type="job",
        object_id=job.id,
        details={"from": old, "to": job.status, "publish_at": job.publish_at.isoformat() if job.publish_at else None},
    )


def run_schedule(db: Session) -> dict[str, int]:
    """Zeitgesteuerte Statuswechsel (alle 5 Minuten): Veröffentlichung, Fristablauf, Ende der Veröffentlichung."""
    now = utcnow()
    today = to_berlin(now).date()
    counts = {"published": 0, "expired": 0, "deactivated": 0}
    due = db.execute(
        select(JobPosting)
        .where(
            or_(
                and_(JobPosting.status == "geplant", JobPosting.publish_at <= now),
                and_(JobPosting.status == "veroeffentlicht", JobPosting.application_deadline < today),
                and_(JobPosting.status.in_(("veroeffentlicht", "geplant")), JobPosting.unpublish_at <= now),
            )
        )
        .with_for_update(skip_locked=True)
    ).scalars()
    for job in due:
        old = job.status
        if job.unpublish_at and job.unpublish_at <= now:
            job.status, key = "deaktiviert", "deactivated"
        elif job.application_deadline and job.application_deadline < today:
            job.status, key = "abgelaufen", "expired"
        else:
            job.status, key = "veroeffentlicht", "published"
            job.published_at = now
        counts[key] += 1
        audit.record(
            db,
            "job.scheduled_status",
            audit.SYSTEM,
            object_type="job",
            object_id=job.id,
            details={"from": old, "to": job.status},
            system=True,
        )
    db.commit()
    return counts
