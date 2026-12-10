"""E-Mail-Vorlagen mit Platzhaltern `{{name}}` (EM-01).

Nur Platzhalter aus der Positivliste sind zulässig. Pflichtplatzhalter einer Vorlage müssen vor
dem Versand auflösbar sein; andernfalls wird kein Versandauftrag erzeugt.
"""

import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import bad_request
from app.models import EmailTemplate

PLACEHOLDERS: dict[str, str] = {
    "vorname": "Vorname der Bewerberin bzw. des Bewerbers",
    "nachname": "Nachname der Bewerberin bzw. des Bewerbers",
    "stellenbezeichnung": "Bezeichnung der Stelle",
    "bewerbungsnummer": "Bewerbungsnummer",
    "unternehmen": "Gesellschaft bzw. Name der Organisation",
    "eingangsdatum": "Eingangsdatum der Bewerbung",
    "ansprechpartner": "Ansprechpartnerin bzw. Ansprechpartner",
    "termin": "Datum und Uhrzeit des Gesprächstermins",
    "dauer": "Voraussichtliche Dauer des Gesprächs",
    "ort": "Ort oder Videolink des Gesprächs",
    "angeforderte_unterlagen": "Liste der angeforderten Unterlagen",
    "rueckmeldefrist": "Frist für die Rückmeldung",
    "link": "Link in die Anwendung (nur interne Nachrichten)",
    "aufgabe": "Bezeichnung der Aufgabe (nur interne Nachrichten)",
    "frist": "Bearbeitungsfrist (nur interne Nachrichten)",
    "stufe": "Eskalationsstufe (nur interne Nachrichten)",
}
_PATTERN = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")


class TemplateError(ValueError):
    pass


@dataclass(frozen=True)
class Rendered:
    subject: str
    body: str
    template_key: str
    template_version: int


def placeholders_in(text: str) -> set[str]:
    return {m.group(1) for m in _PATTERN.finditer(text)}


# Platzhalter, die nur in internen Nachrichten zulässig sind (keine internen Links an Bewerbende).
INTERNAL_ONLY = frozenset({"link", "aufgabe", "frist", "stufe"})


def validate_template(subject: str, body: str, required: list[str], audience: str) -> None:
    used = placeholders_in(subject) | placeholders_in(body)
    unknown = sorted(p for p in used if p not in PLACEHOLDERS)
    if unknown:
        raise bad_request(
            "Unbekannte Platzhalter: " + ", ".join("{{" + p + "}}" for p in unknown),
            {"body_text": "Unbekannte Platzhalter"},
        )
    internal = sorted(used & INTERNAL_ONLY) if audience != "intern" else []
    if internal:
        raise bad_request(
            "Nur in internen Nachrichten zulässig: " + ", ".join("{{" + p + "}}" for p in internal),
            {"body_text": "Platzhalter nur intern zulässig"},
        )
    missing = sorted(set(required) - used)
    if missing:
        raise bad_request(
            "Pflichtplatzhalter fehlen: " + ", ".join("{{" + p + "}}" for p in missing),
            {"body_text": "Pflichtplatzhalter fehlen"},
        )
    if "\n" in subject or "\r" in subject:
        raise bad_request("Der Betreff darf keine Zeilenumbrüche enthalten.", {"subject": "Ungültig"})


def _fill(text: str, values: dict[str, str]) -> str:
    return _PATTERN.sub(lambda m: values.get(m.group(1), m.group(0)), text)


def render(db: Session, key: str, values: dict[str, str | None]) -> Rendered:
    template = db.execute(select(EmailTemplate).where(EmailTemplate.key == key)).scalar_one_or_none()
    if template is None:
        raise TemplateError(f"Vorlage {key} fehlt")
    clean = {k: v.strip() for k, v in values.items() if v and v.strip()}
    used = placeholders_in(template.subject) | placeholders_in(template.body_text)
    unresolved = sorted(p for p in used if p not in clean and p in template.required_placeholders)
    if unresolved:
        raise TemplateError("Nicht auflösbare Pflichtplatzhalter: " + ", ".join(unresolved))
    # Optionale, nicht belegte Platzhalter werden leer ersetzt statt roh versendet.
    filled = {p: clean.get(p, "") for p in used}
    subject = " ".join(_fill(template.subject, filled).split())
    return Rendered(subject, _fill(template.body_text, filled), template.key, template.version)
