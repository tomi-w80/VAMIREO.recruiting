"""Konfiguration des Bewerbungseingangs: E-Mail-Vorlagen, Formularfelder, Datenschutzhinweise."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.authn.deps import require_system
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, not_found
from app.core.time import utcnow
from app.db.session import get_db
from app.models import EmailTemplate, FormField, JobPosting, PrivacyNotice
from app.models.intake import FORM_FIELD_TYPES
from app.services import audit, privacy, richtext, templates

router = APIRouter(prefix="/admin", tags=["Administration: Bewerbungseingang"])
_templates = require_system("config.templates.manage")
_form = require_system("config.form.manage")
_privacy = require_system("config.privacy_notices.manage")


# --------------------------------------------------------------------------- E-Mail-Vorlagen


class TemplateOut(BaseModel):
    id: uuid.UUID
    key: str
    name: str
    audience: str
    subject: str
    body_text: str
    required_placeholders: list[str]
    updated_at: datetime
    version: int


class TemplateIn(BaseModel):
    version: int
    subject: str = Field(min_length=3, max_length=300)
    body_text: str = Field(min_length=10, max_length=20000)


class TemplateCatalog(BaseModel):
    templates: list[TemplateOut]
    placeholders: dict[str, str]


@router.get("/email-templates", response_model=TemplateCatalog)
def list_templates(_: Principal = Depends(_templates), db: Session = Depends(get_db)) -> TemplateCatalog:
    rows = db.execute(select(EmailTemplate).order_by(EmailTemplate.name)).scalars()
    return TemplateCatalog(
        templates=[TemplateOut.model_validate(t, from_attributes=True) for t in rows],
        placeholders=templates.PLACEHOLDERS,
    )


class TemplatePreviewIn(BaseModel):
    subject: str = Field(min_length=1, max_length=300)
    body_text: str = Field(min_length=1, max_length=20000)


class TemplatePreviewOut(BaseModel):
    subject: str
    body: str


@router.post("/email-templates/{template_id}/preview", response_model=TemplatePreviewOut)
def preview_template(
    template_id: uuid.UUID, body: TemplatePreviewIn, _: Principal = Depends(_templates), db: Session = Depends(get_db)
) -> TemplatePreviewOut:
    """Vorschau des bearbeiteten Texts mit fiktiven Beispieldaten; prüft dieselben Regeln wie das Speichern."""
    t = db.get(EmailTemplate, template_id)
    if t is None:
        raise not_found()
    templates.validate_template(body.subject, body.body_text, t.required_placeholders, t.audience)
    subject, text = templates.preview_text(body.subject, body.body_text)
    return TemplatePreviewOut(subject=subject, body=text)


@router.put("/email-templates/{template_id}", response_model=TemplateOut)
def update_template(
    template_id: uuid.UUID, body: TemplateIn, actor: Principal = Depends(_templates), db: Session = Depends(get_db)
) -> TemplateOut:
    t = db.get(EmailTemplate, template_id)
    if t is None:
        raise not_found()
    if t.version != body.version:
        raise conflict()
    templates.validate_template(body.subject, body.body_text, t.required_placeholders, t.audience)
    t.subject, t.body_text, t.updated_by = body.subject.strip(), body.body_text, actor.user.id
    db.flush()
    audit.record(
        db, "config.template.updated", actor.actor, object_type="email_template", object_id=t.id, details={"key": t.key}
    )
    db.commit()
    return TemplateOut.model_validate(t, from_attributes=True)


# --------------------------------------------------------------------------- Formularfelder (BW-01.4)


class FormFieldOut(BaseModel):
    id: uuid.UUID
    job_posting_id: uuid.UUID | None
    key: str
    label: str
    help_text: str | None
    type: str
    options: list[str]
    required: bool
    sort_order: int
    active: bool
    version: int


class FormFieldIn(BaseModel):
    job_posting_id: uuid.UUID | None = None
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{1,39}$")
    label: str = Field(min_length=2, max_length=200)
    help_text: str | None = Field(default=None, max_length=500)
    type: Literal[FORM_FIELD_TYPES]  # type: ignore[valid-type]
    options: list[str] = Field(default_factory=list, max_length=50)
    required: bool = False
    sort_order: int = Field(default=0, ge=0, le=1000)
    active: bool = True

    @field_validator("options")
    @classmethod
    def _options(cls, v: list[str]) -> list[str]:
        cleaned = [o.strip() for o in v if o.strip()]
        if len(set(cleaned)) != len(cleaned) or any(len(o) > 200 for o in cleaned):
            raise ValueError("Auswahlwerte müssen eindeutig und höchstens 200 Zeichen lang sein")
        return cleaned


class FormFieldUpdate(FormFieldIn):
    version: int


# Felder, die bereits fester Bestandteil des Formulars sind, und besonders schutzwürdige Angaben,
# die nicht als Pflichtfeld abgefragt werden sollen (BW-01, Datensparsamkeit).
_RESERVED = {"first_name", "last_name", "email", "phone", "street", "postal_code", "city", "country"}


def _check_field(db: Session, body: FormFieldIn) -> None:
    if body.key in _RESERVED:
        raise bad_request("Dieser Schlüssel ist bereits ein Standardfeld.", {"key": "Reserviert"})
    if body.type == "select" and len(body.options) < 2:
        raise bad_request("Auswahlfelder brauchen mindestens zwei Werte.", {"options": "Mindestens zwei Werte"})
    if body.type != "select" and body.options:
        raise bad_request("Auswahlwerte sind nur bei Auswahlfeldern zulässig.", {"options": "Nicht zulässig"})
    if body.job_posting_id and db.get(JobPosting, body.job_posting_id) is None:
        raise bad_request("Unbekannte Stelle.", {"job_posting_id": "Unbekannt"})


@router.get("/form-fields", response_model=list[FormFieldOut])
def list_fields(_: Principal = Depends(_form), db: Session = Depends(get_db)) -> list[FormFieldOut]:
    rows = db.execute(
        select(FormField).order_by(FormField.job_posting_id.nulls_first(), FormField.sort_order)
    ).scalars()
    return [FormFieldOut.model_validate(f, from_attributes=True) for f in rows]


@router.post("/form-fields", response_model=FormFieldOut, status_code=201)
def create_field(body: FormFieldIn, actor: Principal = Depends(_form), db: Session = Depends(get_db)) -> FormFieldOut:
    _check_field(db, body)
    field = FormField(id=uuid.uuid4(), **body.model_dump())
    db.add(field)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise bad_request("Der Schlüssel ist bereits vergeben.", {"key": "Bereits vergeben"}) from None
    audit.record(
        db,
        "config.form_field.created",
        actor.actor,
        object_type="form_field",
        object_id=field.id,
        details={"key": field.key},
    )
    db.commit()
    return FormFieldOut.model_validate(field, from_attributes=True)


@router.put("/form-fields/{field_id}", response_model=FormFieldOut)
def update_field(
    field_id: uuid.UUID, body: FormFieldUpdate, actor: Principal = Depends(_form), db: Session = Depends(get_db)
) -> FormFieldOut:
    field = db.get(FormField, field_id)
    if field is None:
        raise not_found()
    if field.version != body.version:
        raise conflict()
    if body.key != field.key or body.job_posting_id != field.job_posting_id:
        raise bad_request("Schlüssel und Stellenbezug können nachträglich nicht geändert werden.", {"key": "Fest"})
    _check_field(db, body)
    for k, v in body.model_dump(exclude={"version"}).items():
        setattr(field, k, v)
    db.flush()
    audit.record(
        db,
        "config.form_field.updated",
        actor.actor,
        object_type="form_field",
        object_id=field.id,
        details={"key": field.key},
    )
    db.commit()
    return FormFieldOut.model_validate(field, from_attributes=True)


# --------------------------------------------------------------------------- Datenschutzhinweise (DS-02.3)


class PrivacyNoticeOut(BaseModel):
    id: uuid.UUID
    scope: str
    version: int
    title: str
    text: str
    text_format: str
    html: str
    is_draft_text: bool
    published_at: datetime | None
    current: bool


class PrivacyNoticeIn(BaseModel):
    # imprint = Impressum des Karriereportals (frei gepflegt, versioniert wie die Datenschutzhinweise)
    scope: Literal["portal", "manual", "imprint"]
    title: str = Field(min_length=3, max_length=200)
    # Bereinigtes HTML aus dem Editor
    text: str = Field(min_length=1, max_length=200_000)
    is_draft_text: bool = False

    @field_validator("text")
    @classmethod
    def _text(cls, v: str) -> str:
        cleaned = richtext.sanitize(v)
        if len(richtext.text_content(cleaned)) < 50:
            raise ValueError("Bitte mindestens 50 Zeichen Text eingeben")
        return cleaned


@router.get("/privacy-notices", response_model=list[PrivacyNoticeOut])
def list_notices(_: Principal = Depends(_privacy), db: Session = Depends(get_db)) -> list[PrivacyNoticeOut]:
    rows = list(db.execute(select(PrivacyNotice).order_by(PrivacyNotice.scope, PrivacyNotice.version.desc())).scalars())
    latest: dict[str, int] = {}
    for n in rows:
        if n.published_at is not None:
            latest.setdefault(n.scope, n.version)
    return [
        PrivacyNoticeOut(
            id=n.id,
            scope=n.scope,
            version=n.version,
            title=n.title,
            text=n.text,
            text_format=n.text_format,
            html=privacy.as_html(n),
            is_draft_text=n.is_draft_text,
            published_at=n.published_at,
            current=latest.get(n.scope) == n.version,
        )
        for n in rows
    ]


@router.post("/privacy-notices", response_model=PrivacyNoticeOut, status_code=201)
def publish_notice(
    body: PrivacyNoticeIn, actor: Principal = Depends(_privacy), db: Session = Depends(get_db)
) -> PrivacyNoticeOut:
    """Veröffentlicht eine neue Fassung. Frühere Fassungen bleiben unverändert erhalten (Nachweis je Bewerbung)."""
    version = (
        db.execute(
            select(func.coalesce(func.max(PrivacyNotice.version), 0)).where(PrivacyNotice.scope == body.scope)
        ).scalar_one()
        + 1
    )
    notice = PrivacyNotice(
        id=uuid.uuid4(),
        scope=body.scope,
        version=version,
        title=body.title.strip(),
        text=body.text,
        text_format="html",
        is_draft_text=body.is_draft_text,
        published_at=utcnow(),
        published_by=actor.user.id,
    )
    db.add(notice)
    db.flush()
    audit.record(
        db,
        "config.privacy_notice.published",
        actor.actor,
        object_type="privacy_notice",
        object_id=notice.id,
        details={"scope": notice.scope, "version": version},
    )
    db.commit()
    return PrivacyNoticeOut(
        id=notice.id,
        scope=notice.scope,
        version=notice.version,
        title=notice.title,
        text=notice.text,
        text_format=notice.text_format,
        html=privacy.as_html(notice),
        is_draft_text=notice.is_draft_text,
        published_at=notice.published_at,
        current=True,
    )
