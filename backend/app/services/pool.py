"""Bewerberpool (BP-01): nur mit gesonderter, freiwilliger und dokumentierter Einwilligung.

Ablauf: Die Personalabteilung fordert nach Abschluss des Verfahrens eine Einwilligung an (persönlicher Link)
oder erfasst eine schriftlich erteilte Einwilligung. Erst mit gültiger Einwilligung kann sie die Bewerbung in
den Pool aufnehmen – nie automatisch (AT-21). Widerruf oder Ablauf beenden die Pool-Zuordnung; danach greift
die Löschroutine, sobald das Löschdatum erreicht ist (AT-22).
"""

import secrets
import uuid
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict, not_found
from app.core.time import berlin_today, format_berlin, utcnow
from app.models import Application, Consent, JobPosting, OrgUnit, PoolEntry, PoolMatch, PrivacyNotice
from app.services import audit, outbox, privacy, templates
from app.services.documents import hash_token
from app.services.retention import add_months, months_for
from app.services.settings import get_system_settings
from app.services.tasks import notify, users_with_permission_for_unit

POOL_SOURCES = ("abgelehnt", "zurueckgezogen", "abgeschlossen")
REQUEST_VALID_DAYS = 30
MANAGE = "pool.manage"


def _notice(db: Session) -> PrivacyNotice:
    notice = privacy.current(db, "pool_consent")
    if notice is None:
        raise conflict("Es ist kein Einwilligungstext für den Bewerberpool veröffentlicht.")
    return notice


def consents_of(db: Session, application_id: uuid.UUID) -> list[Consent]:
    return list(
        db.execute(
            select(Consent).where(Consent.application_id == application_id).order_by(Consent.created_at.desc())
        ).scalars()
    )


def active_entry(db: Session, application_id: uuid.UUID) -> PoolEntry | None:
    return db.execute(
        select(PoolEntry).where(PoolEntry.application_id == application_id, PoolEntry.status == "aktiv")
    ).scalar_one_or_none()


def _open_or_valid(db: Session, application_id: uuid.UUID) -> Consent | None:
    today = berlin_today()
    for c in consents_of(db, application_id):
        if c.state == "angefordert" and c.request_expires_at and c.request_expires_at > utcnow():
            return c
        if c.state == "erteilt" and c.valid_until and c.valid_until >= today:
            return c
    return None


def valid_consent(db: Session, application_id: uuid.UUID) -> Consent | None:
    c = _open_or_valid(db, application_id)
    return c if c and c.state == "erteilt" else None


def _check_source(app: Application) -> None:
    if app.status not in POOL_SOURCES:
        raise conflict(
            "Eine Pool-Einwilligung kann erst nach Abschluss des Verfahrens (ohne Einstellung) erbeten werden."
        )
    if app.restricted_at is not None:
        raise conflict("Die Verarbeitung dieser Bewerbung ist eingeschränkt.")


def request_consent(db: Session, app: Application, actor: audit.Actor) -> Consent:
    _check_source(app)
    if not app.email:
        raise bad_request("Für die Bewerbung ist keine E-Mail-Adresse hinterlegt.", {"email": "Fehlt"})
    if _open_or_valid(db, app.id):
        raise conflict("Es liegt bereits eine offene Anfrage oder eine gültige Einwilligung vor.")
    settings = get_system_settings(db)
    if not settings.app_base_url:
        raise conflict(
            "Für den persönlichen Link muss unter sys → Einstellungen die öffentliche Adresse der Anwendung "
            "eingetragen sein."
        )
    notice = _notice(db)
    token = secrets.token_urlsafe(32)
    expires = utcnow() + timedelta(days=REQUEST_VALID_DAYS)
    consent = Consent(
        application_id=app.id,
        state="angefordert",
        privacy_notice_id=notice.id,
        requested_at=utcnow(),
        requested_by=actor.user_id,
        token_hash=hash_token(token),
        request_expires_at=expires,
    )
    db.add(consent)
    db.flush()
    from app.workflow.engine import base_values

    values = base_values(db, app) | {
        "einwilligungslink": f"{settings.app_base_url}/karriere/einwilligung/{token}",
        "gueltig_bis": format_berlin(expires, with_time=False),
    }
    rendered = templates.render(db, "pool_einwilligung", values)
    outbox.enqueue(
        db,
        idempotency_key=f"pool:{consent.id}",
        to_address=app.email,
        rendered=rendered,
        audience="extern",
        application_id=app.id,
        created_by_user_id=actor.user_id,
    )
    audit.record(
        db,
        "pool.consent.requested",
        actor,
        object_type="application",
        object_id=app.id,
        details={"consent_id": str(consent.id), "notice_version": notice.version},
    )
    return consent


def record_consent(
    db: Session, app: Application, channel: str, granted_on: date, reference: str | None, actor: audit.Actor
) -> Consent:
    """Erfasst eine außerhalb des Portals (z. B. schriftlich) erteilte Einwilligung mit Textversion."""
    _check_source(app)
    if channel == "portal":
        raise bad_request(
            "Über das Portal erteilte Einwilligungen werden automatisch erfasst.", {"channel": "Ungültig"}
        )
    today = berlin_today()
    if granted_on > today or granted_on < today - timedelta(days=60):
        raise bad_request(
            "Das Datum der Einwilligung darf nicht in der Zukunft und höchstens 60 Tage zurück liegen.",
            {"granted_on": "Ungültiges Datum"},
        )
    if valid_consent(db, app.id):
        raise conflict("Es liegt bereits eine gültige Einwilligung vor.")
    for c in consents_of(db, app.id):
        if c.state == "angefordert":
            c.state = "abgelaufen"
            c.expired_at = utcnow()
    notice = _notice(db)
    consent = Consent(
        application_id=app.id,
        state="erteilt",
        privacy_notice_id=notice.id,
        granted_at=utcnow(),
        valid_until=add_months(granted_on, months_for(db, "pool", 12)),
        channel=channel,
        recorded_by=actor.user_id,
        evidence={"granted_on": granted_on.isoformat(), "reference": (reference or "").strip()[:200]},
    )
    db.add(consent)
    db.flush()
    audit.record(
        db,
        "pool.consent.recorded",
        actor,
        object_type="application",
        object_id=app.id,
        details={"consent_id": str(consent.id), "channel": channel, "notice_version": notice.version},
    )
    return consent


def add_to_pool(db: Session, app: Application, tags: list[str], remark: str | None, actor: audit.Actor) -> PoolEntry:
    if app.restricted_at is not None:
        raise conflict("Die Verarbeitung dieser Bewerbung ist eingeschränkt.")
    consent = valid_consent(db, app.id)
    if consent is None:
        # AT-21: ohne gültige Einwilligung keine Aufnahme
        raise conflict("Eine Aufnahme in den Bewerberpool ist nur mit gültiger Einwilligung möglich.")
    if active_entry(db, app.id):
        raise conflict("Die Bewerbung ist bereits im Bewerberpool.")
    entry = PoolEntry(
        application_id=app.id,
        consent_id=consent.id,
        tags=_clean_tags(tags),
        remark=(remark or "").strip() or None,
        added_by=actor.user_id,
    )
    db.add(entry)
    db.flush()
    audit.record(
        db, "pool.entry.added", actor, object_type="application", object_id=app.id, details={"entry_id": str(entry.id)}
    )
    return entry


def _clean_tags(tags: list[str]) -> list[str]:
    seen: list[str] = []
    for t in tags:
        t = " ".join(t.split())[:50]
        if t and t.lower() not in {x.lower() for x in seen}:
            seen.append(t)
    return seen[:20]


def update_entry(db: Session, entry: PoolEntry, tags: list[str], remark: str | None, actor: audit.Actor) -> None:
    if entry.status != "aktiv":
        raise conflict("Der Pool-Eintrag ist beendet.")
    entry.tags = _clean_tags(tags)
    entry.remark = (remark or "").strip() or None
    audit.record(
        db,
        "pool.entry.updated",
        actor,
        object_type="application",
        object_id=entry.application_id,
        details={"entry_id": str(entry.id)},
    )


def end_entry(db: Session, entry: PoolEntry, reason: str, actor: audit.Actor, *, system: bool = False) -> None:
    if entry.status != "aktiv":
        return
    entry.status = "beendet"
    entry.ended_at = utcnow()
    entry.end_reason = reason
    audit.record(
        db,
        "pool.entry.ended",
        actor,
        object_type="application",
        object_id=entry.application_id,
        details={"entry_id": str(entry.id), "reason": reason},
        system=system,
    )


def withdraw(db: Session, consent: Consent, channel: str, actor: audit.Actor, *, portal: bool = False) -> None:
    if consent.state not in ("erteilt", "angefordert"):
        raise conflict("Diese Einwilligung ist nicht mehr wirksam.")
    previous = consent.state
    consent.state = "widerrufen" if previous == "erteilt" else "abgelehnt"
    if previous == "erteilt":
        consent.withdrawn_at = utcnow()
        consent.withdrawal_channel = channel
        consent.withdrawal_recorded_by = None if portal else actor.user_id
    else:
        consent.declined_at = utcnow()
    entry = active_entry(db, consent.application_id)
    if entry is not None and previous == "erteilt":
        end_entry(db, entry, "widerruf", actor, system=portal)
    audit.record(
        db,
        "pool.consent.withdrawn" if previous == "erteilt" else "pool.consent.declined",
        actor,
        object_type="application",
        object_id=consent.application_id,
        details={"consent_id": str(consent.id), "channel": channel},
    )
    # Ohne anderen Speichergrund löscht die nächste Routine die Bewerbung, sobald das Löschdatum erreicht ist.


def match_job(db: Session, entry: PoolEntry, job: JobPosting, actor: audit.Actor) -> PoolMatch:
    if entry.status != "aktiv":
        raise conflict("Der Pool-Eintrag ist beendet.")
    existing = db.execute(
        select(PoolMatch).where(PoolMatch.pool_entry_id == entry.id, PoolMatch.job_posting_id == job.id)
    ).scalar_one_or_none()
    if existing is not None:
        raise conflict("Der Eintrag ist dieser Stelle bereits zugeordnet.")
    match = PoolMatch(pool_entry_id=entry.id, job_posting_id=job.id, matched_by=actor.user_id)
    db.add(match)
    db.flush()
    audit.record(
        db,
        "pool.entry.matched",
        actor,
        object_type="application",
        object_id=entry.application_id,
        details={"entry_id": str(entry.id), "job_posting_id": str(job.id)},
    )
    return match


# --------------------------------------------------------------------------- Portal (öffentlich, Token-Link)


def by_token(db: Session, token: str) -> Consent:
    if not token or len(token) > 100:
        raise not_found()
    consent = db.execute(
        select(Consent).where(Consent.token_hash == hash_token(token)).with_for_update()
    ).scalar_one_or_none()
    if consent is None:
        raise not_found()
    return consent


def portal_state(consent: Consent) -> str:
    """Zustand aus Sicht der Bewerberin bzw. des Bewerbers."""
    if consent.state == "angefordert" and consent.request_expires_at and consent.request_expires_at <= utcnow():
        return "abgelaufen"
    if consent.state == "erteilt" and consent.valid_until and consent.valid_until < berlin_today():
        return "abgelaufen"
    return consent.state


def grant_via_portal(db: Session, consent: Consent) -> None:
    if portal_state(consent) != "angefordert":
        raise conflict("Diese Anfrage kann nicht mehr beantwortet werden.")
    consent.state = "erteilt"
    consent.granted_at = utcnow()
    consent.channel = "portal"
    consent.valid_until = add_months(berlin_today(), months_for(db, "pool", 12))
    consent.evidence = {"granted_on": berlin_today().isoformat(), "method": "Bestätigung über persönlichen Link"}
    app = db.get(Application, consent.application_id)
    assert app is not None
    audit.record(
        db,
        "pool.consent.granted",
        audit.Actor(None),
        object_type="application",
        object_id=app.id,
        details={"consent_id": str(consent.id), "channel": "portal"},
    )
    unit = db.get(OrgUnit, app.owning_org_unit_id)
    assert unit is not None
    notify(
        db,
        [u.id for u in users_with_permission_for_unit(db, MANAGE, unit)],
        type="pool",
        text=f"Pool-Einwilligung zu {app.number} erteilt – Aufnahme in den Bewerberpool prüfen",
        dedup_key=f"pool-granted:{consent.id}",
        application_id=app.id,
    )


def decline_via_portal(db: Session, consent: Consent) -> None:
    if portal_state(consent) != "angefordert":
        raise conflict("Diese Anfrage kann nicht mehr beantwortet werden.")
    withdraw(db, consent, "portal", audit.Actor(None), portal=True)


def withdraw_via_portal(db: Session, consent: Consent) -> None:
    if portal_state(consent) != "erteilt":
        raise conflict("Die Einwilligung ist nicht mehr wirksam.")
    withdraw(db, consent, "portal", audit.Actor(None), portal=True)


# --------------------------------------------------------------------------- Tägliche Routine


def expire(db: Session, today: date) -> int:
    """Offene Anfragen und abgelaufene Einwilligungen beenden; Pool-Einträge dazu schließen."""
    now = utcnow()
    count = 0
    for c in db.execute(
        select(Consent).where(Consent.state == "angefordert", Consent.request_expires_at <= now)
    ).scalars():
        c.state = "abgelaufen"
        c.expired_at = now
        count += 1
    for c in db.execute(select(Consent).where(Consent.state == "erteilt", Consent.valid_until < today)).scalars():
        c.state = "abgelaufen"
        c.expired_at = now
        entry = active_entry(db, c.application_id)
        if entry is not None:
            end_entry(db, entry, "ablauf", audit.SYSTEM, system=True)
        audit.record(
            db,
            "pool.consent.expired",
            audit.SYSTEM,
            object_type="application",
            object_id=c.application_id,
            details={"consent_id": str(c.id)},
            system=True,
        )
        count += 1
    db.commit()
    return count
