import logging
from datetime import timedelta
from typing import Any, cast

from sqlalchemy import CursorResult, Result, delete, or_, update

from app.core.time import utcnow
from app.db.session import get_sessionmaker
from app.models import LoginAttempt, UserSession
from app.services.ldap_sessions import revalidate_due_sessions
from app.workers.celery_app import celery_app

log = logging.getLogger(__name__)

LOGIN_ATTEMPT_RETENTION = timedelta(days=30)  # docs/DATENMODELL.md
ENDED_SESSION_RETENTION = timedelta(days=7)


def _rowcount(result: Result[Any]) -> int:
    return cast("CursorResult[Any]", result).rowcount or 0


@celery_app.task(name="recruiting.ldap_revalidate")
def ldap_revalidate() -> dict[str, int]:
    with get_sessionmaker()() as db:
        counts = revalidate_due_sessions(db)
    if counts["revoked"] or counts["unavailable"]:
        log.info("LDAP-Nachprüfung", extra={"counts": counts})
    return counts


@celery_app.task(name="recruiting.sessions_cleanup")
def sessions_cleanup() -> int:
    now = utcnow()
    with get_sessionmaker()() as db:
        db.execute(
            update(UserSession)
            .where(
                UserSession.state.in_(("active", "suspended")),
                or_(UserSession.idle_expires_at < now, UserSession.absolute_expires_at < now),
            )
            .values(state="expired")
        )
        removed = _rowcount(
            db.execute(
                delete(UserSession).where(
                    UserSession.state.in_(("expired", "revoked")),
                    UserSession.absolute_expires_at < now - ENDED_SESSION_RETENTION,
                )
            )
        )
        db.commit()
    return removed


@celery_app.task(name="recruiting.login_attempts_cleanup")
def login_attempts_cleanup() -> int:
    with get_sessionmaker()() as db:
        removed = _rowcount(
            db.execute(delete(LoginAttempt).where(LoginAttempt.created_at < utcnow() - LOGIN_ATTEMPT_RETENTION))
        )
        db.commit()
    return removed


@celery_app.task(name="recruiting.mail_dispatch")
def mail_dispatch() -> dict[str, int]:
    from app.services.outbox import dispatch_due

    with get_sessionmaker()() as db:
        counts = dispatch_due(db)
    if counts["retry"] or counts["failed"]:
        log.warning("E-Mail-Versand mit Fehlern", extra={"counts": counts})
    return counts


@celery_app.task(name="recruiting.document_scan")
def document_scan() -> dict[str, int]:
    from app.services.documents import scan_pending

    with get_sessionmaker()() as db:
        counts = scan_pending(db)
    if counts["infected"] or counts["error"]:
        log.warning("Virenprüfung mit Befund oder Fehler", extra={"counts": counts})
    return counts


@celery_app.task(name="recruiting.documents_cleanup")
def documents_cleanup() -> int:
    from app.services.documents import cleanup_staging

    with get_sessionmaker()() as db:
        return cleanup_staging(db)


@celery_app.task(name="recruiting.job_postings_schedule")
def job_postings_schedule() -> dict[str, int]:
    from app.services.jobs import run_schedule

    with get_sessionmaker()() as db:
        return run_schedule(db)


@celery_app.task(name="recruiting.release_notify")
def release_notify() -> dict[str, object]:
    """Update-Mitteilung an alle Mitarbeitenden, einmal je Version (idempotent)."""
    from app.services import release_notes

    with get_sessionmaker()() as db:
        return release_notes.notify(db)


@celery_app.task(name="recruiting.workflow_hourly")
def workflow_hourly() -> dict[str, int]:
    """Wiedervorlagen (WF-05) und Eskalationen (DB-02) – idempotent, stündlich."""
    from app.services import escalation
    from app.workflow.engine import process_due_follow_ups

    with get_sessionmaker()() as db:
        follow_ups = process_due_follow_ups(db)
    with get_sessionmaker()() as db:
        escalations = escalation.run(db)
    return {"follow_ups": follow_ups, "escalations": escalations}


@celery_app.task(name="recruiting.retention_daily")
def retention_daily() -> dict[str, int]:
    """Löschroutine (DS-01): Einwilligungen ablaufen lassen, Sperren vorlegen, fällige Bewerbungen löschen."""
    from app.services import retention

    with get_sessionmaker()() as db:
        result = retention.run_daily(db)
    log.info("Löschroutine abgeschlossen", extra={"counts": result})
    return result


@celery_app.task(name="recruiting.mail_intake_fetch")
def mail_intake_fetch() -> dict[str, int]:
    """E-Mail-Eingang (0.5.2): Bewerbungspostfach abrufen; Anhänge anschließend auf Viren prüfen."""
    from app.services import mail_intake
    from app.workers.trigger import SCAN, trigger

    with get_sessionmaker()() as db:
        result = mail_intake.fetch(db)
    if result.imported:
        trigger(SCAN)
    return {"imported": result.imported, "skipped": result.skipped, "ok": int(result.ok)}


@celery_app.task(name="recruiting.mail_intake_purge")
def mail_intake_purge() -> dict[str, int]:
    """Verworfene Nachrichten und Verweise nach Ablauf der Frist löschen (OE-52)."""
    from app.services import mail_intake

    with get_sessionmaker()() as db:
        return {"purged": mail_intake.purge(db)}
