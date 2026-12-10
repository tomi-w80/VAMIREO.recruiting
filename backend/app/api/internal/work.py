"""Persönlicher Arbeitsbereich: Aufgaben und Benachrichtigungen (DB-01) sowie Auswahllisten."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import ColumnElement, exists, or_, select, update
from sqlalchemy.orm import Session

from app.authn.deps import authenticated, require_object_permission
from app.authz.policy import application_condition
from app.authz.principal import Principal
from app.core.errors import conflict, not_found
from app.core.time import utcnow
from app.db.session import get_db
from app.models import Application, Notification, OrgUnit, Task, User
from app.services import audit
from app.services.tasks import TASK_PERMISSION, UNIT_MEMBER_TASKS

router = APIRouter(tags=["Arbeitsbereich"])
_user = authenticated()

# Aufgaben, die Personen direkt als erledigt markieren dürfen. Andere erledigen sich durch den Vorgang
# selbst (z. B. „Neue Bewerbung prüfen“ mit dem Übergang in die Prüfung, Phase 3).
MANUALLY_COMPLETABLE = {"versand_fehlgeschlagen", "dokument_pruefung_fehlgeschlagen", "wiedervorlage"}


class TaskOut(BaseModel):
    id: uuid.UUID
    type: str
    title: str
    status: str
    due_at: datetime | None
    overdue: bool
    application_id: uuid.UUID | None
    application_number: str | None
    created_at: datetime
    can_complete: bool


def _visible_tasks(principal: Principal):  # noqa: ANN202
    # Persönliche Aufgaben, auch die vertretener Personen (Vertretung, ROLLEN_RECHTE)
    conds: list[ColumnElement[bool]] = [Task.assignee_user_id.in_({principal.user.id, *principal.deputized_user_ids})]
    units = principal.member_unit_ids | principal.deputized_member_unit_ids
    if units and principal.holds("application.read"):
        # Zuweisungen an einen Fachbereich: sichtbar für dessen Mitglieder
        conds.append(
            Task.type.in_(UNIT_MEMBER_TASKS) & Task.assignee_user_id.is_(None) & Task.assignee_org_unit_id.in_(units)
        )
    for task_type, permission in TASK_PERMISSION.items():
        if principal.holds(permission):
            conds.append(
                (Task.type == task_type)
                & Task.assignee_user_id.is_(None)
                & exists(
                    select(Application.id).where(
                        Application.id == Task.application_id, application_condition(principal, permission)
                    )
                )
            )
    return or_(*conds)


@router.get("/tasks", response_model=list[TaskOut])
def my_tasks(principal: Principal = Depends(_user), db: Session = Depends(get_db)) -> list[TaskOut]:
    now = utcnow()
    tasks = list(
        db.execute(
            select(Task)
            .where(Task.status == "offen", _visible_tasks(principal))
            .order_by(Task.due_at.asc().nulls_last(), Task.created_at)
            .limit(300)
        ).scalars()
    )
    app_ids = {t.application_id for t in tasks if t.application_id}
    numbers = dict(
        db.execute(select(Application.id, Application.number).where(Application.id.in_(app_ids))).tuples().all()
    )
    rows = [(t, numbers.get(t.application_id) if t.application_id else None) for t in tasks]
    return [
        TaskOut(
            id=t.id,
            type=t.type,
            title=t.title,
            status=t.status,
            due_at=t.due_at,
            overdue=bool(t.due_at and t.due_at < now),
            application_id=t.application_id,
            application_number=number,
            created_at=t.created_at,
            can_complete=t.type in MANUALLY_COMPLETABLE,
        )
        for t, number in rows
    ]


@router.post("/tasks/{task_id}/complete", status_code=204)
def complete_task(task_id: uuid.UUID, principal: Principal = Depends(_user), db: Session = Depends(get_db)) -> None:
    task = db.execute(
        select(Task).where(Task.id == task_id, _visible_tasks(principal)).with_for_update()
    ).scalar_one_or_none()
    if task is None:
        raise not_found()
    if task.type not in MANUALLY_COMPLETABLE:
        raise conflict("Diese Aufgabe erledigt sich mit dem zugehörigen Bearbeitungsschritt.")
    if task.status != "offen":
        raise conflict("Die Aufgabe ist bereits abgeschlossen.")
    task.status, task.completed_at, task.completed_by = "erledigt", utcnow(), principal.user.id
    audit.record(db, "task.completed", principal.actor, object_type="task", object_id=task.id)
    db.commit()


class NotificationOut(BaseModel):
    id: uuid.UUID
    type: str
    text: str
    application_id: uuid.UUID | None
    read_at: datetime | None
    created_at: datetime


@router.get("/notifications", response_model=list[NotificationOut])
def notifications(principal: Principal = Depends(_user), db: Session = Depends(get_db)) -> list[NotificationOut]:
    # Hinweise auf Bewerbungen nur, solange die Person die Bewerbung noch sehen darf.
    visible = or_(
        Notification.application_id.is_(None),
        exists(
            select(Application.id).where(
                Application.id == Notification.application_id,
                application_condition(principal, "application.list_summary"),
            )
        ),
    )
    rows = db.execute(
        select(Notification)
        .where(Notification.user_id == principal.user.id, visible)
        .order_by(Notification.created_at.desc())
        .limit(100)
    ).scalars()
    return [NotificationOut.model_validate(n, from_attributes=True) for n in rows]


@router.post("/notifications/read", status_code=204)
def mark_read(
    ids: list[uuid.UUID] | None = None, principal: Principal = Depends(_user), db: Session = Depends(get_db)
) -> None:
    stmt = update(Notification).where(Notification.user_id == principal.user.id, Notification.read_at.is_(None))
    if ids:
        stmt = stmt.where(Notification.id.in_(ids))
    db.execute(stmt.values(read_at=utcnow()))
    db.commit()


class UnitOption(BaseModel):
    id: uuid.UUID
    name: str
    type: str
    parent_id: uuid.UUID | None
    path: str


class UserOption(BaseModel):
    id: uuid.UUID
    label: str


@router.get("/lookups/org-units", response_model=list[UnitOption])
def org_units(_: Principal = Depends(_user), db: Session = Depends(get_db)) -> list[UnitOption]:
    """Aktive Organisationseinheiten für Auswahlfelder (keine personenbezogenen Daten)."""
    rows = db.execute(select(OrgUnit).where(OrgUnit.active.is_(True)).order_by(OrgUnit.path)).scalars()
    return [UnitOption(id=u.id, name=u.name, type=u.type, parent_id=u.parent_id, path=u.path) for u in rows]


@router.get("/lookups/contacts", response_model=list[UserOption])
def contacts(
    _: Principal = Depends(require_object_permission("job.manage")), db: Session = Depends(get_db)
) -> list[UserOption]:
    """Aktive Personen als mögliche Ansprechpartner einer Stelle (nur Name)."""
    rows = db.execute(select(User).where(User.is_active.is_(True)).order_by(User.last_name, User.first_name)).scalars()
    return [UserOption(id=u.id, label=u.display_name) for u in rows]
