"""Bewerbungsworkflow: Statusübergänge, Zuweisungen, Entscheidungen, Notizen, Bewertungen, Korrekturen.

Alle Aktionen prüfen das Recht objektbezogen im Geltungsbereich (app.authz) und ändern den Status
ausschließlich über app.workflow (CLAUDE.md Regeln 3 und 4).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.policy import can_application, get_application, get_job
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, forbidden, not_found
from app.core.time import end_of_day_berlin, utcnow
from app.db.session import get_db
from app.models import Application, Note, Rating, User
from app.models.applications import DOCUMENT_CATEGORIES
from app.services import audit, documents
from app.services.settings import get_system_settings
from app.workers.trigger import MAIL, SCAN, trigger
from app.workflow import engine

router = APIRouter(prefix="/applications", tags=["Bewerbungsworkflow"])


class FollowUpIn(BaseModel):
    due_date: date
    reason: str = Field(min_length=1, max_length=1000)
    responsible_user_id: uuid.UUID


class AppointmentIn(BaseModel):
    starts_at: datetime
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    location: str = Field(min_length=1, max_length=300)
    contact_name: str | None = Field(default=None, max_length=200)
    video_url: str | None = Field(default=None, max_length=500)
    participant_user_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)


class MessageIn(BaseModel):
    subject: str = Field(min_length=1, max_length=300)
    body: str = Field(min_length=1, max_length=20000)


class TransitionIn(BaseModel):
    expected_version: int
    reason: str | None = Field(default=None, max_length=2000)
    target: str | None = None
    requested_documents: str | None = Field(default=None, max_length=2000)
    response_deadline: date | None = None
    follow_up: FollowUpIn | None = None
    appointment: AppointmentIn | None = None
    channel: str | None = Field(default=None, max_length=100)
    occurred_on: date | None = None
    informed: str | None = Field(default=None, max_length=500)
    message: MessageIn | None = None
    # seit 0.4.0: Gespräche, Zusage, Einstellung
    interview_id: uuid.UUID | None = None
    result: Literal["positiv", "negativ", "offen"] | None = None
    notes: str | None = Field(default=None, max_length=20000)
    notify: bool = True
    start_date: date | None = None


def _follow_up(f: FollowUpIn | None) -> engine.FollowUpInput | None:
    return engine.FollowUpInput(f.due_date, f.reason, f.responsible_user_id) if f else None


def _appointment(a: AppointmentIn | None) -> engine.AppointmentInput | None:
    if a is None:
        return None
    return engine.AppointmentInput(
        a.starts_at,
        a.duration_minutes,
        a.location,
        a.contact_name,
        video_url=(a.video_url or "").strip() or None,
        participant_user_ids=list(dict.fromkeys(a.participant_user_ids)),
    )


def _message(m: MessageIn | None) -> engine.MessageOverride | None:
    return engine.MessageOverride(m.subject, m.body) if m else None


def _transition_input(body: TransitionIn) -> engine.TransitionInput:
    return engine.TransitionInput(
        reason=body.reason,
        target=body.target,
        requested_documents=body.requested_documents,
        response_deadline=body.response_deadline,
        follow_up=_follow_up(body.follow_up),
        appointment=_appointment(body.appointment),
        channel=body.channel,
        occurred_on=body.occurred_on,
        informed=body.informed,
        message=_message(body.message),
        interview_id=body.interview_id,
        result=body.result,
        notes=body.notes,
        notify=body.notify,
        start_date=body.start_date,
    )


class ActionResult(BaseModel):
    id: uuid.UUID
    status: str
    version: int
    pending_transition: dict | None


def _result(app: Application) -> ActionResult:
    return ActionResult(id=app.id, status=app.status, version=app.version, pending_transition=app.pending_transition)


class PreviewOut(BaseModel):
    template_key: str
    to_address: str | None
    subject: str
    body: str
    warnings: list[str]


@router.post("/{application_id}/transitions/{key}", response_model=ActionResult)
def transition(
    application_id: uuid.UUID,
    key: str,
    body: TransitionIn,
    principal: Principal = Depends(require_object_permission("application.read")),
    db: Session = Depends(get_db),
) -> ActionResult:
    """Allgemeiner Übergangsendpunkt für Akte und Kanban (WORKFLOW_STATUSMATRIX §8)."""
    app = engine.execute(db, principal, application_id, key.upper(), _transition_input(body), body.expected_version)
    db.commit()
    trigger(MAIL)
    return _result(app)


@router.post("/{application_id}/transitions/{key}/preview", response_model=PreviewOut)
def transition_preview(
    application_id: uuid.UUID,
    key: str,
    body: TransitionIn,
    principal: Principal = Depends(require_object_permission("application.read")),
    db: Session = Depends(get_db),
) -> PreviewOut:
    p = engine.preview(db, principal, application_id, key.upper(), _transition_input(body))
    return PreviewOut(**p.__dict__)


class VersionIn(BaseModel):
    expected_version: int


@router.post("/{application_id}/pending/cancel", response_model=ActionResult)
def cancel_pending(
    application_id: uuid.UUID,
    body: VersionIn,
    principal: Principal = Depends(require_object_permission("application.read")),
    db: Session = Depends(get_db),
) -> ActionResult:
    app = engine.cancel_pending(db, principal, application_id, body.expected_version)
    db.commit()
    return _result(app)


# --------------------------------------------------------------------------- Gespräche (P4-02)


class RescheduleIn(BaseModel):
    expected_version: int
    appointment: AppointmentIn
    notify_applicant: bool = True
    message: MessageIn | None = None


class InterviewOut(BaseModel):
    id: uuid.UUID
    status: str
    version: int


@router.post("/{application_id}/interviews/{interview_id}/reschedule/preview", response_model=PreviewOut)
def reschedule_preview(
    application_id: uuid.UUID,
    interview_id: uuid.UUID,
    body: RescheduleIn,
    principal: Principal = Depends(require_object_permission("interview.manage")),
    db: Session = Depends(get_db),
) -> PreviewOut:
    appointment = _appointment(body.appointment)
    assert appointment is not None
    p = engine.reschedule_preview(db, principal, application_id, interview_id, appointment)
    return PreviewOut(**p.__dict__)


@router.post("/{application_id}/interviews/{interview_id}/reschedule", response_model=InterviewOut)
def reschedule(
    application_id: uuid.UUID,
    interview_id: uuid.UUID,
    body: RescheduleIn,
    principal: Principal = Depends(require_object_permission("interview.manage")),
    db: Session = Depends(get_db),
) -> InterviewOut:
    """Termin verschieben: neue Kalenderdatei (gleiche UID, höhere SEQUENCE) an Bewerber und Teilnehmende."""
    appointment = _appointment(body.appointment)
    assert appointment is not None
    iv = engine.reschedule(
        db,
        principal,
        application_id,
        interview_id,
        appointment,
        notify_applicant=body.notify_applicant,
        message=_message(body.message),
        expected_version=body.expected_version,
    )
    db.commit()
    trigger(MAIL)
    return InterviewOut(id=iv.id, status=iv.status, version=iv.version)


class InterviewRecordIn(BaseModel):
    expected_version: int
    result: Literal["positiv", "negativ", "offen"]
    notes: str | None = Field(default=None, max_length=20000)


@router.put("/{application_id}/interviews/{interview_id}/record", response_model=InterviewOut)
def record_interview(
    application_id: uuid.UUID,
    interview_id: uuid.UUID,
    body: InterviewRecordIn,
    principal: Principal = Depends(require_object_permission("interview.record")),
    db: Session = Depends(get_db),
) -> InterviewOut:
    """Gesprächsnotiz und Ergebnis eines durchgeführten Gesprächs nachtragen oder korrigieren."""
    iv = engine.update_interview_record(
        db,
        principal,
        application_id,
        interview_id,
        result=body.result,
        notes=body.notes,
        expected_version=body.expected_version,
    )
    db.commit()
    return InterviewOut(id=iv.id, status=iv.status, version=iv.version)


# --------------------------------------------------------------------------- Zuweisungen


class TargetIn(BaseModel):
    org_unit_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None


class AssignIn(BaseModel):
    expected_version: int
    targets: list[TargetIn] = Field(min_length=1, max_length=20)
    due_date: date | None = None
    note: str | None = Field(default=None, max_length=2000)


@router.post("/{application_id}/assignments", response_model=ActionResult)
def assign(
    application_id: uuid.UUID,
    body: AssignIn,
    principal: Principal = Depends(require_object_permission("application.assign")),
    db: Session = Depends(get_db),
) -> ActionResult:
    app = engine.assign(
        db,
        principal,
        application_id,
        [engine.AssignmentTarget(t.org_unit_id, t.user_id) for t in body.targets],
        due_date=body.due_date,
        note=body.note,
        expected_version=body.expected_version,
    )
    db.commit()
    trigger(MAIL)
    return _result(app)


@router.delete("/{application_id}/assignments/{assignment_id}", response_model=ActionResult)
def revoke(
    application_id: uuid.UUID,
    assignment_id: uuid.UUID,
    expected_version: int,
    principal: Principal = Depends(require_object_permission("application.assign")),
    db: Session = Depends(get_db),
) -> ActionResult:
    app = engine.revoke_assignment(db, principal, application_id, assignment_id, expected_version)
    db.commit()
    return _result(app)


# --------------------------------------------------------------------------- Entscheidungen


class DecisionIn(BaseModel):
    expected_version: int
    assignment_id: uuid.UUID | None = None
    type: Literal["einladung", "ablehnung", "vertagung"]
    reason_internal: str | None = Field(default=None, max_length=2000)
    remark: str | None = Field(default=None, max_length=2000)
    proposed_slots: str | None = Field(default=None, max_length=1000)
    location: str | None = Field(default=None, max_length=300)
    participants: str | None = Field(default=None, max_length=1000)
    follow_up: FollowUpIn | None = None
    send_direct: bool = False
    appointment: AppointmentIn | None = None
    message: MessageIn | None = None


def _decision_input(body: DecisionIn) -> engine.DecisionInput:
    return engine.DecisionInput(
        type=body.type,
        reason_internal=body.reason_internal,
        remark=body.remark,
        proposed_slots=body.proposed_slots,
        location=body.location,
        participants=body.participants,
        follow_up=_follow_up(body.follow_up),
        send_direct=body.send_direct,
        appointment=_appointment(body.appointment),
        message=_message(body.message),
    )


@router.post("/{application_id}/decisions", response_model=ActionResult)
def decide(
    application_id: uuid.UUID,
    body: DecisionIn,
    principal: Principal = Depends(require_object_permission("application.decide")),
    db: Session = Depends(get_db),
) -> ActionResult:
    app = engine.decide(db, principal, application_id, _decision_input(body), body.expected_version, body.assignment_id)
    db.commit()
    trigger(MAIL)
    return _result(app)


@router.post("/{application_id}/decisions/preview", response_model=PreviewOut)
def decision_preview(
    application_id: uuid.UUID,
    body: DecisionIn,
    principal: Principal = Depends(require_object_permission("application.send_direct")),
    db: Session = Depends(get_db),
) -> PreviewOut:
    key = {"einladung": "T12", "ablehnung": "T15"}.get(body.type)
    if key is None:
        raise bad_request("Für eine Vertagung gibt es keine Vorschau.")
    if not can_application(db, principal, "application.send_direct", application_id):
        raise not_found()
    p = engine.preview(db, principal, application_id, key, _decision_input(body))
    return PreviewOut(**p.__dict__)


# --------------------------------------------------------------------------- Korrekturen und Zuordnung (P3-02, P3-03)


class EditIn(BaseModel):
    expected_version: int
    first_name: str | None = Field(default=None, min_length=1, max_length=200)
    last_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    street: str | None = Field(default=None, max_length=300)
    postal_code: str | None = Field(default=None, max_length=20)
    city: str | None = Field(default=None, max_length=200)
    country: str | None = Field(default=None, max_length=100)
    earliest_start_date: date | None = None
    desired_weekly_hours: Decimal | None = Field(default=None, ge=0, le=60, decimal_places=1)
    responsible_hr_user_id: uuid.UUID | None = None
    due_date: date | None = None
    job_posting_id: uuid.UUID | None = None
    # Rubrik (0.5.6): „bfd“ = Bundesfreiwilligendienst; null entfernt die Rubrik
    rubric: Literal["bfd"] | None = None
    reason: str = Field(min_length=1, max_length=500)


EDITABLE = (
    "first_name",
    "last_name",
    "email",
    "phone",
    "street",
    "postal_code",
    "city",
    "country",
    "earliest_start_date",
    "desired_weekly_hours",
)


@router.patch("/{application_id}", response_model=ActionResult)
def edit(
    application_id: uuid.UUID,
    body: EditIn,
    principal: Principal = Depends(require_object_permission("application.edit")),
    db: Session = Depends(get_db),
) -> ActionResult:
    """Stammdaten ergänzen und korrigieren, Verantwortliche, Frist und Stelle zuordnen (Audit nur mit Feldnamen)."""
    # Berichtigung (DS-02) bleibt auch bei eingeschränkter Verarbeitung möglich.
    app = engine.lock_application(db, principal, "application.edit", application_id, allow_restricted=True)
    engine.check_version(db, app, body.expected_version)
    if app.status in engine.CLOSED_STATUSES:
        raise conflict("Beendete Verfahren können nicht mehr bearbeitet werden.")
    changed: list[str] = []
    new_responsible: uuid.UUID | None = None
    sent = body.model_fields_set
    for name in EDITABLE:
        if name in sent:
            value = getattr(body, name)
            value = str(value) if name == "email" and value is not None else value
            if isinstance(value, str):
                value = value.strip() or None
            if name in ("first_name", "last_name") and not value:
                raise bad_request("Vor- und Nachname sind Pflichtfelder.", {name: "Pflichtfeld"})
            if getattr(app, name) != value:
                setattr(app, name, value)
                changed.append(name)
    if "responsible_hr_user_id" in sent and body.responsible_hr_user_id != app.responsible_hr_user_id:
        if body.responsible_hr_user_id is not None:
            from app.authz.principal import load_principal

            user = db.get(User, body.responsible_hr_user_id)
            if (
                user is None
                or not user.is_active
                or not can_application(db, load_principal(db, user), "application.transition", app.id)
            ):
                raise bad_request(
                    "Die Person ist nicht für diese Bewerbung zuständig.",
                    {"responsible_hr_user_id": "Keine Zuständigkeit"},
                )
        app.responsible_hr_user_id = body.responsible_hr_user_id
        changed.append("responsible_hr_user_id")
        new_responsible = body.responsible_hr_user_id
    if "due_date" in sent:
        new_due = end_of_day_berlin(body.due_date) if body.due_date else None
        if new_due != app.due_at:
            app.due_at = new_due
            changed.append("due_at")
    if "job_posting_id" in sent and body.job_posting_id != app.job_posting_id:
        if body.job_posting_id is None:
            if not app.is_initiative:
                raise bad_request("Eine Stellenbewerbung braucht eine Stelle.", {"job_posting_id": "Pflichtfeld"})
        else:
            job = get_job(db, principal, "job.read", body.job_posting_id)
            if job.status in ("entwurf", "archiviert"):
                raise bad_request("Diese Stelle kann nicht zugeordnet werden.", {"job_posting_id": "Status"})
            app.job_posting_id = job.id
            app.job_title = job.title
        changed.append("job_posting_id")
    if "rubric" in sent and body.rubric != app.rubric:
        app.rubric = body.rubric
        changed.append("rubric")
    if not changed:
        return _result(app)
    app.updated_at = utcnow()
    audit.record(
        db,
        "application.edited",
        principal.actor,
        object_type="application",
        object_id=app.id,
        details={"fields": changed, "reason": body.reason.strip()[:200]},
    )
    if new_responsible is not None:
        # P4-06: Wer neu zuständig wird, erfährt es per Hinweis und E-Mail
        engine.notify_responsible(db, app, new_responsible, principal.actor)
    db.commit()
    trigger(MAIL)
    return _result(app)


# --------------------------------------------------------------------------- Notizen und Bewertungen


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    visibility: Literal["personal_hr", "alle_beteiligten"] = "alle_beteiligten"


class NoteEditIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


@router.post("/{application_id}/notes", status_code=201)
def add_note(
    application_id: uuid.UUID,
    body: NoteIn,
    principal: Principal = Depends(require_object_permission("application.notes.write")),
    db: Session = Depends(get_db),
) -> dict:
    app = get_application(db, principal, "application.notes.write", application_id)
    engine.ensure_not_restricted(app)
    if body.visibility == "personal_hr" and not can_application(db, principal, "application.transition", app.id):
        raise forbidden("Nur die Personalabteilung kann Notizen ausschließlich für die Personalabteilung anlegen.")
    note = Note(application_id=app.id, author_id=principal.user.id, text=body.text.strip(), visibility=body.visibility)
    db.add(note)
    db.flush()
    audit.record(
        db,
        "note.created",
        principal.actor,
        object_type="note",
        object_id=note.id,
        details={"application_id": str(app.id)},
    )
    db.commit()
    return {"id": str(note.id)}


@router.patch("/{application_id}/notes/{note_id}", status_code=204)
def edit_note(
    application_id: uuid.UUID,
    note_id: uuid.UUID,
    body: NoteEditIn,
    principal: Principal = Depends(require_object_permission("application.notes.write")),
    db: Session = Depends(get_db),
) -> None:
    app = get_application(db, principal, "application.notes.write", application_id)
    engine.ensure_not_restricted(app)
    note = db.execute(select(Note).where(Note.id == note_id, Note.application_id == app.id)).scalar_one_or_none()
    if note is None:
        raise not_found()
    if note.author_id != principal.user.id:
        raise forbidden("Notizen können nur von der verfassenden Person geändert werden.")
    note.text, note.edited_at = body.text.strip(), utcnow()
    audit.record(db, "note.edited", principal.actor, object_type="note", object_id=note.id)
    db.commit()


class RatingIn(BaseModel):
    criteria: dict[str, int]
    comment: str | None = Field(default=None, max_length=2000)


@router.put("/{application_id}/rating", status_code=204)
def rate(
    application_id: uuid.UUID,
    body: RatingIn,
    principal: Principal = Depends(require_object_permission("application.ratings.write")),
    db: Session = Depends(get_db),
) -> None:
    """Eigene, menschliche Bewertung anlegen oder ändern (keine automatische Bewertung, DS-02)."""
    app = get_application(db, principal, "application.ratings.write", application_id)
    engine.ensure_not_restricted(app)
    allowed = get_system_settings(db).rating_criteria
    errors = {}
    for name, value in body.criteria.items():
        if name not in allowed:
            errors[f"criteria.{name}"] = "Unbekanntes Kriterium"
        elif not 1 <= value <= 5:
            errors[f"criteria.{name}"] = "Wert zwischen 1 und 5"
    if errors:
        raise bad_request("Bitte prüfen Sie die Bewertung.", errors)
    if not body.criteria and not (body.comment or "").strip():
        raise bad_request("Bitte mindestens ein Kriterium bewerten oder einen Kommentar angeben.")
    rating = db.execute(
        select(Rating).where(Rating.application_id == app.id, Rating.user_id == principal.user.id)
    ).scalar_one_or_none()
    if rating is None:
        rating = Rating(application_id=app.id, user_id=principal.user.id)
        db.add(rating)
    rating.criteria = dict(body.criteria)
    rating.comment = (body.comment or "").strip() or None
    rating.updated_at = utcnow()
    db.flush()
    audit.record(
        db,
        "rating.saved",
        principal.actor,
        object_type="rating",
        object_id=rating.id,
        details={"application_id": str(app.id)},
    )
    db.commit()


# --------------------------------------------------------------------------- Dokumente nachreichen


@router.post("/{application_id}/documents", status_code=201)
def upload_document(
    application_id: uuid.UUID,
    file: UploadFile = File(...),
    category: str = Form(...),
    principal: Principal = Depends(require_object_permission("application.documents.upload")),
    db: Session = Depends(get_db),
) -> dict:
    """Unterlagen nachreichen (z. B. per Post eingegangen). Die Datei wird wie jede andere geprüft."""
    app = get_application(db, principal, "application.documents.upload", application_id)
    engine.ensure_not_restricted(app)
    if app.status in engine.CLOSED_STATUSES:
        raise conflict("Zu beendeten Verfahren können keine Unterlagen nachgereicht werden.")
    if category not in DOCUMENT_CATEGORIES:
        raise bad_request("Unbekannte Dokumentart.", {"category": "Unzulässiger Wert"})
    s = get_system_settings(db)
    stored = documents.store_upload(
        db,
        file.file,
        filename=file.filename,
        declared_mime=file.content_type,
        category=category,
        max_bytes=s.upload_max_file_mb * 1024 * 1024,
        submission_key=None,
        uploaded_by=principal.user.id,
    )
    doc = stored.document
    doc.application_id, doc.scan_status, doc.staging_expires_at = app.id, "pending", None
    audit.record(
        db,
        "document.uploaded",
        principal.actor,
        object_type="document",
        object_id=doc.id,
        details={"application_id": str(app.id)},
    )
    db.commit()
    trigger(SCAN)
    return {"id": str(doc.id)}
