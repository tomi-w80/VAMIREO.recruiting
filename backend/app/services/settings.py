"""Fachliche Einstellungen in der Datenbank (ohne Neustart wirksam)."""

import re
import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.models import Setting
from app.services import richtext


def contrast_with_white(color: str) -> float:
    """Kontrastverhältnis nach WCAG 2.2 zwischen #RRGGBB und Weiß."""

    def channel(c: int) -> float:
        x = c / 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    lum = 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
    return 1.05 / (lum + 0.05)


# Symbole für Verweise in der Fußzeile des Karriereportals (0.5.7); reine Darstellung, keine Funktion
PORTAL_ICONS = ("frage", "telefon", "auto", "fahne", "dokument", "info", "paragraf", "brief", "haus")
_LINK_URL = re.compile(
    r"(https?://[A-Za-z0-9.\-]+(:[0-9]{1,5})?(/[^\s\"'<>`]*)?|/[^\s\"'<>`]*|mailto:[^\s\"'<>`@]+@[^\s\"'<>`@]+)"
)


def portal_link_url(v: str) -> str:
    """Ziel eines Verweises im Karriereportal: https://…, http://…, Pfad ab / oder mailto: (kein javascript: usw.)."""
    v = v.strip()
    if v and not _LINK_URL.fullmatch(v):
        raise ValueError("Adresse im Format https://…, /pfad oder mailto:… angeben")
    return v


class PortalLink(BaseModel):
    """Verweis auf die Website der Gesellschaft im Rahmen des Karriereportals (Band, Seitennavigation, Fußzeile)."""

    label: str = Field(min_length=1, max_length=60)
    url: str = Field(min_length=1, max_length=300)
    icon: Literal["frage", "telefon", "auto", "fahne", "dokument", "info", "paragraf", "brief", "haus"] | None = None

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Bitte eine Bezeichnung angeben")
        return v

    @field_validator("url")
    @classmethod
    def _url(cls, v: str) -> str:
        v = portal_link_url(v)
        if not v:
            raise ValueError("Bitte eine Adresse angeben")
        return v


class SystemSettings(BaseModel):
    session_idle_minutes: int = Field(default=30, ge=5, le=480)
    session_absolute_hours: int = Field(default=10, ge=1, le=24)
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
    # Bewerbungsworkflow (Phase 3)
    # T26: Absage ohne E-Mail dokumentieren (Post/Telefon/persönlich) – Standard aus (OE-15)
    rejection_without_email_enabled: bool = False
    # Kriterien für menschliche Bewertungen (Skala 1–5); keine automatische Bewertung
    rating_criteria: list[str] = Field(
        default_factory=lambda: ["Fachliche Qualifikation", "Berufserfahrung", "Persönlicher Eindruck"],
        max_length=10,
    )
    # Gesellschaft im Kopf des Karriereportals (leer = einzige bzw. erste aktive Gesellschaft)
    portal_company_id: uuid.UUID | None = None
    # Gestaltung der Stellenübersicht im Karriereportal (0.5.1): Überschrift, Einleitung (formatiert),
    # Akzentfarbe der Stellenleisten. Die Farbe muss mit weißer Schrift WCAG-AA-Kontrast erreichen.
    portal_heading: str = Field(default="Unsere Stellenangebote", min_length=1, max_length=120)
    portal_intro_html: str = Field(default="", max_length=20000)
    portal_accent_color: str = "#1a73ab"
    # Rahmen wie auf der Website der Gesellschaft (0.5.7): Startseiten-Verweis und Verweise im Band,
    # linke Seitennavigation mit Überschrift und hervorgehobenen Kästen, Verweise in der Fußzeile.
    # Leer = Bereich wird nicht angezeigt. Anschrift im Kopf abschaltbar, wenn das Logo sie schon trägt.
    portal_home_url: str = Field(default="", max_length=300)
    portal_band_links: list[PortalLink] = Field(default_factory=list, max_length=6)
    portal_sidebar_heading: str = Field(default="", max_length=60)
    portal_sidebar_links: list[PortalLink] = Field(default_factory=list, max_length=15)
    portal_sidebar_box_links: list[PortalLink] = Field(default_factory=list, max_length=3)
    portal_footer_links: list[PortalLink] = Field(default_factory=list, max_length=10)
    portal_header_contact: bool = True
    # Update-Mitteilung per E-Mail an alle Mitarbeitenden bei jeder neuen Version (0.3.1, OE-41)
    release_mail_enabled: bool = True
    # Verknüpfungen zu anderen VAMIREO-Anwendungen im App-Umschalter (leer = nicht angezeigt)
    link_doku_url: str = Field(default="", max_length=200)
    link_erp_url: str = Field(default="", max_length=200)
    link_project_url: str = Field(default="", max_length=200)
    # Datenschutz (Phase 5): Kleingruppenschutz in Auswertungen (OE-26) und Aufbewahrung des Audit-Logs (OE-08)
    stats_min_group_size: int = Field(default=5, ge=2, le=50)
    audit_retention_months: int = Field(default=24, ge=6, le=120)

    @field_validator("rating_criteria")
    @classmethod
    def _criteria(cls, v: list[str]) -> list[str]:
        cleaned = [c.strip() for c in v if c.strip()]
        if len({c.lower() for c in cleaned}) != len(cleaned):
            raise ValueError("Kriterien müssen eindeutig sein")
        if any(len(c) > 80 for c in cleaned):
            raise ValueError("Kriterien dürfen höchstens 80 Zeichen lang sein")
        return cleaned

    @field_validator("branding_primary_color")
    @classmethod
    def _color(cls, v: str) -> str:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            raise ValueError("Farbe im Format #RRGGBB angeben")
        return v.lower()

    @field_validator("portal_accent_color")
    @classmethod
    def _accent(cls, v: str) -> str:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            raise ValueError("Farbe im Format #RRGGBB angeben")
        if contrast_with_white(v) < 4.5:
            raise ValueError("Zu hell: Weiße Schrift auf dieser Farbe ist nicht ausreichend lesbar (mind. 4,5 : 1)")
        return v.lower()

    @field_validator("portal_heading")
    @classmethod
    def _heading(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Bitte eine Überschrift angeben")
        return v

    @field_validator("portal_home_url")
    @classmethod
    def _home(cls, v: str) -> str:
        return portal_link_url(v)

    @field_validator("portal_sidebar_heading")
    @classmethod
    def _sidebar_heading(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("portal_intro_html")
    @classmethod
    def _intro(cls, v: str) -> str:
        cleaned = richtext.sanitize(v)
        return cleaned if richtext.text_content(cleaned) else ""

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
