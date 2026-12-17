"""Berechtigungskatalog und Standardrollen (docs/ROLLEN_RECHTE.md §4 und §5).

Der Katalog ist die einzige Quelle für Rechte. Er wird bei jeder Migration in die Tabelle
`permissions` synchronisiert. Standardrollen werden nur angelegt, wenn sie fehlen; ihre Rechte
können danach in der Administration angepasst werden und werden nicht überschrieben.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PermissionDef:
    key: str
    category: str
    description: str
    kind: str  # "system" (objektunabhängig) | "object" (gegen Geltungsbereich geprüft)


def _p(key: str, category: str, description: str, kind: str = "object") -> PermissionDef:
    return PermissionDef(key, category, description, kind)


_SYS = "system"
CATALOG: tuple[PermissionDef, ...] = (
    _p(
        "system.users.manage",
        "System",
        "Benutzer anlegen, freischalten, intern deaktivieren, MFA zurücksetzen",
        _SYS,
    ),
    _p(
        "system.roles.manage",
        "System",
        "Rollen und Einzelrechte konfigurieren, Rollen zuweisen und entziehen",
        _SYS,
    ),
    _p("system.ldap.manage", "System", "LDAP-/AD-Konfiguration inklusive Verbindungstests", _SYS),
    _p("system.smtp.manage", "System", "SMTP-Konfiguration und Testversand", _SYS),
    _p(
        "system.mail_intake.manage",
        "System",
        "Postfach des E-Mail-Eingangs (IMAP), Verbindungstest und Abruf – ohne Einsicht in Nachrichten",
        _SYS,
    ),
    _p("system.org.manage", "System", "Organisationsstruktur, Verantwortliche, Stellvertreter", _SYS),
    _p(
        "system.settings.manage",
        "System",
        "Systemeinstellungen, Sitzungen, MFA-Richtlinie, Corporate Design",
        _SYS,
    ),
    _p("system.holidays.manage", "System", "Feiertage", _SYS),
    _p("system.info.read", "System", "System- und Versionsinformationen", _SYS),
    _p("system.logs.read", "System", "Technische Systemprotokolle (ohne Bewerberdaten)", _SYS),
    _p("system.api_docs.read", "System", "Interne API-Dokumentation", _SYS),
    _p("config.templates.manage", "Konfiguration", "E-Mail-Vorlagen", _SYS),
    _p("config.form.manage", "Konfiguration", "Formularfelder des Bewerbungsformulars", _SYS),
    _p("config.escalation.manage", "Konfiguration", "Bearbeitungsfristen und Eskalationsregeln", _SYS),
    _p("config.retention.manage", "Konfiguration", "Aufbewahrungs- und Löschregeln", _SYS),
    _p("config.privacy_notices.manage", "Konfiguration", "Datenschutzhinweise, Einwilligungstexte und Impressum", _SYS),
    _p("config.approvals.manage", "Konfiguration", "Beteiligungs- und Freigaberegeln", _SYS),
    _p("job.read", "Stellen", "Stellen intern einsehen"),
    _p("job.manage", "Stellen", "Stellen anlegen, bearbeiten, duplizieren"),
    _p("job.publish", "Stellen", "Stellen veröffentlichen, planen, deaktivieren"),
    _p("job.archive", "Stellen", "Stellen archivieren"),
    _p("job.contact_signatures", "Stellen", "Signaturen der Ansprechpartner pflegen"),
    _p("application.list_summary", "Bewerbungen", "Übersicht mit eingeschränkten Feldern"),
    _p("application.read", "Bewerbungen", "Bewerberakte lesen"),
    _p("application.create_manual", "Bewerbungen", "Bewerbungen manuell erfassen"),
    _p(
        "application.mail_intake",
        "Bewerbungen",
        "E-Mail-Eingang: Nachrichten des Bewerbungspostfachs sichten, übernehmen, zuordnen, verwerfen",
    ),
    _p("application.edit", "Bewerbungen", "Stammdaten ergänzen und korrigieren, Zuordnungen, Fristen"),
    _p("application.assign", "Bewerbungen", "Zuweisen an Fachbereiche und Personen, Zuweisungen entziehen"),
    _p("application.transition", "Bewerbungen", "Statusübergänge der Personalabteilung"),
    _p("application.release", "Bewerbungen", "Freigabe von Einladung, Absage und Zusage"),
    _p("application.decide", "Bewerbungen", "Fachbereichsentscheidung: Einladung, Ablehnung, Vertagen"),
    _p("application.send_direct", "Bewerbungen", "Einladung/Absage ohne Freigabe direkt versenden"),
    _p("application.followup.manage", "Bewerbungen", "Wiedervorlagen verwalten"),
    _p("application.notes.read", "Bewerbungen", "Interne Bemerkungen lesen"),
    _p("application.notes.write", "Bewerbungen", "Interne Bemerkungen schreiben"),
    _p("application.ratings.write", "Bewerbungen", "Bewertungen abgeben"),
    _p("application.documents.read", "Bewerbungen", "Geprüfte Dokumente anzeigen und herunterladen"),
    _p("application.documents.upload", "Bewerbungen", "Dokumente nachreichen"),
    _p("application.documents.quarantine", "Bewerbungen", "Gesperrte Dateien verwalten (ohne Download)"),
    _p("application.communication.read", "Bewerbungen", "Kommunikationshistorie lesen"),
    _p("application.communication.send", "Bewerbungen", "E-Mails an Bewerbende senden"),
    _p("application.close", "Bewerbungen", "Administrativer Abschluss, Rückzug erfassen"),
    _p("application.restrict", "Bewerbungen", "Einschränkung der Verarbeitung"),
    _p("application.delete", "Bewerbungen", "Vorzeitige Löschung"),
    _p("application.legal_hold.manage", "Bewerbungen", "Löschsperren verwalten"),
    _p("interview.read", "Gespräche", "Termine einsehen"),
    _p("interview.manage", "Gespräche", "Termine anlegen, verschieben, absagen"),
    _p("interview.record", "Gespräche", "Gesprächsnotizen und Ergebnis erfassen"),
    _p("approval.decide", "Beteiligung", "Beteiligungs- und Freigabeanfragen entscheiden"),
    _p("pool.read", "Bewerberpool", "Pool durchsuchen"),
    _p("pool.manage", "Bewerberpool", "Einwilligung anfordern, Aufnahme, Zuordnung, Widerruf"),
    _p("stats.read", "Auswertungen", "Auswertungen einsehen"),
    _p("stats.export", "Auswertungen", "Auswertungen exportieren"),
    _p("dsr.manage", "Datenschutz", "Betroffenenanfragen bearbeiten"),
    _p("retention.read", "Datenschutz", "Löschfristen und Löschnachweise einsehen"),
    _p("audit.read", "Protokoll", "Audit-Log lesen (Referenzen, keine Inhalte)", _SYS),
    _p("audit.export", "Protokoll", "Audit-Log exportieren", _SYS),
)

BY_KEY: dict[str, PermissionDef] = {p.key: p for p in CATALOG}
SYSTEM_PERMISSIONS = frozenset(p.key for p in CATALOG if p.kind == "system")
OBJECT_PERMISSIONS = frozenset(p.key for p in CATALOG if p.kind == "object")
# Rechte, deren Vergabe Zugriff auf Bewerberdaten eröffnet – Vergabe erfordert eine Begründung.
APPLICANT_DATA_PERMISSIONS = frozenset(
    {
        "application.read",
        "application.documents.read",
        "application.communication.read",
        "application.mail_intake",
        "pool.read",
        "dsr.manage",
    }
)
# Rechte, die nur Administratoren zugeschrieben werden und für die die MFA-Richtlinie greift.
MFA_SENSITIVE_PREFIX = "system."
#: Administrationsrechte: nur für lokale Konten wirksam und nur mit Zwei-Faktor-Anmeldung (TA-P01, TA-P03).
ADMIN_PERMISSION_PREFIX = MFA_SENSITIVE_PREFIX
ADMIN_ONLY_LOCAL_MESSAGE = (
    "Rollen mit Administrationsrechten können nur lokalen Konten zugewiesen werden. Die Anmeldung als "
    "Administration muss auch ohne Active Directory funktionieren. Legen Sie dafür ein eigenes lokales Konto an."
)


def admin_permissions(perms: frozenset[str] | set[str]) -> set[str]:
    """Administrationsrechte innerhalb einer Rechtemenge."""
    return {p for p in perms if p.startswith(ADMIN_PERMISSION_PREFIX)}


def _with_prefix(prefix: str) -> set[str]:
    return {p.key for p in CATALOG if p.key.startswith(prefix)}


@dataclass(frozen=True)
class RoleDef:
    key: str
    name: str
    description: str
    permissions: frozenset[str]


_HR = {
    "config.templates.manage",
    "config.form.manage",
    "config.escalation.manage",
    "config.approvals.manage",
    *_with_prefix("job."),
    *_with_prefix("application."),
    *_with_prefix("interview."),
    *_with_prefix("pool."),
    "stats.read",
    "stats.export",
    "dsr.manage",
    "retention.read",
} - {"application.send_direct"}

DEFAULT_ROLES: tuple[RoleDef, ...] = (
    RoleDef(
        "administrator",
        "Administrator",
        "Technische Administration und Benutzerverwaltung – kein Zugriff auf Bewerberdaten.",
        frozenset(_with_prefix("system.") | {"config.escalation.manage", "audit.read"}),
    ),
    RoleDef(
        "personalabteilung",
        "Personalabteilung",
        "Steuerung der Bewerbungsverfahren im zugewiesenen Zuständigkeitsbereich.",
        frozenset(_HR),
    ),
    RoleDef(
        "fachbereichsleitung",
        "Fachbereichsleitung",
        "Sichtung und Entscheidung zu ausdrücklich zugewiesenen Bewerbungen.",
        frozenset(
            {
                "job.read",
                "application.list_summary",
                "application.read",
                "application.decide",
                "application.followup.manage",
                "application.notes.read",
                "application.notes.write",
                "application.ratings.write",
                "application.documents.read",
                "application.communication.read",
                "interview.read",
                "interview.record",
            }
        ),
    ),
    RoleDef(
        "fachbereichsmitarbeiter",
        "Fachbereichsmitarbeiter",
        "Bearbeitung zugewiesener Bewerbungen entsprechend erteilter Rechte.",
        frozenset(
            {
                "job.read",
                "application.list_summary",
                "application.read",
                "application.notes.read",
                "application.notes.write",
                "application.ratings.write",
                "application.documents.read",
                "interview.read",
                "interview.record",
            }
        ),
    ),
    RoleDef(
        "geschaeftsfuehrung",
        "Geschäftsführung",
        "Berechtigungsgesteuerte Übersicht und optionale Freigaben.",
        frozenset({"job.read", "application.list_summary", "approval.decide", "stats.read", "stats.export"}),
    ),
    RoleDef(
        "interessenvertretung",
        "Interessenvertretung",
        "Verfahrensbezogene Beteiligung im erforderlichen Umfang.",
        frozenset({"application.list_summary", "application.read", "application.documents.read", "approval.decide"}),
    ),
    RoleDef(
        "datenschutzbeauftragter",
        "Datenschutzbeauftragter",
        "Datenschutzbezogene Prüfungen im erforderlichen Umfang.",
        frozenset(
            {
                "config.retention.manage",
                "config.privacy_notices.manage",
                "application.list_summary",
                "application.delete",
                "application.legal_hold.manage",
                "dsr.manage",
                "retention.read",
                "audit.read",
                "audit.export",
            }
        ),
    ),
)

assert all(p in BY_KEY for r in DEFAULT_ROLES for p in r.permissions), "Unbekanntes Recht in Standardrolle"
