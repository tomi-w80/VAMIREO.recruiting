"""Postfach des E-Mail-Eingangs (0.5.2): IMAP-Konfiguration, Verbindungstest, Abruf anstoßen.

Das Passwort wird verschlüsselt gespeichert und nie ausgegeben. Administratoren sehen hier keine
Nachrichten; die Bearbeitung des Eingangs erfordert das Fachrecht `application.mail_intake`.
"""

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from app.authn.deps import require_system
from app.authz.principal import Principal
from app.core.crypto import encrypt_secret
from app.core.errors import bad_request, conflict
from app.db.session import get_db
from app.services import audit, mail_intake
from app.services.ldap_config import validate_ca_pem
from app.workers.trigger import MAIL_INTAKE, trigger

router = APIRouter(prefix="/admin/mail-intake", tags=["Administration: E-Mail-Eingang"])
_manage = require_system("system.mail_intake.manage")


class ImapOut(BaseModel):
    enabled: bool
    host: str
    port: int
    security: str
    username: str
    password_set: bool
    folder: str
    processed_action: str
    processed_folder: str
    ca_certificates_pem: str
    timeout_seconds: int
    last_fetch_at: str | None
    last_fetch_ok: bool | None
    last_fetch_message: str | None
    last_fetch_count: int | None
    open_count: int
    version: int


_FOLDER_HINT = "Nur Buchstaben ohne Umlaute, Ziffern, Leerzeichen sowie . _ - /"


class ImapIn(BaseModel):
    version: int
    enabled: bool
    host: str = Field(default="", max_length=255)
    port: int = Field(ge=1, le=65535)
    security: Literal["tls", "starttls"]
    username: str = Field(default="", max_length=255)
    # None = unverändert lassen, "" = löschen
    password: str | None = Field(default=None, max_length=500)
    folder: str = Field(default="INBOX", max_length=200)
    processed_action: Literal["move", "delete"]
    processed_folder: str = Field(default="VAMIREO-uebernommen", max_length=200)
    ca_certificates_pem: str = Field(default="", max_length=100_000)
    timeout_seconds: int = Field(default=30, ge=5, le=120)

    @model_validator(mode="after")
    def _check(self) -> "ImapIn":
        self.host = self.host.strip()
        self.username = self.username.strip()
        self.folder = self.folder.strip()
        self.processed_folder = self.processed_folder.strip()
        if not mail_intake.FOLDER_PATTERN.match(self.folder):
            raise ValueError(f"Ordner: {_FOLDER_HINT}.")
        if not mail_intake.FOLDER_PATTERN.match(self.processed_folder):
            raise ValueError(f"Ordner für übernommene Nachrichten: {_FOLDER_HINT}.")
        if self.processed_action == "move" and self.processed_folder.lower() == self.folder.lower():
            raise ValueError("Der Ordner für übernommene Nachrichten muss sich vom Eingangsordner unterscheiden.")
        if self.enabled and (not self.host or not self.username):
            raise ValueError("Für den Abruf sind Server und Benutzername erforderlich.")
        return self


def _out(db: Session) -> ImapOut:
    cfg = mail_intake.get_config(db)
    return ImapOut(
        enabled=cfg.enabled,
        host=cfg.host,
        port=cfg.port,
        security=cfg.security,
        username=cfg.username,
        password_set=cfg.password_enc is not None,
        folder=cfg.folder,
        processed_action=cfg.processed_action,
        processed_folder=cfg.processed_folder,
        ca_certificates_pem=cfg.ca_certificates_pem,
        timeout_seconds=cfg.timeout_seconds,
        last_fetch_at=cfg.last_fetch_at.isoformat() if cfg.last_fetch_at else None,
        last_fetch_ok=cfg.last_fetch_ok,
        last_fetch_message=cfg.last_fetch_message,
        last_fetch_count=cfg.last_fetch_count,
        open_count=mail_intake.open_count(db),
        version=cfg.version,
    )


@router.get("", response_model=ImapOut)
def read(_: Principal = Depends(_manage), db: Session = Depends(get_db)) -> ImapOut:
    out = _out(db)
    db.commit()
    return out


@router.put("", response_model=ImapOut)
def write(body: ImapIn, actor: Principal = Depends(_manage), db: Session = Depends(get_db)) -> ImapOut:
    cfg = mail_intake.get_config(db)
    if cfg.version != body.version:
        raise conflict()
    validate_ca_pem(body.ca_certificates_pem)
    if body.enabled and (body.password == "" or (body.password is None and cfg.password_enc is None)):
        raise bad_request("Für den Abruf ist das Passwort des Postfachs erforderlich.", {"password": "Pflichtfeld"})
    changed = []
    for key in (
        "enabled",
        "host",
        "port",
        "security",
        "username",
        "folder",
        "processed_action",
        "processed_folder",
        "ca_certificates_pem",
        "timeout_seconds",
    ):
        value = getattr(body, key)
        if getattr(cfg, key) != value:
            setattr(cfg, key, value)
            changed.append(key)
    if body.password is not None:
        cfg.password_enc = encrypt_secret(body.password, mail_intake.password_context()) if body.password else None
        changed.append("password")
    cfg.updated_by = actor.user.id
    audit.record(
        db,
        "config.mail_intake.updated",
        actor.actor,
        object_type="config",
        object_id="mail_intake",
        details={"fields": changed},
    )
    db.commit()
    if cfg.enabled:
        trigger(MAIL_INTAKE)
    return _out(db)


class ResultOut(BaseModel):
    ok: bool
    message: str


@router.post("/test", response_model=ResultOut)
def test(actor: Principal = Depends(_manage), db: Session = Depends(get_db)) -> ResultOut:
    """Anmeldung und Ordnerauswahl mit der gespeicherten Konfiguration; es wird nichts abgerufen."""
    cfg = mail_intake.get_config(db)
    ok, message = mail_intake.test_connection(cfg)
    audit.record(
        db, "config.mail_intake.tested", actor.actor, object_type="config", object_id="mail_intake", details={"ok": ok}
    )
    db.commit()
    return ResultOut(ok=ok, message=message)


@router.post("/fetch", response_model=ResultOut, status_code=202)
def fetch_now(_: Principal = Depends(_manage), db: Session = Depends(get_db)) -> ResultOut:
    cfg = mail_intake.get_config(db)
    db.commit()
    if not cfg.enabled:
        return ResultOut(ok=False, message="Der E-Mail-Eingang ist ausgeschaltet.")
    trigger(MAIL_INTAKE)
    return ResultOut(ok=True, message="Der Abruf wurde angestoßen. Das Ergebnis erscheint in wenigen Sekunden.")
