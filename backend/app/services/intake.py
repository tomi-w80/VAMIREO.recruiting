"""Bewerbungseingang online (BW-01 bis BW-03) und manuell (BW-04)."""

import hmac
import time
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.crypto import hmac_hex
from app.core.errors import bad_request, conflict
from app.core.time import utcnow
from app.models import Application, JobPosting, OrgUnit
from app.services import audit, documents, form_config, jobs, privacy
from app.services.settings import get_system_settings
from app.workflow import record_intake

FORM_TOKEN_MAX_AGE = 24 * 3600


def issue_form_token(now: float | None = None) -> str:
    issued = int(now if now is not None else time.time())
    return f"{issued}.{hmac_hex('form-token', str(issued))[:32]}"


def check_form_token(token: str | None, min_seconds: int, now: float | None = None) -> str | None:
    """Gibt einen Fehlercode zurück oder None, wenn das Token gültig ist (OE-12: Mindestausfüllzeit)."""
    if not token or "." not in token:
        return "token_invalid"
    issued_raw, sig = token.split(".", 1)
    if not issued_raw.isdigit() or not hmac.compare_digest(sig, hmac_hex("form-token", issued_raw)[:32]):
        return "token_invalid"
    age = (now if now is not None else time.time()) - int(issued_raw)
    if age < min_seconds:
        return "too_fast"
    if age > FORM_TOKEN_MAX_AGE:
        return "token_expired"
    return None


@dataclass
class PersonData:
    first_name: str
    last_name: str
    email: str | None
    phone: str | None = None
    street: str | None = None
    postal_code: str | None = None
    city: str | None = None
    country: str | None = None
    earliest_start_date: date | None = None
    desired_weekly_hours: Decimal | None = None
    motivation_text: str | None = None
    custom: dict[str, Any] = field(default_factory=dict)


def _apply_person(app: Application, p: PersonData) -> None:
    app.first_name = p.first_name.strip()
    app.last_name = p.last_name.strip()
    app.email = (p.email or "").strip() or None
    for name in ("phone", "street", "postal_code", "city", "country", "motivation_text"):
        value = getattr(p, name)
        setattr(app, name, value.strip() or None if isinstance(value, str) else value)
    app.earliest_start_date = p.earliest_start_date
    app.desired_weekly_hours = p.desired_weekly_hours


def _target(db: Session, job_slug_or_id: JobPosting | None, initiative: bool) -> tuple[JobPosting | None, OrgUnit]:
    settings = get_system_settings(db)
    if initiative:
        if not settings.initiative_enabled or settings.initiative_org_unit_id is None:
            raise bad_request("Initiativbewerbungen sind derzeit nicht möglich.", code="initiative_disabled")
        unit = db.get(OrgUnit, settings.initiative_org_unit_id)
        if unit is None or not unit.active:
            raise bad_request("Initiativbewerbungen sind derzeit nicht möglich.", code="initiative_disabled")
        return None, unit
    job = job_slug_or_id
    if job is None:
        raise bad_request("Bitte wählen Sie eine Stelle aus.", {"job": "Pflichtfeld"})
    unit = db.get(OrgUnit, job.responsible_department_id)
    assert unit is not None
    return job, unit


def _check_documents(job: JobPosting | None, categories: list[str], fields: dict[str, str]) -> None:
    if job is not None and job.cv_required and "lebenslauf" not in categories:
        fields["documents"] = "Für diese Stelle ist ein Lebenslauf erforderlich."


@dataclass(frozen=True)
class SubmitResult:
    number: str
    duplicate: bool


def submit_online(
    db: Session,
    *,
    job_slug: str | None,
    initiative: bool,
    person: PersonData,
    upload_tokens: list[str],
    submission_key: uuid.UUID,
    privacy_notice_id: uuid.UUID,
    privacy_acknowledged: bool,
    form_token: str | None,
    honeypot: str | None,
    ip: str | None,
) -> SubmitResult:
    existing = db.execute(select(Application.number).where(Application.submission_key == submission_key)).scalar()
    if existing:
        return SubmitResult(existing, True)
    settings = get_system_settings(db)
    if honeypot:
        audit.record(db, "portal.submission_rejected", audit.Actor(None, ip), details={"reason": "honeypot"})
        db.commit()
        raise bad_request("Die Bewerbung konnte nicht angenommen werden.", code="rejected")
    form_problem = check_form_token(form_token, settings.form_min_fill_seconds)
    if form_problem == "too_fast":
        raise bad_request(
            "Das Formular wurde sehr schnell abgesendet. Bitte warten Sie einen Moment und senden Sie es erneut.",
            code="too_fast",
        )
    if form_problem:
        raise bad_request(
            "Das Formular ist abgelaufen. Bitte laden Sie die Seite neu; Ihre Eingaben bleiben erhalten.",
            code="form_expired",
        )

    now = utcnow()
    job: JobPosting | None = None
    if not initiative:
        job = db.execute(select(JobPosting).where(JobPosting.public_slug == (job_slug or ""))).scalar_one_or_none()
        if job is None or not jobs.is_accepting(job, now):
            raise bad_request(
                "Für diese Stelle werden derzeit keine Bewerbungen mehr angenommen.", code="job_not_accepting"
            )
    job, unit = _target(db, job, initiative)

    notice = privacy.current(db, "portal")
    errors: dict[str, str] = {}
    if notice is None or notice.id != privacy_notice_id:
        raise bad_request(
            "Die Datenschutzhinweise wurden aktualisiert. Bitte lesen Sie die aktuelle Fassung.",
            {"privacy": "Bitte erneut bestätigen"},
            code="privacy_outdated",
        )
    if not privacy_acknowledged:
        errors["privacy"] = "Bitte bestätigen Sie die Kenntnisnahme der Datenschutzhinweise."

    custom, custom_errors = form_config.validate_values(
        form_config.active_fields(db, job.id if job else None), person.custom
    )
    errors |= custom_errors

    app = Application(
        id=uuid.uuid4(),
        owning_org_unit_id=unit.id,
        job_posting_id=job.id if job else None,
        is_initiative=job is None,
        job_title=job.title if job else None,
        source="online",
        submission_key=submission_key,
        custom_fields=custom,
        privacy_notice_id=notice.id,
        privacy_acknowledged_at=now,
    )
    _apply_person(app, person)

    staged = documents.staged_categories(db, upload_tokens)
    _check_documents(job, staged, errors)
    if len(upload_tokens) > settings.upload_max_files:
        errors["documents"] = f"Höchstens {settings.upload_max_files} Dateien."
    if errors:
        raise bad_request("Bitte prüfen Sie die markierten Eingaben.", errors)

    try:
        record_intake(db, app, received_at=now, actor=audit.Actor(None, ip), send_confirmation=True)
        documents.claim_uploads(db, app, upload_tokens, submission_key, settings.upload_max_total_mb * 1024 * 1024)
        db.commit()
    except IntegrityError:
        # Paralleles Absenden mit demselben Schlüssel: die zuerst gespeicherte Bewerbung gilt.
        db.rollback()
        existing = db.execute(select(Application.number).where(Application.submission_key == submission_key)).scalar()
        if existing:
            return SubmitResult(existing, True)
        raise
    return SubmitResult(app.number, False)


def create_manual(
    db: Session,
    *,
    job: JobPosting | None,
    org_unit: OrgUnit | None,
    person: PersonData,
    source: str,
    source_detail: str | None,
    received_at: datetime,
    upload_tokens: list[str],
    submission_key: uuid.UUID,
    privacy_provided: bool,
    send_confirmation: bool,
    actor: audit.Actor,
) -> Application:
    if db.execute(select(Application.id).where(Application.submission_key == submission_key)).first():
        raise conflict("Diese Bewerbung wurde bereits gespeichert.")
    if source == "online":
        raise bad_request("Bitte wählen Sie die Herkunft der Bewerbung.", {"source": "Herkunft wählen"})
    if received_at > utcnow():
        raise bad_request("Das Eingangsdatum darf nicht in der Zukunft liegen.", {"received_at": "In der Zukunft"})
    if job is not None:
        unit = db.get(OrgUnit, job.responsible_department_id)
        assert unit is not None
    elif org_unit is not None:
        unit = org_unit
    else:
        raise bad_request("Bitte Stelle oder Organisationseinheit angeben.", {"job_posting_id": "Pflichtfeld"})
    settings = get_system_settings(db)
    errors: dict[str, str] = {}
    custom, custom_errors = form_config.validate_values(
        form_config.active_fields(db, job.id if job else None), person.custom
    )
    # Bei manueller Erfassung liegen Zusatzangaben oft nicht vor: Pflicht nur für übermittelte Werte.
    errors |= {k: v for k, v in custom_errors.items() if v != "Pflichtfeld" and v != "Bitte bestätigen"}
    if send_confirmation and not (person.email or "").strip():
        errors["send_confirmation"] = "Ohne E-Mail-Adresse kann keine Bestätigung versendet werden."
    if errors:
        raise bad_request("Bitte prüfen Sie die markierten Eingaben.", errors)
    notice = privacy.current(db, "manual") if privacy_provided else None
    app = Application(
        id=uuid.uuid4(),
        owning_org_unit_id=unit.id,
        job_posting_id=job.id if job else None,
        is_initiative=job is None,
        job_title=job.title if job else None,
        source=source,
        source_detail=(source_detail or "").strip() or None,
        submission_key=submission_key,
        custom_fields=custom,
        privacy_notice_id=notice.id if notice else None,
        privacy_acknowledged_at=utcnow() if notice else None,
        created_by_user_id=actor.user_id,
    )
    _apply_person(app, person)
    record_intake(db, app, received_at=received_at, actor=actor, send_confirmation=send_confirmation)
    documents.claim_uploads(db, app, upload_tokens, submission_key, settings.upload_max_total_mb * 1024 * 1024)
    return app
