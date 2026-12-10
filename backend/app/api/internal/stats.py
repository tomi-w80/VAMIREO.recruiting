"""Auswertungen (ST-02): Kennzahlen im Geltungsbereich der anfragenden Person, mit Kleingruppenschutz."""

import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.principal import Principal
from app.core.errors import bad_request
from app.core.time import format_berlin
from app.db.session import get_db
from app.models import JobPosting, OrgUnit
from app.services import audit
from app.services import statistics as svc

router = APIRouter(prefix="/stats", tags=["Auswertungen"])


class CellOut(BaseModel):
    label: str
    count: int | None


class AverageOut(BaseModel):
    label: str
    value: float | None
    cases: int | None


class StatsOut(BaseModel):
    k: int
    generated_at: str
    totals: list[CellOut]
    averages: list[AverageOut]
    by_month: list[CellOut]
    by_job: list[CellOut]
    by_facility: list[CellOut]
    by_unit: list[CellOut]
    by_source: list[CellOut]
    by_status: list[CellOut]
    includes_deleted: int | None


def _filters(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    org_unit_id: uuid.UUID | None = Query(default=None),
    job_posting_id: uuid.UUID | None = Query(default=None),
) -> svc.Filters:
    if date_from and date_to and date_from > date_to:
        raise bad_request("Der Zeitraum ist ungültig.", {"date_to": "Liegt vor dem Beginn"})
    return svc.Filters(date_from, date_to, org_unit_id, job_posting_id)


def _cells(cells: list[svc.Cell]) -> list[CellOut]:
    return [CellOut(label=c.label, count=c.count) for c in cells]


@router.get("", response_model=StatsOut)
def stats(
    f: svc.Filters = Depends(_filters),
    principal: Principal = Depends(require_object_permission("stats.read")),
    db: Session = Depends(get_db),
) -> StatsOut:
    r = svc.build(db, principal, f)
    return StatsOut(
        k=r.k,
        generated_at=format_berlin(r.generated_at),
        totals=_cells(r.totals),
        averages=[AverageOut(label=lbl, value=v, cases=n if n >= r.k or n == 0 else None) for lbl, v, n in r.averages],
        by_month=_cells(r.by_month),
        by_job=_cells(r.by_job),
        by_facility=_cells(r.by_facility),
        by_unit=_cells(r.by_unit),
        by_source=_cells(r.by_source),
        by_status=_cells(r.by_status),
        includes_deleted=r.includes_deleted,
    )


def _filter_text(db: Session, f: svc.Filters) -> str:
    parts = []
    if f.date_from or f.date_to:
        start = f.date_from.strftime("%d.%m.%Y") if f.date_from else "…"
        end = f.date_to.strftime("%d.%m.%Y") if f.date_to else "…"
        parts.append(f"Eingang {start} – {end}")
    if f.org_unit_id:
        unit = db.get(OrgUnit, f.org_unit_id)
        parts.append(f"Organisationseinheit: {unit.name if unit else '–'}")
    if f.job_posting_id:
        job = db.get(JobPosting, f.job_posting_id)
        parts.append(f"Stelle: {job.title if job else '–'}")
    return "; ".join(parts) or "Alle Bewerbungen im eigenen Geltungsbereich"


@router.get("/export")
def export(
    format: Literal["csv", "xlsx"] = Query(default="csv"),  # noqa: A002
    f: svc.Filters = Depends(_filters),
    principal: Principal = Depends(require_object_permission("stats.export")),
    db: Session = Depends(get_db),
) -> Response:
    if not principal.holds("stats.read"):
        from app.core.errors import forbidden

        raise forbidden()
    report = svc.build(db, principal, f)
    text = _filter_text(db, f)
    audit.record(db, "stats.exported", principal.actor, details={"format": format})
    db.commit()
    stamp = report.generated_at.strftime("%Y%m%d")
    if format == "xlsx":
        return Response(
            svc.to_xlsx(report, text),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f'attachment; filename="Auswertung_{stamp}.xlsx"',
                "Cache-Control": "no-store",
            },
        )
    return Response(
        svc.to_csv(report, text),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="Auswertung_{stamp}.csv"', "Cache-Control": "no-store"},
    )
