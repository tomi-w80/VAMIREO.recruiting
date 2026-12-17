"""Dashboard (DB-01): rollenbezogene Kennzahlen, Kalender, gespeicherte Filter, Auswahllisten für Zuweisungen.

Kennzahlen zählen nur Bewerbungen im eigenen Geltungsbereich. Profilbilder anderer Mitarbeitender
sind für angemeldete interne Benutzer sichtbar (OE-32, Entscheidung vom 09.12.2026).
"""

import uuid
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.orm import Session

from app.api.internal.work import _visible_tasks
from app.authn.deps import authenticated, require_object_permission
from app.authz.policy import application_condition, can_application, get_application, job_condition
from app.authz.principal import Principal, load_principal
from app.core.errors import bad_request, conflict, not_found
from app.core.time import BERLIN, berlin_today, utcnow
from app.db.session import get_db
from app.models import (
    Application,
    Assignment,
    EmailMessage,
    FollowUp,
    Interview,
    JobPosting,
    OrgUnit,
    SavedFilter,
    Task,
    User,
    UserAvatar,
    UserRoleAssignment,
)
from app.workflow.transitions import ACTIVE_STATUSES, STATUS_LABELS

router = APIRouter(tags=["Dashboard"])
_user = authenticated()

AVATAR_URL = "/api/internal/v1/users/{id}/avatar?v={v}"


def avatar_url(db: Session, user_id: uuid.UUID | None) -> str | None:
    if user_id is None:
        return None
    avatar = db.get(UserAvatar, user_id)
    return AVATAR_URL.format(id=user_id, v=avatar.sha256[:12]) if avatar else None


@router.get("/users/{user_id}/avatar")
def user_avatar(user_id: uuid.UUID, _: Principal = Depends(_user), db: Session = Depends(get_db)) -> Response:
    """Profilbild einer anderen Person, z. B. bei Zuständigkeiten (OE-32)."""
    avatar = db.get(UserAvatar, user_id)
    user = db.get(User, user_id)
    if avatar is None or user is None or not user.is_active:
        raise not_found()
    return Response(
        avatar.data,
        media_type=avatar.content_type,
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


class StatusCount(BaseModel):
    status: str
    label: str
    count: int


class DashboardOut(BaseModel):
    status_counts: list[StatusCount]
    active_total: int
    open_tasks: int
    overdue_tasks: int
    due_follow_ups: int
    my_open_assignments: int
    open_jobs: int | None = None  # nur mit Leserecht auf Stellen
    failed_messages: int = 0
    new_last_7_days: int
    upcoming_interviews: int = 0  # geplante Gespräche der nächsten 7 Tage


def _interview_visibility(principal: Principal) -> ColumnElement[bool]:
    """Gespräche: mit Gesprächsrecht im Geltungsbereich oder als eingetragene teilnehmende Person."""
    own = Interview.participant_user_ids.contains([principal.user.id])
    if principal.holds("interview.read"):
        return application_condition(principal, "interview.read") | own
    return own


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(
    principal: Principal = Depends(require_object_permission("application.list_summary")),
    db: Session = Depends(get_db),
) -> DashboardOut:
    visible = application_condition(principal, "application.list_summary")
    rows = dict(
        db.execute(select(Application.status, func.count()).where(visible).group_by(Application.status)).tuples().all()
    )
    counts = [StatusCount(status=s, label=STATUS_LABELS[s], count=rows.get(s, 0)) for s in STATUS_LABELS]
    now = utcnow()
    tasks = select(Task).where(Task.status == "offen", _visible_tasks(principal)).subquery()
    open_tasks = db.execute(select(func.count()).select_from(tasks)).scalar_one()
    overdue = db.execute(select(func.count()).select_from(tasks).where(tasks.c.due_at < now)).scalar_one()
    due_fus = db.execute(
        select(func.count())
        .select_from(FollowUp)
        .where(
            FollowUp.responsible_user_id == principal.user.id,
            FollowUp.status.in_(("offen", "faellig")),
            FollowUp.due_date <= berlin_today(),
        )
    ).scalar_one()
    users = {principal.user.id, *principal.deputized_user_ids}
    units = principal.member_unit_ids | principal.deputized_member_unit_ids
    mine: ColumnElement[bool] = Assignment.user_id.in_(users)
    if units:
        mine = mine | and_(Assignment.user_id.is_(None), Assignment.org_unit_id.in_(units))
    my_assignments = db.execute(
        select(func.count())
        .select_from(Assignment)
        .where(Assignment.revoked_at.is_(None), Assignment.state == "offen", mine)
    ).scalar_one()
    new7 = db.execute(
        select(func.count()).where(visible, Application.received_at >= now - timedelta(days=7))
    ).scalar_one()
    open_jobs = None
    if principal.holds("job.read"):
        open_jobs = db.execute(
            select(func.count())
            .select_from(JobPosting)
            .where(JobPosting.status == "veroeffentlicht", job_condition(principal, "job.read"))
        ).scalar_one()
    failed = db.execute(
        select(func.count())
        .select_from(EmailMessage)
        .join(Application, Application.id == EmailMessage.application_id)
        .where(EmailMessage.status == "fehlgeschlagen", visible)
    ).scalar_one()
    upcoming = db.execute(
        select(func.count())
        .select_from(Interview)
        .join(Application, Application.id == Interview.application_id)
        .where(
            Interview.status == "geplant",
            Interview.starts_at >= now,
            Interview.starts_at < now + timedelta(days=7),
            _interview_visibility(principal),
        )
    ).scalar_one()
    return DashboardOut(
        upcoming_interviews=upcoming,
        open_jobs=open_jobs,
        failed_messages=failed,
        status_counts=counts,
        active_total=sum(rows.get(s, 0) for s in ACTIVE_STATUSES),
        open_tasks=open_tasks,
        overdue_tasks=overdue,
        due_follow_ups=due_fus,
        my_open_assignments=my_assignments,
        new_last_7_days=new7,
    )


class CalendarEntry(BaseModel):
    date: date
    kind: str  # wiedervorlage | aufgabe | gespraech
    title: str
    application_id: uuid.UUID | None
    application_number: str | None


@router.get("/calendar", response_model=list[CalendarEntry])
def calendar(
    month: str = Query(pattern=r"^\d{4}-\d{2}$"),
    principal: Principal = Depends(require_object_permission("application.list_summary")),
    db: Session = Depends(get_db),
) -> list[CalendarEntry]:
    """Wiedervorlagen, Fristen eigener Aufgaben und geplante Gespräche eines Monats (Europe/Berlin)."""
    try:
        first = date.fromisoformat(month + "-01")
    except ValueError as exc:
        raise bad_request("Ungültiger Monat.", {"month": "Format JJJJ-MM"}) from exc
    last = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    entries: list[CalendarEntry] = []
    visible = application_condition(principal, "application.list_summary")
    for fu, number in db.execute(
        select(FollowUp, Application.number)
        .join(Application, Application.id == FollowUp.application_id)
        .where(
            FollowUp.status.in_(("offen", "faellig")),
            FollowUp.due_date >= first,
            FollowUp.due_date < last,
            visible,
        )
        .order_by(FollowUp.due_date)
    ).all():
        entries.append(
            CalendarEntry(
                date=fu.due_date,
                kind="wiedervorlage",
                title=f"Wiedervorlage {number}",
                application_id=fu.application_id,
                application_number=number,
            )
        )
    start = datetime.combine(first, datetime.min.time(), tzinfo=BERLIN)
    end = datetime.combine(last, datetime.min.time(), tzinfo=BERLIN)
    for task in db.execute(
        select(Task)
        .where(Task.status == "offen", _visible_tasks(principal), Task.due_at >= start, Task.due_at < end)
        .order_by(Task.due_at)
    ).scalars():
        task_number = db.execute(
            select(Application.number).where(Application.id == task.application_id)
        ).scalar_one_or_none()
        assert task.due_at is not None
        entries.append(
            CalendarEntry(
                date=task.due_at.astimezone(BERLIN).date(),
                kind="aufgabe",
                title=task.title,
                application_id=task.application_id,
                application_number=task_number,
            )
        )
    for iv, number in db.execute(
        select(Interview, Application.number)
        .join(Application, Application.id == Interview.application_id)
        .where(
            Interview.status == "geplant",
            Interview.starts_at >= start,
            Interview.starts_at < end,
            _interview_visibility(principal),
        )
        .order_by(Interview.starts_at)
    ).all():
        local = iv.starts_at.astimezone(BERLIN)
        entries.append(
            CalendarEntry(
                date=local.date(),
                kind="gespraech",
                title=f"{local:%H:%M} Uhr Gespräch {number}",
                application_id=iv.application_id,
                application_number=number,
            )
        )
    return sorted(entries, key=lambda e: (e.date, e.kind, e.title))


# --------------------------------------------------------------------------- gespeicherte Filter


class SavedFilterIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    query: dict[str, str] = Field(default_factory=dict)


class SavedFilterOut(BaseModel):
    id: uuid.UUID
    name: str
    query: dict[str, str]


FILTER_KEYS = {"status", "q", "job_posting_id", "org_unit_id", "rubric", "responsible", "overdue", "view"}


@router.get("/saved-filters", response_model=list[SavedFilterOut])
def saved_filters(principal: Principal = Depends(_user), db: Session = Depends(get_db)) -> list[SavedFilterOut]:
    rows = db.execute(
        select(SavedFilter).where(SavedFilter.user_id == principal.user.id).order_by(SavedFilter.name)
    ).scalars()
    return [SavedFilterOut(id=r.id, name=r.name, query=r.query) for r in rows]


@router.post("/saved-filters", response_model=SavedFilterOut, status_code=201)
def save_filter(
    body: SavedFilterIn, principal: Principal = Depends(_user), db: Session = Depends(get_db)
) -> SavedFilterOut:
    unknown = set(body.query) - FILTER_KEYS
    if unknown or any(len(v) > 200 for v in body.query.values()):
        raise bad_request("Ungültiger Filter.", {"query": "Unbekannte Angaben"})
    exists = db.execute(
        select(SavedFilter).where(SavedFilter.user_id == principal.user.id, SavedFilter.name == body.name.strip())
    ).scalar_one_or_none()
    if exists is not None:
        raise conflict("Es gibt bereits einen Filter mit diesem Namen.")
    row = SavedFilter(user_id=principal.user.id, name=body.name.strip(), query=body.query)
    db.add(row)
    db.commit()
    return SavedFilterOut(id=row.id, name=row.name, query=row.query)


@router.delete("/saved-filters/{filter_id}", status_code=204)
def delete_filter(filter_id: uuid.UUID, principal: Principal = Depends(_user), db: Session = Depends(get_db)) -> None:
    row = db.execute(
        select(SavedFilter).where(SavedFilter.id == filter_id, SavedFilter.user_id == principal.user.id)
    ).scalar_one_or_none()
    if row is None:
        raise not_found()
    db.delete(row)
    db.commit()


# --------------------------------------------------------------------------- Auswahl für Zuweisungen und Wiedervorlagen


class PersonOption(BaseModel):
    id: uuid.UUID
    label: str
    avatar_url: str | None


class UnitTarget(BaseModel):
    id: uuid.UUID
    name: str
    type: str


class AssignmentTargets(BaseModel):
    units: list[UnitTarget]
    people: list[PersonOption]


def _people_with(db: Session, permission: str) -> list[User]:
    rows = db.execute(
        select(User)
        .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
        .where(User.is_active.is_(True), UserRoleAssignment.revoked_at.is_(None))
        .distinct()
        .order_by(User.last_name, User.first_name)
    ).scalars()
    return [u for u in rows if load_principal(db, u).holds(permission)]


@router.get("/lookups/assignment-targets", response_model=AssignmentTargets)
def assignment_targets(
    _: Principal = Depends(require_object_permission("application.assign")), db: Session = Depends(get_db)
) -> AssignmentTargets:
    """Fachbereiche und Personen mit Leserecht auf Bewerbungen (nur Name und Profilbild)."""
    units = db.execute(select(OrgUnit).where(OrgUnit.active.is_(True)).order_by(OrgUnit.path)).scalars()
    people = _people_with(db, "application.read")
    return AssignmentTargets(
        units=[UnitTarget(id=u.id, name=u.name, type=u.type) for u in units],
        people=[PersonOption(id=u.id, label=u.display_name, avatar_url=avatar_url(db, u.id)) for u in people],
    )


@router.get("/lookups/responsible-people", response_model=list[PersonOption])
def responsible_people(
    application_id: uuid.UUID,
    principal: Principal = Depends(require_object_permission("application.read")),
    db: Session = Depends(get_db),
) -> list[PersonOption]:
    """Mögliche verantwortliche Personen für Wiedervorlagen: aktive Personen mit Zugriff auf die Bewerbung."""
    app = get_application(db, principal, "application.read", application_id)
    result = []
    for user in _people_with(db, "application.read"):
        if can_application(db, load_principal(db, user), "application.read", app.id):
            result.append(PersonOption(id=user.id, label=user.display_name, avatar_url=avatar_url(db, user.id)))
    return result
