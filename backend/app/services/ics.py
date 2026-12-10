"""Kalenderdateien (iCalendar, RFC 5545) für Vorstellungsgespräche (VG-01, seit 0.4.0).

Eine Einladung, ihre Verschiebungen und die Absage tragen dieselbe `UID`; `SEQUENCE` steigt mit jeder
Änderung, damit Kalenderprogramme die Datei als Aktualisierung desselben Termins übernehmen.
Die Datei enthält keine internen Inhalte (Notizen, Bewertungen) und für interne Teilnehmende keine
Namen von Bewerbenden – nur Bewerbungsnummer und Stelle.
"""

from datetime import UTC, datetime, timedelta

from app.core.time import utcnow
from app.version import PRODUCT_NAME, __version__

DEFAULT_DURATION = 60


def _escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\n").replace("\n", "\\n")
    )


def _fold(line: str) -> str:
    """Zeilen nach 75 Oktetten umbrechen (Fortsetzung mit führendem Leerzeichen)."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    parts: list[str] = []
    current = b""
    for ch in line:
        encoded = ch.encode("utf-8")
        if len(current) + len(encoded) > (75 if not parts else 74):
            parts.append(current.decode("utf-8"))
            current = b""
        current += encoded
    parts.append(current.decode("utf-8"))
    return "\r\n ".join(parts)


def _utc(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def build(
    *,
    uid: str,
    sequence: int,
    starts_at: datetime,
    duration_minutes: int | None,
    summary: str,
    location: str,
    description: str = "",
    organizer: str | None = None,
    cancel: bool = False,
) -> str:
    """Erzeugt eine VCALENDAR-Datei mit genau einem Termin (CRLF-Zeilenenden)."""
    method = "CANCEL" if cancel else ("REQUEST" if organizer else "PUBLISH")
    ends_at = starts_at + timedelta(minutes=duration_minutes or DEFAULT_DURATION)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//VAMIREO//{PRODUCT_NAME} {__version__}//DE",
        "CALSCALE:GREGORIAN",
        f"METHOD:{method}",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"SEQUENCE:{sequence}",
        f"DTSTAMP:{_utc(utcnow())}",
        f"DTSTART:{_utc(starts_at)}",
        f"DTEND:{_utc(ends_at)}",
        f"SUMMARY:{_escape(summary)}",
        f"LOCATION:{_escape(location)}",
    ]
    if description:
        lines.append(f"DESCRIPTION:{_escape(description)}")
    if organizer:
        lines.append(f"ORGANIZER:mailto:{organizer}")
    lines.append("STATUS:CANCELLED" if cancel else "STATUS:CONFIRMED")
    lines += ["TRANSP:OPAQUE", "END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"
