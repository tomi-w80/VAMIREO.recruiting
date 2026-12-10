"""Eskalation überfälliger Aufgaben nach Arbeitstagen (DB-02, WORKFLOW_STATUSMATRIX §10, AT-15).

Ein stündlicher Job erzeugt je erreichter Stufe genau ein `escalation_events` (eindeutig je Aufgabe
und Stufe) und die zugehörigen Benachrichtigungen in derselben Transaktion. Erledigte oder
aufgehobene Aufgaben lösen nichts mehr aus (AT-45).
"""

import uuid

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import time as t
from app.core.time import format_berlin, utcnow
from app.models import Application, EscalationEvent, OrgUnit, OrgUnitMember, Task, User
from app.services import audit, outbox, templates
from app.services.calendar import holidays
from app.services.settings import get_system_settings
from app.services.task_rules import TASK_TYPE_LABELS, get_rule
from app.services.tasks import TASK_PERMISSION, notify, users_with_permission_for_unit

HR_PERMISSION = "application.transition"


def _unit_members(db: Session, unit_id: uuid.UUID) -> list[User]:
    return list(
        db.execute(
            select(User)
            .join(OrgUnitMember, OrgUnitMember.user_id == User.id)
            .where(OrgUnitMember.org_unit_id == unit_id, User.is_active.is_(True))
            .distinct()
        ).scalars()
    )


def _first_level(db: Session, task: Task, unit: OrgUnit | None) -> list[User]:
    """Verantwortliche Person bzw. Zuweisung."""
    if task.assignee_user_id:
        user = db.get(User, task.assignee_user_id)
        return [user] if user is not None and user.is_active else []
    if task.type == "fachbereich_sichten" and task.assignee_org_unit_id:
        return _unit_members(db, task.assignee_org_unit_id)
    permission = TASK_PERMISSION.get(task.type, HR_PERMISSION)
    return users_with_permission_for_unit(db, permission, unit) if unit is not None else []


def _escalation_target(db: Session, unit: OrgUnit | None) -> list[User]:
    """Eskalationsziel der Einheit, sonst der nächsthöheren Einheit."""
    while unit is not None:
        if unit.escalation_target_user_id:
            user = db.get(User, unit.escalation_target_user_id)
            if user is not None and user.is_active:
                return [user]
        unit = db.get(OrgUnit, unit.parent_id) if unit.parent_id else None
    return []


def recipients(db: Session, task: Task, level: int) -> list[User]:
    app = db.get(Application, task.application_id) if task.application_id else None
    unit_id = task.assignee_org_unit_id or (app.owning_org_unit_id if app else None)
    unit = db.get(OrgUnit, unit_id) if unit_id else None
    owning = db.get(OrgUnit, app.owning_org_unit_id) if app else unit
    first = _first_level(db, task, unit)
    if level == 1:
        users = first
    elif level == 2:
        users = first + (users_with_permission_for_unit(db, HR_PERMISSION, owning) if owning else [])
    else:
        users = _escalation_target(db, unit) or _escalation_target(db, owning)
        if not users and owning is not None:
            users = users_with_permission_for_unit(db, HR_PERMISSION, owning)
    seen: dict[uuid.UUID, User] = {}
    for u in users:
        seen.setdefault(u.id, u)
    return list(seen.values())


def run(db: Session) -> int:
    """Stündlich: Stufen für offene Aufgaben auslösen. Liefert die Anzahl neuer Eskalationsereignisse."""
    now = utcnow()
    settings = get_system_settings(db)
    hol = holidays(db)
    created = 0
    tasks = list(db.execute(select(Task).where(Task.status == "offen").order_by(Task.created_at).limit(2000)).scalars())
    for task in tasks:
        rule = get_rule(db, task.type)
        if not rule.escalation_active:
            continue
        elapsed = t.business_days_between(task.created_at, now, hol)
        for level, days in enumerate(rule.level_days(), start=1):
            if elapsed < days:
                break
            event_id = db.execute(
                insert(EscalationEvent)
                .values(id=uuid.uuid4(), task_id=task.id, level=level, recipients=0)
                .on_conflict_do_nothing(constraint="uq_escalation_events")
                .returning(EscalationEvent.id)
            ).scalar_one_or_none()
            if event_id is None:
                continue
            created += 1
            app = db.get(Application, task.application_id) if task.application_id else None
            users = recipients(db, task, level)
            label = TASK_TYPE_LABELS.get(task.type, task.type)
            number = app.number if app else "–"
            notify(
                db,
                [u.id for u in users],
                type="eskalation" if level == 3 else "erinnerung",
                text=(f"Eskalation Stufe {level}: " if level == 3 else f"Erinnerung (Stufe {level}): ")
                + f"{label} – {number}",
                dedup_key=f"eskalation:{task.id}:{level}",
                application_id=task.application_id,
            )
            values = {
                "aufgabe": label,
                "bewerbungsnummer": number,
                "stufe": str(level),
                "frist": format_berlin(task.due_at, with_time=False) if task.due_at else None,
                "link": f"{settings.app_base_url}/app/aufgaben" if settings.app_base_url else None,
            }
            for user in users:
                if not user.email:
                    continue
                try:
                    rendered = templates.render(db, "eskalation" if level == 3 else "erinnerung", values)
                except templates.TemplateError:
                    break
                outbox.enqueue(
                    db,
                    idempotency_key=f"eskalation:{task.id}:{level}:{user.id}",
                    to_address=user.email,
                    rendered=rendered,
                    audience="intern",
                    application_id=task.application_id,
                    recipient_user_id=user.id,
                )
            db.execute(update(EscalationEvent).where(EscalationEvent.id == event_id).values(recipients=len(users)))
            audit.record(
                db,
                "task.escalated",
                audit.SYSTEM,
                object_type="task",
                object_id=task.id,
                details={"level": level, "recipients": len(users), "type": task.type},
                system=True,
            )
        db.commit()
    return created
