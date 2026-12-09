"""Fachliche Einstellungen in der Datenbank (ohne Neustart wirksam)."""

import re
import uuid
from typing import Any

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.models import Setting


class SystemSettings(BaseModel):
    session_idle_minutes: int = Field(default=30, ge=5, le=480)
    session_absolute_hours: int = Field(default=10, ge=1, le=24)
    mfa_required_for_admins: bool = True
    local_lockout_threshold: int = Field(default=5, ge=3, le=20)
    local_lockout_minutes: int = Field(default=15, ge=1, le=1440)
    login_rate_limit_per_ip: int = Field(default=20, ge=5, le=1000)
    branding_primary_color: str = "#0069b4"
    # Basisadresse der Anwendung für Links in E-Mails und QR-Codes, z. B. https://recruiting.example.de
    app_base_url: str = Field(default="", max_length=200)
    # Ersatz für {{unternehmen}}, wenn der Bewerbung keine Gesellschaft zugeordnet ist
    organization_name: str = Field(default="Lebenshilfe Harzkreis-Quedlinburg gGmbH", min_length=1, max_length=200)
    # Bewerbungseingang (BW-01 bis BW-03)
    upload_max_file_mb: int = Field(default=20, ge=1, le=50)
    upload_max_total_mb: int = Field(default=50, ge=1, le=200)
    upload_max_files: int = Field(default=10, ge=1, le=30)
    form_min_fill_seconds: int = Field(default=5, ge=0, le=120)
    initiative_enabled: bool = False
    initiative_org_unit_id: uuid.UUID | None = None
    intake_due_business_days: int = Field(default=3, ge=1, le=30)
    # Verknüpfungen zu anderen VAMIREO-Anwendungen im App-Umschalter (leer = nicht angezeigt)
    link_doku_url: str = Field(default="", max_length=200)
    link_erp_url: str = Field(default="", max_length=200)
    link_project_url: str = Field(default="", max_length=200)

    @field_validator("branding_primary_color")
    @classmethod
    def _color(cls, v: str) -> str:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            raise ValueError("Farbe im Format #RRGGBB angeben")
        return v.lower()

    @field_validator("app_base_url", "link_doku_url", "link_erp_url", "link_project_url")
    @classmethod
    def _base_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if v and not re.fullmatch(r"https?://[A-Za-z0-9.\-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~\-/]*)?", v):
            raise ValueError("Adresse im Format https://host[:port][/pfad] angeben")
        return v


_KEY = "system"


def get_system_settings(db: Session) -> SystemSettings:
    row = db.get(Setting, _KEY)
    data: dict[str, Any] = row.value if row and isinstance(row.value, dict) else {}
    return SystemSettings.model_validate(data)


def get_system_settings_version(db: Session) -> int:
    row = db.get(Setting, _KEY)
    return row.version if row else 0


def save_system_settings(db: Session, new: SystemSettings, user_id: uuid.UUID | None) -> Setting:
    row = db.get(Setting, _KEY)
    if row is None:
        row = Setting(key=_KEY, value=new.model_dump(mode="json"), updated_by=user_id)
        db.add(row)
    else:
        row.value = new.model_dump(mode="json")
        row.updated_by = user_id
    db.flush()
    return row
