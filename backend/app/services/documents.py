"""Bewerbungsunterlagen: Inhaltsprüfung, Ablage, Virenprüfung, Quarantäne (BW-02, AT-04, AT-44).

Ablauf: Upload → Typprüfung am Inhalt → Ablage unter `incoming/` (Status `staging`, solange die
Bewerbung nicht abgesendet ist) → mit dem Absenden `pending` → Virenprüfung → `clean` (Ablage
`clean/`) oder `infected` (Ablage `quarantine/`). Nur `clean` ist abrufbar.
"""

import hashlib
import logging
import secrets
import shutil
import uuid
import zipfile
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, bad_request
from app.core.time import utcnow
from app.models import Application, ApplicationDocument
from app.services import audit, clamav
from app.services.tasks import create_task

log = logging.getLogger(__name__)

STAGING_TTL = timedelta(hours=6)
MAX_SCAN_ATTEMPTS = 5
_CHUNK = 1024 * 1024
_EXTENSIONS = {"pdf": {".pdf"}, "docx": {".docx"}, "jpeg": {".jpg", ".jpeg"}, "png": {".png"}}
MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "jpeg": "image/jpeg",
    "png": "image/png",
}
CATEGORY_LABELS = {
    "lebenslauf": "Lebenslauf",
    "anschreiben": "Anschreiben",
    "zeugnis": "Zeugnis",
    "nachweis": "Weiterer Nachweis",
    "sonstiges": "Sonstiges",
}
# Schutz vor Zip-Bomben in DOCX-Dateien
_ZIP_MAX_ENTRIES = 5000
_ZIP_MAX_UNCOMPRESSED = 300 * 1024 * 1024
_ZIP_MAX_RATIO = 200


def _root() -> Path:
    return get_settings().documents_dir


def _path(area: str, key: str) -> Path:
    return _root() / area / key[:2] / key


def _area(status: str) -> str:
    return {"clean": "clean", "infected": "quarantine"}.get(status, "incoming")


def ensure_dirs() -> None:
    for area in ("incoming", "clean", "quarantine", "tmp"):
        (_root() / area).mkdir(parents=True, exist_ok=True, mode=0o700)


def _invalid(message: str) -> AppError:
    return bad_request(message, {"file": message}, code="invalid_file")


def _check_docx(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as zf:
            infos = zf.infolist()
            if len(infos) > _ZIP_MAX_ENTRIES:
                raise _invalid("Die DOCX-Datei ist ungewöhnlich aufgebaut und wurde abgewiesen.")
            names = {i.filename for i in infos}
            total = 0
            for info in infos:
                total += info.file_size
                if info.filename.startswith("/") or ".." in info.filename.split("/"):
                    raise _invalid("Die DOCX-Datei enthält unzulässige Pfade.")
                if info.compress_size and info.file_size / info.compress_size > _ZIP_MAX_RATIO:
                    raise _invalid("Die DOCX-Datei ist ungewöhnlich stark komprimiert und wurde abgewiesen.")
            if total > _ZIP_MAX_UNCOMPRESSED:
                raise _invalid("Die DOCX-Datei ist entpackt zu groß.")
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise _invalid("Die Datei ist kein gültiges Word-Dokument (DOCX).")
            if any(n.lower().endswith("vbaproject.bin") for n in names):
                raise _invalid("Word-Dokumente mit Makros sind nicht zulässig.")
    except zipfile.BadZipFile:
        raise _invalid("Die Datei ist kein gültiges Word-Dokument (DOCX).") from None


def detect_type(path: Path, filename: str) -> str:
    with path.open("rb") as fh:
        head = fh.read(16)
    if head.startswith(b"%PDF-"):
        kind = "pdf"
    elif head.startswith(b"\x89PNG\r\n\x1a\n"):
        kind = "png"
    elif head.startswith(b"\xff\xd8\xff"):
        kind = "jpeg"
    elif head.startswith(b"PK\x03\x04"):
        _check_docx(path)
        kind = "docx"
    else:
        raise _invalid("Zulässig sind PDF, DOCX, JPG und PNG. Der Inhalt der Datei entspricht keinem dieser Formate.")
    if Path(filename).suffix.lower() not in _EXTENSIONS[kind]:
        raise _invalid("Dateiendung und Inhalt der Datei passen nicht zusammen.")
    return kind


def clean_filename(name: str | None) -> str:
    base = Path((name or "").replace("\\", "/")).name
    base = "".join(ch for ch in base if ch.isprintable() and ch not in '<>:"|?*').strip(" .")
    return (base or "dokument")[:200]


@dataclass(frozen=True)
class StoredUpload:
    document: ApplicationDocument
    token: str


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def store_upload(
    db: Session,
    stream: BinaryIO,
    *,
    filename: str | None,
    declared_mime: str | None,
    category: str,
    max_bytes: int,
    submission_key: uuid.UUID | None,
    uploaded_by: uuid.UUID | None,
) -> StoredUpload:
    """Speichert eine Datei nach Größen- und Inhaltsprüfung im Staging und gibt ein Upload-Token zurück."""
    ensure_dirs()
    name = clean_filename(filename)
    tmp = _root() / "tmp" / secrets.token_hex(16)
    digest = hashlib.sha256()
    size = 0
    try:
        with tmp.open("wb") as out:
            while chunk := stream.read(_CHUNK):
                size += len(chunk)
                if size > max_bytes:
                    raise _invalid(f"Die Datei ist größer als {max_bytes // (1024 * 1024)} MB.")
                digest.update(chunk)
                out.write(chunk)
        if size == 0:
            raise _invalid("Die Datei ist leer.")
        kind = detect_type(tmp, name)
        key = secrets.token_hex(32)
        target = _path("incoming", key)
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        shutil.move(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    token = secrets.token_urlsafe(32)
    doc = ApplicationDocument(
        id=uuid.uuid4(),
        upload_token_hash=hash_token(token),
        submission_key=submission_key,
        category=category,
        original_filename=name,
        storage_key=key,
        size_bytes=size,
        sha256=digest.hexdigest(),
        detected_type=kind,
        declared_mime=(declared_mime or "")[:100] or None,
        scan_status="staging",
        staging_expires_at=utcnow() + STAGING_TTL,
        uploaded_by_user_id=uploaded_by,
    )
    db.add(doc)
    db.flush()
    return StoredUpload(doc, token)


def claim_uploads(
    db: Session, application: Application, tokens: list[str], submission_key: uuid.UUID | None, max_total: int
) -> list[ApplicationDocument]:
    """Ordnet Staging-Dateien der Bewerbung zu. Tokens sind nur mit dem passenden Formularschlüssel gültig."""
    if not tokens:
        return []
    hashes = [hash_token(t) for t in tokens]
    docs = list(
        db.execute(
            select(ApplicationDocument)
            .where(
                ApplicationDocument.upload_token_hash.in_(hashes),
                ApplicationDocument.application_id.is_(None),
                ApplicationDocument.scan_status == "staging",
            )
            .with_for_update()
        ).scalars()
    )
    if len(docs) != len(set(hashes)) or any(d.submission_key != submission_key for d in docs):
        raise bad_request(
            "Mindestens eine hochgeladene Datei ist nicht mehr verfügbar. Bitte laden Sie die Dateien erneut hoch.",
            {"documents": "Bitte erneut hochladen"},
            code="upload_expired",
        )
    if sum(d.size_bytes for d in docs) > max_total:
        raise bad_request(
            f"Alle Dateien zusammen dürfen höchstens {max_total // (1024 * 1024)} MB groß sein.",
            {"documents": "Gesamtgröße überschritten"},
        )
    for d in docs:
        d.application_id = application.id
        d.scan_status = "pending"
        d.staging_expires_at = None
    return docs


def scan_pending(db: Session, limit: int = 20) -> dict[str, int]:
    counts = {"clean": 0, "infected": 0, "error": 0, "deferred": 0}
    docs = list(
        db.execute(
            select(ApplicationDocument)
            .where(ApplicationDocument.scan_status == "pending")
            .order_by(ApplicationDocument.created_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        ).scalars()
    )
    for doc in docs:
        source = _path("incoming", doc.storage_key)
        try:
            result = clamav.scan_file(source)
        except (clamav.ScannerUnavailable, FileNotFoundError) as exc:
            doc.scan_attempts += 1
            if doc.scan_attempts >= MAX_SCAN_ATTEMPTS:
                doc.scan_status = "error"
                doc.scanned_at = utcnow()
                _scan_problem_task(db, doc)
                counts["error"] += 1
            else:
                counts["deferred"] += 1
            log.warning("Virenprüfung nicht möglich (%s)", type(exc).__name__)
            continue
        doc.scan_attempts += 1
        doc.scanned_at = utcnow()
        doc.scan_status = "clean" if result.clean else "infected"
        doc.scan_signature = result.signature
        target = _path(_area(doc.scan_status), doc.storage_key)
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        shutil.move(source, target)
        if not result.clean:
            _scan_problem_task(db, doc)
            audit.record(
                db,
                "document.quarantined",
                audit.SYSTEM,
                object_type="document",
                object_id=doc.id,
                details={
                    "application_id": str(doc.application_id) if doc.application_id else None,
                    "inbound_mail_id": str(doc.inbound_mail_id) if doc.inbound_mail_id else None,
                    "signature": result.signature,
                },
                system=True,
            )
        counts[doc.scan_status] += 1
    db.commit()
    return counts


def _scan_problem_task(db: Session, doc: ApplicationDocument) -> None:
    if doc.inbound_mail_id is not None:
        return  # Anhang im E-Mail-Eingang: der Sperrvermerk erscheint dort an der Nachricht
    owner = db.get(Application, doc.application_id) if doc.application_id else None
    create_task(
        db,
        type="dokument_pruefung_fehlgeschlagen",
        source_type="document",
        source_id=str(doc.id),
        application_id=doc.application_id,
        assignee_org_unit_id=owner.owning_org_unit_id if owner else None,
        title="Dokument in Quarantäne"
        if doc.scan_status == "infected"
        else "Virenprüfung eines Dokuments fehlgeschlagen",
    )


def open_clean(doc: ApplicationDocument) -> Path:
    if doc.scan_status != "clean":
        raise FileNotFoundError(doc.storage_key)
    return _path("clean", doc.storage_key)


def cleanup_staging(db: Session) -> int:
    """Entfernt nicht abgesendete Uploads nach Ablauf der Frist sowie verwaiste temporäre Dateien."""
    now = utcnow()
    expired = list(
        db.execute(
            select(ApplicationDocument).where(
                ApplicationDocument.scan_status == "staging",
                ApplicationDocument.application_id.is_(None),
                ApplicationDocument.staging_expires_at < now,
            )
        ).scalars()
    )
    for doc in expired:
        _path("incoming", doc.storage_key).unlink(missing_ok=True)
    if expired:
        db.execute(delete(ApplicationDocument).where(ApplicationDocument.id.in_([d.id for d in expired])))
    db.commit()
    tmp = _root() / "tmp"
    if tmp.is_dir():
        for leftover in tmp.iterdir():
            if now.timestamp() - leftover.stat().st_mtime > STAGING_TTL.total_seconds():
                leftover.unlink(missing_ok=True)
    return len(expired)


def staging_usage(db: Session, submission_key: uuid.UUID) -> tuple[int, int]:
    """Anzahl und Gesamtgröße der bereits hochgeladenen, noch nicht abgesendeten Dateien eines Formulars."""
    row = db.execute(
        select(func.count(), func.coalesce(func.sum(ApplicationDocument.size_bytes), 0)).where(
            ApplicationDocument.submission_key == submission_key, ApplicationDocument.scan_status == "staging"
        )
    ).one()
    return int(row[0]), int(row[1])


def staged_categories(db: Session, tokens: list[str]) -> list[str]:
    """Kategorien noch nicht zugeordneter Uploads (für die Pflichtprüfung vor dem Speichern)."""
    if not tokens:
        return []
    return list(
        db.execute(
            select(ApplicationDocument.category).where(
                ApplicationDocument.upload_token_hash.in_([hash_token(t) for t in tokens]),
                ApplicationDocument.application_id.is_(None),
            )
        ).scalars()
    )


def discard_staged(db: Session, doc: ApplicationDocument) -> None:
    if doc.application_id is not None or doc.scan_status != "staging":
        return
    _path("incoming", doc.storage_key).unlink(missing_ok=True)
    db.delete(doc)


def remove_file(status: str, key: str) -> None:
    """Entfernt die Datei eines gelöschten Dokuments aus allen Bereichen (DS-01)."""
    for area in {_area(status), "incoming", "clean", "quarantine"}:
        _path(area, key).unlink(missing_ok=True)


def remove_orphans(db: Session, min_age_seconds: int = 3600) -> int:
    """Bereinigung: Dateien ohne Dokumentdatensatz (z. B. nach abgebrochener Löschung) werden entfernt."""
    removed = 0
    now = utcnow().timestamp()
    for area in ("incoming", "clean", "quarantine"):
        base = _root() / area
        if not base.is_dir():
            continue
        files = [f for f in base.glob("*/*") if f.is_file() and now - f.stat().st_mtime > min_age_seconds]
        for start in range(0, len(files), 500):
            chunk = files[start : start + 500]
            known = set(
                db.execute(
                    select(ApplicationDocument.storage_key).where(
                        ApplicationDocument.storage_key.in_([f.name for f in chunk])
                    )
                ).scalars()
            )
            for f in chunk:
                if f.name not in known:
                    f.unlink(missing_ok=True)
                    removed += 1
    return removed
