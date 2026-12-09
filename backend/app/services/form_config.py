"""Zusätzliche Formularfelder (BW-01.4) und Prüfung ihrer Werte."""

import uuid
from datetime import date
from typing import Any

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.orm import Session

from app.models import FormField

TEXT_MAX = 500
TEXTAREA_MAX = 5000


def active_fields(db: Session, job_posting_id: uuid.UUID | None) -> list[FormField]:
    cond: ColumnElement[bool] = FormField.job_posting_id.is_(None)
    if job_posting_id:
        cond = or_(cond, FormField.job_posting_id == job_posting_id)
    return list(
        db.execute(
            select(FormField).where(FormField.active.is_(True), cond).order_by(FormField.sort_order, FormField.label)
        )
        .scalars()
        .all()
    )


def validate_values(fields: list[FormField], raw: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """Prüft übermittelte Werte gegen die Konfiguration. Unbekannte Schlüssel werden verworfen."""
    values: dict[str, Any] = {}
    errors: dict[str, str] = {}
    for f in fields:
        name = f"custom.{f.key}"
        value = raw.get(f.key)
        empty = (
            value is None or (isinstance(value, str) and not value.strip()) or (f.type == "checkbox" and value is False)
        )
        if empty:
            if f.required:
                errors[name] = "Pflichtfeld" if f.type != "checkbox" else "Bitte bestätigen"
            continue
        try:
            values[f.key] = _coerce(f, value)
        except ValueError as exc:
            errors[name] = str(exc)
    return values, errors


def _coerce(f: FormField, value: Any) -> Any:
    if f.type in ("text", "textarea"):
        if not isinstance(value, str):
            raise ValueError("Text erwartet")
        limit = TEXT_MAX if f.type == "text" else TEXTAREA_MAX
        if len(value) > limit:
            raise ValueError(f"Höchstens {limit} Zeichen")
        return value.strip()
    if f.type == "number":
        if isinstance(value, bool):
            raise ValueError("Zahl erwartet")
        try:
            number = float(str(value).replace(",", "."))
        except ValueError:
            raise ValueError("Zahl erwartet") from None
        if not -1e9 < number < 1e9:
            raise ValueError("Wert außerhalb des zulässigen Bereichs")
        return number
    if f.type == "date":
        try:
            return date.fromisoformat(str(value)).isoformat()
        except ValueError:
            raise ValueError("Datum im Format JJJJ-MM-TT erwartet") from None
    if f.type == "select":
        if value not in f.options:
            raise ValueError("Bitte einen der angebotenen Werte wählen")
        return value
    if f.type == "checkbox":
        if not isinstance(value, bool):
            raise ValueError("Ja/Nein erwartet")
        return value
    raise ValueError("Unbekannter Feldtyp")
