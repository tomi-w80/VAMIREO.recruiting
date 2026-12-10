"""Vorstellungsgespräche: Termine, Kalenderdateien, interne Teilnehmende (VG-01, seit 0.4.0).

Statusänderungen der Bewerbung erfolgen weiterhin ausschließlich in `app.workflow.engine`; dieses Modul
verwaltet nur die Termine selbst. Nachrichten an Bewerbende erzeugt die Engine (Vorlagen mit Vorschau),
dieses Modul liefert dafür Platzhalterwerte und Kalenderdateien.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import bad_request
from app.core.time import BERLIN, format_berlin, utcnow
from app.models import Application, Interview, User
from app.services import audit, ics, outbox, smtp, templates
from app.services.settings import get_system_settings
from app.services.tasks import notify

RESULT_LABELS = {"positiv": "positiv", "negativ": "negativ", "offen": "offen"}


@dataclass
class AppointmentInput:
    starts_at: datetime
    duration_minutes: int | None
    location: str
    contact_name: str | None
    video_url: str | None = None
    participant_user_ids: list[uuid.UUID] = field(default_factory=list)


def _required(errors: dict[str, str]) -> None:
    if errors:
        raise bad_request("Bitte prüfen Sie die markierten Angaben.", errors)


def validate(db: Session, a: AppointmentInput | None) -> AppointmentInput:
    if a is None:
        _required({"appointment.starts_at": "Pflichtfeld", "appointment.location": "Pflichtfeld"})
        raise AssertionError
    errors: dict[str, str] = {}
    if a.starts_at.tzinfo is None:
        a.starts_at = a.starts_at.replace(tzinfo=BERLIN)
    if a.starts_at <= utcnow():
        errors["appointment.starts_at"] = "Der Termin muss in der Zukunft liegen"
    if not a.location or not a.location.strip():
        errors["appointment.location"] = "Pflichtfeld"
    if a.duration_minutes is not None and not 5 <= a.duration_minutes <= 480:
        errors["appointment.duration_minutes"] = "Zwischen 5 und 480 Minuten"
    if a.video_url:
        a.video_url = a.video_url.strip()
        if not a.video_url.lower().startswith("https://") or any(c.isspace() for c in a.video_url):
            errors["appointment.video_url"] = "Bitte einen https-Link angeben"
    a.video_url = a.video_url or None
    a.contact_name = (a.contact_name or "").strip() or None
    ids = list(dict.fromkeys(a.participant_user_ids))
    if ids:
        found = set(db.execute(select(User.id).where(User.id.in_(ids), User.is_active.is_(True))).scalars())
        if len(found) != len(ids):
            errors["appointment.participant_user_ids"] = "Unbekannte oder inaktive Person"
    a.participant_user_ids = ids
    _required(errors)
    return a


def values(
    starts_at: datetime,
    duration_minutes: int | None,
    location: str,
    video_url: str | None,
    contact_name: str | None,
) -> dict[str, str | None]:
    """Platzhalterwerte eines Termins für Vorlagen (Einladung, Verschiebung, Absage)."""
    termin = format_berlin(starts_at) + " Uhr"
    place = location.strip() + (f" – Videokonferenz: {video_url}" if video_url else "")
    return {
        "termin": termin,
        "gespraechsdatum": termin,
        "dauer": f"ca. {duration_minutes} Minuten" if duration_minutes else None,
        "ort": place,
        "gespraechsort": place,
        "videolink": video_url,
        "ansprechpartner": contact_name or None,
    }


def values_of(iv: Interview) -> dict[str, str | None]:
    return values(iv.starts_at, iv.duration_minutes, iv.location, iv.video_url, iv.contact_name)


def values_of_input(a: AppointmentInput) -> dict[str, str | None]:
    return values(a.starts_at, a.duration_minutes, a.location, a.video_url, a.contact_name)


def planned(db: Session, application_id: uuid.UUID) -> list[Interview]:
    return list(
        db.execute(
            select(Interview)
            .where(Interview.application_id == application_id, Interview.status == "geplant")
            .order_by(Interview.starts_at)
        ).scalars()
    )


def create(db: Session, app: Application, a: AppointmentInput, created_by: uuid.UUID | None) -> Interview:
    iv = Interview(
        application_id=app.id,
        status="geplant",
        starts_at=a.starts_at,
        duration_minutes=a.duration_minutes,
        location=a.location.strip(),
        video_url=a.video_url,
        contact_name=a.contact_name,
        participant_user_ids=a.participant_user_ids,
        ics_uid=f"{uuid.uuid4()}@vamireo-recruiting",
        ics_sequence=0,
        invitation_pending=True,
        created_by=created_by,
    )
    db.add(iv)
    db.flush()
    return iv


def applicant_ics(db: Session, app: Application, iv: Interview, *, cancel: bool = False) -> str:
    """Kalenderdatei für die Bewerberin bzw. den Bewerber."""
    cfg = smtp.get_config(db)
    description = f"Bewerbungsnummer: {app.number}"
    if iv.contact_name:
        description += f"\nAnsprechperson: {iv.contact_name}"
    if iv.video_url:
        description += f"\nVideokonferenz: {iv.video_url}"
    return ics.build(
        uid=iv.ics_uid,
        sequence=iv.ics_sequence,
        starts_at=iv.starts_at,
        duration_minutes=iv.duration_minutes,
        summary=f"Vorstellungsgespräch – {app.job_title or 'Initiativbewerbung'}",
        location=iv.location + (f" ({iv.video_url})" if iv.video_url else ""),
        description=description,
        organizer=cfg.from_address or None,
        cancel=cancel,
    )


def _internal_ics(db: Session, app: Application, iv: Interview, *, cancel: bool) -> str:
    """Kalenderdatei für interne Teilnehmende: nur Nummer und Stelle, keine Namen (WF-03).

    Eigene UID je Termin, damit die Einladung an Bewerbende und der interne Kalendereintrag sich in
    Kalenderprogrammen nicht gegenseitig ersetzen.
    """
    settings = get_system_settings(db)
    link = f"{settings.app_base_url}/app/bewerbungen/{app.id}" if settings.app_base_url else ""
    return ics.build(
        uid="intern-" + iv.ics_uid,
        sequence=iv.ics_sequence,
        starts_at=iv.starts_at,
        duration_minutes=iv.duration_minutes,
        summary=f"Vorstellungsgespräch {app.number} – {app.job_title or 'Initiativbewerbung'}",
        location=iv.location + (f" ({iv.video_url})" if iv.video_url else ""),
        description=link,
        organizer=None,
        cancel=cancel,
    )


def notify_participants(db: Session, app: Application, iv: Interview, event: str) -> int:
    """In-App-Hinweis und interne E-Mail mit Kalenderdatei an interne Teilnehmende.

    event: "neu" | "verschoben" | "abgesagt". Ohne E-Mail-Adresse nur der In-App-Hinweis.
    """
    if not iv.participant_user_ids:
        return 0
    label = {"neu": "Vorstellungsgespräch", "verschoben": "Gespräch verschoben", "abgesagt": "Gespräch abgesagt"}[event]
    when = format_berlin(iv.starts_at) + " Uhr"
    notify(
        db,
        list(iv.participant_user_ids),
        type="gespraech",
        text=f"{label}: {app.number} am {when}",
        dedup_key=f"gespraech:{iv.id}:{iv.ics_sequence}:{event}",
        application_id=app.id,
    )
    settings = get_system_settings(db)
    users = list(db.execute(select(User).where(User.id.in_(iv.participant_user_ids))).scalars())
    sent = 0
    for user in users:
        if not user.email or not user.is_active:
            continue
        try:
            rendered = templates.render(
                db,
                "interner_termin",
                {
                    **values_of(iv),
                    "bewerbungsnummer": app.number,
                    "stellenbezeichnung": app.job_title or "Initiativbewerbung",
                    "link": f"{settings.app_base_url}/app/bewerbungen/{app.id}" if settings.app_base_url else None,
                },
            )
        except templates.TemplateError:
            break
        if event != "neu":
            prefix = "Verschoben: " if event == "verschoben" else "Abgesagt: "
            rendered = templates.Rendered(
                prefix + rendered.subject, rendered.body, rendered.template_key, rendered.template_version
            )
        if outbox.enqueue(
            db,
            idempotency_key=f"gespraech-intern:{iv.id}:{iv.ics_sequence}:{event}:{user.id}",
            to_address=user.email,
            rendered=rendered,
            audience="intern",
            application_id=app.id,
            recipient_user_id=user.id,
            ics_content=_internal_ics(db, app, iv, cancel=event == "abgesagt"),
        ):
            sent += 1
    return sent


def cancel(
    db: Session, app: Application, iv: Interview, reason: str, actor: audit.Actor, *, inform_staff: bool
) -> None:
    """Termin absagen (ohne Nachricht an Bewerbende – die erzeugt die Engine bei Bedarf)."""
    was_sent = not iv.invitation_pending
    iv.status = "abgesagt"
    iv.cancelled_at = utcnow()
    iv.cancel_reason = reason
    iv.ics_sequence += 1
    db.flush()
    if inform_staff and was_sent:
        notify_participants(db, app, iv, "abgesagt")
    audit.record(
        db,
        "interview.cancelled",
        actor,
        object_type="interview",
        object_id=iv.id,
        details={"application_id": str(app.id)},
        system=actor.user_id is None,
    )
