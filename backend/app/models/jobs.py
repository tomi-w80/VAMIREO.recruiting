"""Stellenausschreibungen (ST-01, docs/DATENMODELL.md §3.4)."""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._types import check_in, created_at, updated_at, uuid_pk

JOB_STATUSES = ("entwurf", "geplant", "veroeffentlicht", "deaktiviert", "abgelaufen", "archiviert")
CONTRACT_TYPES = ("unbefristet", "befristet", "minijob", "ausbildung", "sonstige")


class JobPosting(Base):
    __tablename__ = "job_postings"
    __table_args__ = (
        CheckConstraint(check_in("status", JOB_STATUSES), name="status"),
        CheckConstraint(check_in("contract_type", CONTRACT_TYPES), name="contract_type"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    posting_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    company_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org_units.id", ondelete="RESTRICT"))
    facility_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org_units.id", ondelete="RESTRICT"))
    department_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org_units.id", ondelete="RESTRICT"))
    # Maßgeblich für Geltungsbereiche (ROLLEN_RECHTE.md §3) und für neue Bewerbungen auf diese Stelle
    responsible_department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("org_units.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    work_location: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    # Bereinigtes HTML aus dem Editor (seit 0.3.1, app/services/richtext.py). Nur Positivliste, keine Skripte.
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    requirements: Mapped[str] = mapped_column(Text, nullable=False, default="")
    employment_scope: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    contract_type: Mapped[str] = mapped_column(String(20), nullable=False, default="unbefristet")
    start_date: Mapped[date | None] = mapped_column(Date)
    start_date_text: Mapped[str | None] = mapped_column(String(100))  # z. B. „ab sofort“
    application_deadline: Mapped[date | None] = mapped_column(Date)
    contact_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    contact_display: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="entwurf", index=True)
    publish_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    unpublish_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    public_slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    cv_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}
