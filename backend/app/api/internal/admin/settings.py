"""Systemeinstellungen und Corporate Design (AD-01, UI-01)."""

import hashlib
from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.authn.deps import require_system
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict
from app.core.time import utcnow
from app.db.session import get_db
from app.models import BrandingAsset, OrgUnit
from app.schemas.admin import SystemSettingsIn, SystemSettingsOut
from app.schemas.common import Message
from app.services import audit, release_notes
from app.services.settings import SystemSettings, get_system_settings, get_system_settings_version, save_system_settings
from app.workers.trigger import RELEASE, trigger

router = APIRouter(prefix="/admin/settings", tags=["Administration: Einstellungen"])
_settings = require_system("system.settings.manage")

_LOGO_TYPES = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg", b"RIFF": "image/webp"}
_MAX_LOGO = 1_000_000


def _field_message(error: Any) -> str:
    """Eigene Prüftexte der Einstellungen (z. B. Kontrast) anzeigen, sonst einen allgemeinen Hinweis."""
    if error.get("type") == "value_error":
        return str(error.get("msg", "")).removeprefix("Value error, ") or "Ungültiger Wert"
    return "Ungültiger Wert"


def _out(db: Session) -> SystemSettingsOut:
    s = get_system_settings(db)
    return SystemSettingsOut(
        version=get_system_settings_version(db),
        logo_custom=db.get(BrandingAsset, "logo") is not None,
        portal_logo_custom=db.get(BrandingAsset, "portal_logo") is not None,
        portal_sidebar_image_custom=db.get(BrandingAsset, "portal_sidebar_image") is not None,
        release_notification=release_notes.status(db),
        **s.model_dump(),
    )


@router.get("", response_model=SystemSettingsOut)
def read(_: Principal = Depends(_settings), db: Session = Depends(get_db)) -> SystemSettingsOut:
    return _out(db)


@router.put("", response_model=SystemSettingsOut)
def write(
    body: SystemSettingsIn, actor: Principal = Depends(_settings), db: Session = Depends(get_db)
) -> SystemSettingsOut:
    if get_system_settings_version(db) != body.version:
        raise conflict()
    old = get_system_settings(db).model_dump(mode="json")
    unknown = set(body.values) - set(SystemSettings.model_fields)
    if unknown:
        raise bad_request("Unbekannte Einstellungen: " + ", ".join(sorted(unknown)))
    try:
        new = SystemSettings.model_validate({**old, **body.values})
    except ValidationError as exc:
        fields = {".".join(str(p) for p in e["loc"]): _field_message(e) for e in exc.errors()}
        raise bad_request("Bitte prüfen Sie die markierten Eingaben.", fields) from exc
    if new.initiative_org_unit_id and db.get(OrgUnit, new.initiative_org_unit_id) is None:
        raise bad_request("Die Organisationseinheit existiert nicht.", {"initiative_org_unit_id": "Unbekannt"})
    if new.portal_company_id:
        company = db.get(OrgUnit, new.portal_company_id)
        if company is None or company.type != "gesellschaft":
            raise bad_request("Bitte eine Gesellschaft auswählen.", {"portal_company_id": "Keine Gesellschaft"})
    save_system_settings(db, new, actor.user.id)
    audit.record(
        db,
        "config.settings.updated",
        actor.actor,
        object_type="config",
        object_id="system",
        details={k: {"old": old[k], "new": v} for k, v in new.model_dump(mode="json").items() if old.get(k) != v},
    )
    db.commit()
    if new.release_mail_enabled and not old.get("release_mail_enabled", True):
        trigger(RELEASE)
    return _out(db)


_LOGO_SAVED = {
    "logo": "Das Logo wurde gespeichert.",
    "portal_logo": "Das Logo des Karriereportals wurde gespeichert.",
    "portal_sidebar_image": "Das Bild der Seitennavigation wurde gespeichert.",
}


async def _store_logo(key: str, file: UploadFile, actor: Principal, db: Session) -> Message:
    data = await file.read(_MAX_LOGO + 1)
    if len(data) > _MAX_LOGO:
        raise bad_request("Das Logo darf höchstens 1 MB groß sein.")
    content_type = next((t for sig, t in _LOGO_TYPES.items() if data.startswith(sig)), None)
    if content_type == "image/webp" and data[8:12] != b"WEBP":
        content_type = None
    if content_type is None:
        raise bad_request("Zulässig sind PNG, JPG oder WEBP.")
    digest = hashlib.sha256(data).hexdigest()
    asset = db.get(BrandingAsset, key)
    if asset is None:
        asset = BrandingAsset(key=key, content_type=content_type, data=data, sha256=digest, updated_at=utcnow())
        db.add(asset)
    else:
        asset.content_type, asset.data, asset.sha256, asset.updated_at = content_type, data, digest, utcnow()
    asset.updated_by = actor.user.id
    action = f"config.{key}.updated"
    audit.record(
        db,
        action,
        actor.actor,
        object_type="config",
        object_id=key,
        details={"sha256": digest, "content_type": content_type},
    )
    db.commit()
    return Message(message=_LOGO_SAVED[key])


def _delete_logo(key: str, actor: Principal, db: Session) -> None:
    asset = db.get(BrandingAsset, key)
    if asset is not None:
        db.delete(asset)
        action = f"config.{key}.reset"
        audit.record(db, action, actor.actor, object_type="config", object_id=key)
        db.commit()


@router.put("/logo", response_model=Message)
async def upload_logo(
    file: UploadFile = File(...), actor: Principal = Depends(_settings), db: Session = Depends(get_db)
) -> Message:
    return await _store_logo("logo", file, actor, db)


@router.delete("/logo", response_model=Message)
def reset_logo(actor: Principal = Depends(_settings), db: Session = Depends(get_db)) -> Message:
    _delete_logo("logo", actor, db)
    return Message(message="Das mitgelieferte Original-Logo wird wieder verwendet.")


@router.put("/portal-logo", response_model=Message)
async def upload_portal_logo(
    file: UploadFile = File(...), actor: Principal = Depends(_settings), db: Session = Depends(get_db)
) -> Message:
    """Eigenes Logo nur für das Karriereportal, z. B. das Logo der Gesellschaft (0.5.1)."""
    return await _store_logo("portal_logo", file, actor, db)


@router.delete("/portal-logo", response_model=Message)
def reset_portal_logo(actor: Principal = Depends(_settings), db: Session = Depends(get_db)) -> Message:
    _delete_logo("portal_logo", actor, db)
    return Message(message="Das Karriereportal zeigt wieder das Logo der Anwendung.")


@router.put("/portal-sidebar-image", response_model=Message)
async def upload_portal_sidebar_image(
    file: UploadFile = File(...), actor: Principal = Depends(_settings), db: Session = Depends(get_db)
) -> Message:
    """Bild über der Seitennavigation des Karriereportals, wie auf der Website der Gesellschaft (0.5.7)."""
    return await _store_logo("portal_sidebar_image", file, actor, db)


@router.delete("/portal-sidebar-image", response_model=Message)
def reset_portal_sidebar_image(actor: Principal = Depends(_settings), db: Session = Depends(get_db)) -> Message:
    _delete_logo("portal_sidebar_image", actor, db)
    return Message(message="Das Bild der Seitennavigation wurde entfernt.")
