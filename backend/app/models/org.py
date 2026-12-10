"""Organisationsstruktur (ORG-01)."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._types import check_in, created_at, updated_at, uuid_pk

ORG_UNIT_TYPES = ("gesellschaft", "standort", "einrichtung", "fachbereich", "abteilung")
MEMBER_FUNCTIONS = ("verantwortlich", "stellvertretung", "zustaendig", "mitarbeiter")


class OrgUnit(Base):
    __tablename__ = "org_units"
    __table_args__ = (CheckConstraint(check_in("type", ORG_UNIT_TYPES), name="type"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str | None] = mapped_column(String(50), unique=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org_units.id", ondelete="RESTRICT"))
    # Materialisierter Pfad "/<uuid>/<uuid>/" für schnelle Teilbaumabfragen (Geltungsbereich org_unit)
    path: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    escalation_target_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Anschrift und Kontakt (Kopf des Karriereportals, v. a. für Gesellschaften)
    street: Mapped[str | None] = mapped_column(String(300))
    postal_code: Mapped[str | None] = mapped_column(String(20))
    city: Mapped[str | None] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(50))
    email: Mapped[str | None] = mapped_column(String(254))
    website: Mapped[str | None] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class OrgUnitMember(Base):
    __tablename__ = "org_unit_members"
    __table_args__ = (
        CheckConstraint(check_in("function", MEMBER_FUNCTIONS), name="function"),
        UniqueConstraint("org_unit_id", "user_id", "function", name="uq_org_unit_members"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    org_unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("org_units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    function: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()
