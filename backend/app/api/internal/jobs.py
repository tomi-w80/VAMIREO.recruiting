"""Stellenverwaltung (ST-01). Geltungsbereich: zuständiger Fachbereich der Stelle."""

import io
import uuid
from datetime import date, datetime
from typing import Literal

import segno
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.policy import covers_unit, get_job, job_condition
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, forbidden
from app.core.time import utcnow
from app.db.session import get_db
from app.models import Application, JobPosting, OrgUnit, User
from app.models.jobs import CONTRACT_TYPES
from app.services import audit, richtext
from app.services import jobs as svc
from app.services.settings import get_system_settings

router = APIRouter(prefix="/jobs", tags=["Stellen"])

_EDITABLE = (
    "title",
    "company_id",
    "facility_id",
    "department_id",
    "responsible_department_id",
    "work_location",
    "description",
    "requirements",
    "employment_scope",
    "contract_type",
    "start_date",
    "start_date_text",
    "application_deadline",
    "contact_user_id",
    "contact_display",
    "unpublish_at",
    "cv_required",
)


class JobIn(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    company_id: uuid.UUID | None = None
    facility_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    responsible_department_id: uuid.UUID
    work_location: str = Field(min_length=2, max_length=300)
    # Bereinigtes HTML aus dem Editor (app/services/richtext.py)
    description: str = Field(min_length=1, max_length=50000)
    requirements: str = Field(default="", max_length=50000)
    employment_scope: str = Field(min_length=2, max_length=200)
    contract_type: Literal[CONTRACT_TYPES]  # type: ignore[valid-type]
    start_date: date | None = None
    start_date_text: str | None = Field(default=None, max_length=100)
    application_deadline: date | None = None
    contact_user_id: uuid.UUID | None = None
    contact_display: str | None = Field(default=None, max_length=1000)
    unpublish_at: datetime | None = None
    cv_required: bool = True

    @field_validator("title", "work_location", "employment_scope")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("description")
    @classmethod
    def _description(cls, v: str) -> str:
        cleaned = richtext.sanitize(v)
        if len(richtext.text_content(cleaned)) < 10:
            raise ValueError("Bitte mindestens 10 Zeichen Text eingeben")
        return cleaned

    @field_validator("requirements")
    @classmethod
    def _requirements(cls, v: str) -> str:
        cleaned = richtext.sanitize(v)
        return cleaned if richtext.text_content(cleaned) else ""


class JobUpdate(JobIn):
    version: int


class JobOut(BaseModel):
    id: uuid.UUID
    posting_number: str
    title: str
    status: str
    status_label: str
    company_id: uuid.UUID | None
    facility_id: uuid.UUID | None
    department_id: uuid.UUID | None
    responsible_department_id: uuid.UUID
    responsible_department_name: str
    work_location: str
    description: str
    requirements: str
    employment_scope: str
    contract_type: str
    start_date: date | None
    start_date_text: str | None
    application_deadline: date | None
    contact_user_id: uuid.UUID | None
    contact_display: str | None
    publish_at: datetime | None
    unpublish_at: datetime | None
    published_at: datetime | None
    public_slug: str
    public_url: str
    cv_required: bool
    accepting: bool
    application_count: int
    created_at: datetime
    updated_at: datetime
    version: int
    can_manage: bool
    can_publish: bool
    can_archive: bool


def _public_url(db: Session, job: JobPosting) -> str:
    base = get_system_settings(db).app_base_url
    return f"{base}/karriere/stellen/{job.public_slug}"


def _out(db: Session, principal: Principal, job: JobPosting) -> JobOut:
    unit = db.get(OrgUnit, job.responsible_department_id)
    count = db.execute(select(func.count()).where(Application.job_posting_id == job.id)).scalar_one()
    data = {k: getattr(job, k) for k in JobOut.model_fields if hasattr(job, k)}
    return JobOut(
        **data,
        status_label=svc.STATUS_LABELS[job.status],
        responsible_department_name=unit.name if unit else "",
        public_url=_public_url(db, job),
        accepting=svc.is_accepting(job, utcnow()),
        application_count=count,
        can_manage=_may(db, principal, "job.manage", job),
        can_publish=_may(db, principal, "job.publish", job),
        can_archive=_may(db, principal, "job.archive", job),
    )


def _may(db: Session, principal: Principal, permission: str, job: JobPosting) -> bool:
    return (
        db.execute(select(JobPosting.id).where(JobPosting.id == job.id, job_condition(principal, permission))).first()
        is not None
    )


def _check_units(db: Session, principal: Principal, body: JobIn) -> None:
    """Die Person muss für den zuständigen Fachbereich Stellen verwalten dürfen; Bezüge müssen existieren."""
    errors: dict[str, str] = {}
    for key in ("company_id", "facility_id", "department_id", "responsible_department_id"):
        uid = getattr(body, key)
        if uid is not None and db.get(OrgUnit, uid) is None:
            errors[key] = "Unbekannte Organisationseinheit"
    if body.contact_user_id and db.get(User, body.contact_user_id) is None:
        errors["contact_user_id"] = "Unbekannte Person"
    if errors:
        raise bad_request("Bitte prüfen Sie die markierten Eingaben.", errors)
    unit = db.get(OrgUnit, body.responsible_department_id)
    assert unit is not None
    assigned_ok = any(g.scope_type == "assigned" for g in principal.grants_for("job.manage")) and (
        unit.id in principal.member_unit_ids | principal.deputized_member_unit_ids
    )
    if not (covers_unit(principal, "job.manage", unit) or assigned_ok):
        raise forbidden("Für diesen Fachbereich dürfen Sie keine Stellen verwalten.")


@router.get("", response_model=list[JobOut])
def list_jobs(
    status: str | None = None,
    principal: Principal = Depends(require_object_permission("job.read")),
    db: Session = Depends(get_db),
) -> list[JobOut]:
    stmt = select(JobPosting).where(job_condition(principal, "job.read"))
    if status and status != "alle":
        stmt = stmt.where(JobPosting.status == status)
    elif not status:
        stmt = stmt.where(JobPosting.status != "archiviert")
    rows = db.execute(stmt.order_by(JobPosting.updated_at.desc()).limit(500)).scalars()
    return [_out(db, principal, j) for j in rows]


@router.get("/{job_id}", response_model=JobOut)
def get_one(
    job_id: uuid.UUID,
    principal: Principal = Depends(require_object_permission("job.read")),
    db: Session = Depends(get_db),
) -> JobOut:
    return _out(db, principal, get_job(db, principal, "job.read", job_id))


@router.post("", response_model=JobOut, status_code=201)
def create(
    body: JobIn,
    principal: Principal = Depends(require_object_permission("job.manage")),
    db: Session = Depends(get_db),
) -> JobOut:
    _check_units(db, principal, body)
    job = JobPosting(
        id=uuid.uuid4(),
        posting_number=svc.next_posting_number(db),
        public_slug=svc.new_slug(db, body.title),
        status="entwurf",
        created_by=principal.user.id,
        **body.model_dump(include=set(_EDITABLE)),
    )
    svc.check_dates(job)
    db.add(job)
    db.flush()
    audit.record(db, "job.created", principal.actor, object_type="job", object_id=job.id, details={"title": job.title})
    db.commit()
    return _out(db, principal, job)


@router.put("/{job_id}", response_model=JobOut)
def update(
    job_id: uuid.UUID,
    body: JobUpdate,
    principal: Principal = Depends(require_object_permission("job.manage")),
    db: Session = Depends(get_db),
) -> JobOut:
    job = get_job(db, principal, "job.manage", job_id)
    if job.version != body.version:
        raise conflict()
    if job.status == "archiviert":
        raise conflict("Archivierte Stellen können nicht mehr bearbeitet werden.")
    _check_units(db, principal, body)
    changed = []
    for key in _EDITABLE:
        new = getattr(body, key)
        if getattr(job, key) != new:
            setattr(job, key, new)
            changed.append(key)
    svc.check_dates(job)
    audit.record(db, "job.updated", principal.actor, object_type="job", object_id=job.id, details={"fields": changed})
    db.commit()
    return _out(db, principal, job)


@router.post("/{job_id}/duplicate", response_model=JobOut, status_code=201)
def duplicate(
    job_id: uuid.UUID,
    principal: Principal = Depends(require_object_permission("job.manage")),
    db: Session = Depends(get_db),
) -> JobOut:
    source = get_job(db, principal, "job.read", job_id)
    copy = JobPosting(
        id=uuid.uuid4(),
        posting_number=svc.next_posting_number(db),
        public_slug=svc.new_slug(db, source.title),
        status="entwurf",
        created_by=principal.user.id,
        **{k: getattr(source, k) for k in _EDITABLE if k != "unpublish_at"},
    )
    copy.title = f"{source.title} (Kopie)"[:300]
    _check_units(db, principal, JobIn.model_validate({k: getattr(copy, k) for k in JobIn.model_fields}))
    db.add(copy)
    db.flush()
    audit.record(
        db, "job.duplicated", principal.actor, object_type="job", object_id=copy.id, details={"source": str(source.id)}
    )
    db.commit()
    return _out(db, principal, copy)


class StatusIn(BaseModel):
    action: Literal["publish", "schedule", "deactivate", "archive"]
    publish_at: datetime | None = None
    version: int


@router.post("/{job_id}/status", response_model=JobOut)
def change_status(
    job_id: uuid.UUID,
    body: StatusIn,
    principal: Principal = Depends(require_object_permission("job.read")),
    db: Session = Depends(get_db),
) -> JobOut:
    permission = "job.archive" if body.action == "archive" else "job.publish"
    if not principal.holds(permission):
        raise forbidden()
    job = get_job(db, principal, permission, job_id)
    if job.version != body.version:
        raise conflict()
    svc.change_status(db, job, body.action, principal.actor, body.publish_at)
    db.commit()
    return _out(db, principal, job)


@router.get("/{job_id}/qr.svg")
def qr_code(
    job_id: uuid.UUID,
    request: Request,
    principal: Principal = Depends(require_object_permission("job.read")),
    db: Session = Depends(get_db),
) -> Response:
    """QR-Code mit dem Link zur öffentlichen Stellenseite (ST-01, Aushang)."""
    job = get_job(db, principal, "job.read", job_id)
    url = _public_url(db, job)
    if not url.startswith("http"):
        url = str(request.base_url).rstrip("/") + url
    buf = io.BytesIO()
    segno.make(url, error="m").save(buf, kind="svg", scale=8, border=2, xmldecl=False, svgns=True)
    return Response(
        buf.getvalue(),
        media_type="image/svg+xml",
        headers={"Content-Disposition": f'inline; filename="qr-{job.posting_number}.svg"'},
    )
