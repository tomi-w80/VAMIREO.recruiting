"""Öffentliches Karriereportal: Stellen, Formular, Uploads, Absenden (BW-01 bis BW-03).

Alle Endpunkte sind bewusst ohne Anmeldung erreichbar. Sie geben nur veröffentlichte Stellen und
keine Bewerberdaten heraus. Begrenzung der Anfragen erfolgt im Reverse Proxy (OE-12).
"""

import uuid
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authn.deps import client_ip
from app.core.errors import bad_request, not_found
from app.core.time import utcnow
from app.db.session import get_db
from app.models import ApplicationDocument, BrandingAsset, FormField, JobPosting, OrgUnit, PrivacyNotice
from app.models.applications import DOCUMENT_CATEGORIES
from app.services import documents, form_config, intake, jobs, privacy, richtext
from app.services import org as org_svc
from app.services.settings import PortalLink, get_system_settings
from app.workers.trigger import MAIL, SCAN, trigger

router = APIRouter(prefix="/portal", tags=["Öffentlich: Karriereportal"])


class JobSummary(BaseModel):
    slug: str
    title: str
    company: str | None
    facility: str | None
    work_location: str
    employment_scope: str
    contract_type: str
    contract_type_label: str
    start_date: date | None
    start_date_text: str | None
    application_deadline: date | None
    published_at: str | None


class JobDetail(JobSummary):
    description: str
    requirements: str
    contact_display: str | None
    cv_required: bool


def _unit_names(db: Session, job: JobPosting) -> tuple[str | None, str | None]:
    names = {}
    for key in ("company_id", "facility_id"):
        uid = getattr(job, key)
        unit = db.get(OrgUnit, uid) if uid else None
        names[key] = unit.name if unit else None
    return names["company_id"], names["facility_id"]


def _summary(db: Session, job: JobPosting) -> dict[str, Any]:
    company, facility = _unit_names(db, job)
    return {
        "slug": job.public_slug,
        "title": job.title,
        "company": company,
        "facility": facility,
        "work_location": job.work_location,
        "employment_scope": job.employment_scope,
        "contract_type": job.contract_type,
        "contract_type_label": jobs.CONTRACT_LABELS[job.contract_type],
        "start_date": job.start_date,
        "start_date_text": job.start_date_text,
        "application_deadline": job.application_deadline,
        "published_at": job.published_at.isoformat() if job.published_at else None,
    }


@router.get("/jobs", response_model=list[JobSummary])
def list_jobs(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.execute(
        select(JobPosting)
        .where(jobs.accepting_condition(utcnow()))
        .order_by(JobPosting.published_at.desc().nulls_last(), JobPosting.title)
    ).scalars()
    return [_summary(db, j) for j in rows]


def _accepting_job(db: Session, slug: str) -> JobPosting:
    job = db.execute(select(JobPosting).where(JobPosting.public_slug == slug)).scalar_one_or_none()
    if job is None or not jobs.is_accepting(job, utcnow()):
        raise not_found("Diese Stelle ist nicht (mehr) ausgeschrieben.")
    return job


@router.get("/jobs/{slug}", response_model=JobDetail)
def job_detail(slug: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    job = _accepting_job(db, slug)
    return {
        **_summary(db, job),
        "description": job.description,
        "requirements": job.requirements,
        "contact_display": job.contact_display,
        "cv_required": job.cv_required,
    }


class FieldOut(BaseModel):
    key: str
    label: str
    help_text: str | None
    type: str
    options: list[str]
    required: bool


class PrivacyOut(BaseModel):
    id: uuid.UUID
    version: int
    title: str
    # Bereinigtes HTML (ältere Fassungen aus reinem Text umgewandelt)
    html: str
    is_draft_text: bool


def _privacy_out(notice: PrivacyNotice) -> PrivacyOut:
    return PrivacyOut(
        id=notice.id,
        version=notice.version,
        title=notice.title,
        html=privacy.as_html(notice),
        is_draft_text=notice.is_draft_text,
    )


class FormConfig(BaseModel):
    job: JobDetail | None
    initiative: bool
    fields: list[FieldOut]
    privacy: PrivacyOut
    form_token: str
    max_file_mb: int
    max_total_mb: int
    max_files: int
    categories: dict[str, str]


class CompanyOut(BaseModel):
    name: str
    street: str | None
    postal_code: str | None
    city: str | None
    phone: str | None
    email: str | None
    website: str | None


class PortalInfo(BaseModel):
    initiative_enabled: bool
    company: CompanyOut | None
    imprint_available: bool
    privacy_available: bool
    # Gestaltung der Stellenübersicht (0.5.1, sys → Einstellungen → Karriereportal)
    heading: str
    intro_html: str
    accent_color: str
    # Eigenes Portal-Logo; None = Logo der Anwendung (/api/public/v1/branding)
    logo_url: str | None
    # Rahmen wie auf der Website (0.5.7); leere Listen = Bereich ausgeblendet
    home_url: str
    band_links: list[PortalLink]
    sidebar_heading: str
    sidebar_links: list[PortalLink]
    sidebar_box_links: list[PortalLink]
    sidebar_image_url: str | None
    footer_links: list[PortalLink]
    header_contact: bool


@router.get("/info", response_model=PortalInfo)
def info(db: Session = Depends(get_db)) -> PortalInfo:
    s = get_system_settings(db)
    unit = org_svc.portal_company(db)
    logo = db.get(BrandingAsset, "portal_logo")
    side = db.get(BrandingAsset, "portal_sidebar_image")
    return PortalInfo(
        initiative_enabled=s.initiative_enabled and s.initiative_org_unit_id is not None,
        company=CompanyOut.model_validate(unit, from_attributes=True) if unit else None,
        imprint_available=privacy.current(db, "imprint") is not None,
        privacy_available=privacy.current(db, "portal") is not None,
        heading=s.portal_heading,
        intro_html=s.portal_intro_html,
        accent_color=s.portal_accent_color,
        logo_url=f"/api/public/v1/portal/logo?v={logo.sha256[:12]}" if logo else None,
        home_url=s.portal_home_url,
        band_links=s.portal_band_links,
        sidebar_heading=s.portal_sidebar_heading,
        sidebar_links=s.portal_sidebar_links,
        sidebar_box_links=s.portal_sidebar_box_links,
        sidebar_image_url=f"/api/public/v1/portal/sidebar-image?v={side.sha256[:12]}" if side else None,
        footer_links=s.portal_footer_links,
        header_contact=s.portal_header_contact,
    )


@router.get("/logo")
def portal_logo(db: Session = Depends(get_db)) -> Response:
    """Eigenes Logo des Karriereportals (sys → Einstellungen); ohne Upload 404."""
    asset = db.get(BrandingAsset, "portal_logo")
    if asset is None:
        raise not_found("Es ist kein eigenes Logo für das Karriereportal hinterlegt.")
    return Response(asset.data, media_type=asset.content_type, headers={"Cache-Control": "public, max-age=300"})


@router.get("/sidebar-image")
def portal_sidebar_image(db: Session = Depends(get_db)) -> Response:
    """Bild über der Seitennavigation des Karriereportals (sys → Organisation, 0.5.7); ohne Upload 404."""
    asset = db.get(BrandingAsset, "portal_sidebar_image")
    if asset is None:
        raise not_found("Es ist kein Bild für die Seitennavigation hinterlegt.")
    return Response(asset.data, media_type=asset.content_type, headers={"Cache-Control": "public, max-age=300"})


class LegalOut(PrivacyOut):
    published_at: str


@router.get("/legal/{kind}", response_model=LegalOut)
def legal(kind: Literal["impressum", "datenschutz"], db: Session = Depends(get_db)) -> LegalOut:
    """Impressum bzw. aktueller Datenschutzhinweis des Portals (frei gepflegt unter sys → Rechtstexte)."""
    notice = privacy.current(db, "imprint" if kind == "impressum" else "portal")
    if notice is None:
        raise not_found("Dieser Text ist noch nicht veröffentlicht.")
    assert notice.published_at is not None
    return LegalOut(**_privacy_out(notice).model_dump(), published_at=notice.published_at.isoformat())


def _fields(rows: list[FormField]) -> list[FieldOut]:
    return [
        FieldOut(
            key=f.key, label=f.label, help_text=f.help_text, type=f.type, options=list(f.options), required=f.required
        )
        for f in rows
    ]


@router.get("/form", response_model=FormConfig)
def form(job: str | None = None, initiative: bool = False, db: Session = Depends(get_db)) -> FormConfig:
    s = get_system_settings(db)
    detail = None
    job_id = None
    if initiative:
        if not (s.initiative_enabled and s.initiative_org_unit_id):
            raise not_found("Initiativbewerbungen sind derzeit nicht möglich.")
    else:
        if not job:
            raise bad_request("Bitte eine Stelle angeben.")
        detail = JobDetail.model_validate(job_detail(job, db))
        job_id = _accepting_job(db, job).id
    notice = privacy.current(db, "portal")
    if notice is None:
        raise not_found("Das Bewerbungsformular ist derzeit nicht verfügbar.")
    return FormConfig(
        job=detail,
        initiative=initiative,
        fields=_fields(form_config.active_fields(db, job_id)),
        privacy=_privacy_out(notice),
        form_token=intake.issue_form_token(),
        max_file_mb=s.upload_max_file_mb,
        max_total_mb=s.upload_max_total_mb,
        max_files=s.upload_max_files,
        categories=documents.CATEGORY_LABELS,
    )


class UploadOut(BaseModel):
    token: str
    filename: str
    size_bytes: int
    category: str


@router.post("/uploads", response_model=UploadOut, status_code=201)
def upload(
    request: Request,
    file: UploadFile = File(...),
    category: str = Form(...),
    submission_key: uuid.UUID = Form(...),
    db: Session = Depends(get_db),
) -> UploadOut:
    if category not in DOCUMENT_CATEGORIES:
        raise bad_request("Unbekannte Dokumentart.", {"category": "Unzulässiger Wert"})
    s = get_system_settings(db)
    count, total = documents.staging_usage(db, submission_key)
    if count >= s.upload_max_files:
        raise bad_request(f"Höchstens {s.upload_max_files} Dateien je Bewerbung.", {"file": "Zu viele Dateien"})
    remaining = s.upload_max_total_mb * 1024 * 1024 - total
    max_bytes = min(s.upload_max_file_mb * 1024 * 1024, remaining)
    if max_bytes <= 0:
        raise bad_request(
            f"Alle Dateien zusammen dürfen höchstens {s.upload_max_total_mb} MB groß sein.", {"file": "Zu groß"}
        )
    stored = documents.store_upload(
        db,
        file.file,
        filename=file.filename,
        declared_mime=file.content_type,
        category=category,
        max_bytes=max_bytes,
        submission_key=submission_key,
        uploaded_by=None,
    )
    db.commit()
    doc = stored.document
    return UploadOut(token=stored.token, filename=doc.original_filename, size_bytes=doc.size_bytes, category=category)


class DiscardIn(BaseModel):
    token: str = Field(min_length=10, max_length=100)
    submission_key: uuid.UUID


@router.post("/uploads/discard", status_code=204)
def discard(body: DiscardIn, db: Session = Depends(get_db)) -> None:
    doc = db.execute(
        select(ApplicationDocument).where(
            ApplicationDocument.upload_token_hash == documents.hash_token(body.token),
            ApplicationDocument.submission_key == body.submission_key,
            ApplicationDocument.application_id.is_(None),
        )
    ).scalar_one_or_none()
    if doc is not None:
        documents.discard_staged(db, doc)
        db.commit()


def _opt(v: str | None) -> str | None:
    return v.strip() or None if isinstance(v, str) else v


class ApplicationIn(BaseModel):
    job: str | None = Field(default=None, max_length=120)
    initiative: bool = False
    submission_key: uuid.UUID
    form_token: str = Field(max_length=100)
    website: str | None = Field(default=None, max_length=200)  # Honeypot, für Menschen unsichtbar
    first_name: str = Field(min_length=1, max_length=200)
    last_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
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
    privacy_notice_id: uuid.UUID
    privacy_acknowledged: bool

    @field_validator("first_name", "last_name")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Pflichtfeld")
        return v.strip()

    @field_validator("phone", "street", "postal_code", "city", "country", "motivation_text")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        return _opt(v)


class SubmitOut(BaseModel):
    number: str


@router.post("/applications", response_model=SubmitOut, status_code=201)
def submit(body: ApplicationIn, request: Request, db: Session = Depends(get_db)) -> SubmitOut:
    result = intake.submit_online(
        db,
        job_slug=body.job,
        initiative=body.initiative,
        person=intake.PersonData(
            first_name=body.first_name,
            last_name=body.last_name,
            email=str(body.email),
            phone=body.phone,
            street=body.street,
            postal_code=body.postal_code,
            city=body.city,
            country=body.country,
            earliest_start_date=body.earliest_start_date,
            desired_weekly_hours=body.desired_weekly_hours,
            # Bewerbende geben reinen Text ein; gespeichert wird gleichwertiges, maskiertes HTML.
            motivation_text=richtext.plain_to_html(body.motivation_text) if body.motivation_text else None,
            custom=body.custom,
        ),
        upload_tokens=body.documents,
        submission_key=body.submission_key,
        privacy_notice_id=body.privacy_notice_id,
        privacy_acknowledged=body.privacy_acknowledged,
        form_token=body.form_token,
        honeypot=body.website,
        ip=client_ip(request),
    )
    if not result.duplicate:
        trigger(MAIL, SCAN)
    return SubmitOut(number=result.number)
