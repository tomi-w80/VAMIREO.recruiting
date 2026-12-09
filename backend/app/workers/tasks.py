import logging
from datetime import timedelta

from sqlalchemy import delete, or_, update

from app.core.time import utcnow
from app.db.session import get_sessionmaker
from app.models import LoginAttempt, UserSession
from app.services.ldap_sessions import revalidate_due_sessions
from app.workers.celery_app import celery_app

log = logging.getLogger(__name__)

LOGIN_ATTEMPT_RETENTION = timedelta(days=30)  # docs/DATENMODELL.md
ENDED_SESSION_RETENTION = timedelta(days=7)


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
        removed = db.execute(
            delete(UserSession).where(
                UserSession.state.in_(("expired", "revoked")),
                UserSession.absolute_expires_at < now - ENDED_SESSION_RETENTION,
            )
        ).rowcount
        db.commit()
    return removed


@celery_app.task(name="recruiting.login_attempts_cleanup")
def login_attempts_cleanup() -> int:
    with get_sessionmaker()() as db:
        removed = db.execute(
            delete(LoginAttempt).where(LoginAttempt.created_at < utcnow() - LOGIN_ATTEMPT_RETENTION)
        ).rowcount
        db.commit()
    return removed
