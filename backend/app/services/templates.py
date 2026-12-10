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
    # seit 0.4.0
    "gespraechsdatum": "Datum und Uhrzeit des Gesprächs (gleich {{termin}})",
    "gespraechsort": "Ort des Gesprächs (gleich {{ort}})",
    "videolink": "Link zur Videokonferenz, falls angegeben",
    "eintrittsdatum": "Vereinbartes Eintrittsdatum",
    # seit 0.5.0
    "einwilligungslink": "Persönlicher Link zur Pool-Einwilligung im Karriereportal",
    "gueltig_bis": "Gültigkeit der Pool-Einwilligung bzw. Frist der Anfrage",
    "freigabe": "Bezeichnung der Freigabe bzw. Beteiligung (nur interne Nachrichten)",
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
INTERNAL_ONLY = frozenset({"link", "aufgabe", "frist", "stufe", "freigabe"})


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


# Fiktive Beispieldaten für die Vorschau in sys → E-Mail-Vorlagen (keine realen Bewerberdaten).
SAMPLE_VALUES: dict[str, str] = {
    "vorname": "Erika",
    "nachname": "Musterfrau",
    "stellenbezeichnung": "Pflegefachkraft (m/w/d)",
    "bewerbungsnummer": "BW-2026-000123",
    "unternehmen": "Beispiel gGmbH",
    "eingangsdatum": "01.12.2026",
    "ansprechpartner": "Max Beispiel",
    "termin": "Dienstag, 15.12.2026, 10:00 Uhr",
    "dauer": "60 Minuten",
    "ort": "Verwaltung, Beispielstraße 1, Raum 2",
    "angeforderte_unterlagen": "- Abschlusszeugnis\n- Arbeitszeugnis",
    "rueckmeldefrist": "22.12.2026",
    "link": "https://recruiting.example.invalid/app/bewerbungen/beispiel",
    "aufgabe": "Bewerbung prüfen",
    "frist": "18.12.2026",
    "stufe": "1",
    "gespraechsdatum": "Dienstag, 15.12.2026, 10:00 Uhr",
    "gespraechsort": "Verwaltung, Beispielstraße 1, Raum 2",
    "videolink": "https://video.example.invalid/raum-123",
    "eintrittsdatum": "01.02.2027",
}


def preview_text(subject: str, body: str) -> tuple[str, str]:
    """Vorschau eines (ungespeicherten) Vorlagentexts mit fiktiven Beispieldaten (P4-01)."""
    values = SAMPLE_VALUES
    used = placeholders_in(subject) | placeholders_in(body)
    filled = {p: values.get(p, "") for p in used}
    return " ".join(_fill(subject, filled).split()), _fill(body, filled)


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
