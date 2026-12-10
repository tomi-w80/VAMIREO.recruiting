"""E-Mail-Eingang (0.5.2, BW-04): Bewerbungspostfach per IMAP abrufen, Übernahme per Klick.

Eingegangene Nachrichten werden nie automatisch zu Bewerbungen. Die Personalabteilung entscheidet je
Nachricht: übernehmen (neue Bewerbung), einer bestehenden Bewerbung zuordnen oder verwerfen (OE-52).
Nach der Bearbeitung werden Absender, Betreff und Text entfernt; es bleibt nur ein Verweis ohne
Personendaten, der doppelte Übernahmen verhindert und nach Ablauf der Frist gelöscht wird.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._types import check_in, created_at, updated_at, uuid_pk

IMAP_SECURITY = ("tls", "starttls")
IMAP_PROCESSED_ACTIONS = ("move", "delete")
INBOUND_STATUSES = ("neu", "uebernommen", "zugeordnet", "verworfen")
DISCARD_REASONS = ("keine_bewerbung", "spam", "doppelt")


class ImapConfig(Base):
    """Genau eine Zeile. Nur verschlüsselte Verbindungen mit Zertifikats- und Hostnamenprüfung."""

    __tablename__ = "imap_config"
    __table_args__ = (
        CheckConstraint("id = 1", name="singleton"),
        CheckConstraint(check_in("security", IMAP_SECURITY), name="security"),
        CheckConstraint(check_in("processed_action", IMAP_PROCESSED_ACTIONS), name="processed_action"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    host: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    port: Mapped[int] = mapped_column(Integer, nullable=False, default=993)
    security: Mapped[str] = mapped_column(String(10), nullable=False, default="tls")
    username: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    password_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    folder: Mapped[str] = mapped_column(String(200), nullable=False, default="INBOX")
    processed_action: Mapped[str] = mapped_column(String(10), nullable=False, default="move")
    processed_folder: Mapped[str] = mapped_column(String(200), nullable=False, default="VAMIREO-uebernommen")
    ca_certificates_pem: Mapped[str] = mapped_column(Text, nullable=False, default="")
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    # Ergebnis des letzten Abrufs (ohne Zugangsdaten, ohne Nachrichteninhalte)
    last_fetch_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_fetch_ok: Mapped[bool | None] = mapped_column(Boolean)
    last_fetch_message: Mapped[str | None] = mapped_column(String(400))
    last_fetch_count: Mapped[int | None] = mapped_column(Integer)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class InboundMail(Base):
    """Eine abgerufene Nachricht. Anhänge liegen als Dokumente (application_documents.inbound_mail_id) vor
    und werden wie Uploads am Inhalt geprüft und auf Viren gescannt."""

    __tablename__ = "inbound_mails"
    __table_args__ = (
        CheckConstraint(check_in("status", INBOUND_STATUSES), name="status"),
        CheckConstraint(f"discard_reason IS NULL OR {check_in('discard_reason', DISCARD_REASONS)}", name="reason"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    # HMAC der Message-ID (oder des Inhalts): verhindert doppelten Abruf, ohne die Kennung zu speichern
    message_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="neu", index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    from_address: Mapped[str | None] = mapped_column(String(320))
    from_name: Mapped[str | None] = mapped_column(String(200))
    subject: Mapped[str | None] = mapped_column(String(500))
    body_text: Mapped[str | None] = mapped_column(Text)
    body_truncated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Nicht übernommene Anhänge: [{"filename": ..., "reason": ...}]
    rejected_attachments: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    discard_reason: Mapped[str | None] = mapped_column(String(20))
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    application_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("applications.id", ondelete="SET NULL"))
    purge_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = created_at()
