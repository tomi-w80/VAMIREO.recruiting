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
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.policy import application_condition, can_application, covers_unit, get_application, get_job
from app.authz.principal import Principal
from app.core.errors import AppError, bad_request, conflict, forbidden, not_found
from app.db.session import get_db
from app.models import (
    Application,
    ApplicationDocument,
    EmailMessage,
    OrgUnit,
    PrivacyNotice,
    StatusHistory,
    User,
)
from app.models.applications import APPLICATION_SOURCES, DOCUMENT_CATEGORIES
from app.services import audit, documents, intake, outbox
from app.services.settings import get_system_settings
from app.workers.trigger import MAIL, SCAN, trigger

router = APIRouter(prefix="/applications", tags=["Bewerbungen"])

STATUS_LABELS = {
    "neu_eingegangen": "Neu eingegangen",
    "in_pruefung": "In Prüfung",
    "unterlagen_angefordert": "Unterlagen angefordert",
    "im_fachbereich": "Im Fachbereich",
    "einladung_vorgeschlagen": "Einladung vorgeschlagen",
    "ablehnung_vorgeschlagen": "Ablehnung vorgeschlagen",
    "zurueckgestellt": "Zurückgestellt",
    "eingeladen": "Eingeladen",
    "gespraech_durchgefuehrt": "Gespräch durchgeführt",
    "in_entscheidungsfindung": "In Entscheidungsfindung",
    "zusage_erteilt": "Zusage erteilt",
    "eingestellt": "Eingestellt",
    "abgelehnt": "Abgelehnt",
    "zurueckgezogen": "Zurückgezogen",
    "abgeschlossen": "Abgeschlossen",
}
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
    source: str
    received_at: datetime
    due_at: datetime | None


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


def _summary(a: Application) -> ApplicationSummary:
    return ApplicationSummary(
        id=a.id,
        number=a.number,
        status=a.status,
        status_label=STATUS_LABELS[a.status],
        job_title=a.job_title,
        is_initiative=a.is_initiative,
        source=a.source,
        received_at=a.received_at,
        due_at=a.due_at,
    )


@router.get("", response_model=list[ApplicationSummary])
def list_applications(
    status: str | None = None,
    job_posting_id: uuid.UUID | None = None,
    q: str | None = None,
    principal: Principal = Depends(require_object_permission("application.list_summary")),
    db: Session = Depends(get_db),
) -> list[ApplicationSummary]:
    stmt = select(Application).where(application_condition(principal, "application.list_summary"))
    if status:
        stmt = stmt.where(Application.status == status)
    if job_posting_id:
        stmt = stmt.where(Application.job_posting_id == job_posting_id)
    if q and q.strip():
        term = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Application.number).like(term),
                func.lower(Application.job_title).like(term),
            )
        )
    rows = db.execute(stmt.order_by(Application.received_at.desc()).limit(500)).scalars()
    return [_summary(a) for a in rows]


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
            actor_name=u.display_name if u else None,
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
            MessageOut.model_validate(m, from_attributes=True)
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
        version=app.version,
        documents=docs,
        history=history,
        messages=messages,
        can_requeue=can_application(db, principal, "application.communication.send", app.id),
    )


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
    return MessageOut.model_validate(msg, from_attributes=True)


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
    motivation_text: str | None = Field(default=None, max_length=5000)
    custom: dict[str, Any] = Field(default_factory=dict)
    documents: list[str] = Field(default_factory=list, max_length=30)
    privacy_provided: bool = False
    send_confirmation: bool = False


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
            motivation_text=body.motivation_text,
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
    db.commit()
    trigger(MAIL, SCAN)
    return _summary(app)
