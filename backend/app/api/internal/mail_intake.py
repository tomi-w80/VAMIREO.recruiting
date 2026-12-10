"""E-Mail-Eingang (0.5.2): Nachrichten des Bewerbungspostfachs sichten, zuordnen, verwerfen.

Die Übernahme als neue Bewerbung läuft über die manuelle Erfassung (POST /applications/manual mit
`inbound_mail_id`). Vorschläge für Stelle und bestehende Bewerbung beruhen nur auf einfachen
Textvergleichen (Stellentitel im Betreff, Absenderadresse, Bewerbungsnummer); entschieden wird immer
von einer Person (Pflichtenheft §24.3).
"""

import re
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.policy import application_condition, get_application, job_condition
from app.authz.principal import Principal
from app.core.errors import AppError, conflict, not_found
from app.db.session import get_db
from app.models import Application, ApplicationDocument, InboundMail, JobPosting
from app.models.applications import DOCUMENT_CATEGORIES
from app.services import audit, documents, mail_intake
from app.workflow import engine

router = APIRouter(prefix="/mail-intake", tags=["E-Mail-Eingang"])
PERMISSION = "application.mail_intake"
_perm = require_object_permission(PERMISSION)
# Bewerbungsnummern wie BW-2026-000123 (Format nach OE-17)
_NUMBER = re.compile(r"\b[A-Z]{2,5}-\d[\d-]{3,14}\d\b")


class AttachmentOut(BaseModel):
    id: uuid.UUID
    filename: str
    size_bytes: int
    detected_type: str
    scan_status: str


class RejectedOut(BaseModel):
    filename: str
    reason: str


class MailSummary(BaseModel):
    id: uuid.UUID
    status: str
    received_at: datetime
    from_name: str | None
    from_address: str | None
    subject: str | None
    attachment_count: int
    rejected_count: int
    blocked_count: int
    discard_reason: str | None
    discard_label: str | None
    purge_after: datetime | None


class JobSuggestion(BaseModel):
    id: uuid.UUID
    title: str


class ApplicationSuggestion(BaseModel):
    id: uuid.UUID
    number: str
    name: str
    job_title: str | None
    status: str
    reason: str


class MailDetail(MailSummary):
    body_text: str | None
    body_truncated: bool
    attachments: list[AttachmentOut]
    rejected_attachments: list[RejectedOut]
    suggested_jobs: list[JobSuggestion]
    suggested_applications: list[ApplicationSuggestion]
    can_attach: bool


class MailList(BaseModel):
    items: list[MailSummary]
    open_count: int
    discarded_count: int


class CountOut(BaseModel):
    open_count: int


def _counts(db: Session, mail_ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[int, int]]:
    if not mail_ids:
        return {}
    rows = db.execute(
        select(
            ApplicationDocument.inbound_mail_id,
            func.count(),
            func.count().filter(ApplicationDocument.scan_status.in_(("infected", "error"))),
        )
        .where(ApplicationDocument.inbound_mail_id.in_(mail_ids))
        .group_by(ApplicationDocument.inbound_mail_id)
    ).all()
    return {r[0]: (int(r[1]), int(r[2])) for r in rows if r[0] is not None}


def _summary(mail: InboundMail, counts: tuple[int, int]) -> MailSummary:
    return MailSummary(
        id=mail.id,
        status=mail.status,
        received_at=mail.received_at,
        from_name=mail.from_name,
        from_address=mail.from_address,
        subject=mail.subject,
        attachment_count=counts[0],
        rejected_count=len(mail.rejected_attachments or []),
        blocked_count=counts[1],
        discard_reason=mail.discard_reason,
        discard_label=mail_intake.DISCARD_LABELS.get(mail.discard_reason or ""),
        purge_after=mail.purge_after,
    )


@router.get("/count", response_model=CountOut)
def count(_: Principal = Depends(_perm), db: Session = Depends(get_db)) -> CountOut:
    return CountOut(open_count=mail_intake.open_count(db))


@router.get("", response_model=MailList)
def list_mails(
    status: Literal["neu", "verworfen"] = Query("neu"),
    _: Principal = Depends(_perm),
    db: Session = Depends(get_db),
) -> MailList:
    mails = list(
        db.execute(
            select(InboundMail)
            .where(InboundMail.status == status)
            .order_by(InboundMail.received_at.desc() if status == "neu" else InboundMail.processed_at.desc())
            .limit(500)
        ).scalars()
    )
    counts = _counts(db, [m.id for m in mails])
    discarded = db.execute(
        select(func.count()).select_from(InboundMail).where(InboundMail.status == "verworfen")
    ).scalar()
    return MailList(
        items=[_summary(m, counts.get(m.id, (0, 0))) for m in mails],
        open_count=mail_intake.open_count(db),
        discarded_count=int(discarded or 0),
    )


def _norm(value: str) -> str:
    value = re.sub(r"\((m|w|d|x)(/(m|w|d|x))*\)", " ", value.lower())
    return " ".join(re.sub(r"[^\wäöüß]+", " ", value).split())


def _job_suggestions(db: Session, principal: Principal, mail: InboundMail) -> list[JobSuggestion]:
    haystack = _norm(f"{mail.subject or ''} {(mail.body_text or '')[:3000]}")
    if not haystack:
        return []
    jobs = db.execute(
        select(JobPosting)
        .where(JobPosting.status.notin_(("entwurf", "archiviert")), job_condition(principal, "job.read"))
        .order_by(JobPosting.title)
    ).scalars()
    found = []
    for job in jobs:
        title = _norm(job.title)
        if len(title) >= 4 and title in haystack:
            found.append(JobSuggestion(id=job.id, title=job.title))
    return found[:5]


def _application_suggestions(db: Session, principal: Principal, mail: InboundMail) -> list[ApplicationSuggestion]:
    numbers = set(_NUMBER.findall(f"{mail.subject or ''} {(mail.body_text or '')[:5000]}"))
    conditions = []
    if mail.from_address:
        conditions.append(func.lower(Application.email) == mail.from_address.lower())
    if numbers:
        conditions.append(Application.number.in_(numbers))
    if not conditions:
        return []
    apps = db.execute(
        select(Application)
        .where(
            or_(*conditions),
            Application.status.notin_(engine.CLOSED_STATUSES),
            application_condition(principal, "application.documents.upload"),
        )
        .order_by(Application.received_at.desc())
        .limit(10)
    ).scalars()
    result = []
    for a in apps:
        reason = "Bewerbungsnummer in der Nachricht" if a.number in numbers else "Gleiche Absenderadresse"
        result.append(
            ApplicationSuggestion(
                id=a.id,
                number=a.number,
                name=f"{a.first_name} {a.last_name}".strip(),
                job_title=a.job_title,
                status=a.status,
                reason=reason,
            )
        )
    return result


@router.get("/{mail_id}", response_model=MailDetail)
def detail(mail_id: uuid.UUID, principal: Principal = Depends(_perm), db: Session = Depends(get_db)) -> MailDetail:
    mail = mail_intake.get_open(db, mail_id)
    if mail.status not in ("neu", "verworfen"):
        raise not_found("Die Nachricht wurde bereits übernommen.")
    docs = mail_intake.attachments_of(db, mail.id)
    blocked = sum(1 for d in docs if d.scan_status in ("infected", "error"))
    base = _summary(mail, (len(docs), blocked))
    audit.record(db, "mail_intake.viewed", principal.actor, object_type="inbound_mail", object_id=mail.id)
    db.commit()
    return MailDetail(
        **base.model_dump(),
        body_text=mail.body_text,
        body_truncated=mail.body_truncated,
        attachments=[
            AttachmentOut(
                id=d.id,
                filename=d.original_filename,
                size_bytes=d.size_bytes,
                detected_type=d.detected_type,
                scan_status=d.scan_status,
            )
            for d in docs
        ],
        rejected_attachments=[RejectedOut(**r) for r in (mail.rejected_attachments or [])],
        suggested_jobs=_job_suggestions(db, principal, mail) if mail.status == "neu" else [],
        suggested_applications=_application_suggestions(db, principal, mail) if mail.status == "neu" else [],
        can_attach=principal.holds("application.documents.upload"),
    )


@router.get("/{mail_id}/attachments/{document_id}/download")
def download(
    mail_id: uuid.UUID,
    document_id: uuid.UUID,
    principal: Principal = Depends(_perm),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Nur geprüfte Anhänge; ungeprüfte und gesperrte Dateien sind nicht abrufbar (wie AT-44)."""
    doc = db.execute(
        select(ApplicationDocument).where(
            ApplicationDocument.id == document_id, ApplicationDocument.inbound_mail_id == mail_id
        )
    ).scalar_one_or_none()
    if doc is None:
        raise not_found()
    if doc.scan_status != "clean":
        raise AppError(
            409,
            "document_locked",
            "Der Anhang wird noch auf Viren geprüft."
            if doc.scan_status == "pending"
            else "Der Anhang ist gesperrt und kann nicht geöffnet werden.",
        )
    path = documents.open_clean(doc)
    if not path.is_file():
        raise not_found("Die Datei ist nicht mehr vorhanden.")
    audit.record(
        db,
        "mail_intake.attachment_downloaded",
        principal.actor,
        object_type="document",
        object_id=doc.id,
        details={"inbound_mail_id": str(mail_id)},
    )
    db.commit()
    return FileResponse(
        path,
        media_type=documents.MEDIA_TYPES[doc.detected_type],
        filename=doc.original_filename,
        content_disposition_type="attachment",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


class DiscardIn(BaseModel):
    reason: Literal["keine_bewerbung", "spam", "doppelt"]


@router.post("/{mail_id}/discard", response_model=MailSummary)
def discard(
    mail_id: uuid.UUID, body: DiscardIn, principal: Principal = Depends(_perm), db: Session = Depends(get_db)
) -> MailSummary:
    mail = mail_intake.get_open(db, mail_id, lock=True)
    mail_intake.discard(db, mail, body.reason, principal.actor)
    db.commit()
    return _summary(mail, _counts(db, [mail.id]).get(mail.id, (0, 0)))


@router.post("/{mail_id}/restore", response_model=MailSummary)
def restore(mail_id: uuid.UUID, principal: Principal = Depends(_perm), db: Session = Depends(get_db)) -> MailSummary:
    mail = mail_intake.get_open(db, mail_id, lock=True)
    mail_intake.restore(db, mail, principal.actor)
    db.commit()
    return _summary(mail, _counts(db, [mail.id]).get(mail.id, (0, 0)))


class DocumentSelection(BaseModel):
    id: uuid.UUID
    category: Literal[DOCUMENT_CATEGORIES]  # type: ignore[valid-type]


class AttachIn(BaseModel):
    application_id: uuid.UUID
    documents: list[DocumentSelection] = Field(default_factory=list, max_length=30)


class AttachOut(BaseModel):
    application_id: uuid.UUID
    number: str
    documents: int


@router.post("/{mail_id}/attach", response_model=AttachOut)
def attach(
    mail_id: uuid.UUID,
    body: AttachIn,
    principal: Principal = Depends(require_object_permission("application.documents.upload")),
    db: Session = Depends(get_db),
) -> AttachOut:
    """Anhänge einer Nachricht als nachgereichte Unterlagen einer bestehenden Bewerbung zuordnen."""
    if not principal.holds(PERMISSION):
        raise not_found()
    app = get_application(db, principal, "application.documents.upload", body.application_id)
    engine.ensure_not_restricted(app)
    if app.status in engine.CLOSED_STATUSES:
        raise conflict("Zu beendeten Verfahren können keine Unterlagen nachgereicht werden.")
    mail = mail_intake.get_open(db, mail_id, lock=True)
    adopted = mail_intake.adopt(
        db,
        mail,
        app,
        [mail_intake.Selection(d.id, d.category) for d in body.documents],
        status="zugeordnet",
        actor=principal.actor,
    )
    for doc in adopted:
        audit.record(
            db,
            "document.uploaded",
            principal.actor,
            object_type="document",
            object_id=doc.id,
            details={"application_id": str(app.id), "source": "mail_intake"},
        )
    db.commit()
    return AttachOut(application_id=app.id, number=app.number, documents=len(adopted))
