"""Bewerbungen: Übersicht, Akte, manuelle Erfassung, Dokumente, Versandstatus.

Jede Abfrage wird über app.authz.policy gefiltert; fremde Bewerbungen sind nicht existent (404).
Statusänderungen erfolgen ausschließlich über app.workflow.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from app.api.internal.dashboard import avatar_url
from app.authn.deps import require_object_permission
from app.authz.policy import application_condition, can_application, covers_unit, get_application, get_job
from app.authz.principal import Principal
from app.core.errors import AppError, bad_request, conflict, forbidden, not_found
from app.core.time import utcnow
from app.db.session import get_db
from app.models import (
    Application,
    ApplicationDocument,
    Assignment,
    Decision,
    EmailMessage,
    FollowUp,
    Interview,
    Note,
    OrgUnit,
    PrivacyNotice,
    Rating,
    StatusHistory,
    User,
)
from app.models.applications import APPLICATION_SOURCES, DOCUMENT_CATEGORIES
from app.services import audit, documents, intake, mail_intake, outbox, richtext
from app.services.settings import get_system_settings
from app.workers.trigger import MAIL, SCAN, trigger
from app.workflow import engine
from app.workflow.transitions import CLOSED_STATUSES
from app.workflow.transitions import STATUS_LABELS as TRANSITION_STATUS_LABELS

router = APIRouter(prefix="/applications", tags=["Bewerbungen"])

STATUS_LABELS = TRANSITION_STATUS_LABELS
SOURCE_LABELS = {
    "online": "Onlineportal",
    "email": "E-Mail",
    "post": "Post",
    "persoenlich": "Persönliche Übergabe",
    "personalvermittlung": "Personalvermittlung",
    "jobportal": "Externes Jobportal",
    "sonstige": "Sonstige",
}


def _locked(scan_status: str) -> AppError:
    if scan_status == "infected":
        return AppError(423, "document_quarantined", "Die Datei wurde als Schadsoftware erkannt und gesperrt.")
    if scan_status == "error":
        return AppError(423, "document_unchecked", "Die Datei konnte nicht geprüft werden und bleibt gesperrt.")
    return AppError(423, "document_pending", "Die Datei wird noch auf Schadsoftware geprüft. Bitte später erneut.")


class ApplicationSummary(BaseModel):
    id: uuid.UUID
    number: str
    status: str
    status_label: str
    job_title: str | None
    is_initiative: bool
    # Rubrik (0.5.6), z. B. „bfd“ = Bundesfreiwilligendienst; gesetzt von der Personalabteilung
    rubric: str | None = None
    rubric_label: str | None = None
    source: str
    received_at: datetime
    due_at: datetime | None
    version: int = 0
    overdue: bool = False
    pending: bool = False
    # Name nur, wenn die Person die Akte lesen darf (Übersicht mit eingeschränkten Feldern)
    applicant_name: str | None = None
    responsible_name: str | None = None


class DocumentOut(BaseModel):
    id: uuid.UUID
    category: str
    category_label: str
    original_filename: str
    size_bytes: int
    detected_type: str
    scan_status: str
    created_at: datetime


class HistoryOut(BaseModel):
    from_status: str | None
    to_status: str
    to_label: str
    transition_key: str
    actor_name: str | None
    reason: str | None = None
    created_at: datetime


class MessageOut(BaseModel):
    id: uuid.UUID
    audience: str
    template_key: str | None
    to_address: str
    subject: str
    status: str
    attempts: int
    max_attempts: int
    next_attempt_at: datetime | None
    handed_over_at: datetime | None
    last_error: str | None
    created_at: datetime
    body_text: str = ""
    created_by: str | None = None
    has_calendar: bool = False
    is_copy: bool = False


def _message_out(db: Session, m: EmailMessage) -> MessageOut:
    out = MessageOut.model_validate(m, from_attributes=True)
    by = db.get(User, m.created_by_user_id) if m.created_by_user_id else None
    out.created_by = by.display_name if by else "System"
    out.has_calendar = bool(m.ics_content)
    out.is_copy = m.idempotency_key.startswith("erneut:")
    return out


class InterviewOut(BaseModel):
    id: uuid.UUID
    status: str
    starts_at: datetime
    duration_minutes: int
    location: str
    video_url: str | None
    contact_name: str | None
    participants: list["PersonRef"]
    invitation_pending: bool
    result: str | None
    notes: str | None
    recorded_by: "PersonRef | None"
    recorded_at: datetime | None
    cancelled_at: datetime | None
    cancel_reason: str | None
    version: int


class ApplicationDetail(ApplicationSummary):
    first_name: str
    last_name: str
    email: str | None
    phone: str | None
    street: str | None
    postal_code: str | None
    city: str | None
    country: str | None
    earliest_start_date: date | None
    desired_weekly_hours: Decimal | None
    motivation_text: str | None
    custom_fields: dict[str, Any]
    source_label: str
    source_detail: str | None
    job_posting_id: uuid.UUID | None
    owning_org_unit_id: uuid.UUID
    owning_org_unit_name: str
    privacy_notice_version: int | None
    privacy_acknowledged_at: datetime | None
    version: int
    documents: list[DocumentOut] | None
    history: list[HistoryOut]
    messages: list[MessageOut] | None
    can_requeue: bool
    can_send_messages: bool
    manual_templates: dict[str, str]
    start_date: date | None
    interviews: list[InterviewOut] | None
    can_manage_interviews: bool
    can_record_interviews: bool
    workflow: "WorkflowOut"


class PersonRef(BaseModel):
    id: uuid.UUID
    label: str
    avatar_url: str | None


class DecisionOut(BaseModel):
    id: uuid.UUID
    assignment_id: uuid.UUID | None
    type: str
    decided_by: PersonRef | None
    reason_internal: str | None
    remark: str | None
    proposed_slots: str | None
    location: str | None
    participants: str | None
    sent_directly: bool
    superseded_at: datetime | None
    created_at: datetime


class AssignmentOut(BaseModel):
    id: uuid.UUID
    org_unit_id: uuid.UUID | None
    org_unit_name: str | None
    person: PersonRef | None
    members: list[PersonRef]
    state: str
    due_at: datetime | None
    note: str | None
    assigned_by: str | None
    assigned_at: datetime
    revoked_at: datetime | None
    is_mine: bool
    decision: DecisionOut | None


class FollowUpOut(BaseModel):
    id: uuid.UUID
    due_date: date
    reason: str
    responsible: PersonRef | None
    status: str
    created_at: datetime


class NoteOut(BaseModel):
    id: uuid.UUID
    author: PersonRef | None
    text: str
    visibility: str
    created_at: datetime
    edited_at: datetime | None
    is_mine: bool


class RatingOut(BaseModel):
    user: PersonRef | None
    criteria: dict[str, int]
    comment: str | None
    updated_at: datetime
    is_mine: bool


class TransitionOption(BaseModel):
    key: str
    label: str
    targets: list[str]
    kind: str
    coupled: bool
    needs: list[str]


class DuplicateHint(BaseModel):
    count: int
    numbers: list[str]


class WorkflowOut(BaseModel):
    transitions: list[TransitionOption]
    # Einschränkung der Verarbeitung (DS-02) und Löschdatum (DS-01), seit 0.5.0
    restricted: bool = False
    retention_until: date | None = None
    pending_transition: dict[str, Any] | None
    responsible_hr: PersonRef | None
    assignments: list[AssignmentOut]
    decisions: list[DecisionOut]
    follow_ups: list[FollowUpOut]
    notes: list[NoteOut] | None
    ratings: list[RatingOut] | None
    rating_criteria: list[str]
    duplicates: DuplicateHint | None
    can_edit: bool
    can_assign: bool
    can_write_notes: bool
    can_write_hr_notes: bool
    can_rate: bool
    can_upload: bool
    can_decide: bool
    can_send_direct: bool
    can_cancel_pending: bool
    rejection_without_email: bool


def _person(db: Session, user_id: uuid.UUID | None) -> PersonRef | None:
    if user_id is None:
        return None
    user = db.get(User, user_id)
    if user is None:
        return None
    return PersonRef(id=user.id, label=user.display_name, avatar_url=avatar_url(db, user.id))


def _decision_out(db: Session, d: Decision) -> DecisionOut:
    return DecisionOut(
        id=d.id,
        assignment_id=d.assignment_id,
        type=d.type,
        decided_by=_person(db, d.decided_by),
        reason_internal=d.reason_internal,
        remark=d.remark,
        proposed_slots=d.proposed_slots,
        location=d.location,
        participants=d.participants,
        sent_directly=d.sent_directly,
        superseded_at=d.superseded_at,
        created_at=d.created_at,
    )


def _duplicates(db: Session, principal: Principal, app: Application) -> DuplicateHint | None:
    """Hinweis auf mögliche Dubletten (gleiche E-Mail-Adresse oder gleicher Name); keine Zusammenführung."""
    same = func.lower(Application.last_name) == app.last_name.lower()
    same = same & (func.lower(Application.first_name) == app.first_name.lower())
    if app.email:
        same = or_(same, func.lower(Application.email) == app.email.lower())
    total = db.execute(select(func.count()).where(Application.id != app.id, same)).scalar_one()
    if not total:
        return None
    visible = db.execute(
        select(Application.number)
        .where(Application.id != app.id, same, application_condition(principal, "application.list_summary"))
        .order_by(Application.received_at.desc())
        .limit(10)
    ).scalars()
    return DuplicateHint(count=total, numbers=list(visible))


def _workflow(db: Session, principal: Principal, app: Application) -> WorkflowOut:
    def can(perm: str) -> bool:
        return can_application(db, principal, perm, app.id)

    own_ids = {a.id for a in engine.own_assignments(db, principal, app.id)}
    decisions = list(
        db.execute(select(Decision).where(Decision.application_id == app.id).order_by(Decision.created_at)).scalars()
    )
    current = {d.assignment_id: d for d in decisions if d.superseded_at is None and d.assignment_id}
    assignments = []
    for a in db.execute(
        select(Assignment).where(Assignment.application_id == app.id).order_by(Assignment.assigned_at)
    ).scalars():
        unit = db.get(OrgUnit, a.org_unit_id) if a.org_unit_id else None
        by = db.get(User, a.assigned_by) if a.assigned_by else None
        members = [] if a.user_id else [_person(db, u.id) for u in engine.assignment_users(db, a)]
        assignments.append(
            AssignmentOut(
                id=a.id,
                org_unit_id=a.org_unit_id,
                org_unit_name=unit.name if unit else None,
                person=_person(db, a.user_id),
                members=[m for m in members if m][:12],
                state=a.state,
                due_at=a.due_at,
                note=a.note,
                assigned_by=by.display_name if by else None,
                assigned_at=a.assigned_at,
                revoked_at=a.revoked_at,
                is_mine=a.id in own_ids,
                decision=_decision_out(db, current[a.id]) if a.id in current else None,
            )
        )
    follow_ups = [
        FollowUpOut(
            id=f.id,
            due_date=f.due_date,
            reason=f.reason,
            responsible=_person(db, f.responsible_user_id),
            status=f.status,
            created_at=f.created_at,
        )
        for f in db.execute(
            select(FollowUp).where(FollowUp.application_id == app.id).order_by(FollowUp.created_at.desc())
        ).scalars()
    ]
    is_hr = can("application.transition")
    notes = None
    if can("application.notes.read"):
        stmt = select(Note).where(Note.application_id == app.id)
        if not is_hr:
            stmt = stmt.where(Note.visibility == "alle_beteiligten")
        notes = [
            NoteOut(
                id=n.id,
                author=_person(db, n.author_id),
                text=n.text,
                visibility=n.visibility,
                created_at=n.created_at,
                edited_at=n.edited_at,
                is_mine=n.author_id == principal.user.id,
            )
            for n in db.execute(stmt.order_by(Note.created_at.desc())).scalars()
        ]
    ratings = [
        RatingOut(
            user=_person(db, r.user_id),
            criteria=r.criteria,
            comment=r.comment,
            updated_at=r.updated_at,
            is_mine=r.user_id == principal.user.id,
        )
        for r in db.execute(select(Rating).where(Rating.application_id == app.id).order_by(Rating.created_at)).scalars()
    ]
    pending = app.pending_transition
    settings = get_system_settings(db)
    restricted = app.restricted_at is not None
    return WorkflowOut(
        restricted=restricted,
        retention_until=app.retention_until,
        transitions=[
            TransitionOption(
                key=t.key, label=t.label, targets=list(t.targets), kind=t.kind, coupled=t.coupled, needs=list(t.needs)
            )
            for t in engine.available_transitions(db, principal, app)
        ],
        pending_transition={**pending, "to_label": STATUS_LABELS.get(pending.get("to", ""), "")} if pending else None,
        responsible_hr=_person(db, app.responsible_hr_user_id),
        assignments=assignments,
        decisions=[_decision_out(db, d) for d in decisions],
        follow_ups=follow_ups,
        notes=notes,
        ratings=ratings,
        rating_criteria=settings.rating_criteria,
        duplicates=_duplicates(db, principal, app) if can("application.read") else None,
        can_edit=can("application.edit") and app.status not in CLOSED_STATUSES,
        can_assign=can("application.assign"),
        can_write_notes=can("application.notes.write") and not restricted,
        can_write_hr_notes=can("application.notes.write") and is_hr and not restricted,
        can_rate=can("application.ratings.write") and not restricted,
        can_upload=can("application.documents.upload") and app.status not in CLOSED_STATUSES and not restricted,
        can_decide=bool(own_ids) and can("application.decide") and app.status in ("im_fachbereich", "zurueckgestellt"),
        can_send_direct=bool(own_ids) and can("application.send_direct"),
        can_cancel_pending=bool(pending)
        and (can("application.release") or (pending or {}).get("initiated_by") == str(principal.user.id)),
        rejection_without_email=settings.rejection_without_email_enabled,
    )


def _summary(a: Application, readable: bool = False, responsible: str | None = None) -> ApplicationSummary:
    return ApplicationSummary(
        id=a.id,
        number=a.number,
        status=a.status,
        status_label=STATUS_LABELS[a.status],
        job_title=a.job_title,
        is_initiative=a.is_initiative,
        rubric=a.rubric,
        rubric_label=engine.RUBRICS.get(a.rubric) if a.rubric else None,
        source=a.source,
        received_at=a.received_at,
        due_at=a.due_at,
        version=a.version,
        overdue=bool(a.due_at and a.due_at < utcnow() and a.status not in CLOSED_STATUSES),
        pending=bool(a.pending_transition),
        applicant_name=f"{a.last_name}, {a.first_name}" if readable else None,
        responsible_name=responsible,
    )


@router.get("", response_model=list[ApplicationSummary])
def list_applications(
    status: str | None = None,
    job_posting_id: uuid.UUID | None = None,
    org_unit_id: uuid.UUID | None = None,
    responsible: str | None = None,
    overdue: bool = False,
    include_closed: bool = True,
    q: str | None = None,
    rubric: str | None = None,
    principal: Principal = Depends(require_object_permission("application.list_summary")),
    db: Session = Depends(get_db),
) -> list[ApplicationSummary]:
    readable = application_condition(principal, "application.read")
    stmt = select(Application, readable.label("readable"), User).outerjoin(
        User, User.id == Application.responsible_hr_user_id
    )
    stmt = stmt.where(application_condition(principal, "application.list_summary"))
    if status:
        stmt = stmt.where(Application.status.in_(status.split(",")))
    if not include_closed:
        stmt = stmt.where(Application.status.notin_(CLOSED_STATUSES))
    if job_posting_id:
        stmt = stmt.where(Application.job_posting_id == job_posting_id)
    if org_unit_id:
        unit = db.get(OrgUnit, org_unit_id)
        if unit is not None:
            stmt = stmt.where(
                Application.owning_org_unit_id.in_(select(OrgUnit.id).where(OrgUnit.path.startswith(unit.path)))
            )
    if responsible == "me":
        # zuständig in der Personalabteilung oder aktive Zuweisung an mich, vertretene Personen oder meine Einheiten
        users = {principal.user.id, *principal.deputized_user_ids}
        units = principal.member_unit_ids | principal.deputized_member_unit_ids
        target: ColumnElement[bool] = Assignment.user_id.in_(users)
        if units:
            target = target | (Assignment.user_id.is_(None) & Assignment.org_unit_id.in_(units))
        assigned = (
            select(Assignment.id)
            .where(Assignment.application_id == Application.id, Assignment.revoked_at.is_(None), target)
            .where(Assignment.state != "beendet")
            .exists()
        )
        stmt = stmt.where((Application.responsible_hr_user_id == principal.user.id) | assigned)
    if overdue:
        stmt = stmt.where(Application.due_at < utcnow(), Application.status.notin_(CLOSED_STATUSES))
    if rubric == "keine":
        stmt = stmt.where(Application.rubric.is_(None))
    elif rubric:
        stmt = stmt.where(Application.rubric == rubric)
    if q and q.strip():
        term = f"%{q.strip().lower()}%"
        # Namenssuche nur in Akten, die die Person lesen darf
        name = func.lower(Application.last_name + " " + Application.first_name)
        stmt = stmt.where(
            or_(
                func.lower(Application.number).like(term),
                func.lower(Application.job_title).like(term),
                readable
                & (name.like(term) | func.lower(Application.first_name + " " + Application.last_name).like(term)),
            )
        )
    rows = db.execute(stmt.order_by(Application.received_at.desc()).limit(500)).all()
    return [_summary(a, bool(r), u.display_name if u else None) for a, r, u in rows]


def _detail(db: Session, principal: Principal, app: Application) -> ApplicationDetail:
    unit = db.get(OrgUnit, app.owning_org_unit_id)
    notice = db.get(PrivacyNotice, app.privacy_notice_id) if app.privacy_notice_id else None
    docs = None
    if can_application(db, principal, "application.documents.read", app.id) or can_application(
        db, principal, "application.documents.quarantine", app.id
    ):
        docs = [
            DocumentOut(
                id=d.id,
                category=d.category,
                category_label=documents.CATEGORY_LABELS[d.category],
                original_filename=d.original_filename,
                size_bytes=d.size_bytes,
                detected_type=d.detected_type,
                scan_status=d.scan_status,
                created_at=d.created_at,
            )
            for d in db.execute(
                select(ApplicationDocument)
                .where(ApplicationDocument.application_id == app.id)
                .order_by(ApplicationDocument.created_at)
            ).scalars()
        ]
    history = [
        HistoryOut(
            from_status=h.from_status,
            to_status=h.to_status,
            to_label=STATUS_LABELS[h.to_status],
            transition_key=h.transition_key,
            actor_name=u.display_name if u else ("System" if h.actor_type == "system" else None),
            reason=h.reason,
            created_at=h.created_at,
        )
        for h, u in db.execute(
            select(StatusHistory, User)
            .outerjoin(User, User.id == StatusHistory.actor_user_id)
            .where(StatusHistory.application_id == app.id)
            .order_by(StatusHistory.id)
        ).all()
    ]
    messages = None
    if can_application(db, principal, "application.communication.read", app.id):
        messages = [
            _message_out(db, m)
            for m in db.execute(
                select(EmailMessage)
                .where(EmailMessage.application_id == app.id, EmailMessage.audience == "extern")
                .order_by(EmailMessage.created_at)
            ).scalars()
        ]
    return ApplicationDetail(
        **_summary(app).model_dump(),
        first_name=app.first_name,
        last_name=app.last_name,
        email=app.email,
        phone=app.phone,
        street=app.street,
        postal_code=app.postal_code,
        city=app.city,
        country=app.country,
        earliest_start_date=app.earliest_start_date,
        desired_weekly_hours=app.desired_weekly_hours,
        motivation_text=app.motivation_text,
        custom_fields=app.custom_fields,
        source_label=SOURCE_LABELS[app.source],
        source_detail=app.source_detail,
        job_posting_id=app.job_posting_id,
        owning_org_unit_id=app.owning_org_unit_id,
        owning_org_unit_name=unit.name if unit else "",
        privacy_notice_version=notice.version if notice else None,
        privacy_acknowledged_at=app.privacy_acknowledged_at,
        documents=docs,
        history=history,
        messages=messages,
        can_requeue=can_application(db, principal, "application.communication.send", app.id),
        can_send_messages=can_application(db, principal, "application.communication.send", app.id)
        and app.status not in CLOSED_STATUSES
        and bool(app.email),
        manual_templates=engine.manual_templates_for(app),
        start_date=app.start_date,
        interviews=_interviews(db, principal, app),
        can_manage_interviews=can_application(db, principal, "interview.manage", app.id),
        can_record_interviews=can_application(db, principal, "interview.record", app.id),
        workflow=_workflow(db, principal, app),
    )


def _interviews(db: Session, principal: Principal, app: Application) -> list[InterviewOut] | None:
    """Gesprächstermine: vollständig mit Gesprächsrecht, sonst nur Termine, an denen die Person teilnimmt."""
    full = can_application(db, principal, "interview.read", app.id)
    rows = list(
        db.execute(select(Interview).where(Interview.application_id == app.id).order_by(Interview.starts_at)).scalars()
    )
    if not full:
        rows = [iv for iv in rows if principal.user.id in (iv.participant_user_ids or [])]
        if not rows:
            return None
    out = []
    for iv in rows:
        people = [_person(db, uid) for uid in iv.participant_user_ids or []]
        out.append(
            InterviewOut(
                id=iv.id,
                status=iv.status,
                starts_at=iv.starts_at,
                duration_minutes=iv.duration_minutes,
                location=iv.location,
                video_url=iv.video_url,
                contact_name=iv.contact_name,
                participants=[p for p in people if p],
                invitation_pending=iv.invitation_pending,
                result=iv.result if full else None,
                notes=iv.notes if full else None,
                recorded_by=_person(db, iv.recorded_by) if full else None,
                recorded_at=iv.recorded_at,
                cancelled_at=iv.cancelled_at,
                cancel_reason=iv.cancel_reason if full else None,
                version=iv.version,
            )
        )
    return out


@router.get("/{application_id}", response_model=ApplicationDetail)
def get_one(
    application_id: uuid.UUID,
    principal: Principal = Depends(require_object_permission("application.read")),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    app = get_application(db, principal, "application.read", application_id)
    audit.record(db, "application.viewed", principal.actor, object_type="application", object_id=app.id)
    db.commit()
    return _detail(db, principal, app)


@router.get("/{application_id}/documents/{document_id}/download")
def download(
    application_id: uuid.UUID,
    document_id: uuid.UUID,
    principal: Principal = Depends(require_object_permission("application.documents.read")),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Nur geprüfte Dateien (AT-44). Ungeprüfte und gesperrte Dateien sind nicht abrufbar."""
    app = get_application(db, principal, "application.documents.read", application_id)
    doc = db.execute(
        select(ApplicationDocument).where(
            ApplicationDocument.id == document_id, ApplicationDocument.application_id == app.id
        )
    ).scalar_one_or_none()
    if doc is None:
        raise not_found()
    if doc.scan_status != "clean":
        raise _locked(doc.scan_status)
    path = documents.open_clean(doc)
    if not path.is_file():
        raise not_found("Die Datei ist nicht mehr vorhanden.")
    audit.record(
        db,
        "document.downloaded",
        principal.actor,
        object_type="document",
        object_id=doc.id,
        details={"application_id": str(app.id)},
    )
    db.commit()
    return FileResponse(
        path,
        media_type=documents.MEDIA_TYPES[doc.detected_type],
        filename=doc.original_filename,
        content_disposition_type="attachment",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/{application_id}/messages/{message_id}/requeue", response_model=MessageOut)
def requeue(
    application_id: uuid.UUID,
    message_id: uuid.UUID,
    principal: Principal = Depends(require_object_permission("application.communication.send")),
    db: Session = Depends(get_db),
) -> MessageOut:
    app = get_application(db, principal, "application.communication.send", application_id)
    engine.ensure_not_restricted(app)
    msg = db.execute(
        select(EmailMessage).where(EmailMessage.id == message_id, EmailMessage.application_id == app.id)
    ).scalar_one_or_none()
    if msg is None:
        raise not_found()
    if msg.status != "fehlgeschlagen":
        raise conflict("Nur fehlgeschlagene Nachrichten können erneut versendet werden.")
    outbox.requeue(db, msg)
    audit.record(db, "email.requeued", principal.actor, object_type="email_message", object_id=msg.id)
    db.commit()
    trigger(MAIL)
    return _message_out(db, msg)


@router.post("/{application_id}/messages/{message_id}/resend", response_model=MessageOut, status_code=201)
def resend(
    application_id: uuid.UUID,
    message_id: uuid.UUID,
    principal: Principal = Depends(require_object_permission("application.communication.send")),
    db: Session = Depends(get_db),
) -> MessageOut:
    """Bereits versendete Nachricht erneut senden (neue Kopie, eigener Versandstatus; P4-03)."""
    new_id = engine.resend_message(db, principal, application_id, message_id)
    db.commit()
    trigger(MAIL)
    msg = db.get(EmailMessage, new_id)
    assert msg is not None
    return _message_out(db, msg)


class ManualPreviewIn(BaseModel):
    template_key: str = Field(min_length=1, max_length=50)


class ManualMessageIn(ManualPreviewIn):
    expected_version: int
    subject: str | None = Field(default=None, max_length=300)
    body: str | None = Field(default=None, max_length=20000)


class MessagePreviewOut(BaseModel):
    template_key: str
    to_address: str | None
    subject: str
    body: str
    warnings: list[str] = []


@router.post("/{application_id}/messages/preview", response_model=MessagePreviewOut)
def manual_message_preview(
    application_id: uuid.UUID,
    body: ManualPreviewIn,
    principal: Principal = Depends(require_object_permission("application.communication.send")),
    db: Session = Depends(get_db),
) -> MessagePreviewOut:
    p = engine.manual_message_preview(db, principal, application_id, body.template_key)
    return MessagePreviewOut(
        template_key=p.template_key, to_address=p.to_address, subject=p.subject, body=p.body, warnings=p.warnings
    )


@router.post("/{application_id}/messages", response_model=MessageOut, status_code=201)
def send_message(
    application_id: uuid.UUID,
    body: ManualMessageIn,
    principal: Principal = Depends(require_object_permission("application.communication.send")),
    db: Session = Depends(get_db),
) -> MessageOut:
    """Einzelnachricht ohne Statuswechsel (z. B. Zwischenbescheid); Text vor dem Versand bearbeitbar (P4-01)."""
    override = None
    if body.subject is not None or body.body is not None:
        override = engine.MessageOverride(body.subject or "", body.body or "")
    msg_id = engine.send_manual_message(
        db, principal, application_id, body.template_key, override, body.expected_version
    )
    db.commit()
    trigger(MAIL)
    msg = db.get(EmailMessage, msg_id)
    assert msg is not None
    return _message_out(db, msg)


# --------------------------------------------------------------------------- manuelle Erfassung (BW-04)


class UploadOut(BaseModel):
    token: str
    filename: str
    size_bytes: int
    category: str


@router.post("/uploads", response_model=UploadOut, status_code=201)
def upload_for_manual(
    file: UploadFile = File(...),
    category: str = Form(...),
    submission_key: uuid.UUID = Form(...),
    principal: Principal = Depends(require_object_permission("application.create_manual")),
    db: Session = Depends(get_db),
) -> UploadOut:
    if category not in DOCUMENT_CATEGORIES:
        raise bad_request("Unbekannte Dokumentart.", {"category": "Unzulässiger Wert"})
    s = get_system_settings(db)
    count, total = documents.staging_usage(db, submission_key)
    if count >= s.upload_max_files:
        raise bad_request(f"Höchstens {s.upload_max_files} Dateien je Bewerbung.", {"file": "Zu viele Dateien"})
    max_bytes = min(s.upload_max_file_mb * 1024 * 1024, s.upload_max_total_mb * 1024 * 1024 - total)
    if max_bytes <= 0:
        raise bad_request(f"Alle Dateien zusammen dürfen höchstens {s.upload_max_total_mb} MB groß sein.")
    stored = documents.store_upload(
        db,
        file.file,
        filename=file.filename,
        declared_mime=file.content_type,
        category=category,
        max_bytes=max_bytes,
        submission_key=submission_key,
        uploaded_by=principal.user.id,
    )
    db.commit()
    d = stored.document
    return UploadOut(token=stored.token, filename=d.original_filename, size_bytes=d.size_bytes, category=category)


class MailDocumentIn(BaseModel):
    id: uuid.UUID
    category: Literal[DOCUMENT_CATEGORIES]  # type: ignore[valid-type]


class ManualIn(BaseModel):
    submission_key: uuid.UUID
    job_posting_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    source: Literal[APPLICATION_SOURCES]  # type: ignore[valid-type]
    source_detail: str | None = Field(default=None, max_length=300)
    received_at: datetime
    first_name: str = Field(min_length=1, max_length=200)
    last_name: str = Field(min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    street: str | None = Field(default=None, max_length=300)
    postal_code: str | None = Field(default=None, max_length=20)
    city: str | None = Field(default=None, max_length=200)
    country: str | None = Field(default=None, max_length=100)
    earliest_start_date: date | None = None
    desired_weekly_hours: Decimal | None = Field(default=None, ge=0, le=60, decimal_places=1)
    # Bereinigtes HTML aus dem Editor
    motivation_text: str | None = Field(default=None, max_length=20000)
    custom: dict[str, Any] = Field(default_factory=dict)
    documents: list[str] = Field(default_factory=list, max_length=30)
    privacy_provided: bool = False
    send_confirmation: bool = False
    # Rubrik (0.5.6), von der erfassenden Person gewählt; leer = keine
    rubric: Literal["bfd"] | None = None
    # Übernahme aus dem E-Mail-Eingang (0.5.2): Nachricht und die übernommenen Anhänge mit Dokumentart
    inbound_mail_id: uuid.UUID | None = None
    mail_documents: list[MailDocumentIn] = Field(default_factory=list, max_length=30)


@router.post("/manual", response_model=ApplicationSummary, status_code=201)
def create_manual(
    body: ManualIn,
    principal: Principal = Depends(require_object_permission("application.create_manual")),
    db: Session = Depends(get_db),
) -> ApplicationSummary:
    job = get_job(db, principal, "job.read", body.job_posting_id) if body.job_posting_id else None
    unit = None
    if job is None:
        if body.org_unit_id is None:
            raise bad_request(
                "Bitte eine Stelle oder – bei Initiativbewerbungen – eine Organisationseinheit wählen.",
                {"job_posting_id": "Pflichtfeld"},
            )
        unit = db.get(OrgUnit, body.org_unit_id)
        if unit is None:
            raise bad_request("Unbekannte Organisationseinheit.", {"org_unit_id": "Unbekannt"})
    target = unit if unit is not None else db.get(OrgUnit, job.responsible_department_id)  # type: ignore[union-attr]
    assert target is not None
    if not covers_unit(principal, "application.create_manual", target):
        raise forbidden("Für diese Organisationseinheit dürfen Sie keine Bewerbungen erfassen.")
    if job is not None and job.status in ("entwurf", "archiviert"):
        raise bad_request("Für diese Stelle können keine Bewerbungen erfasst werden.", {"job_posting_id": "Status"})
    mail = None
    if body.inbound_mail_id is not None:
        if not principal.holds("application.mail_intake"):
            raise forbidden("Für den E-Mail-Eingang fehlt Ihnen die Berechtigung.")
        if body.source != "email":
            raise bad_request("Aus dem E-Mail-Eingang übernommene Bewerbungen haben die Herkunft E-Mail.")
        mail = mail_intake.get_open(db, body.inbound_mail_id, lock=True)
        if mail.status != "neu":
            raise conflict("Die Nachricht wurde bereits bearbeitet.")
    app = intake.create_manual(
        db,
        job=job,
        org_unit=unit,
        person=intake.PersonData(
            first_name=body.first_name,
            last_name=body.last_name,
            email=str(body.email) if body.email else None,
            phone=body.phone,
            street=body.street,
            postal_code=body.postal_code,
            city=body.city,
            country=body.country,
            earliest_start_date=body.earliest_start_date,
            desired_weekly_hours=body.desired_weekly_hours,
            motivation_text=richtext.sanitize_optional(body.motivation_text),
            custom=body.custom,
        ),
        source=body.source,
        source_detail=body.source_detail,
        received_at=body.received_at,
        upload_tokens=body.documents,
        submission_key=body.submission_key,
        privacy_provided=body.privacy_provided,
        send_confirmation=body.send_confirmation,
        actor=principal.actor,
    )
    if body.rubric is not None:
        app.rubric = body.rubric
    if mail is not None:
        mail_intake.adopt(
            db,
            mail,
            app,
            [mail_intake.Selection(d.id, d.category) for d in body.mail_documents],
            status="uebernommen",
            actor=principal.actor,
        )
    db.commit()
    trigger(MAIL, SCAN)
    return _summary(app)


ApplicationDetail.model_rebuild()
