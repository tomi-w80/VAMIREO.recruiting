"""Konfiguration des Bewerbungseingangs: Zusatzfelder, Datenschutzhinweise, Nummernkreis."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._types import check_in, created_at, uuid_pk

FORM_FIELD_TYPES = ("text", "textarea", "date", "number", "select", "checkbox")
PRIVACY_SCOPES = ("portal", "manual", "pool_consent", "imprint")
# Textformat: "text" (Fassungen vor 0.3.1, reiner Text) oder "html" (bereinigtes HTML aus dem Editor)
TEXT_FORMATS = ("text", "html")


class FormField(Base):
    """Zusätzliches Formularfeld (BW-01.4). Ohne Stellenbezug gilt es für alle Stellen und Initiativbewerbungen."""

    __tablename__ = "form_fields"
    __table_args__ = (
        CheckConstraint(check_in("type", FORM_FIELD_TYPES), name="type"),
        CheckConstraint("key ~ '^[a-z][a-z0-9_]{1,39}$'", name="key_format"),
        UniqueConstraint("job_posting_id", "key", name="uq_form_fields_job_key", postgresql_nulls_not_distinct=True),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    job_posting_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("job_postings.id", ondelete="CASCADE"))
    key: Mapped[str] = mapped_column(String(40), nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    help_text: Mapped[str | None] = mapped_column(String(500))
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    options: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = created_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class PrivacyNotice(Base):
    """Versionierte Datenschutzhinweise (DS-02.3) und Impressum. Nach der Veröffentlichung unveränderlich."""

    __tablename__ = "privacy_notices"
    __table_args__ = (
        CheckConstraint(check_in("scope", PRIVACY_SCOPES), name="scope"),
        CheckConstraint(check_in("text_format", TEXT_FORMATS), name="text_format"),
        UniqueConstraint("scope", "version", name="uq_privacy_notices_scope_version"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    scope: Mapped[str] = mapped_column(String(20), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    # Veröffentlichte Fassungen bleiben unverändert; ältere reine Textfassungen behalten "text".
    text_format: Mapped[str] = mapped_column(String(10), nullable=False, default="html")
    is_draft_text: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()


class NumberRange(Base):
    """Fortlaufende Bewerbungsnummern je Eingangsjahr (OE-17). Vergabe unter Zeilensperre."""

    __tablename__ = "number_ranges"
    scope: Mapped[str] = mapped_column(String(30), primary_key=True)
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_value: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
