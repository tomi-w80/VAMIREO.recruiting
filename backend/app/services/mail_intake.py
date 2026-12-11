"""E-Mail-Eingang (0.5.2): Bewerbungspostfach per IMAP abrufen, Nachrichten zur Übernahme bereitstellen.

Ablauf: Der Abruf (Celery, alle zwei Minuten, oder „Jetzt abrufen“) holt jede Nachricht des
konfigurierten Ordners, legt sie im E-Mail-Eingang ab und verschiebt sie danach auf dem Server in den
Ordner für übernommene Nachrichten (oder löscht sie, wenn so eingestellt). Anhänge durchlaufen dieselbe
Inhalts- und Virenprüfung wie Uploads im Portal. Aus einer Nachricht entsteht nie automatisch eine
Bewerbung: die Personalabteilung übernimmt, ordnet zu oder verwirft (OE-52, keine automatisierte
Auswahl nach Pflichtenheft §24.3).

Die Verbindung ist immer verschlüsselt (IMAPS oder STARTTLS) mit Zertifikats- und Hostnamenprüfung.
Technische Logs und Abrufmeldungen enthalten weder Zugangsdaten noch Absender oder Betreffzeilen.
"""

import email
import html
import imaplib
import io
import logging
import re
import ssl
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from email import policy
from email.message import EmailMessage as MimeMessage
from email.utils import parsedate_to_datetime
from typing import Protocol

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from app.core.crypto import decrypt_secret, hmac_hex
from app.core.errors import AppError, bad_request, conflict
from app.core.time import utcnow
from app.models import Application, ApplicationDocument, ImapConfig, InboundMail
from app.services import audit, documents
from app.services.settings import get_system_settings

log = logging.getLogger(__name__)

_CONTEXT = "imap_config.password"
_LOCK_KEY = 0x6D61696C  # "mail": verhindert parallele Abrufe
MAX_PER_RUN = 50
BODY_MAX_CHARS = 50_000
# Verworfene Nachrichten lassen sich so lange zurückholen; danach werden sie gelöscht (OE-52).
DISCARD_KEEP = timedelta(days=30)
# Verweise auf übernommene Nachrichten (ohne Inhalte) verhindern so lange einen doppelten Abruf.
REFERENCE_KEEP = timedelta(days=30)
DISCARD_LABELS = {"keine_bewerbung": "Keine Bewerbung", "spam": "Spam oder Werbung", "doppelt": "Doppelt eingegangen"}
FOLDER_PATTERN = re.compile(r"^[A-Za-z0-9 ._/\-]{1,200}$")


class ImapError(Exception):
    """Fehler beim Abruf; die Meldung enthält keine Zugangsdaten und keine Nachrichteninhalte."""


# ---------------------------------------------------------------------------- Konfiguration


def get_config(db: Session) -> ImapConfig:
    cfg = db.get(ImapConfig, 1)
    if cfg is None:
        cfg = ImapConfig(id=1)
        db.add(cfg)
        db.flush()
    return cfg


def password_context() -> str:
    return _CONTEXT


def _password(cfg: ImapConfig) -> str | None:
    return decrypt_secret(cfg.password_enc, _CONTEXT) if cfg.password_enc else None


def _tls_context(cfg: ImapConfig) -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    if cfg.ca_certificates_pem.strip():
        ctx.load_verify_locations(cadata=cfg.ca_certificates_pem)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.check_hostname = True
    ctx.verify_mode = ssl.CERT_REQUIRED
    return ctx


def sanitize(exc: BaseException, secret: str | None) -> str:
    if isinstance(exc, ssl.SSLCertVerificationError):
        text_ = f"TLS-Zertifikat ungültig: {exc.verify_message}"
    elif isinstance(exc, imaplib.IMAP4.error):
        text_ = f"IMAP: {exc}"
    elif isinstance(exc, TimeoutError):
        text_ = "Zeitüberschreitung bei der Verbindung zum Mailserver"
    elif isinstance(exc, ConnectionRefusedError):
        text_ = "Verbindung abgelehnt (Server oder Port prüfen)"
    else:
        text_ = f"{type(exc).__name__}: {exc}"
    if secret:
        text_ = text_.replace(secret, "***")
    return " ".join(text_.split())[:300]


def _quote(name: str) -> str:
    return '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'


# ---------------------------------------------------------------------------- IMAP-Zugriff


class Mailbox(Protocol):
    def uids(self) -> list[bytes]: ...
    def size(self, uid: bytes) -> int: ...
    def fetch(self, uid: bytes, *, header_only: bool = False) -> bytes: ...
    def finish(self, uid: bytes) -> None: ...
    def close(self) -> None: ...


class ImapMailbox:
    """Dünne Schicht über imaplib; verbindet beim Erzeugen und wählt den Eingangsordner."""

    def __init__(self, cfg: ImapConfig) -> None:
        self.cfg = cfg
        self.secret = _password(cfg)
        if not cfg.host or not cfg.username or not self.secret:
            raise ImapError("Server, Benutzername und Passwort des Postfachs sind erforderlich.")
        ctx = _tls_context(cfg)
        try:
            if cfg.security == "tls":
                self.client: imaplib.IMAP4 = imaplib.IMAP4_SSL(
                    cfg.host, cfg.port, ssl_context=ctx, timeout=cfg.timeout_seconds
                )
            else:
                self.client = imaplib.IMAP4(cfg.host, cfg.port, timeout=cfg.timeout_seconds)
                if "STARTTLS" not in self.client.capabilities:
                    self.client.shutdown()
                    raise ImapError(
                        "Der Server bietet kein STARTTLS an; ein Abruf ohne Verschlüsselung ist unzulässig."
                    )
                self.client.starttls(ssl_context=ctx)
            self.client.login(cfg.username, self.secret)
            typ, _ = self.client.select(_quote(cfg.folder))
            if typ != "OK":
                raise ImapError(f"Der Ordner „{cfg.folder}“ wurde im Postfach nicht gefunden.")
            if cfg.processed_action == "move":
                self.client.create(_quote(cfg.processed_folder))  # meldet NO, wenn der Ordner schon existiert
        except ImapError:
            raise
        except (imaplib.IMAP4.error, OSError, ssl.SSLError) as exc:
            raise ImapError(sanitize(exc, self.secret)) from None

    def _ok(self, typ: str, what: str) -> None:
        if typ != "OK":
            raise ImapError(f"Der Mailserver hat „{what}“ abgelehnt.")

    def uids(self) -> list[bytes]:
        typ, data = self.client.uid("SEARCH", None, "ALL")  # type: ignore[arg-type]
        self._ok(typ, "Suche")
        return (data[0] or b"").split()

    def size(self, uid: bytes) -> int:
        typ, data = self.client.uid("FETCH", uid.decode(), "(RFC822.SIZE)")
        self._ok(typ, "Größenabfrage")
        match = re.search(rb"RFC822\.SIZE (\d+)", b" ".join(d for d in data if isinstance(d, bytes)))
        return int(match.group(1)) if match else 0

    def fetch(self, uid: bytes, *, header_only: bool = False) -> bytes:
        part = "BODY.PEEK[HEADER]" if header_only else "BODY.PEEK[]"
        typ, data = self.client.uid("FETCH", uid.decode(), f"({part})")
        self._ok(typ, "Abruf")
        for item in data:
            if isinstance(item, tuple) and len(item) == 2:
                return bytes(item[1])
        raise ImapError("Der Mailserver hat eine Nachricht ohne Inhalt geliefert.")

    def finish(self, uid: bytes) -> None:
        """Verschiebt die Nachricht in den Ordner für übernommene Nachrichten oder löscht sie."""
        caps = self.client.capabilities
        if self.cfg.processed_action == "move" and "MOVE" in caps:
            typ, _ = self.client.uid("MOVE", uid.decode(), _quote(self.cfg.processed_folder))
            self._ok(typ, "Verschieben")
            return
        if self.cfg.processed_action == "move":
            typ, _ = self.client.uid("COPY", uid.decode(), _quote(self.cfg.processed_folder))
            self._ok(typ, "Kopieren")
        typ, _ = self.client.uid("STORE", uid.decode(), "+FLAGS", "(\\Deleted)")
        self._ok(typ, "Löschen")
        if "UIDPLUS" in caps:
            typ, _ = self.client.uid("EXPUNGE", uid.decode())
        else:
            typ, _ = self.client.expunge()
        self._ok(typ, "Endgültig löschen")

    def close(self) -> None:
        try:
            self.client.logout()
        except (imaplib.IMAP4.error, OSError):
            pass


def connect(cfg: ImapConfig) -> Mailbox:
    return ImapMailbox(cfg)


# ---------------------------------------------------------------------------- Nachrichten zerlegen


@dataclass
class Attachment:
    filename: str
    content_type: str
    data: bytes


@dataclass
class ParsedMail:
    message_key: str
    received_at: datetime
    from_address: str | None
    from_name: str | None
    subject: str | None
    body_text: str
    body_truncated: bool
    attachments: list[Attachment] = field(default_factory=list)


_BLOCK_END = re.compile(r"<\s*(br|/p|/div|/li|/tr|/h[1-6])\b[^>]*>", re.IGNORECASE)
_DROP = re.compile(r"<\s*(script|style|head)\b.*?<\s*/\s*\1\s*>", re.IGNORECASE | re.DOTALL)
_TAG = re.compile(r"<[^>]+>")


def html_to_text(markup: str) -> str:
    value = _DROP.sub(" ", markup)
    value = _BLOCK_END.sub("\n", value)
    value = html.unescape(_TAG.sub("", value))
    lines = [" ".join(line.split()) for line in value.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _header(msg: MimeMessage, name: str) -> str | None:
    try:
        value = msg.get(name)
    except (ValueError, IndexError, TypeError):
        return None
    if value is None:
        return None
    return " ".join(str(value).split()) or None


def _sender(msg: MimeMessage) -> tuple[str | None, str | None]:
    try:
        header = msg["From"]
        addresses = getattr(header, "addresses", ()) if header is not None else ()
        if addresses:
            addr = addresses[0]
            address = (addr.addr_spec or "").strip().lower() or None
            if address and ("@" not in address or len(address) > 320):
                address = None
            return address, (addr.display_name or "").strip()[:200] or None
    except (ValueError, IndexError, TypeError, AttributeError):
        pass
    return None, None


def _received(msg: MimeMessage, now: datetime) -> datetime:
    raw = _header(msg, "Date")
    try:
        value = parsedate_to_datetime(raw) if raw else None
    except (TypeError, ValueError, IndexError):
        value = None
    if value is None or value.tzinfo is None or value > now or value < now - timedelta(days=3650):
        return now
    return value


def _body(msg: MimeMessage) -> str:
    try:
        part = msg.get_body(preferencelist=("plain", "html"))
        if part is None:
            return ""
        content = part.get_content()
    except (LookupError, ValueError, KeyError, AssertionError):
        return ""
    if not isinstance(content, str):
        return ""
    return html_to_text(content) if part.get_content_type() == "text/html" else content.strip()


def parse(raw: bytes, now: datetime | None = None) -> ParsedMail:
    now = now or utcnow()
    msg = email.message_from_bytes(raw, policy=policy.default)
    assert isinstance(msg, MimeMessage)
    message_id = _header(msg, "Message-ID")
    key = hmac_hex("inbound-mail", message_id if message_id else raw.hex())
    address, name = _sender(msg)
    body = _body(msg)
    subject = _header(msg, "Subject")
    attachments: list[Attachment] = []
    for part in msg.iter_attachments():
        if not isinstance(part, MimeMessage):
            continue
        # Eingebettete Bilder (z. B. Logos in Signaturen) sind keine Bewerbungsunterlagen
        if part.get("Content-ID") and part.get_content_disposition() != "attachment":
            continue
        try:
            data = part.get_payload(decode=True)
        except (ValueError, TypeError):
            data = None
        filename = part.get_filename() or ("nachricht.eml" if part.get_content_type() == "message/rfc822" else "")
        if not isinstance(data, bytes):
            data = part.as_bytes() if part.get_content_type() == "message/rfc822" else b""
        attachments.append(Attachment(filename=filename, content_type=part.get_content_type(), data=data))
    return ParsedMail(
        message_key=key,
        received_at=_received(msg, now),
        from_address=address,
        from_name=name,
        subject=subject[:500] if subject else None,
        body_text=body[:BODY_MAX_CHARS],
        body_truncated=len(body) > BODY_MAX_CHARS,
        attachments=attachments,
    )


def header_key(raw_header: bytes) -> tuple[str, MimeMessage]:
    msg = email.message_from_bytes(raw_header, policy=policy.default)
    assert isinstance(msg, MimeMessage)
    message_id = _header(msg, "Message-ID")
    return hmac_hex("inbound-mail", message_id if message_id else raw_header.hex()), msg


# ---------------------------------------------------------------------------- Abruf


@dataclass
class FetchResult:
    ok: bool
    message: str
    imported: int = 0
    skipped: int = 0


def _max_message_bytes(db: Session) -> int:
    s = get_system_settings(db)
    # Base64 vergrößert Anhänge um etwa ein Drittel; Puffer für Text und Kopfzeilen
    return int(s.upload_max_total_mb * 1024 * 1024 * 1.4) + 2 * 1024 * 1024


def _known(db: Session, key: str) -> bool:
    return db.execute(select(InboundMail.id).where(InboundMail.message_key == key)).first() is not None


def store(db: Session, parsed: ParsedMail) -> InboundMail:
    """Legt die Nachricht im E-Mail-Eingang ab; Anhänge werden geprüft und zur Virenprüfung vorgemerkt."""
    s = get_system_settings(db)
    mail = InboundMail(
        id=uuid.uuid4(),
        message_key=parsed.message_key,
        status="neu",
        received_at=parsed.received_at,
        from_address=parsed.from_address,
        from_name=parsed.from_name,
        subject=parsed.subject,
        body_text=parsed.body_text,
        body_truncated=parsed.body_truncated,
        rejected_attachments=[],
    )
    db.add(mail)
    db.flush()
    rejected: list[dict[str, str]] = []
    total = 0
    accepted = 0
    max_file = s.upload_max_file_mb * 1024 * 1024
    max_total = s.upload_max_total_mb * 1024 * 1024
    for att in parsed.attachments:
        name = documents.clean_filename(att.filename) if att.filename else "(ohne Dateinamen)"
        if accepted >= s.upload_max_files:
            rejected.append({"filename": name, "reason": f"Mehr als {s.upload_max_files} Anhänge"})
            continue
        if total + len(att.data) > max_total:
            rejected.append(
                {"filename": name, "reason": f"Alle Anhänge zusammen größer als {s.upload_max_total_mb} MB"}
            )
            continue
        try:
            stored = documents.store_upload(
                db,
                io.BytesIO(att.data),
                filename=att.filename or "anhang",
                declared_mime=att.content_type,
                category="sonstiges",
                max_bytes=max_file,
                submission_key=None,
                uploaded_by=None,
            )
        except AppError as exc:
            rejected.append({"filename": name, "reason": exc.message})
            continue
        doc = stored.document
        doc.inbound_mail_id = mail.id
        doc.scan_status = "pending"
        doc.staging_expires_at = None
        total += doc.size_bytes
        accepted += 1
    mail.rejected_attachments = rejected
    return mail


def _store_oversized(db: Session, raw_header: bytes, key: str, size: int, limit: int) -> InboundMail:
    _, msg = header_key(raw_header)
    address, name = _sender(msg)
    subject = _header(msg, "Subject")
    mail = InboundMail(
        id=uuid.uuid4(),
        message_key=key,
        status="neu",
        received_at=_received(msg, utcnow()),
        from_address=address,
        from_name=name,
        subject=subject[:500] if subject else None,
        body_text="",
        body_truncated=False,
        rejected_attachments=[
            {
                "filename": "(gesamte Nachricht)",
                "reason": f"Die Nachricht ist mit {size // (1024 * 1024)} MB größer als zulässig "
                f"({limit // (1024 * 1024)} MB). Sie liegt weiterhin im Postfach.",
            }
        ],
    )
    db.add(mail)
    db.flush()
    return mail


def _record(db: Session, cfg: ImapConfig, result: FetchResult) -> None:
    """Status des Abrufs ohne die Versionsnummer der Einstellungen zu erhöhen: Sonst bekäme die
    Administration nach jedem automatischen Abruf beim Speichern einen Versionskonflikt."""
    values = {
        "last_fetch_at": utcnow(),
        "last_fetch_ok": result.ok,
        "last_fetch_message": result.message[:400],
        "last_fetch_count": result.imported,
    }
    db.execute(update(ImapConfig).where(ImapConfig.id == cfg.id).values(**values))
    for key, value in values.items():
        set_committed_value(cfg, key, value)


def fetch(db: Session, *, opener=connect, limit: int = MAX_PER_RUN) -> FetchResult:  # noqa: ANN001
    """Ein Abrufdurchgang. Jede Nachricht wird erst gespeichert (Commit) und danach auf dem Server
    verschoben bzw. gelöscht; schlägt das fehl, verhindert der Verweis einen doppelten Eintrag."""
    engine = db.get_bind()
    with engine.connect() as lock_conn:  # type: ignore[union-attr]
        if not lock_conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": _LOCK_KEY}).scalar():
            return FetchResult(True, "Ein Abruf läuft bereits.")
        try:
            return _fetch(db, opener, limit)
        finally:
            lock_conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": _LOCK_KEY})
            lock_conn.commit()


def _fetch(db: Session, opener, limit: int) -> FetchResult:  # noqa: ANN001
    cfg = get_config(db)
    if not cfg.enabled:
        db.commit()
        return FetchResult(True, "Der E-Mail-Eingang ist ausgeschaltet.")
    try:
        box = opener(cfg)
    except ImapError as exc:
        result = FetchResult(False, str(exc))
        _record(db, cfg, result)
        db.commit()
        log.warning("Abruf des Bewerbungspostfachs fehlgeschlagen")
        return result
    move = cfg.processed_action == "move"
    imported = skipped = 0
    limit_bytes = _max_message_bytes(db)
    try:
        for uid in box.uids()[:limit]:
            size = box.size(uid)
            if size > limit_bytes:
                raw_header = box.fetch(uid, header_only=True)
                key, _ = header_key(raw_header)
                if not _known(db, key):
                    mail = _store_oversized(db, raw_header, key, size, limit_bytes)
                    _audit_received(db, mail, 0)
                    db.commit()
                    imported += 1
                # Im Löschmodus bleibt eine zu große Nachricht unverändert im Postfach, damit nichts verloren geht
                if move:
                    box.finish(uid)
                continue
            parsed = parse(box.fetch(uid))
            if _known(db, parsed.message_key):
                skipped += 1
            else:
                mail = store(db, parsed)
                _audit_received(db, mail, len(parsed.attachments) - len(mail.rejected_attachments))
                imported += 1
            db.commit()
            box.finish(uid)
        result = FetchResult(True, _summary(imported, skipped), imported, skipped)
    except ImapError as exc:
        db.rollback()
        result = FetchResult(False, str(exc), imported, skipped)
    except (imaplib.IMAP4.error, OSError, ssl.SSLError) as exc:
        db.rollback()
        result = FetchResult(False, sanitize(exc, getattr(box, "secret", None)), imported, skipped)
    finally:
        box.close()
    cfg = get_config(db)
    _record(db, cfg, result)
    db.commit()
    if not result.ok:
        log.warning("Abruf des Bewerbungspostfachs unvollständig")
    return result


def _audit_received(db: Session, mail: InboundMail, accepted: int) -> None:
    audit.record(
        db,
        "mail_intake.received",
        audit.SYSTEM,
        object_type="inbound_mail",
        object_id=mail.id,
        details={"attachments": accepted, "rejected": len(mail.rejected_attachments)},
        system=True,
    )


def _summary(imported: int, skipped: int) -> str:
    if imported == 0 and skipped == 0:
        return "Abruf erfolgreich, keine neuen Nachrichten."
    text_ = f"Abruf erfolgreich: {imported} neue Nachricht{'en' if imported != 1 else ''}"
    if skipped:
        text_ += f", {skipped} bereits bekannte erneut abgelegt"
    return text_ + "."


def test_connection(cfg: ImapConfig, *, opener=connect) -> tuple[bool, str]:  # noqa: ANN001
    try:
        box = opener(cfg)
    except ImapError as exc:
        return False, str(exc)
    try:
        count = len(box.uids())
    except (ImapError, imaplib.IMAP4.error, OSError) as exc:
        return False, str(exc) if isinstance(exc, ImapError) else sanitize(exc, None)
    finally:
        box.close()
    noun = "Nachricht" if count == 1 else "Nachrichten"
    return True, f"Verbindung erfolgreich. Im Ordner „{cfg.folder}“ liegen {count} {noun}."


# ---------------------------------------------------------------------------- Bearbeitung


def open_count(db: Session) -> int:
    return int(
        db.execute(select(func.count()).select_from(InboundMail).where(InboundMail.status == "neu")).scalar() or 0
    )


def attachments_of(db: Session, mail_id: uuid.UUID) -> list[ApplicationDocument]:
    return list(
        db.execute(
            select(ApplicationDocument)
            .where(ApplicationDocument.inbound_mail_id == mail_id)
            .order_by(ApplicationDocument.created_at, ApplicationDocument.original_filename)
        ).scalars()
    )


def get_open(db: Session, mail_id: uuid.UUID, *, lock: bool = False) -> InboundMail:
    stmt = select(InboundMail).where(InboundMail.id == mail_id)
    if lock:
        stmt = stmt.with_for_update()
    mail = db.execute(stmt).scalar_one_or_none()
    if mail is None:
        raise AppError(404, "not_found", "Die Nachricht wurde nicht gefunden.")
    return mail


def _require_new(mail: InboundMail) -> None:
    if mail.status != "neu":
        raise conflict("Die Nachricht wurde bereits bearbeitet.")


@dataclass(frozen=True)
class Selection:
    document_id: uuid.UUID
    category: str


def _remove_docs(db: Session, docs: list[ApplicationDocument]) -> None:
    for d in docs:
        documents.remove_file(d.scan_status, d.storage_key)
        db.delete(d)


def _clear(mail: InboundMail) -> None:
    mail.from_address = None
    mail.from_name = None
    mail.subject = None
    mail.body_text = None
    mail.rejected_attachments = []


def adopt(
    db: Session,
    mail: InboundMail,
    app: Application,
    selections: list[Selection],
    *,
    status: str,
    actor: audit.Actor,
) -> list[ApplicationDocument]:
    """Ordnet die ausgewählten Anhänge der Bewerbung zu, verwirft die übrigen und entfernt die Inhalte
    der Nachricht. Gesperrte (infizierte) Anhänge können nicht übernommen werden."""
    _require_new(mail)
    docs = {d.id: d for d in attachments_of(db, mail.id)}
    chosen: list[ApplicationDocument] = []
    for sel in selections:
        doc = docs.get(sel.document_id)
        if doc is None:
            raise bad_request("Ein ausgewählter Anhang gehört nicht zu dieser Nachricht.", {"documents": "Unbekannt"})
        if doc.scan_status in ("infected", "error"):
            raise bad_request(
                f"Der Anhang „{doc.original_filename}“ ist gesperrt und kann nicht übernommen werden.",
                {"documents": "Gesperrter Anhang"},
            )
        doc.category = sel.category
        chosen.append(doc)
    for doc in chosen:
        doc.application_id = app.id
        doc.inbound_mail_id = None
    _remove_docs(db, [d for d in docs.values() if d not in chosen])
    _clear(mail)
    mail.status = status
    mail.application_id = app.id
    mail.processed_at = utcnow()
    mail.processed_by_user_id = actor.user_id
    mail.purge_after = mail.processed_at + REFERENCE_KEEP
    audit.record(
        db,
        "mail_intake.taken_over" if status == "uebernommen" else "mail_intake.attached",
        actor,
        object_type="inbound_mail",
        object_id=mail.id,
        details={"application_id": str(app.id), "documents": len(chosen)},
    )
    return chosen


def discard(db: Session, mail: InboundMail, reason: str, actor: audit.Actor) -> None:
    _require_new(mail)
    mail.status = "verworfen"
    mail.discard_reason = reason
    mail.processed_at = utcnow()
    mail.processed_by_user_id = actor.user_id
    mail.purge_after = mail.processed_at + DISCARD_KEEP
    audit.record(
        db, "mail_intake.discarded", actor, object_type="inbound_mail", object_id=mail.id, details={"reason": reason}
    )


def restore(db: Session, mail: InboundMail, actor: audit.Actor) -> None:
    if mail.status != "verworfen":
        raise conflict("Nur verworfene Nachrichten können zurückgeholt werden.")
    mail.status = "neu"
    mail.discard_reason = None
    mail.processed_at = None
    mail.processed_by_user_id = None
    mail.purge_after = None
    audit.record(db, "mail_intake.restored", actor, object_type="inbound_mail", object_id=mail.id)


def purge(db: Session, now: datetime | None = None) -> int:
    """Tägliche Bereinigung: verworfene Nachrichten nach 30 Tagen samt Anhängen, Verweise auf
    übernommene Nachrichten ebenso (OE-52)."""
    now = now or utcnow()
    ids = list(
        db.execute(
            select(InboundMail.id).where(InboundMail.purge_after.is_not(None), InboundMail.purge_after < now)
        ).scalars()
    )
    for mail_id in ids:
        _remove_docs(db, attachments_of(db, mail_id))
    if ids:
        db.flush()
        db.execute(delete(InboundMail).where(InboundMail.id.in_(ids)))
        audit.record(
            db, "mail_intake.purged", audit.SYSTEM, object_type="inbound_mail", details={"count": len(ids)}, system=True
        )
    db.commit()
    return len(ids)
