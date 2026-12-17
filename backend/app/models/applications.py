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
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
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
    "unterlagen_ausstehend",
    "abschliessende_entscheidung",
)
TASK_STATUSES = ("offen", "erledigt", "aufgehoben")
DECISION_TYPES = ("einladung", "ablehnung", "vertagung")
FOLLOW_UP_STATUSES = ("offen", "faellig", "erledigt", "aufgehoben")
NOTE_VISIBILITIES = ("personal_hr", "alle_beteiligten")
INTERVIEW_STATUSES = ("geplant", "durchgefuehrt", "abgesagt")
INTERVIEW_RESULTS = ("positiv", "negativ", "offen")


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
    # Rubrik (0.5.6), von der Personalabteilung gesetzt, z. B. „bfd“ (Bundesfreiwilligendienst); leer = keine
    rubric: Mapped[str | None] = mapped_column(String(30), index=True)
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
    # Vereinbartes Eintrittsdatum (T21 optional, T22 Pflicht; seit 0.4.0)
    start_date: Mapped[date | None] = mapped_column(Date)
    desired_weekly_hours: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    # Bereinigtes HTML (seit 0.3.1): Portal-Eingaben als reiner Text, umgewandelt; manuelle Erfassung per Editor
    motivation_text: Mapped[str | None] = mapped_column(Text)
    custom_fields: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    privacy_notice_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("privacy_notices.id", ondelete="RESTRICT"))
    privacy_acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    responsible_hr_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Berechnetes Löschdatum (DS-01, seit 0.5.0): gesetzt beim Abschluss nach der Aufbewahrungsregel
    retention_until: Mapped[date | None] = mapped_column(Date, index=True)
    retention_rule: Mapped[str | None] = mapped_column(String(20))
    # Einschränkung der Verarbeitung (DS-02, Art. 18 DSGVO): keine Bearbeitung außer Aufhebung
    restricted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    restriction_reason: Mapped[str | None] = mapped_column(String(1000))
    # Versandgekoppelter Übergang, der auf die SMTP-Übergabe wartet (WORKFLOW_STATUSMATRIX §3)
    pending_transition: Mapped[dict | None] = mapped_column(JSONB)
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
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Hinweis der Personalabteilung an den Fachbereich (intern)
    note: Mapped[str | None] = mapped_column(Text)
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    assigned_at: Mapped[datetime] = created_at()
    revoked_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class ApplicationDocument(Base):
    """Hochgeladene Datei. Ohne application_id liegt sie noch im Staging (Upload vor dem Absenden) oder
    gehört als Anhang zu einer Nachricht im E-Mail-Eingang (inbound_mail_id)."""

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
    # Anhang einer Nachricht im E-Mail-Eingang (0.5.2), solange sie nicht übernommen ist
    inbound_mail_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("inbound_mails.id", ondelete="CASCADE"), index=True
    )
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
    # Bei versandgekoppelten Übergängen die auslösende Person (actor_type = system)
    initiated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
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


class Decision(Base):
    """Fachbereichsentscheidung (WF-04). Wird nie gelöscht; eine neue Entscheidung derselben Zuweisung
    setzt `superseded_at` der alten. Es gibt keine automatische Bewertung oder Entscheidung."""

    __tablename__ = "decisions"
    __table_args__ = (CheckConstraint(check_in("type", DECISION_TYPES), name="type"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("assignments.id", ondelete="CASCADE"))
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    reason_internal: Mapped[str | None] = mapped_column(Text)
    remark: Mapped[str | None] = mapped_column(Text)
    proposed_slots: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(300))
    participants: Mapped[str | None] = mapped_column(Text)
    follow_up_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("follow_ups.id", ondelete="SET NULL"))
    sent_directly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class FollowUp(Base):
    """Wiedervorlage (WF-05)."""

    __tablename__ = "follow_ups"
    __table_args__ = (
        CheckConstraint(check_in("status", FOLLOW_UP_STATUSES), name="status"),
        CheckConstraint("reason <> ''", name="reason"),
        Index("ix_follow_ups_open", "due_date", postgresql_where=text("status = 'offen'")),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("assignments.id", ondelete="SET NULL"))
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    responsible_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="offen")
    due_processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()


class Note(Base):
    """Interne Bemerkung. Nie Bestandteil externer Nachrichten (WORKFLOW_STATUSMATRIX §6)."""

    __tablename__ = "notes"
    __table_args__ = (CheckConstraint(check_in("visibility", NOTE_VISIBILITIES), name="visibility"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    visibility: Mapped[str] = mapped_column(String(20), nullable=False, default="alle_beteiligten")
    created_at: Mapped[datetime] = created_at()
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Rating(Base):
    """Menschliche Bewertung nach konfigurierbaren Kriterien (keine automatische Bewertung, DS-02)."""

    __tablename__ = "ratings"
    __table_args__ = (UniqueConstraint("application_id", "user_id", name="uq_ratings_user"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    criteria: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class EscalationEvent(Base):
    """Erreichte Eskalationsstufe einer Aufgabe. Der eindeutige Schlüssel verhindert Doppelversand (AT-15)."""

    __tablename__ = "escalation_events"
    __table_args__ = (UniqueConstraint("task_id", "level", name="uq_escalation_events"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False)
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    recipients: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    triggered_at: Mapped[datetime] = created_at()


class Interview(Base):
    """Vorstellungsgespräch (VG-01, seit 0.4.0).

    Entsteht mit der Einladung (T12, T20). Verschiebung und Absage erhöhen `ics_sequence`, damit
    Kalenderprogramme die Kalenderdatei als Aktualisierung derselben Einladung erkennen (`ics_uid`).
    Notizen und Ergebnis sind intern und werden nie in Nachrichten an Bewerbende übernommen.
    """

    __tablename__ = "interviews"
    __table_args__ = (
        CheckConstraint(check_in("status", INTERVIEW_STATUSES), name="status"),
        CheckConstraint(f"result IS NULL OR {check_in('result', INTERVIEW_RESULTS)}", name="result"),
        CheckConstraint("duration_minutes IS NULL OR duration_minutes BETWEEN 5 AND 480", name="duration"),
        Index("ix_interviews_starts_at", "starts_at", postgresql_where=text("status = 'geplant'")),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="geplant")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[int | None] = mapped_column(Integer)
    location: Mapped[str] = mapped_column(String(300), nullable=False)
    video_url: Mapped[str | None] = mapped_column(String(500))
    contact_name: Mapped[str | None] = mapped_column(String(200))
    # Interne Teilnehmende (Benutzerkonten); erhalten eine interne Benachrichtigung mit Kalenderdatei
    participant_user_ids: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=False, default=list
    )
    ics_uid: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    ics_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Einladung noch nicht an SMTP übergeben (versandgekoppelter Übergang ausstehend)
    invitation_pending: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    result: Mapped[str | None] = mapped_column(String(10))
    notes: Mapped[str | None] = mapped_column(Text)
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}
