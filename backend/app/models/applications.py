"""Bewerbungen und Zuweisungen.

Phase 1 enthält nur den für die Berechtigungsprüfung nötigen Kern (Prüfobjekt für AT-42, AT-57, AT-60).
Das vollständige Modell laut docs/DATENMODELL.md folgt ab Phase 2.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, text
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


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (CheckConstraint(check_in("status", APPLICATION_STATUSES), name="status"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="neu_eingegangen", index=True)
    owning_org_unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("org_units.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    job_title: Mapped[str | None] = mapped_column(String(300))
    first_name: Mapped[str] = mapped_column(String(200), nullable=False)
    last_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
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
