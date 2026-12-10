"""Löschkonzept (DS-01) und Einschränkung der Verarbeitung (DS-02).

- Beim Abschluss einer Bewerbung wird das Löschdatum nach der Aufbewahrungsregel der Abschlussart berechnet.
- Die tägliche Löschroutine löscht fällige Bewerbungen ohne aktive Löschsperre und ohne gültige
  Pool-Einwilligung vollständig: Datensätze (per Kaskade inklusive Dokumentmetadaten, Notizen, Bewertungen,
  Zuweisungen, Entscheidungen, Terminen, Aufgaben, Benachrichtigungen, Einwilligungen und E-Mails) und Dateien.
- Zurück bleiben ein anonymisierter Statistikfakt, ein personenfreier Löschnachweis und der Eintrag im
  Löschjournal außerhalb der Datenbank, mit dem Löschungen nach einer Wiederherstellung erneut angewendet
  werden (AT-31).
"""

import calendar
import json
import logging
import os
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import bad_request, conflict
from app.core.time import berlin_today, to_berlin, utcnow
from app.models import (
    Application,
    ApplicationDocument,
    ApplicationFact,
    Consent,
    DeletionLog,
    EmailMessage,
    Interview,
    LegalHold,
    Note,
    OrgUnit,
    PoolEntry,
    RetentionRule,
    StatusHistory,
)
from app.services import audit, documents
from app.services.tasks import create_task, notify, users_with_permission_for_unit

log = logging.getLogger("app.retention")

JOURNAL_FILE = "deletion-journal.jsonl"
# Erste Entscheidung im Verfahren für die Statistik „Zeit bis zur ersten Entscheidung“ (ST-02)
DECISION_STATUSES = (
    "einladung_vorgeschlagen",
    "ablehnung_vorgeschlagen",
    "eingeladen",
    "abgelehnt",
    "zusage_erteilt",
)
HOLD_REVIEW_PERMISSION = "application.legal_hold.manage"


def add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def rules(db: Session) -> dict[str, RetentionRule]:
    return {r.closure_type: r for r in db.execute(select(RetentionRule)).scalars()}


def months_for(db: Session, closure_type: str, default: int) -> int:
    rule = db.get(RetentionRule, closure_type)
    return rule.months if rule else default


def compute_retention(db: Session, app: Application) -> None:
    """Setzt das Löschdatum nach der Regel der Abschlussart. Einstellung: ab Eintritt, sonst ab Abschluss."""
    if app.closed_at is None:
        return
    base = to_berlin(app.closed_at).date()
    if app.status == "eingestellt" and app.start_date:
        base = max(base, app.start_date)
    months = months_for(db, app.status, 3 if app.status == "eingestellt" else 6)
    app.retention_until = add_months(base, months)
    app.retention_rule = app.status


# --------------------------------------------------------------------------- Sperren und Einschränkung


def active_holds(db: Session, application_id: uuid.UUID) -> list[LegalHold]:
    return list(
        db.execute(
            select(LegalHold)
            .where(LegalHold.application_id == application_id, LegalHold.released_at.is_(None))
            .order_by(LegalHold.created_at)
        ).scalars()
    )


def has_valid_pool_consent(db: Session, application_id: uuid.UUID, today: date | None = None) -> bool:
    today = today or berlin_today()
    return (
        db.execute(
            select(Consent.id).where(
                Consent.application_id == application_id,
                Consent.state == "erteilt",
                Consent.valid_until >= today,
            )
        ).first()
        is not None
    )


def blockers(db: Session, app: Application) -> list[str]:
    """Gründe, die einer Löschung entgegenstehen (für Anzeige und Prüfung)."""
    reasons = []
    if active_holds(db, app.id):
        reasons.append("Aktive Löschsperre")
    if has_valid_pool_consent(db, app.id):
        reasons.append("Gültige Einwilligung in den Bewerberpool")
    return reasons


def add_hold(db: Session, app: Application, reason: str, review_at: date, actor: audit.Actor) -> LegalHold:
    reason = reason.strip()
    errors = {}
    if not reason:
        errors["reason"] = "Pflichtfeld"
    if review_at <= berlin_today():
        errors["review_at"] = "Das Prüfdatum muss in der Zukunft liegen"
    elif review_at > add_months(berlin_today(), 36):
        errors["review_at"] = "Eine Löschsperre ist spätestens nach drei Jahren zu überprüfen"
    if errors:
        raise bad_request("Bitte prüfen Sie die markierten Eingaben.", errors)
    hold = LegalHold(application_id=app.id, reason=reason, review_at=review_at, created_by=actor.user_id)
    db.add(hold)
    db.flush()
    # Der Grund kann personenbezogen sein und gehört nicht in das Audit-Log.
    audit.record(
        db,
        "application.legal_hold.created",
        actor,
        object_type="application",
        object_id=app.id,
        details={"hold_id": str(hold.id), "review_at": review_at.isoformat()},
    )
    return hold


def release_hold(db: Session, hold: LegalHold, reason: str, actor: audit.Actor) -> None:
    if hold.released_at is not None:
        raise conflict("Die Löschsperre ist bereits aufgehoben.")
    if not reason.strip():
        raise bad_request("Bitte geben Sie einen Grund an.", {"reason": "Pflichtfeld"})
    hold.released_at = utcnow()
    hold.released_by = actor.user_id
    hold.release_reason = reason.strip()
    audit.record(
        db,
        "application.legal_hold.released",
        actor,
        object_type="application",
        object_id=hold.application_id,
        details={"hold_id": str(hold.id)},
    )


def extend_hold(db: Session, hold: LegalHold, review_at: date, actor: audit.Actor) -> None:
    if hold.released_at is not None:
        raise conflict("Die Löschsperre ist bereits aufgehoben.")
    if review_at <= berlin_today() or review_at > add_months(berlin_today(), 36):
        raise bad_request(
            "Das Prüfdatum muss in der Zukunft und höchstens drei Jahre entfernt liegen.",
            {"review_at": "Ungültiges Datum"},
        )
    hold.review_at = review_at
    hold.review_notified_on = None
    audit.record(
        db,
        "application.legal_hold.extended",
        actor,
        object_type="application",
        object_id=hold.application_id,
        details={"hold_id": str(hold.id), "review_at": review_at.isoformat()},
    )


def set_restriction(db: Session, app: Application, reason: str, actor: audit.Actor) -> None:
    if app.restricted_at is not None:
        raise conflict("Die Verarbeitung ist bereits eingeschränkt.")
    if not reason.strip():
        raise bad_request("Bitte geben Sie einen Grund an.", {"reason": "Pflichtfeld"})
    app.restricted_at = utcnow()
    app.restriction_reason = reason.strip()
    audit.record(db, "application.restricted", actor, object_type="application", object_id=app.id)


def lift_restriction(db: Session, app: Application, actor: audit.Actor) -> None:
    if app.restricted_at is None:
        raise conflict("Die Verarbeitung ist nicht eingeschränkt.")
    app.restricted_at = None
    app.restriction_reason = None
    audit.record(db, "application.restriction_lifted", actor, object_type="application", object_id=app.id)


# --------------------------------------------------------------------------- Löschung


def _month(value: datetime | date | None) -> date | None:
    if value is None:
        return None
    day = to_berlin(value).date() if isinstance(value, datetime) else value
    return day.replace(day=1)


def _fact(db: Session, app: Application) -> ApplicationFact:
    received = to_berlin(app.received_at).date()
    first_decision = db.execute(
        select(func.min(StatusHistory.created_at)).where(
            StatusHistory.application_id == app.id, StatusHistory.to_status.in_(DECISION_STATUSES)
        )
    ).scalar()
    held = db.execute(
        select(func.count())
        .select_from(Interview)
        .where(Interview.application_id == app.id, Interview.status == "durchgefuehrt")
    ).scalar_one()
    return ApplicationFact(
        id=uuid.uuid4(),  # zufällig, ohne Bezug zur Bewerbungs-ID
        received_month=received.replace(day=1),
        closed_month=_month(app.closed_at),
        job_posting_id=app.job_posting_id,
        is_initiative=app.is_initiative,
        org_unit_id=app.owning_org_unit_id,
        source=app.source,
        final_status=app.status,
        interviews=held,
        days_to_first_decision=(to_berlin(first_decision).date() - received).days if first_decision else None,
        days_total=(to_berlin(app.closed_at).date() - received).days if app.closed_at else None,
    )


def _journal_path() -> Path:
    return get_settings().deletion_journal_dir / JOURNAL_FILE


def append_journal(application_id: uuid.UUID, kind: str, deleted_at: datetime) -> None:
    """Schreibt vor dem Commit in das Journal. Ohne Journaleintrag keine Löschung (AT-31)."""
    path = _journal_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    line = json.dumps(
        {"application_id": str(application_id), "deleted_at": deleted_at.isoformat(), "kind": kind},
        separators=(",", ":"),
    )
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        os.write(fd, (line + "\n").encode())
        os.fsync(fd)
    finally:
        os.close(fd)


def read_journal() -> list[dict]:
    path = _journal_path()
    if not path.exists():
        return []
    entries = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            entries.append(json.loads(raw))
        except ValueError:
            log.error("Ungültige Zeile im Löschjournal übersprungen")
    return entries


@dataclass
class Deleted:
    log: DeletionLog
    files: list[tuple[str, str]]


def delete_application(
    db: Session, app: Application, *, kind: str, rule: str, actor: audit.Actor, system: bool = False
) -> Deleted:
    """Löscht die Bewerbung vollständig in der laufenden Transaktion. Dateien entfernt der Aufrufer nach dem Commit."""
    if kind != "journal" and active_holds(db, app.id):
        raise conflict("Für diese Bewerbung besteht eine aktive Löschsperre.")
    docs = list(db.execute(select(ApplicationDocument).where(ApplicationDocument.application_id == app.id)).scalars())
    counts = {
        "documents": len(docs),
        "messages": db.execute(
            select(func.count()).select_from(EmailMessage).where(EmailMessage.application_id == app.id)
        ).scalar_one(),
        "notes": db.execute(select(func.count()).select_from(Note).where(Note.application_id == app.id)).scalar_one(),
    }
    if app.closed_at is not None:
        db.add(_fact(db, app))
    # Pool-Einträge beenden, bevor die Kaskade sie entfernt (keine fachliche Wirkung, nur Ordnung im Ablauf)
    db.execute(update(PoolEntry).where(PoolEntry.application_id == app.id).values(status="beendet"))
    now = utcnow()
    entry = DeletionLog(
        application_id=app.id,
        application_number=app.number,
        kind=kind,
        rule=rule,
        executed_by=actor.user_id,
        items=counts,
    )
    db.add(entry)
    files = [(d.scan_status, d.storage_key) for d in docs]
    app_id, number = app.id, app.number
    db.delete(app)
    db.flush()
    audit.record(
        db,
        "application.deleted",
        actor,
        object_type="application",
        object_id=app_id,
        details={"kind": kind, "rule": rule, "number": number, **counts},
        system=system,
    )
    if kind != "journal":
        append_journal(app_id, kind, now)
    return Deleted(entry, files)


def remove_files(files: list[tuple[str, str]]) -> None:
    for status, key in files:
        documents.remove_file(status, key)


def manual_delete(db: Session, app: Application, reason: str, confirm_number: str, actor: audit.Actor) -> DeletionLog:
    """Vorzeitige Löschung (DS-02, Löschverlangen oder Entscheidung der Personalabteilung)."""
    errors = {}
    if not reason.strip():
        errors["reason"] = "Pflichtfeld"
    if confirm_number.strip() != app.number:
        errors["confirm_number"] = "Bitte geben Sie zur Bestätigung die Bewerbungsnummer ein"
    if errors:
        raise bad_request("Bitte prüfen Sie die markierten Eingaben.", errors)
    if app.pending_transition:
        raise conflict("Für diese Bewerbung ist ein Versand ausstehend. Bitte brechen Sie ihn zuerst ab.")
    result = delete_application(db, app, kind="vorzeitig", rule="vorzeitig", actor=actor)
    db.commit()
    remove_files(result.files)
    return result.log


# --------------------------------------------------------------------------- Tägliche Routine


def _hold_reviews(db: Session, today: date) -> int:
    due = list(
        db.execute(
            select(LegalHold, Application)
            .join(Application, Application.id == LegalHold.application_id)
            .where(
                LegalHold.released_at.is_(None),
                LegalHold.review_at <= today,
                (LegalHold.review_notified_on.is_(None)) | (LegalHold.review_notified_on < LegalHold.review_at),
            )
        ).all()
    )
    for hold, app in due:
        unit = db.get(OrgUnit, app.owning_org_unit_id)
        assert unit is not None
        create_task(
            db,
            type="loeschsperre_pruefen",
            source_type="legal_hold",
            source_id=f"{hold.id}:{hold.review_at.isoformat()}",
            application_id=app.id,
            assignee_org_unit_id=app.owning_org_unit_id,
            title=f"Löschsperre zu {app.number} überprüfen",
        )
        notify(
            db,
            [u.id for u in users_with_permission_for_unit(db, HOLD_REVIEW_PERMISSION, unit)],
            type="loeschsperre",
            text=f"Löschsperre zu {app.number} ist zu überprüfen",
            dedup_key=f"hold-review:{hold.id}:{hold.review_at.isoformat()}",
            application_id=app.id,
        )
        hold.review_notified_on = today
    db.commit()
    return len(due)


def due_applications(db: Session, today: date) -> list[uuid.UUID]:
    hold = select(LegalHold.id).where(LegalHold.application_id == Application.id, LegalHold.released_at.is_(None))
    consent = select(Consent.id).where(
        Consent.application_id == Application.id, Consent.state == "erteilt", Consent.valid_until >= today
    )
    return list(
        db.execute(
            select(Application.id)
            .where(
                Application.retention_until.is_not(None),
                Application.retention_until <= today,
                ~hold.exists(),
                ~consent.exists(),
            )
            .order_by(Application.retention_until)
        ).scalars()
    )


def run_daily(db: Session, today: date | None = None) -> dict[str, int]:
    """Tägliche Routine: Einwilligungen ablaufen lassen, Sperren zur Prüfung vorlegen, fällige Bewerbungen löschen."""
    from app.services import pool

    today = today or berlin_today()
    result = {"consents_expired": pool.expire(db, today), "hold_reviews": _hold_reviews(db, today), "deleted": 0}
    for app_id in due_applications(db, today):
        app = db.execute(select(Application).where(Application.id == app_id).with_for_update()).scalar_one_or_none()
        if app is None or app.pending_transition:
            db.rollback()
            continue
        try:
            deleted = delete_application(
                db, app, kind="frist", rule=app.retention_rule or app.status, actor=audit.SYSTEM, system=True
            )
            db.commit()
        except Exception:
            db.rollback()
            log.exception("Löschung einer fälligen Bewerbung fehlgeschlagen")
            continue
        remove_files(deleted.files)
        result["deleted"] += 1
    result["orphans_removed"] = documents.remove_orphans(db)
    return result


def reapply_journal(db: Session) -> int:
    """Wendet alle Löschungen aus dem Journal erneut an (nach einer Wiederherstellung, AT-31)."""
    count = 0
    for item in read_journal():
        try:
            app_id = uuid.UUID(item["application_id"])
        except (KeyError, ValueError):
            continue
        app = db.get(Application, app_id)
        if app is None:
            continue
        deleted = delete_application(db, app, kind="journal", rule="journal", actor=audit.SYSTEM, system=True)
        db.commit()
        remove_files(deleted.files)
        count += 1
    return count
