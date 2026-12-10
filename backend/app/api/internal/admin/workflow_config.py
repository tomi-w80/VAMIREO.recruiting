"""Konfiguration des Bewerbungsworkflows: Feiertage und Bearbeitungsfristen/Eskalationen (DB-02)."""

import uuid
from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authn.deps import require_system
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, not_found
from app.db.session import get_db
from app.models import Holiday
from app.services import audit
from app.services.task_rules import CONFIGURABLE, TASK_TYPE_LABELS, Rule, all_rules, save_rule

router = APIRouter(prefix="/admin/workflow", tags=["Administration: Workflow"])
_holidays = require_system("system.holidays.manage")
_escalation = require_system("config.escalation.manage")


class HolidayIn(BaseModel):
    date: date
    name: str = Field(min_length=1, max_length=200)


class HolidayOut(HolidayIn):
    id: uuid.UUID
    region: str


@router.get("/holidays", response_model=list[HolidayOut])
def list_holidays(year: int, _: Principal = Depends(_holidays), db: Session = Depends(get_db)) -> list[HolidayOut]:
    rows = db.execute(
        select(Holiday)
        .where(Holiday.date >= date(year, 1, 1), Holiday.date <= date(year, 12, 31))
        .order_by(Holiday.date)
    ).scalars()
    return [HolidayOut(id=h.id, date=h.date, name=h.name, region=h.region) for h in rows]


@router.post("/holidays", response_model=HolidayOut, status_code=201)
def add_holiday(body: HolidayIn, actor: Principal = Depends(_holidays), db: Session = Depends(get_db)) -> HolidayOut:
    if db.execute(select(Holiday).where(Holiday.date == body.date, Holiday.region == "ST")).scalar_one_or_none():
        raise conflict("Für dieses Datum ist bereits ein Feiertag eingetragen.")
    h = Holiday(date=body.date, name=body.name.strip(), region="ST", updated_by=actor.user.id)
    db.add(h)
    db.flush()
    audit.record(
        db,
        "holiday.created",
        actor.actor,
        object_type="holiday",
        object_id=h.id,
        details={"date": body.date.isoformat()},
    )
    db.commit()
    return HolidayOut(id=h.id, date=h.date, name=h.name, region=h.region)


@router.delete("/holidays/{holiday_id}", status_code=204)
def delete_holiday(holiday_id: uuid.UUID, actor: Principal = Depends(_holidays), db: Session = Depends(get_db)) -> None:
    h = db.get(Holiday, holiday_id)
    if h is None:
        raise not_found()
    audit.record(
        db, "holiday.deleted", actor.actor, object_type="holiday", object_id=h.id, details={"date": h.date.isoformat()}
    )
    db.delete(h)
    db.commit()


class TaskRuleIO(BaseModel):
    task_type: str
    label: str = ""
    deadline_business_days: int = Field(ge=0, le=60)
    level1_business_days: int = Field(ge=1, le=60)
    level2_business_days: int = Field(ge=2, le=90)
    level3_business_days: int = Field(ge=3, le=120)
    escalation_active: bool

    @model_validator(mode="after")
    def _order(self) -> "TaskRuleIO":
        if not self.level1_business_days < self.level2_business_days < self.level3_business_days:
            raise ValueError("Die Stufen müssen aufsteigend sein (Stufe 1 < Stufe 2 < Stufe 3)")
        return self


@router.get("/task-rules", response_model=list[TaskRuleIO])
def list_rules(_: Principal = Depends(_escalation), db: Session = Depends(get_db)) -> list[TaskRuleIO]:
    return [TaskRuleIO(label=TASK_TYPE_LABELS[r.task_type], **r.__dict__) for r in all_rules(db)]


@router.put("/task-rules", response_model=list[TaskRuleIO])
def write_rules(
    body: list[TaskRuleIO], actor: Principal = Depends(_escalation), db: Session = Depends(get_db)
) -> list[TaskRuleIO]:
    for r in body:
        if r.task_type not in CONFIGURABLE:
            raise bad_request("Unbekannter Aufgabentyp.", {"task_type": r.task_type})
        save_rule(
            db,
            Rule(
                r.task_type,
                r.deadline_business_days,
                r.level1_business_days,
                r.level2_business_days,
                r.level3_business_days,
                r.escalation_active,
            ),
            actor.user.id,
        )
    audit.record(db, "config.task_rules.updated", actor.actor, details={"types": [r.task_type for r in body]})
    db.commit()
    return list_rules(actor, db)
