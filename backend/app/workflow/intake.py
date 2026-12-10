"""T01: Eingang einer Bewerbung (WF-01, AT-06, AT-07, AT-08).

Alles geschieht in einer Transaktion (transaktionale Outbox): Nummer, Status, Statushistorie,
Aufgabe, Versandaufträge, Benachrichtigungen und Audit-Eintrag. Ein SMTP-Ausfall berührt den
Eingang nicht; die Nachrichten werden später zugestellt.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.time import format_berlin
from app.models import Application, OrgUnit, StatusHistory
from app.services import audit, outbox, templates
from app.services.calendar import add_business_days
from app.services.numbering import next_application_number
from app.services.settings import get_system_settings
from app.services.tasks import create_task, notify, users_with_permission_for_unit

log = logging.getLogger(__name__)

TRANSITION = "T01"
INITIAL_STATUS = "neu_eingegangen"
# Empfänger der internen Eingangsbenachrichtigung: zuständige Personalabteilung
HR_PERMISSION = "application.transition"


@dataclass(frozen=True)
class IntakeResult:
    application: Application
    confirmation_queued: bool


def company_name(db: Session, unit: OrgUnit, fallback: str) -> str:
    ids = [uuid.UUID(p) for p in unit.path.strip("/").split("/") if p]
    for uid in reversed(ids):
        candidate = db.get(OrgUnit, uid)
        if candidate is not None and candidate.type == "gesellschaft":
            return candidate.name
    return fallback


def record_intake(
    db: Session,
    application: Application,
    *,
    received_at: datetime,
    actor: audit.Actor,
    send_confirmation: bool,
) -> IntakeResult:
    """Vervollständigt eine neue, noch nicht gespeicherte Bewerbung und löst alle Folgeaktionen aus.

    Der Aufrufer committet. `application` enthält bereits Personendaten, Stelle bzw. Initiative und
    die maßgebliche Organisationseinheit.
    """
    settings = get_system_settings(db)
    unit = db.get(OrgUnit, application.owning_org_unit_id)
    assert unit is not None
    application.number = next_application_number(db, received_at)
    application.received_at = received_at
    application.status = INITIAL_STATUS
    application.due_at = add_business_days(db, received_at, settings.intake_due_business_days)
    db.add(application)
    db.flush()

    db.add(
        StatusHistory(
            application_id=application.id,
            from_status=None,
            to_status=INITIAL_STATUS,
            transition_key=TRANSITION,
            actor_type="user" if actor.user_id else "anonymous",
            actor_user_id=actor.user_id,
        )
    )
    create_task(
        db,
        type="eingang_pruefen",
        source_type="application",
        source_id=str(application.id),
        application_id=application.id,
        due_at=application.due_at,
        assignee_org_unit_id=application.owning_org_unit_id,
        title=f"Neue Bewerbung {application.number} prüfen",
    )

    job_title = application.job_title or "Initiativbewerbung"
    values: dict[str, str | None] = {
        "vorname": application.first_name,
        "nachname": application.last_name,
        "stellenbezeichnung": application.job_title,
        "bewerbungsnummer": application.number,
        "unternehmen": company_name(db, unit, settings.organization_name),
        "eingangsdatum": format_berlin(received_at, with_time=False),
    }

    confirmation = False
    if send_confirmation and application.email:
        key = "eingangsbestaetigung_initiativ" if application.is_initiative else "eingangsbestaetigung"
        try:
            rendered = templates.render(db, key, values)
        except templates.TemplateError as exc:
            log.warning("Eingangsbestätigung nicht erzeugt: %s", type(exc).__name__)
            create_task(
                db,
                type="versand_fehlgeschlagen",
                source_type="application_confirmation",
                source_id=str(application.id),
                application_id=application.id,
                assignee_org_unit_id=application.owning_org_unit_id,
                title="Eingangsbestätigung konnte nicht erzeugt werden (Vorlage prüfen)",
            )
        else:
            confirmation = (
                outbox.enqueue(
                    db,
                    idempotency_key=f"eingang:{application.id}",
                    to_address=application.email,
                    rendered=rendered,
                    audience="extern",
                    application_id=application.id,
                    created_by_user_id=actor.user_id,
                )
                is not None
            )

    recipients = users_with_permission_for_unit(db, HR_PERMISSION, unit)
    notify(
        db,
        [u.id for u in recipients],
        type="bewerbung_eingegangen",
        text=f"Neue Bewerbung {application.number} – {job_title}",
        dedup_key=f"eingang:{application.id}",
        application_id=application.id,
    )
    base = settings.app_base_url
    internal_values = {**values, "link": f"{base}/app/bewerbungen/{application.id}" if base else None}
    for user in recipients:
        if not user.email:
            continue
        try:
            rendered = templates.render(db, "eingang_benachrichtigung", internal_values)
        except templates.TemplateError:
            # Ohne Basisadresse ist der Link nicht auflösbar; die In-App-Benachrichtigung genügt dann.
            break
        outbox.enqueue(
            db,
            idempotency_key=f"eingang-intern:{application.id}:{user.id}",
            to_address=user.email,
            rendered=rendered,
            audience="intern",
            application_id=application.id,
            recipient_user_id=user.id,
        )

    audit.record(
        db,
        "application.received",
        actor,
        object_type="application",
        object_id=application.id,
        details={
            "number": application.number,
            "source": application.source,
            "job_posting_id": str(application.job_posting_id) if application.job_posting_id else None,
            "initiative": application.is_initiative,
            "confirmation_queued": confirmation,
            "notified_users": len(recipients),
        },
    )
    return IntakeResult(application, confirmation)
