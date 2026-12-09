"""Bewerbungen, Dokumente, Zuweisungen, Statushistorie, Aufgaben (docs/DATENMODELL.md §3.5).

Statusänderungen erfolgen ausschließlich über app.workflow.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._types import check_in, created_at, updated_at, uuid_pk

APPLICATION_STATUSES = (
    "neu_eingegangen",
    "in_pruefung",
    "unterlagen_angefordert",
    "im_fachbereich",
    "einladung_vorgeschlagen",
    "ablehnung_vorgeschlagen",
    "zurueckgestellt",
    "eingeladen",
    "gespraech_durchgefuehrt",
    "in_entscheidungsfindung",
    "zusage_erteilt",
    "eingestellt",
    "abgelehnt",
    "zurueckgezogen",
    "abgeschlossen",
)
ASSIGNMENT_STATES = ("offen", "entschieden", "vertagt", "entzogen", "beendet")
APPLICATION_SOURCES = ("online", "email", "post", "persoenlich", "personalvermittlung", "jobportal", "sonstige")
DOCUMENT_CATEGORIES = ("lebenslauf", "anschreiben", "zeugnis", "nachweis", "sonstiges")
SCAN_STATUSES = ("staging", "pending", "clean", "infected", "error")
TASK_TYPES = (
    "eingang_pruefen",
    "fachbereich_sichten",
    "wiedervorlage",
    "freigabe_einladung",
    "freigabe_absage",
    "widerspruch_klaeren",
    "versand_fehlgeschlagen",
    "beteiligung",
    "loeschsperre_pruefen",
    "dokument_pruefung_fehlgeschlagen",
)
TASK_STATUSES = ("offen", "erledigt", "aufgehoben")


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint(check_in("status", APPLICATION_STATUSES), name="status"),
        CheckConstraint(check_in("source", APPLICATION_SOURCES), name="uq_tasks_source"),
        CheckConstraint("is_initiative OR job_posting_id IS NOT NULL", name="job_or_initiative"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="neu_eingegangen", index=True)
    owning_org_unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("org_units.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    job_posting_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("job_postings.id", ondelete="RESTRICT"), index=True
    )
    is_initiative: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Stellenbezeichnung zum Eingangszeitpunkt (bleibt bei späteren Änderungen der Stelle erhalten)
    job_title: Mapped[str | None] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(30), nullable=False, default="online")
    source_detail: Mapped[str | None] = mapped_column(String(300))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    submission_key: Mapped[uuid.UUID | None] = mapped_column(unique=True)
    first_name: Mapped[str] = mapped_column(String(200), nullable=False)
    last_name: Mapped[str] = mapped_column(String(200), nullable=False)
    # Bei manueller Erfassung (z. B. Post) kann die E-Mail-Adresse fehlen.
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(50))
    street: Mapped[str | None] = mapped_column(String(300))
    postal_code: Mapped[str | None] = mapped_column(String(20))
    city: Mapped[str | None] = mapped_column(String(200))
    country: Mapped[str | None] = mapped_column(String(100))
    earliest_start_date: Mapped[date | None] = mapped_column(Date)
    desired_weekly_hours: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    motivation_text: Mapped[str | None] = mapped_column(Text)
    custom_fields: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    privacy_notice_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("privacy_notices.id", ondelete="RESTRICT"))
    privacy_acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    responsible_hr_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        CheckConstraint(check_in("state", ASSIGNMENT_STATES), name="state"),
        CheckConstraint("org_unit_id IS NOT NULL OR user_id IS NOT NULL", name="target"),
        Index("ix_assignments_active", "application_id", postgresql_where=text("revoked_at IS NULL")),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), nullable=False)
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org_units.id", ondelete="RESTRICT"))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    state: Mapped[str] = mapped_column(String(20), nullable=False, default="offen")
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    assigned_at: Mapped[datetime] = created_at()
    revoked_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ApplicationDocument(Base):
    """Hochgeladene Datei. Ohne application_id liegt sie noch im Staging (Upload vor dem Absenden)."""

    __tablename__ = "application_documents"
    __table_args__ = (
        CheckConstraint(check_in("category", DOCUMENT_CATEGORIES), name="category"),
        CheckConstraint(check_in("scan_status", SCAN_STATUSES), name="scan_status"),
        CheckConstraint(check_in("detected_type", ("pdf", "docx", "jpeg", "png")), name="detected_type"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    upload_token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    submission_key: Mapped[uuid.UUID | None] = mapped_column(index=True)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    detected_type: Mapped[str] = mapped_column(String(10), nullable=False)
    declared_mime: Mapped[str | None] = mapped_column(String(100))
    scan_status: Mapped[str] = mapped_column(String(10), nullable=False, default="staging", index=True)
    scan_signature: Mapped[str | None] = mapped_column(String(200))
    scan_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    staging_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()


class StatusHistory(Base):
    __tablename__ = "status_history"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(30))
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    transition_key: Mapped[str] = mapped_column(String(10), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(10), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint(check_in("type", TASK_TYPES), name="type"),
        CheckConstraint(check_in("status", TASK_STATUSES), name="status"),
        Index("ix_tasks_open", "status", "due_at", postgresql_where=text("status = 'offen'")),
        UniqueConstraint("source_type", "source_id", "type", name="uq_tasks_source"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    type: Mapped[str] = mapped_column(String(40), nullable=False)
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    assignee_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    assignee_org_unit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org_units.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="offen")
    # Eindeutige Herkunft verhindert doppelte Aufgaben bei wiederholter Ausführung
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_id: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = created_at()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class Notification(Base):
    """In-App-Hinweis an eine Person. Enthält keine Bewerberdaten, nur Verweise und Nummern."""

    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("user_id", "dedup_key", name="uq_notifications_dedup"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(40), nullable=False)
    application_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(String(500), nullable=False)
    dedup_key: Mapped[str] = mapped_column(String(150), nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()
