"""Übergangsmatrix als Daten (docs/WORKFLOW_STATUSMATRIX.md §2).

API, Kanban-Ansicht und Tests leiten sich von dieser Tabelle ab. Nicht aufgeführte Übergänge sind
unzulässig (AT-27). Seit 0.4.0 vollständig (T01–T27); Freigaberegeln (BET-01) folgen mit Phase 5.
"""

from dataclasses import dataclass

STATUS_LABELS: dict[str, str] = {
    "neu_eingegangen": "Neu eingegangen",
    "in_pruefung": "In Prüfung",
    "unterlagen_angefordert": "Unterlagen angefordert",
    "im_fachbereich": "Im Fachbereich",
    "einladung_vorgeschlagen": "Einladung vorgeschlagen",
    "ablehnung_vorgeschlagen": "Ablehnung vorgeschlagen",
    "zurueckgestellt": "Zurückgestellt",
    "eingeladen": "Eingeladen",
    "gespraech_durchgefuehrt": "Gespräch durchgeführt",
    "in_entscheidungsfindung": "In Entscheidungsfindung",
    "zusage_erteilt": "Zusage erteilt",
    "eingestellt": "Eingestellt",
    "abgelehnt": "Abgelehnt",
    "zurueckgezogen": "Zurückgezogen",
    "abgeschlossen": "Abgeschlossen",
}
CLOSED_STATUSES = frozenset({"eingestellt", "abgelehnt", "zurueckgezogen", "abgeschlossen"})
ACTIVE_STATUSES = frozenset(STATUS_LABELS) - CLOSED_STATUSES


@dataclass(frozen=True)
class TransitionDef:
    key: str
    label: str
    sources: frozenset[str]
    targets: tuple[str, ...]  # mehrere Ziele: Auswahl über Pflichtangabe `target` (T13, T16)
    permission: str
    # Art der Ausführung: "status" (allgemeiner Endpunkt), "assign" (Zuweisung), "decide"
    # (Fachbereichsentscheidung, Ergebnis der Aggregationsregel), "release" (versandgekoppelt)
    kind: str = "status"
    coupled: bool = False  # Zielstatus erst nach SMTP-Übergabe (§3)
    allowed_while_pending: bool = False


def _t(
    key: str, label: str, sources: set[str] | frozenset[str], targets: tuple[str, ...], permission: str, **kw
) -> TransitionDef:  # noqa: ANN003, E501
    return TransitionDef(key, label, frozenset(sources), targets, permission, **kw)


_REJECTABLE = {
    "ablehnung_vorgeschlagen",
    "in_pruefung",
    "unterlagen_angefordert",
    "zurueckgestellt",
    "gespraech_durchgefuehrt",
    "in_entscheidungsfindung",
}

TRANSITIONS: dict[str, TransitionDef] = {
    t.key: t
    for t in (
        _t("T02", "Prüfung beginnen", {"neu_eingegangen"}, ("in_pruefung",), "application.transition"),
        _t(
            "T03",
            "Unterlagen anfordern",
            {"neu_eingegangen", "in_pruefung"},
            ("unterlagen_angefordert",),
            "application.transition",
        ),
        _t(
            "T04",
            "Unterlagen eingegangen",
            {"unterlagen_angefordert"},
            ("in_pruefung",),
            "application.transition",
        ),
        _t(
            "T05",
            "An Fachbereich weiterleiten",
            {"neu_eingegangen", "in_pruefung", "unterlagen_angefordert"},
            ("im_fachbereich",),
            "application.assign",
            kind="assign",
        ),
        _t(
            "T06",
            "Einladung vorschlagen",
            {"im_fachbereich", "zurueckgestellt"},
            ("einladung_vorgeschlagen",),
            "application.decide",
            kind="decide",
        ),
        _t(
            "T07",
            "Ablehnung vorschlagen",
            {"im_fachbereich", "zurueckgestellt"},
            ("ablehnung_vorgeschlagen",),
            "application.decide",
            kind="decide",
        ),
        _t(
            "T08",
            "Auf später vertagen",
            {"im_fachbereich", "zurueckgestellt"},
            ("zurueckgestellt",),
            "application.decide",
            kind="decide",
        ),
        _t(
            "T09",
            "Zurückstellen",
            {"in_pruefung", "unterlagen_angefordert"},
            ("zurueckgestellt",),
            "application.transition",
        ),
        _t("T10", "Wieder aufnehmen", {"zurueckgestellt"}, ("in_pruefung",), "application.transition"),
        _t(
            "T11",
            "Erneut an Fachbereich weiterleiten",
            {"zurueckgestellt"},
            ("im_fachbereich",),
            "application.assign",
            kind="assign",
        ),
        _t(
            "T12",
            "Einladung versenden",
            {"einladung_vorgeschlagen", "in_pruefung", "im_fachbereich"},
            ("eingeladen",),
            "application.release",
            kind="release",
            coupled=True,
        ),
        _t(
            "T13",
            "Einladungsvorschlag zurückweisen",
            {"einladung_vorgeschlagen"},
            ("in_pruefung", "im_fachbereich"),
            "application.transition",
        ),
        _t(
            "T14",
            "Absage versenden",
            _REJECTABLE,
            ("abgelehnt",),
            "application.release",
            kind="release",
            coupled=True,
        ),
        _t(
            "T15",
            "Absage direkt versenden",
            {"im_fachbereich", "zurueckgestellt"},
            ("abgelehnt",),
            "application.send_direct",
            kind="decide",
            coupled=True,
        ),
        _t(
            "T16",
            "Ablehnungsvorschlag zurückweisen",
            {"ablehnung_vorgeschlagen"},
            ("in_pruefung", "im_fachbereich"),
            "application.transition",
        ),
        _t(
            "T17",
            "Gespräch dokumentieren",
            {"eingeladen"},
            ("gespraech_durchgefuehrt",),
            "interview.record",
        ),
        _t("T18", "Termin absagen", {"eingeladen"}, ("in_pruefung",), "application.transition"),
        _t(
            "T19",
            "Entscheidungsfindung beginnen",
            {"gespraech_durchgefuehrt"},
            ("in_entscheidungsfindung",),
            "application.transition",
        ),
        _t(
            "T20",
            "Zu einem weiteren Gespräch einladen",
            {"gespraech_durchgefuehrt", "in_entscheidungsfindung"},
            ("eingeladen",),
            "application.release",
            kind="release",
            coupled=True,
        ),
        _t(
            "T21",
            "Zusage versenden",
            {"in_entscheidungsfindung"},
            ("zusage_erteilt",),
            "application.release",
            kind="release",
            coupled=True,
        ),
        _t("T22", "Einstellung erfassen", {"zusage_erteilt"}, ("eingestellt",), "application.transition"),
        _t(
            "T23",
            "Rückzug erfassen",
            ACTIVE_STATUSES,
            ("zurueckgezogen",),
            "application.close",
            allowed_while_pending=True,
        ),
        _t(
            "T24",
            "Verfahren abschließen",
            {"eingestellt", "abgelehnt", "zurueckgezogen"},
            ("abgeschlossen",),
            "application.close",
        ),
        _t("T25", "Administrativ abschließen", ACTIVE_STATUSES, ("abgeschlossen",), "application.close"),
        _t(
            "T26",
            "Absage anderweitig mitgeteilt",
            _REJECTABLE,
            ("abgelehnt",),
            "application.release",
        ),
        # Vorschlag OE-33: Rückholung aus dem Fachbereich ohne Entscheidung (z. B. nach Entzug aller Zuweisungen)
        _t("T27", "Aus dem Fachbereich zurückholen", {"im_fachbereich"}, ("in_pruefung",), "application.transition"),
    )
}

# Übergänge, die Personen direkt über den allgemeinen Übergangsendpunkt auslösen
STATUS_ENDPOINT_KINDS = frozenset({"status", "release"})
# Direktversand einer Einladung durch den Fachbereich (T12 aus im_fachbereich/zurueckgestellt)
DIRECT_INVITE_SOURCES = frozenset({"im_fachbereich", "zurueckgestellt"})
