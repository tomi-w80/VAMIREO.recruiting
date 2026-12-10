"""Statistiken und Auswertungen (ST-02).

Grundlage sind laufende und abgeschlossene Bewerbungen (gefiltert nach den Berechtigungen der anfragenden
Person, AT-29) sowie die anonymisierten Fakten gelöschter Bewerbungen. Jede ausgewiesene Zahl unterhalb der
Mindestgruppengröße *k* wird unterdrückt („< k“), Durchschnittswerte erst ab *k* Fällen (OE-26).
Es gibt keine Auswertung über einzelne Personen.
"""

import csv
import io
import uuid
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from xml.sax.saxutils import escape

from sqlalchemy import ColumnElement, false, func, or_, select, true
from sqlalchemy.orm import Session

from app.authz.policy import application_condition
from app.authz.principal import Principal
from app.core.time import to_berlin, utcnow
from app.models import Application, ApplicationFact, Interview, JobPosting, OrgUnit, StatusHistory
from app.services.retention import DECISION_STATUSES
from app.services.settings import get_system_settings
from app.workflow.transitions import CLOSED_STATUSES, STATUS_LABELS

PERMISSION = "stats.read"
SOURCE_LABELS = {
    "online": "Online-Portal",
    "email": "E-Mail",
    "post": "Post",
    "persoenlich": "Persönlich",
    "personalvermittlung": "Personalvermittlung",
    "jobportal": "Jobportal",
    "sonstige": "Sonstige",
}


@dataclass
class Filters:
    date_from: date | None = None
    date_to: date | None = None
    org_unit_id: uuid.UUID | None = None
    job_posting_id: uuid.UUID | None = None


@dataclass
class Row:
    month: date
    job_posting_id: uuid.UUID | None
    job_title: str | None
    is_initiative: bool
    org_unit_id: uuid.UUID | None
    source: str
    status: str
    interviews: int
    days_to_first_decision: int | None
    days_total: int | None
    overdue: bool = False


@dataclass
class Cell:
    label: str
    count: int | None  # None = unterdrückt


@dataclass
class Report:
    k: int
    generated_at: datetime
    totals: list[Cell] = field(default_factory=list)
    averages: list[tuple[str, float | None, int]] = field(default_factory=list)
    by_month: list[Cell] = field(default_factory=list)
    by_job: list[Cell] = field(default_factory=list)
    by_facility: list[Cell] = field(default_factory=list)
    by_unit: list[Cell] = field(default_factory=list)
    by_source: list[Cell] = field(default_factory=list)
    by_status: list[Cell] = field(default_factory=list)
    includes_deleted: int | None = 0


def _fact_condition(principal: Principal) -> ColumnElement[bool]:
    """Fakten gelöschter Bewerbungen: nur bei globalem oder einheitsbezogenem Geltungsbereich."""
    conditions = []
    for grant in principal.grants_for(PERMISSION):
        if grant.scope_type == "global":
            return true()
        if grant.scope_type == "org_unit" and grant.org_unit_path:
            subtree = select(OrgUnit.id).where(OrgUnit.path.startswith(grant.org_unit_path, autoescape=True))
            conditions.append(ApplicationFact.org_unit_id.in_(subtree))
    return or_(*conditions) if conditions else false()


def _unit_filter(db: Session, column, unit_id: uuid.UUID | None):  # noqa: ANN001, ANN202
    if unit_id is None:
        return true()
    unit = db.get(OrgUnit, unit_id)
    if unit is None:
        return false()
    return column.in_(select(OrgUnit.id).where(OrgUnit.path.startswith(unit.path, autoescape=True)))


def _live_rows(db: Session, principal: Principal, f: Filters) -> list[Row]:
    first_decision = (
        select(func.min(StatusHistory.created_at))
        .where(StatusHistory.application_id == Application.id, StatusHistory.to_status.in_(DECISION_STATUSES))
        .scalar_subquery()
    )
    held = (
        select(func.count())
        .select_from(Interview)
        .where(Interview.application_id == Application.id, Interview.status == "durchgefuehrt")
        .scalar_subquery()
    )
    stmt = select(Application, first_decision, held).where(
        application_condition(principal, PERMISSION), _unit_filter(db, Application.owning_org_unit_id, f.org_unit_id)
    )
    if f.job_posting_id:
        stmt = stmt.where(Application.job_posting_id == f.job_posting_id)
    now = utcnow()
    rows = []
    for app, decided, interviews in db.execute(stmt).all():
        received = to_berlin(app.received_at).date()
        if (f.date_from and received < f.date_from) or (f.date_to and received > f.date_to):
            continue
        rows.append(
            Row(
                month=received.replace(day=1),
                job_posting_id=app.job_posting_id,
                job_title=app.job_title,
                is_initiative=app.is_initiative,
                org_unit_id=app.owning_org_unit_id,
                source=app.source,
                status=app.status,
                interviews=interviews or 0,
                days_to_first_decision=(to_berlin(decided).date() - received).days if decided else None,
                days_total=(to_berlin(app.closed_at).date() - received).days if app.closed_at else None,
                overdue=app.status not in CLOSED_STATUSES and app.due_at is not None and app.due_at < now,
            )
        )
    return rows


def _fact_rows(db: Session, principal: Principal, f: Filters) -> list[Row]:
    stmt = select(ApplicationFact).where(
        _fact_condition(principal), _unit_filter(db, ApplicationFact.org_unit_id, f.org_unit_id)
    )
    if f.job_posting_id:
        stmt = stmt.where(ApplicationFact.job_posting_id == f.job_posting_id)
    if f.date_from:
        stmt = stmt.where(ApplicationFact.received_month >= f.date_from.replace(day=1))
    if f.date_to:
        stmt = stmt.where(ApplicationFact.received_month <= f.date_to)
    return [
        Row(
            month=x.received_month,
            job_posting_id=x.job_posting_id,
            job_title=None,
            is_initiative=x.is_initiative,
            org_unit_id=x.org_unit_id,
            source=x.source,
            status=x.final_status,
            interviews=x.interviews,
            days_to_first_decision=x.days_to_first_decision,
            days_total=x.days_total,
        )
        for x in db.execute(stmt).scalars()
    ]


def _suppress(n: int, k: int) -> int | None:
    return n if n == 0 or n >= k else None


def _cells(counter: Counter, k: int, labels: dict | None = None, order: list | None = None) -> list[Cell]:
    keys = (
        order
        if order is not None
        else sorted(counter, key=lambda x: (-counter[x], str(labels.get(x) if labels else x)))
    )
    return [Cell(str(labels.get(key, key)) if labels else str(key), _suppress(counter[key], k)) for key in keys]


def build(db: Session, principal: Principal, f: Filters) -> Report:
    k = get_system_settings(db).stats_min_group_size
    live = _live_rows(db, principal, f)
    facts = _fact_rows(db, principal, f)
    rows = live + facts
    report = Report(k=k, generated_at=utcnow(), includes_deleted=_suppress(len(facts), k))

    n = len(rows)
    report.totals = [
        Cell("Bewerbungen", _suppress(n, k)),
        Cell("Laufende Verfahren", _suppress(sum(r.status not in CLOSED_STATUSES for r in rows), k)),
        Cell("Mit Vorstellungsgespräch", _suppress(sum(r.interviews > 0 for r in rows), k)),
        Cell("Vorstellungsgespräche", _suppress(sum(r.interviews for r in rows), k)),
        Cell("Einstellungen", _suppress(sum(r.status == "eingestellt" for r in rows), k)),
        Cell("Absagen", _suppress(sum(r.status == "abgelehnt" for r in rows), k)),
        Cell("Rückzüge", _suppress(sum(r.status == "zurueckgezogen" for r in rows), k)),
        Cell("Überfällige Vorgänge", _suppress(sum(r.overdue for r in rows), k)),
    ]
    for label, values in (
        ("Bearbeitungsdauer bis zum Abschluss (Tage)", [r.days_total for r in rows if r.days_total is not None]),
        (
            "Zeit bis zur ersten Entscheidung (Tage)",
            [r.days_to_first_decision for r in rows if r.days_to_first_decision is not None],
        ),
    ):
        avg = round(sum(values) / len(values), 1) if len(values) >= k else None
        report.averages.append((label, avg, len(values)))

    months = Counter(r.month for r in rows)
    report.by_month = [Cell(m.strftime("%m/%Y"), _suppress(months[m], k)) for m in sorted(months)]

    jobs = Counter(("initiativ" if r.is_initiative else r.job_posting_id) for r in rows)
    titles: dict = {"initiativ": "Initiativbewerbungen"}
    ids = [j for j in jobs if isinstance(j, uuid.UUID)]
    if ids:
        titles |= {j.id: j.title for j in db.execute(select(JobPosting).where(JobPosting.id.in_(ids))).scalars()}
    for r in live:
        if r.job_posting_id and r.job_posting_id not in titles and r.job_title:
            titles[r.job_posting_id] = r.job_title
    titles[None] = "Stelle nicht mehr vorhanden"
    report.by_job = _cells(jobs, k, titles)

    units = {u.id: u for u in db.execute(select(OrgUnit)).scalars()}

    def facility_of(unit_id: uuid.UUID | None) -> uuid.UUID | None:
        unit = units.get(unit_id) if unit_id else None
        if unit is None:
            return None
        for part in reversed([p for p in unit.path.strip("/").split("/") if p]):
            candidate = units.get(uuid.UUID(part))
            if candidate is not None and candidate.type == "einrichtung":
                return candidate.id
        return None

    unit_labels: dict = {uid: u.name for uid, u in units.items()} | {None: "ohne Zuordnung"}
    report.by_unit = _cells(Counter(r.org_unit_id for r in rows), k, unit_labels)
    report.by_facility = _cells(Counter(facility_of(r.org_unit_id) for r in rows), k, unit_labels)
    report.by_source = _cells(Counter(r.source for r in rows), k, SOURCE_LABELS)
    statuses = Counter(r.status for r in rows)
    report.by_status = _cells(statuses, k, STATUS_LABELS, [s for s in STATUS_LABELS if statuses[s]])
    return report


# --------------------------------------------------------------------------- Export


def _value(cell: Cell, k: int) -> str:
    return str(cell.count) if cell.count is not None else f"< {k}"


def _safe(text: str) -> str:
    """Schutz vor Formel-Injektion in Tabellenkalkulationen."""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def sections(report: Report) -> list[tuple[str, list[tuple[str, str]]]]:
    k = report.k
    avg = [
        (label, (f"{v:.1f}".replace(".", ",") if v is not None else f"< {k} Fälle")) for label, v, _ in report.averages
    ]
    return [
        ("Kennzahlen", [(c.label, _value(c, k)) for c in report.totals] + avg),
        ("Nach Monat", [(c.label, _value(c, k)) for c in report.by_month]),
        ("Nach Stelle", [(c.label, _value(c, k)) for c in report.by_job]),
        ("Nach Einrichtung", [(c.label, _value(c, k)) for c in report.by_facility]),
        ("Nach Fachbereich", [(c.label, _value(c, k)) for c in report.by_unit]),
        ("Nach Herkunft", [(c.label, _value(c, k)) for c in report.by_source]),
        ("Nach Status", [(c.label, _value(c, k)) for c in report.by_status]),
    ]


def to_csv(report: Report, filter_text: str) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["Auswertung VAMIREO.recruiting", filter_text])
    w.writerow([f"Werte unter {report.k} werden nicht ausgewiesen (Kleingruppenschutz)."])
    for title, items in sections(report):
        w.writerow([])
        w.writerow([title, "Anzahl"])
        for label, value in items:
            w.writerow([_safe(label), value])
    return ("﻿" + buf.getvalue()).encode("utf-8")


def _sheet(rows: list[list[str]]) -> str:
    out = []
    for i, row in enumerate(rows, start=1):
        cells = []
        for j, value in enumerate(row):
            ref = f"{chr(65 + j)}{i}"
            if value.isdigit():
                cells.append(f'<c r="{ref}"><v>{value}</v></c>')
            else:
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(value)}</t></is></c>')
        out.append(f'<row r="{i}">{"".join(cells)}</row>')
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<cols><col min="1" max="1" width="48" customWidth="1"/>'
        '<col min="2" max="2" width="14" customWidth="1"/></cols>'
        f"<sheetData>{''.join(out)}</sheetData></worksheet>"
    )


def to_xlsx(report: Report, filter_text: str) -> bytes:
    """Schlankes XLSX (Office Open XML) ohne Zusatzbibliothek; nur Texte und ganze Zahlen."""
    sheets = [
        (
            "Hinweise",
            [
                ["Auswertung VAMIREO.recruiting"],
                [filter_text],
                [f"Werte unter {report.k} werden nicht ausgewiesen (Kleingruppenschutz)."],
            ],
        )
    ]
    for title, items in sections(report):
        sheets.append((title, [[title, "Anzahl"], *[[label, value] for label, value in items]]))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            + "".join(
                f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                for i in range(1, len(sheets) + 1)
            )
            + "</Types>",
        )
        z.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/></Relationships>',
        )
        z.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
            + "".join(
                f'<sheet name="{escape(name[:31])}" sheetId="{i}" r:id="rId{i}"/>'
                for i, (name, _) in enumerate(sheets, start=1)
            )
            + "</sheets></workbook>",
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(
                f'<Relationship Id="rId{i}" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                f'Target="worksheets/sheet{i}.xml"/>'
                for i in range(1, len(sheets) + 1)
            )
            + "</Relationships>",
        )
        for i, (_, rows) in enumerate(sheets, start=1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", _sheet(rows))
    return buf.getvalue()
