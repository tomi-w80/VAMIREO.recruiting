"""Datenschutz, Bewerberpool, Beteiligung und anonymisierte Statistik (Phase 5, docs/DATENMODELL.md §3.6–3.7).

Alle Tabellen mit Personenbezug hängen per ``ON DELETE CASCADE`` an der Bewerbung und verschwinden mit ihr.
``application_facts`` und ``deletion_log`` überdauern die Löschung und enthalten keine personenbezogenen Daten.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._types import check_in, created_at, updated_at, uuid_pk

# Abschlussarten für Aufbewahrungsfristen; "pool" ist die Gültigkeit einer Pool-Einwilligung.
RETENTION_TYPES = ("abgelehnt", "zurueckgezogen", "eingestellt", "abgeschlossen", "pool")
CONSENT_STATES = ("angefordert", "erteilt", "abgelehnt", "widerrufen", "abgelaufen")
CONSENT_CHANNELS = ("portal", "schriftlich", "email", "persoenlich", "telefon", "sonstige")
POOL_STATES = ("aktiv", "beendet")
POOL_END_REASONS = ("widerruf", "ablauf", "manuell", "loeschung")
APPROVAL_STATES = ("offen", "erteilt", "verweigert", "zurueckgezogen")
# Übergänge, vor denen Freigaben verlangt werden können (WORKFLOW_STATUSMATRIX T19/T21)
APPROVAL_TRANSITIONS = ("T21",)
DELETION_KINDS = ("frist", "vorzeitig", "journal")


class RetentionRule(Base):
    __tablename__ = "retention_rules"
    __table_args__ = (
        CheckConstraint(check_in("closure_type", RETENTION_TYPES), name="closure_type"),
        CheckConstraint("months BETWEEN 1 AND 120", name="months"),
    )
    closure_type: Mapped[str] = mapped_column(String(20), primary_key=True)
    months: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class LegalHold(Base):
    """Löschsperre (DS-01): begründet, befristet überprüfbar, protokolliert."""

    __tablename__ = "legal_holds"
    __table_args__ = (Index("ix_legal_holds_active", "application_id", postgresql_where=text("released_at IS NULL")),)
    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    review_at: Mapped[date] = mapped_column(Date, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    review_notified_on: Mapped[date | None] = mapped_column(Date)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    release_reason: Mapped[str | None] = mapped_column(String(1000))


class Consent(Base):
    """Gesonderte, freiwillige Einwilligung zur Aufnahme in den Bewerberpool (BP-01)."""

    __tablename__ = "consents"
    __table_args__ = (
        CheckConstraint(check_in("state", CONSENT_STATES), name="state"),
        CheckConstraint(f"channel IS NULL OR {check_in('channel', CONSENT_CHANNELS)}", name="channel"),
        CheckConstraint(
            f"withdrawal_channel IS NULL OR {check_in('withdrawal_channel', CONSENT_CHANNELS)}",
            name="withdrawal_channel",
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type: Mapped[str] = mapped_column(String(20), nullable=False, default="pool")
    state: Mapped[str] = mapped_column(String(20), nullable=False, default="angefordert")
    # Textversion, auf die sich die Einwilligung bezieht (unveränderliche Fassung)
    privacy_notice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("privacy_notices.id", ondelete="RESTRICT"), nullable=False
    )
    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    requested_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    request_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    granted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[date | None] = mapped_column(Date)
    channel: Mapped[str | None] = mapped_column(String(20))
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    declined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawal_channel: Mapped[str | None] = mapped_column(String(20))
    withdrawal_recorded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    expired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Nachweis ohne Inhaltsdaten (z. B. Art der Erklärung, Kennung des Schriftstücks)
    evidence: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = created_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class PoolEntry(Base):
    __tablename__ = "pool_entries"
    __table_args__ = (
        CheckConstraint(check_in("status", POOL_STATES), name="status"),
        CheckConstraint(f"end_reason IS NULL OR {check_in('end_reason', POOL_END_REASONS)}", name="end_reason"),
        Index(
            "uq_pool_entries_active",
            "application_id",
            unique=True,
            postgresql_where=text("status = 'aktiv'"),
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Ohne Einwilligung keine Aufnahme (AT-21): NOT NULL. NO ACTION statt RESTRICT, damit die Löschung der
    # Bewerbung Einwilligung und Pool-Eintrag in einem Schritt entfernen kann.
    consent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("consents.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="aktiv")
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(50)), nullable=False, default=list)
    remark: Mapped[str | None] = mapped_column(String(1000))
    added_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    added_at: Mapped[datetime] = created_at()
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_reason: Mapped[str | None] = mapped_column(String(20))
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class PoolMatch(Base):
    """Zuordnung eines Pool-Eintrags zu einer neuen Stelle."""

    __tablename__ = "pool_matches"
    __table_args__ = (UniqueConstraint("pool_entry_id", "job_posting_id", name="uq_pool_matches_entry_job"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    pool_entry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pool_entries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_posting_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("job_postings.id", ondelete="CASCADE"), nullable=False)
    matched_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    matched_at: Mapped[datetime] = created_at()


class ApprovalRule(Base):
    """Beteiligungs- und Freigaberegel (BET-01)."""

    __tablename__ = "approval_rules"
    __table_args__ = (CheckConstraint(check_in("trigger_transition", APPROVAL_TRANSITIONS), name="trigger_transition"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    trigger_transition: Mapped[str] = mapped_column(String(10), nullable=False, default="T21")
    approver_role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False)
    # Nur Bewerbungen dieser Einheit (inklusive untergeordneter Einheiten); NULL = alle
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org_units.id", ondelete="RESTRICT"))
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    description: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"
    __table_args__ = (
        CheckConstraint(check_in("status", APPROVAL_STATES), name="status"),
        Index("ix_approval_requests_open", "application_id", postgresql_where=text("status = 'offen'")),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("approval_rules.id", ondelete="SET NULL"))
    # Kopie der Regelangaben zum Zeitpunkt der Anfrage (Regeln können sich später ändern)
    rule_name: Mapped[str] = mapped_column(String(200), nullable=False)
    approver_role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    transition_key: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="offen")
    requested_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    requested_at: Mapped[datetime] = created_at()
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    comment: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class ApplicationFact(Base):
    """Anonymisierte Statistikfakten (ST-02). Ohne Bezug zur Bewerbungs-ID, ohne Namen, Monatsgenauigkeit."""

    __tablename__ = "application_facts"
    id: Mapped[uuid.UUID] = uuid_pk()
    received_month: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    closed_month: Mapped[date | None] = mapped_column(Date)
    job_posting_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("job_postings.id", ondelete="SET NULL"))
    is_initiative: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org_units.id", ondelete="SET NULL"), index=True)
    source: Mapped[str] = mapped_column(String(30), nullable=False)
    final_status: Mapped[str] = mapped_column(String(30), nullable=False)
    interviews: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    days_to_first_decision: Mapped[int | None] = mapped_column(Integer)
    days_total: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = created_at()


class DeletionLog(Base):
    """Personenfreier Löschnachweis (DS-01). Die Laufzeitrolle darf nur einfügen und lesen."""

    __tablename__ = "deletion_log"
    __table_args__ = (CheckConstraint(check_in("kind", DELETION_KINDS), name="kind"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    application_number: Mapped[str] = mapped_column(String(30), nullable=False)
    deleted_at: Mapped[datetime] = created_at()
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    rule: Mapped[str] = mapped_column(String(50), nullable=False)
    executed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    items: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
