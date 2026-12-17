"""Ausführung der Statusübergänge (WF-02 bis WF-06, WORKFLOW_STATUSMATRIX §2–§9).

Einzige Stelle neben dem Eingang (T01), die `applications.status` ändert (CLAUDE.md Regel 4).
Jede Aktion prüft Recht im Geltungsbereich, Ausgangsstatus, Pflichtangaben und Version
(optimistische Sperre, AT-26) und schreibt Statushistorie, Folgeaktionen und Audit in einer
Transaktion. Es gibt keine automatische Bewertung, Auswahl oder Ablehnung.
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.authz.policy import application_condition, can_application
from app.authz.principal import Principal, load_principal
from app.core.errors import bad_request, conflict, forbidden, not_found
from app.core.time import berlin_today, end_of_day_berlin, format_berlin, utcnow
from app.models import (
    Application,
    Assignment,
    Decision,
    EmailMessage,
    FollowUp,
    Interview,
    JobPosting,
    Note,
    OrgUnit,
    OrgUnitMember,
    StatusHistory,
    Task,
    User,
)
from app.services import approvals, audit, outbox, retention, templates
from app.services.calendar import add_business_days
from app.services.defaults import BFD_MARKER
from app.services.settings import get_system_settings
from app.services.task_rules import get_rule
from app.services.tasks import create_task, notify, users_with_permission_for_unit
from app.workflow import interviews
from app.workflow.intake import company_name
from app.workflow.interviews import AppointmentInput
from app.workflow.transitions import (
    CLOSED_STATUSES,
    DIRECT_INVITE_SOURCES,
    STATUS_ENDPOINT_KINDS,
    STATUS_LABELS,
    TRANSITIONS,
    TransitionDef,
)

log = logging.getLogger(__name__)

ACTIVE_ASSIGNMENT = ("offen", "entschieden", "vertagt")
HR_PERMISSION = "application.transition"


# --------------------------------------------------------------------------- Eingaben


@dataclass
class FollowUpInput:
    due_date: date
    reason: str
    responsible_user_id: uuid.UUID


@dataclass
class MessageOverride:
    """Vor dem Versand bearbeiteter Text (Vorschau mit Bearbeitung, §4/§11)."""

    subject: str
    body: str


@dataclass
class TransitionInput:
    reason: str | None = None
    target: str | None = None
    requested_documents: str | None = None
    response_deadline: date | None = None
    follow_up: FollowUpInput | None = None
    appointment: AppointmentInput | None = None
    channel: str | None = None
    occurred_on: date | None = None
    informed: str | None = None
    message: MessageOverride | None = None
    # seit 0.4.0: Gespräche, Zusage, Einstellung
    interview_id: uuid.UUID | None = None
    result: str | None = None
    notes: str | None = None
    notify: bool = True
    start_date: date | None = None


@dataclass
class AssignmentTarget:
    org_unit_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None


@dataclass
class DecisionInput:
    type: str  # einladung | ablehnung | vertagung
    reason_internal: str | None = None
    remark: str | None = None
    proposed_slots: str | None = None
    location: str | None = None
    participants: str | None = None
    follow_up: FollowUpInput | None = None
    send_direct: bool = False
    appointment: AppointmentInput | None = None
    message: MessageOverride | None = None


@dataclass
class Preview:
    template_key: str
    to_address: str | None
    subject: str
    body: str
    warnings: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- Hilfen


def _required(field_errors: dict[str, str]) -> None:
    if field_errors:
        raise bad_request("Bitte prüfen Sie die markierten Eingaben.", field_errors)


def ensure_not_restricted(app: Application) -> None:
    """Einschränkung der Verarbeitung (DS-02): keine Bearbeitung außer Berichtigung und Aufhebung."""
    if app.restricted_at is not None:
        raise conflict(
            "Die Verarbeitung dieser Bewerbung ist eingeschränkt. Bitte heben Sie die Einschränkung zuerst auf."
        )


def lock_application(
    db: Session,
    principal: Principal,
    permission: str,
    application_id: uuid.UUID,
    *,
    allow_restricted: bool = False,
) -> Application:
    app = db.execute(
        select(Application)
        .where(Application.id == application_id, application_condition(principal, permission))
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if app is None:
        # Ohne Leserecht ist die Bewerbung nicht existent (404); mit Leserecht fehlt nur das Handlungsrecht.
        if can_application(db, principal, "application.read", application_id):
            raise forbidden()
        raise not_found()
    if not allow_restricted:
        ensure_not_restricted(app)
    return app


def _changed_by(db: Session, app: Application) -> str | None:
    user = db.execute(
        select(User)
        .join(StatusHistory, StatusHistory.actor_user_id == User.id)
        .where(StatusHistory.application_id == app.id)
        .order_by(StatusHistory.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    return user.display_name if user else None


def check_version(db: Session, app: Application, expected_version: int) -> None:
    """Optimistische Sperre (AT-26): keine automatische Wiederholung, sondern Hinweis mit aktuellem Stand."""
    if app.version != expected_version:
        who = _changed_by(db, app)
        raise conflict(
            (
                f"Die Bewerbung wurde zwischenzeitlich von {who} geändert"
                if who
                else "Die Bewerbung wurde zwischenzeitlich geändert"
            )
            + f" (neuer Status: {STATUS_LABELS[app.status]}). Bitte prüfen Sie den aktuellen Stand.",
            extra={"current_status": app.status, "current_version": app.version},
        )


def _check_not_pending(app: Application, t: TransitionDef) -> None:
    if app.pending_transition and not t.allowed_while_pending:
        target = STATUS_LABELS.get(app.pending_transition.get("to", ""), "")
        raise conflict(
            f"Für diese Bewerbung ist ein Versand ausstehend (→ {target}). Bitte warten Sie die Übergabe ab "
            "oder brechen Sie den Versand ab."
        )


def _hr_users(db: Session, app: Application) -> list[User]:
    unit = db.get(OrgUnit, app.owning_org_unit_id)
    assert unit is not None
    return users_with_permission_for_unit(db, HR_PERMISSION, unit)


def _set_status(
    db: Session,
    app: Application,
    to: str,
    key: str,
    actor: audit.Actor,
    *,
    reason: str | None = None,
    actor_type: str = "user",
    initiated_by: uuid.UUID | None = None,
) -> None:
    previous = app.status
    app.status = to
    db.add(
        StatusHistory(
            application_id=app.id,
            from_status=previous,
            to_status=to,
            transition_key=key,
            actor_type=actor_type,
            actor_user_id=actor.user_id if actor_type == "user" else None,
            initiated_by_user_id=initiated_by,
            reason=reason,
        )
    )
    if previous == "neu_eingegangen":
        complete_tasks(db, app.id, ("eingang_pruefen",), actor.user_id or initiated_by)
    if to in CLOSED_STATUSES and previous not in CLOSED_STATUSES:
        _close(db, app)
    audit.record(
        db,
        "application.status.changed",
        actor if actor_type == "user" else audit.SYSTEM,
        object_type="application",
        object_id=app.id,
        details={
            "from": previous,
            "to": to,
            "transition": key,
            "initiated_by": str(initiated_by) if initiated_by else None,
        },
        system=actor_type == "system",
    )
    db.flush()


def complete_tasks(db: Session, application_id: uuid.UUID, types: tuple[str, ...], user_id: uuid.UUID | None) -> None:
    db.execute(
        update(Task)
        .where(Task.application_id == application_id, Task.type.in_(types), Task.status == "offen")
        .values(status="erledigt", completed_at=utcnow(), completed_by=user_id)
    )


def complete_tasks_by_source(
    db: Session, source_type: str, source_prefix: str, user_id: uuid.UUID | None, *, cancel: bool = False
) -> None:
    db.execute(
        update(Task)
        .where(
            Task.source_type == source_type,
            Task.source_id.startswith(source_prefix, autoescape=True),
            Task.status == "offen",
        )
        .values(
            status="aufgehoben" if cancel else "erledigt",
            completed_at=utcnow(),
            completed_by=None if cancel else user_id,
        )
    )


def _cancel_tasks(db: Session, where) -> None:  # noqa: ANN001
    db.execute(update(Task).where(where, Task.status == "offen").values(status="aufgehoben", completed_at=utcnow()))


def _close(db: Session, app: Application) -> None:
    """Abschlussaktionen bei Eintritt in einen beendeten Status (§1, AT-45); Löschdatum berechnen (DS-01)."""
    now = utcnow()
    app.closed_at = now
    retention.compute_retention(db, app)
    approvals.withdraw_open(db, app.id, audit.SYSTEM)
    _cancel_tasks(db, Task.application_id == app.id)
    for iv in interviews.planned(db, app.id):
        # Kein Gespräch mehr nach Abschluss; Bewerbende werden über den Abschluss selbst informiert.
        interviews.cancel(db, app, iv, "Verfahren beendet", audit.SYSTEM, inform_staff=True)
    db.execute(
        update(FollowUp)
        .where(FollowUp.application_id == app.id, FollowUp.status.in_(("offen", "faellig")))
        .values(status="aufgehoben")
    )
    db.execute(
        update(Assignment)
        .where(
            Assignment.application_id == app.id,
            Assignment.state.in_(ACTIVE_ASSIGNMENT),
            Assignment.revoked_at.is_(None),
        )
        .values(state="beendet", version=Assignment.version + 1)
    )


def _active_assignments(db: Session, app_id: uuid.UUID) -> list[Assignment]:
    return list(
        db.execute(
            select(Assignment)
            .where(
                Assignment.application_id == app_id,
                Assignment.revoked_at.is_(None),
                Assignment.state.in_(ACTIVE_ASSIGNMENT),
            )
            .order_by(Assignment.assigned_at)
        ).scalars()
    )


def assignment_users(db: Session, a: Assignment) -> list[User]:
    """Personen hinter einer Zuweisung: die zugewiesene Person bzw. die Mitglieder des Fachbereichs."""
    if a.user_id:
        user = db.get(User, a.user_id)
        return [user] if user is not None and user.is_active else []
    rows = db.execute(
        select(User)
        .join(OrgUnitMember, OrgUnitMember.user_id == User.id)
        .where(OrgUnitMember.org_unit_id == a.org_unit_id, User.is_active.is_(True))
        .distinct()
    ).scalars()
    return list(rows)


def own_assignments(db: Session, principal: Principal, app_id: uuid.UUID) -> list[Assignment]:
    users = {principal.user.id, *principal.deputized_user_ids}
    units = principal.member_unit_ids | principal.deputized_member_unit_ids
    return [
        a
        for a in _active_assignments(db, app_id)
        if (a.user_id in users) or (a.user_id is None and a.org_unit_id in units)
    ]


def _validate_follow_up(
    db: Session, app: Application, f: FollowUpInput | None, prefix: str = "follow_up"
) -> FollowUpInput:
    errors: dict[str, str] = {}
    if f is None:
        _required({f"{prefix}.due_date": "Pflichtfeld", f"{prefix}.reason": "Pflichtfeld"})
        raise AssertionError
    if f.due_date <= berlin_today():
        errors[f"{prefix}.due_date"] = "Das Datum muss in der Zukunft liegen"
    if not f.reason or not f.reason.strip():
        errors[f"{prefix}.reason"] = "Pflichtfeld"
    user = db.get(User, f.responsible_user_id)
    if user is None or not user.is_active:
        errors[f"{prefix}.responsible_user_id"] = "Unbekannte oder inaktive Person"
    elif not can_application(db, load_principal(db, user), "application.read", app.id):
        errors[f"{prefix}.responsible_user_id"] = "Die Person hat keinen Zugriff auf diese Bewerbung"
    _required(errors)
    f.reason = f.reason.strip()
    return f


def _create_follow_up(
    db: Session, app: Application, f: FollowUpInput, actor: audit.Actor, assignment_id: uuid.UUID | None = None
) -> FollowUp:
    # Eine neue Vertagung ersetzt die vorherige offene Wiedervorlage derselben Bewerbung (T08).
    db.execute(
        update(FollowUp)
        .where(FollowUp.application_id == app.id, FollowUp.status == "offen", FollowUp.assignment_id == assignment_id)
        .values(status="aufgehoben")
    )
    fu = FollowUp(
        application_id=app.id,
        assignment_id=assignment_id,
        due_date=f.due_date,
        reason=f.reason,
        responsible_user_id=f.responsible_user_id,
        status="offen",
        created_by=actor.user_id,
    )
    db.add(fu)
    db.flush()
    audit.record(
        db,
        "follow_up.created",
        actor,
        object_type="follow_up",
        object_id=fu.id,
        details={"application_id": str(app.id), "due_date": f.due_date.isoformat()},
    )
    return fu


def _finish_follow_ups(db: Session, app_id: uuid.UUID) -> None:
    db.execute(
        update(FollowUp)
        .where(FollowUp.application_id == app_id, FollowUp.status.in_(("offen", "faellig")))
        .values(status="erledigt")
    )
    db.execute(
        update(Task)
        .where(Task.application_id == app_id, Task.type == "wiedervorlage", Task.status == "offen")
        .values(status="erledigt", completed_at=utcnow())
    )


def _task_due(db: Session, task_type: str) -> datetime:
    return add_business_days(db, utcnow(), get_rule(db, task_type).deadline_business_days)


def _base_values(db: Session, app: Application) -> dict[str, str | None]:
    settings = get_system_settings(db)
    unit = db.get(OrgUnit, app.owning_org_unit_id)
    assert unit is not None
    contact = None
    if app.job_posting_id:
        job = db.get(JobPosting, app.job_posting_id)
        if job is not None and job.contact_user_id:
            person = db.get(User, job.contact_user_id)
            contact = person.display_name if person else None
    return {
        "vorname": app.first_name,
        "nachname": app.last_name,
        "stellenbezeichnung": app.job_title or "Initiativbewerbung",
        "bewerbungsnummer": app.number,
        "unternehmen": company_name(db, unit, settings.organization_name),
        "eingangsdatum": format_berlin(app.received_at, with_time=False),
        "ansprechpartner": contact,
    }


base_values = _base_values  # öffentlich für Pool-Einwilligung und Beteiligung (Phase 5)


def _validate_appointment(db: Session, a: AppointmentInput | None) -> AppointmentInput:
    return interviews.validate(db, a)


def _internal_texts(db: Session, app: Application) -> list[str]:
    """Interne Bemerkungen der Akte für den Hinweis, falls Teile davon im Nachrichtentext stehen (§6)."""
    texts = list(db.execute(select(Note.text).where(Note.application_id == app.id)).scalars())
    for d in db.execute(select(Decision).where(Decision.application_id == app.id)).scalars():
        texts += [t for t in (d.reason_internal, d.remark) if t]
    return texts


def _leak_warnings(db: Session, app: Application, body: str) -> list[str]:
    haystack = " ".join(body.lower().split())
    for text in _internal_texts(db, app):
        words = text.split()
        # einfacher Textabgleich: zusammenhängende Folge von 5 Wörtern aus einer internen Bemerkung
        for i in range(max(len(words) - 4, 0)):
            fragment = " ".join(words[i : i + 5]).lower()
            if len(fragment) >= 20 and fragment in haystack:
                return ["Der Text enthält Teile einer internen Bemerkung. Bitte prüfen Sie den Text vor dem Versand."]
    return []


MESSAGE_TEMPLATES = {
    "T03": "unterlagenanforderung",
    "T12": "einladung",
    "T14": "absage",
    "T15": "absage",
    "T18": "terminabsage",
    "T20": "einladung",
    "T21": "zusage",
}


def _render(db: Session, app: Application, key: str, values: dict[str, str | None]) -> templates.Rendered:
    try:
        return templates.render(db, key, {**_base_values(db, app), **values})
    except templates.TemplateError as exc:
        raise bad_request(
            f"Die E-Mail-Vorlage kann nicht vollständig erzeugt werden ({exc}). Bitte ergänzen Sie die Angaben "
            "oder lassen Sie die Vorlage prüfen.",
            code="template_unresolved",
        ) from exc


def _apply_override(rendered: templates.Rendered, override: MessageOverride | None) -> templates.Rendered:
    if override is None:
        return rendered
    subject = " ".join(override.subject.split())
    if not subject or not override.body.strip():
        _required({"message.subject": "Pflichtfeld", "message.body": "Pflichtfeld"})
    if len(subject) > 300 or len(override.body) > 20000:
        _required({"message.body": "Text zu lang"})
    if templates.placeholders_in(subject) | templates.placeholders_in(override.body):
        _required({"message.body": "Der Text enthält nicht ersetzte Platzhalter"})
    return templates.Rendered(subject, override.body, rendered.template_key, rendered.template_version)


def _transition_values(
    db: Session, app: Application, t_key: str, inp: TransitionInput | DecisionInput
) -> dict[str, str | None]:
    if t_key == "T03" and isinstance(inp, TransitionInput):
        return {
            "angeforderte_unterlagen": inp.requested_documents,
            "rueckmeldefrist": inp.response_deadline.strftime("%d.%m.%Y") if inp.response_deadline else None,
        }
    if t_key in ("T12", "T20") and inp.appointment is not None:
        return interviews.values_of_input(inp.appointment)
    if t_key == "T18":
        current = interviews.planned(db, app.id)
        return interviews.values_of(current[0]) if current else {}
    if t_key == "T21" and isinstance(inp, TransitionInput):
        return {
            "eintrittsdatum": inp.start_date.strftime("%d.%m.%Y")
            if inp.start_date
            else "wird noch mit Ihnen abgestimmt"
        }
    return {}


# --------------------------------------------------------------------------- Abfrage zulässiger Übergänge


@dataclass(frozen=True)
class Available:
    key: str
    label: str
    targets: tuple[str, ...]
    kind: str
    coupled: bool
    needs: tuple[str, ...]


NEEDS: dict[str, tuple[str, ...]] = {
    "T03": ("requested_documents", "response_deadline", "message"),
    "T05": ("assignment",),
    "T09": ("follow_up",),
    "T11": ("assignment",),
    "T12": ("appointment", "message"),
    "T13": ("target", "reason"),
    "T14": ("message",),
    "T16": ("target", "reason"),
    "T17": ("interview", "result", "notes"),
    "T18": ("reason", "notify", "message"),
    "T20": ("appointment", "message"),
    "T21": ("start_date", "message"),
    "T22": ("start_date",),
    "T23": ("occurred_on", "channel"),
    "T25": ("reason", "informed"),
    "T26": ("channel", "occurred_on"),
    "T27": ("reason",),
}


def available_transitions(db: Session, principal: Principal, app: Application) -> list[Available]:
    """Zulässige Übergänge für Person und Bewerbung (Kanban-Ziele und Aktionen der Akte, §8)."""
    settings = get_system_settings(db)
    result: list[Available] = []
    own = own_assignments(db, principal, app.id) if app.status in DIRECT_INVITE_SOURCES else []
    for t in TRANSITIONS.values():
        if app.status not in t.sources:
            continue
        if app.pending_transition and not t.allowed_while_pending:
            continue
        if t.key == "T26" and not settings.rejection_without_email_enabled:
            continue
        if t.kind == "decide":
            if not own or not can_application(db, principal, "application.decide", app.id):
                continue
            if t.key == "T15" and not can_application(db, principal, "application.send_direct", app.id):
                continue
        elif not can_application(db, principal, t.permission, app.id):
            continue
        if t.key in ("T03",) and not app.email:
            continue
        if t.key in ("T12", "T14", "T20", "T21") and not app.email:
            continue
        if t.key == "T21" and approvals.missing_for(db, app.id, "T21"):
            continue  # Zusage erst nach erteilten Freigaben (BET-01); die Akte zeigt den Stand
        if app.restricted_at is not None:
            continue  # eingeschränkte Verarbeitung (DS-02)
        if t.key in ("T17", "T18"):
            current = [iv for iv in interviews.planned(db, app.id) if not iv.invitation_pending]
            if not current or (t.key == "T17" and current[0].starts_at > utcnow()):
                continue
        result.append(Available(t.key, t.label, t.targets, t.kind, t.coupled, NEEDS.get(t.key, ())))
    return result


# --------------------------------------------------------------------------- allgemeiner Übergang


def preview(
    db: Session, principal: Principal, application_id: uuid.UUID, key: str, inp: TransitionInput | DecisionInput
) -> Preview:
    """Vorschau einer Nachricht vor dem Versand (bearbeitbar, mit Hinweis auf interne Inhalte)."""
    t = TRANSITIONS.get(key)
    template_key = MESSAGE_TEMPLATES.get(key)
    if t is None or template_key is None:
        raise not_found()
    permission = "application.decide" if t.kind == "decide" else t.permission
    if not can_application(db, principal, permission, application_id):
        raise not_found()
    app = db.get(Application, application_id)
    assert app is not None
    if key in ("T12", "T20") and inp.appointment is not None:
        _validate_appointment(db, inp.appointment)
    rendered = _render(db, app, template_key, _transition_values(db, app, key, inp))
    return Preview(template_key, app.email, rendered.subject, rendered.body, _leak_warnings(db, app, rendered.body))


def execute(
    db: Session,
    principal: Principal,
    application_id: uuid.UUID,
    key: str,
    inp: TransitionInput,
    expected_version: int,
) -> Application:
    t = TRANSITIONS.get(key)
    if t is None or t.kind not in STATUS_ENDPOINT_KINDS:
        raise bad_request("Dieser Statusübergang ist nicht zulässig.", code="transition_not_allowed")
    app = lock_application(db, principal, t.permission, application_id)
    check_version(db, app, expected_version)
    if app.status not in t.sources:
        raise conflict(
            f"Der Übergang „{t.label}“ ist im Status „{STATUS_LABELS[app.status]}“ nicht zulässig.",
            extra={"current_status": app.status, "current_version": app.version},
        )
    _check_not_pending(app, t)
    actor = principal.actor
    settings = get_system_settings(db)

    if key == "T02":
        if app.responsible_hr_user_id is None:
            app.responsible_hr_user_id = principal.user.id
        _set_status(db, app, "in_pruefung", key, actor)
    elif key == "T03":
        errors: dict[str, str] = {}
        if not app.email:
            errors["email"] = "Für die Bewerbung ist keine E-Mail-Adresse hinterlegt"
        if not inp.requested_documents or not inp.requested_documents.strip():
            errors["requested_documents"] = "Pflichtfeld"
        if inp.response_deadline is None or inp.response_deadline <= berlin_today():
            errors["response_deadline"] = "Die Frist muss in der Zukunft liegen"
        _required(errors)
        assert inp.response_deadline is not None and app.email
        rendered = _apply_override(
            _render(db, app, "unterlagenanforderung", _transition_values(db, app, key, inp)), inp.message
        )
        _set_status(db, app, "unterlagen_angefordert", key, actor)
        outbox.enqueue(
            db,
            idempotency_key=f"unterlagen:{app.id}:{uuid.uuid4()}",
            to_address=app.email,
            rendered=rendered,
            audience="extern",
            application_id=app.id,
            created_by_user_id=actor.user_id,
        )
        create_task(
            db,
            type="unterlagen_ausstehend",
            source_type="document_request",
            source_id=f"{app.id}:{inp.response_deadline.isoformat()}:{uuid.uuid4()}",
            application_id=app.id,
            due_at=end_of_day_berlin(inp.response_deadline),
            assignee_org_unit_id=app.owning_org_unit_id,
            title=f"Angeforderte Unterlagen zu {app.number} prüfen",
        )
    elif key == "T04":
        complete_tasks(db, app.id, ("unterlagen_ausstehend",), actor.user_id)
        _set_status(db, app, "in_pruefung", key, actor)
    elif key == "T09":
        f = _validate_follow_up(db, app, inp.follow_up)
        fu = _create_follow_up(db, app, f, actor)
        _set_status(db, app, "zurueckgestellt", key, actor, reason=f.reason)
        _notify_follow_up(db, app, fu)
    elif key == "T10":
        _finish_follow_ups(db, app.id)
        _set_status(db, app, "in_pruefung", key, actor)
    elif key in ("T13", "T16"):
        if inp.target not in t.targets:
            _required({"target": "Bitte wählen Sie den neuen Status"})
        if not inp.reason or not inp.reason.strip():
            _required({"reason": "Pflichtfeld"})
        assert inp.target is not None and inp.reason is not None
        _supersede_decisions(db, app.id)
        complete_tasks(db, app.id, ("freigabe_einladung", "freigabe_absage"), actor.user_id)
        if inp.target == "im_fachbereich":
            active = _active_assignments(db, app.id)
            if not active:
                _required({"target": "Es gibt keine aktive Zuweisung; bitte zuerst neu weiterleiten"})
            for a in active:
                a.state = "offen"
                _assignment_task(db, app, a, round_id=str(uuid.uuid4()))
        _set_status(db, app, inp.target, key, actor, reason=inp.reason.strip())
    elif key in ("T12", "T14", "T20", "T21"):
        if not app.email:
            raise bad_request("Für die Bewerbung ist keine E-Mail-Adresse hinterlegt.", {"email": "Fehlt"})
        if key in ("T12", "T20"):
            inp.appointment = _validate_appointment(db, inp.appointment)
        if key == "T21" and inp.start_date is not None and inp.start_date < berlin_today():
            _required({"start_date": "Das Eintrittsdatum darf nicht in der Vergangenheit liegen"})
        if key == "T21":
            missing = approvals.missing_for(db, app.id, "T21")
            if missing:
                raise conflict(
                    "Vor der Zusage fehlen erforderliche Freigaben: "
                    + ", ".join(
                        f"{r.rule_name} ({'verweigert' if r.status == 'verweigert' else 'offen'})" for r in missing
                    )
                )
        _start_coupled(db, app, t, inp, actor, sent_directly=False)
    elif key == "T17":
        _record_interview(db, app, inp, actor)
        _set_status(db, app, "gespraech_durchgefuehrt", key, actor)
    elif key == "T18":
        if not inp.reason or not inp.reason.strip():
            _required({"reason": "Pflichtfeld"})
        assert inp.reason is not None
        _cancel_interviews_with_message(db, app, inp, actor)
        _set_status(db, app, "in_pruefung", key, actor, reason=inp.reason.strip())
    elif key == "T19":
        _set_status(db, app, "in_entscheidungsfindung", key, actor)
        approvals.create_requests(db, app, actor)
    elif key == "T22":
        if inp.start_date is None:
            _required({"start_date": "Pflichtfeld"})
        assert inp.start_date is not None
        app.start_date = inp.start_date
        complete_tasks(db, app.id, ("abschliessende_entscheidung",), actor.user_id)
        _set_status(
            db,
            app,
            "eingestellt",
            key,
            actor,
            reason=f"Eintritt am {inp.start_date.strftime('%d.%m.%Y')}",
        )
    elif key == "T23":
        errors = {}
        if inp.occurred_on is None or inp.occurred_on > berlin_today():
            errors["occurred_on"] = "Bitte das Datum der Rücknahme angeben (nicht in der Zukunft)"
        if not inp.channel or not inp.channel.strip():
            errors["channel"] = "Pflichtfeld"
        _required(errors)
        if app.pending_transition:
            _cancel_pending_message(db, app, actor)
        assert inp.occurred_on is not None and inp.channel is not None
        _set_status(
            db,
            app,
            "zurueckgezogen",
            key,
            actor,
            reason=f"Rücknahme am {inp.occurred_on.strftime('%d.%m.%Y')} über {inp.channel.strip()}",
        )
    elif key == "T24":
        _set_status(db, app, "abgeschlossen", key, actor)
    elif key == "T25":
        errors = {}
        if not inp.reason or not inp.reason.strip():
            errors["reason"] = "Pflichtfeld"
        if not inp.informed or not inp.informed.strip():
            errors["informed"] = "Bitte angeben, ob und wie die Bewerberin bzw. der Bewerber informiert wurde"
        _required(errors)
        assert inp.reason is not None and inp.informed is not None
        _set_status(
            db, app, "abgeschlossen", key, actor, reason=f"{inp.reason.strip()} – Information: {inp.informed.strip()}"
        )
    elif key == "T26":
        if not settings.rejection_without_email_enabled:
            raise conflict("Die Dokumentation einer Absage ohne E-Mail ist nicht aktiviert.")
        errors = {}
        if inp.channel not in ("post", "telefon", "persoenlich"):
            errors["channel"] = "Post, Telefon oder persönlich"
        if inp.occurred_on is None or inp.occurred_on > berlin_today():
            errors["occurred_on"] = "Bitte das Datum angeben (nicht in der Zukunft)"
        _required(errors)
        assert inp.occurred_on is not None
        complete_tasks(db, app.id, ("freigabe_absage",), actor.user_id)
        _set_status(
            db,
            app,
            "abgelehnt",
            key,
            actor,
            reason=f"Absage {inp.occurred_on.strftime('%d.%m.%Y')} anderweitig mitgeteilt ({inp.channel})"
            + (f": {inp.reason.strip()}" if inp.reason and inp.reason.strip() else ""),
        )
    elif key == "T27":
        if not inp.reason or not inp.reason.strip():
            _required({"reason": "Pflichtfeld"})
        assert inp.reason is not None
        for a in _active_assignments(db, app.id):
            _revoke(db, a, actor)
        _set_status(db, app, "in_pruefung", key, actor, reason=inp.reason.strip())
    else:  # pragma: no cover - Tabelle und Ausführung sind gemeinsam gepflegt
        raise bad_request("Dieser Statusübergang ist nicht zulässig.", code="transition_not_allowed")
    db.flush()
    return app


# --------------------------------------------------------------------------- versandgekoppelte Übergänge (§3)


def _start_coupled(
    db: Session,
    app: Application,
    t: TransitionDef,
    inp: TransitionInput | DecisionInput,
    actor: audit.Actor,
    *,
    sent_directly: bool,
) -> None:
    assert app.email
    template_key = MESSAGE_TEMPLATES[t.key]
    rendered = _apply_override(_render(db, app, template_key, _transition_values(db, app, t.key, inp)), inp.message)
    target = t.targets[0]
    linked: dict[str, object] = {
        "key": t.key,
        "from": app.status,
        "to": target,
        "initiated_by": str(actor.user_id) if actor.user_id else None,
        "sent_directly": sent_directly,
    }
    ics_content = None
    if t.key in ("T12", "T20"):
        assert inp.appointment is not None
        interview = interviews.create(db, app, inp.appointment, actor.user_id)
        linked["interview_id"] = str(interview.id)
        ics_content = interviews.applicant_ics(db, app, interview)
    if t.key == "T21" and isinstance(inp, TransitionInput) and inp.start_date is not None:
        linked["start_date"] = inp.start_date.isoformat()
    message_id = outbox.enqueue(
        db,
        idempotency_key=f"uebergang:{t.key}:{app.id}:{uuid.uuid4()}",
        to_address=app.email,
        rendered=rendered,
        audience="extern",
        application_id=app.id,
        created_by_user_id=actor.user_id,
        ics_content=ics_content,
    )
    assert message_id is not None
    db.execute(update(EmailMessage).where(EmailMessage.id == message_id).values(linked_transition=linked))
    app.pending_transition = {
        **linked,
        "message_id": str(message_id),
        "failed": False,
        "requested_at": utcnow().isoformat(),
    }
    audit.record(
        db,
        "application.transition.requested",
        actor,
        object_type="application",
        object_id=app.id,
        details={
            "transition": t.key,
            "from": app.status,
            "to": target,
            "message_id": str(message_id),
            "direct": sent_directly,
        },
    )
    db.flush()


def complete_pending(db: Session, msg: EmailMessage) -> None:
    """Vollzieht den Übergang nach erfolgreicher SMTP-Übergabe (Aufruf durch den Versand-Worker)."""
    if not msg.linked_transition or not msg.application_id:
        return
    app = db.execute(
        select(Application)
        .where(Application.id == msg.application_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if app is None:
        return
    pending = app.pending_transition or {}
    if pending.get("message_id") != str(msg.id) or app.status != pending.get("from"):
        # Status oder ausstehender Übergang haben sich zwischenzeitlich geändert: nichts vollziehen.
        audit.record(
            db,
            "application.transition.skipped",
            audit.SYSTEM,
            object_type="application",
            object_id=app.id,
            details={"message_id": str(msg.id)},
            system=True,
        )
        return
    initiated = uuid.UUID(pending["initiated_by"]) if pending.get("initiated_by") else None
    key, to = pending["key"], pending["to"]
    app.pending_transition = None
    if to == "eingeladen":
        complete_tasks(db, app.id, ("freigabe_einladung", "widerspruch_klaeren"), initiated)
    elif to == "zusage_erteilt":
        complete_tasks(db, app.id, ("abschliessende_entscheidung",), initiated)
        if pending.get("start_date"):
            app.start_date = date.fromisoformat(pending["start_date"])
    else:
        complete_tasks(db, app.id, ("freigabe_absage", "widerspruch_klaeren"), initiated)
    if pending.get("interview_id"):
        iv = db.get(Interview, uuid.UUID(pending["interview_id"]))
        if iv is not None and iv.status == "geplant":
            iv.invitation_pending = False
            interviews.notify_participants(db, app, iv, "neu")
    _set_status(db, app, to, key, audit.SYSTEM, actor_type="system", initiated_by=initiated)
    if to == "eingeladen":
        # Zuweisungen bleiben für Gespräch und Entscheidung bestehen; offene Sichtungsaufgaben entfallen.
        _cancel_tasks(db, (Task.application_id == app.id) & (Task.type == "fachbereich_sichten"))


def pending_failed(db: Session, msg: EmailMessage) -> None:
    """Endgültiger Versandfehler: alter Status bleibt, Fehlermarke am ausstehenden Übergang (§3.4)."""
    if not msg.application_id:
        return
    app = db.execute(
        select(Application)
        .where(Application.id == msg.application_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if app is not None and app.pending_transition and app.pending_transition.get("message_id") == str(msg.id):
        app.pending_transition = {**app.pending_transition, "failed": True}


def pending_requeued(db: Session, msg: EmailMessage) -> None:
    app = db.get(Application, msg.application_id) if msg.application_id else None
    if app is not None and app.pending_transition and app.pending_transition.get("message_id") == str(msg.id):
        app.pending_transition = {**app.pending_transition, "failed": False}


def _cancel_pending_message(db: Session, app: Application, actor: audit.Actor) -> None:
    pending = app.pending_transition or {}
    msg = db.execute(
        select(EmailMessage).where(EmailMessage.id == uuid.UUID(pending["message_id"])).with_for_update()
    ).scalar_one_or_none()
    if msg is not None:
        if msg.status == "wird_gesendet":
            raise conflict("Die Nachricht wird gerade übergeben. Bitte versuchen Sie es in einer Minute erneut.")
        if msg.status == "an_smtp_uebergeben":
            raise conflict("Die Nachricht wurde bereits übergeben; der Übergang wird gleich vollzogen.")
        msg.status = "abgebrochen"
        msg.next_attempt_at = None
    if pending.get("interview_id"):
        iv = db.get(Interview, uuid.UUID(pending["interview_id"]))
        if iv is not None and iv.status == "geplant":
            interviews.cancel(db, app, iv, "Einladung nicht versendet", actor, inform_staff=False)
    app.pending_transition = None
    db.execute(
        update(Task)
        .where(Task.source_type == "email_message", Task.source_id == pending["message_id"], Task.status == "offen")
        .values(status="erledigt", completed_at=utcnow(), completed_by=actor.user_id)
    )
    audit.record(
        db,
        "application.transition.cancelled",
        actor,
        object_type="application",
        object_id=app.id,
        details={"transition": pending.get("key"), "message_id": pending.get("message_id")},
    )


def cancel_pending(db: Session, principal: Principal, application_id: uuid.UUID, expected_version: int) -> Application:
    app = lock_application(db, principal, "application.read", application_id, allow_restricted=True)
    pending = app.pending_transition
    if not pending:
        raise conflict("Es ist kein Versand ausstehend.")
    allowed = can_application(db, principal, "application.release", app.id) or (
        pending.get("initiated_by") == str(principal.user.id)
    )
    if not allowed:
        raise forbidden()
    check_version(db, app, expected_version)
    _cancel_pending_message(db, app, principal.actor)
    db.flush()
    return app


# --------------------------------------------------------------------------- Zuweisungen (T05, T11, WF-03)


def _assignment_task(db: Session, app: Application, a: Assignment, round_id: str | None = None) -> None:
    create_task(
        db,
        type="fachbereich_sichten",
        source_type="assignment",
        source_id=f"{a.id}:{round_id}" if round_id else str(a.id),
        application_id=app.id,
        due_at=a.due_at or _task_due(db, "fachbereich_sichten"),
        assignee_user_id=a.user_id,
        assignee_org_unit_id=None if a.user_id else a.org_unit_id,
        title=f"Bewerbung {app.number} sichten und entscheiden",
    )


def _notify_assignment(db: Session, app: Application, a: Assignment) -> int:
    settings = get_system_settings(db)
    users = assignment_users(db, a)
    notify(
        db,
        [u.id for u in users],
        type="bewerbung_zugewiesen",
        text=f"Bewerbung {app.number} zur Sichtung – {app.job_title or 'Initiativbewerbung'}",
        dedup_key=f"zuweisung:{a.id}:{a.version}",
        application_id=app.id,
    )
    base = settings.app_base_url
    for user in users:
        if not user.email or not base:
            continue
        try:
            rendered = templates.render(
                db,
                "interne_weiterleitung",
                {
                    "bewerbungsnummer": app.number,
                    "stellenbezeichnung": app.job_title or "Initiativbewerbung",
                    "frist": format_berlin(a.due_at, with_time=False) if a.due_at else None,
                    "link": f"{base}/app/bewerbungen/{app.id}",
                },
            )
        except templates.TemplateError:
            break
        # Interne Weiterleitung ohne Anhänge und ohne Inhalte der Akte (WF-03)
        outbox.enqueue(
            db,
            idempotency_key=f"weiterleitung:{a.id}:{a.version}:{user.id}",
            to_address=user.email,
            rendered=rendered,
            audience="intern",
            application_id=app.id,
            recipient_user_id=user.id,
        )
    return len(users)


def assign(
    db: Session,
    principal: Principal,
    application_id: uuid.UUID,
    targets: list[AssignmentTarget],
    *,
    due_date: date | None,
    note: str | None,
    expected_version: int,
) -> Application:
    app = lock_application(db, principal, "application.assign", application_id)
    check_version(db, app, expected_version)
    key = {"zurueckgestellt": "T11"}.get(app.status, "T05")
    t = TRANSITIONS[key]
    if app.status not in t.sources and app.status != "im_fachbereich":
        raise conflict(
            f"Im Status „{STATUS_LABELS[app.status]}“ ist keine Weiterleitung möglich.",
            extra={"current_status": app.status, "current_version": app.version},
        )
    _check_not_pending(app, t)
    if not targets:
        _required({"targets": "Bitte mindestens einen Fachbereich oder eine Person wählen"})
    if due_date is not None and due_date < berlin_today():
        _required({"due_date": "Die Frist darf nicht in der Vergangenheit liegen"})
    errors: dict[str, str] = {}
    existing = _active_assignments(db, app.id)
    created: list[Assignment] = []
    for i, target in enumerate(targets):
        if target.org_unit_id is None and target.user_id is None:
            errors[f"targets.{i}"] = "Fachbereich oder Person wählen"
            continue
        if target.org_unit_id is not None:
            unit = db.get(OrgUnit, target.org_unit_id)
            if unit is None or not unit.active:
                errors[f"targets.{i}.org_unit_id"] = "Unbekannte oder inaktive Organisationseinheit"
                continue
        if target.user_id is not None:
            user = db.get(User, target.user_id)
            if user is None or not user.is_active:
                errors[f"targets.{i}.user_id"] = "Unbekannte oder inaktive Person"
                continue
            if not load_principal(db, user).holds("application.read"):
                errors[f"targets.{i}.user_id"] = "Die Person hat keine Rolle mit Lesezugriff auf Bewerbungen"
                continue
        if any(a.org_unit_id == target.org_unit_id and a.user_id == target.user_id for a in existing + created):
            errors[f"targets.{i}"] = "Bereits zugewiesen"
            continue
        a = Assignment(
            application_id=app.id,
            org_unit_id=target.org_unit_id,
            user_id=target.user_id,
            state="offen",
            due_at=end_of_day_berlin(due_date) if due_date else None,
            note=(note or "").strip() or None,
            assigned_by=principal.user.id,
        )
        db.add(a)
        created.append(a)
    _required(errors)
    db.flush()
    notified = 0
    for a in created:
        if a.due_at is None:
            a.due_at = _task_due(db, "fachbereich_sichten")
        _assignment_task(db, app, a)
        notified += _notify_assignment(db, app, a)
        audit.record(
            db,
            "assignment.created",
            principal.actor,
            object_type="assignment",
            object_id=a.id,
            details={
                "application_id": str(app.id),
                "org_unit_id": str(a.org_unit_id) if a.org_unit_id else None,
                "user_id": str(a.user_id) if a.user_id else None,
            },
        )
    if app.status != "im_fachbereich":
        if key == "T11":
            _finish_follow_ups(db, app.id)
        _set_status(db, app, "im_fachbereich", key, principal.actor)
    else:
        db.flush()
    return app


def _revoke(db: Session, a: Assignment, actor: audit.Actor) -> None:
    a.state = "entzogen"
    a.revoked_at = utcnow()
    a.revoked_by = actor.user_id
    _cancel_tasks(
        db,
        (Task.application_id == a.application_id)
        & (Task.type == "fachbereich_sichten")
        & (Task.source_id.startswith(str(a.id))),
    )
    audit.record(db, "assignment.revoked", actor, object_type="assignment", object_id=a.id)


def revoke_assignment(
    db: Session, principal: Principal, application_id: uuid.UUID, assignment_id: uuid.UUID, expected_version: int
) -> Application:
    app = lock_application(db, principal, "application.assign", application_id)
    check_version(db, app, expected_version)
    a = db.execute(
        select(Assignment).where(Assignment.id == assignment_id, Assignment.application_id == app.id)
    ).scalar_one_or_none()
    if a is None:
        raise not_found()
    if a.revoked_at is not None or a.state not in ACTIVE_ASSIGNMENT:
        raise conflict("Die Zuweisung ist nicht mehr aktiv.")
    _revoke(db, a, principal.actor)
    db.flush()
    if app.status in ("im_fachbereich", "zurueckgestellt") and _active_assignments(db, app.id):
        _aggregate(db, app, principal.actor)
    # Version erhöhen, damit parallele Ansichten den geänderten Stand erkennen
    app.updated_at = utcnow()
    db.flush()
    return app


# --------------------------------------------------------------------------- Entscheidungen (WF-04, §4, §5)


def _supersede_decisions(db: Session, app_id: uuid.UUID, assignment_id: uuid.UUID | None = None) -> None:
    stmt = update(Decision).where(Decision.application_id == app_id, Decision.superseded_at.is_(None))
    if assignment_id is not None:
        stmt = stmt.where(Decision.assignment_id == assignment_id)
    db.execute(stmt.values(superseded_at=utcnow()))


def _current_decisions(db: Session, app_id: uuid.UUID) -> dict[uuid.UUID, Decision]:
    rows = db.execute(
        select(Decision).where(
            Decision.application_id == app_id, Decision.superseded_at.is_(None), Decision.assignment_id.is_not(None)
        )
    ).scalars()
    return {d.assignment_id: d for d in rows if d.assignment_id}


def _notify_hr(db: Session, app: Application, type_: str, text: str, dedup: str) -> None:
    notify(db, [u.id for u in _hr_users(db, app)], type=type_, text=text, dedup_key=dedup, application_id=app.id)


def _aggregate(db: Session, app: Application, actor: audit.Actor) -> str | None:
    """Aggregationsregel (§5, OE-16) unter Zeilensperre der Bewerbung. Liefert den neuen Status oder None."""
    active = _active_assignments(db, app.id)
    decisions = _current_decisions(db, app.id)
    current = [decisions[a.id] for a in active if a.id in decisions]
    types = {d.type for d in current}
    all_decided = bool(active) and len(current) == len(active)
    if len(types) > 1:
        create_task(
            db,
            type="widerspruch_klaeren",
            source_type="decision_conflict",
            source_id=f"{app.id}:{sorted(str(d.id) for d in current)}"[:100],
            application_id=app.id,
            due_at=_task_due(db, "widerspruch_klaeren"),
            assignee_org_unit_id=app.owning_org_unit_id,
            title=f"Widersprüchliche Entscheidungen zu {app.number} klären",
        )
        _notify_hr(
            db,
            app,
            "entscheidung_widerspruch",
            f"Widersprüchliche Entscheidungen zu {app.number}",
            f"widerspruch:{app.id}:{len(current)}",
        )
        return None
    complete_tasks(db, app.id, ("widerspruch_klaeren",), actor.user_id)
    if not all_decided:
        if current:
            _notify_hr(
                db,
                app,
                "entscheidung_teilweise",
                f"Teilentscheidung zu {app.number} ({len(current)} von {len(active)})",
                f"teil:{app.id}:{len(current)}:{next(iter(types))}",
            )
        return None
    only = next(iter(types))
    if only == "einladung" and app.status != "einladung_vorgeschlagen":
        _set_status(db, app, "einladung_vorgeschlagen", "T06", actor)
        create_task(
            db,
            type="freigabe_einladung",
            source_type="proposal",
            source_id=f"{app.id}:{uuid.uuid4()}",
            application_id=app.id,
            due_at=_task_due(db, "freigabe_einladung"),
            assignee_org_unit_id=app.owning_org_unit_id,
            title=f"Einladung zu {app.number} freigeben",
        )
        _notify_hr(
            db,
            app,
            "einladung_vorgeschlagen",
            f"Einladung zu {app.number} vorgeschlagen",
            f"vorschlag:{app.id}:{app.version}",
        )
        _finish_follow_ups(db, app.id)
        return "einladung_vorgeschlagen"
    if only == "ablehnung" and app.status != "ablehnung_vorgeschlagen":
        _set_status(db, app, "ablehnung_vorgeschlagen", "T07", actor)
        create_task(
            db,
            type="freigabe_absage",
            source_type="proposal",
            source_id=f"{app.id}:{uuid.uuid4()}",
            application_id=app.id,
            due_at=_task_due(db, "freigabe_absage"),
            assignee_org_unit_id=app.owning_org_unit_id,
            title=f"Absage zu {app.number} freigeben",
        )
        _notify_hr(
            db,
            app,
            "ablehnung_vorgeschlagen",
            f"Ablehnung zu {app.number} vorgeschlagen",
            f"vorschlag:{app.id}:{app.version}",
        )
        _finish_follow_ups(db, app.id)
        return "ablehnung_vorgeschlagen"
    if only == "vertagung":
        # Maßgeblich ist das früheste Wiedervorlagedatum; spätere offene Wiedervorlagen entfallen.
        open_fus = list(
            db.execute(
                select(FollowUp)
                .where(FollowUp.application_id == app.id, FollowUp.status == "offen")
                .order_by(FollowUp.due_date, FollowUp.created_at)
            ).scalars()
        )
        for fu in open_fus[1:]:
            fu.status = "aufgehoben"
        _notify_hr(db, app, "vertagt", f"Bewerbung {app.number} wurde vertagt", f"vertagt:{app.id}:{app.version}")
        if app.status != "zurueckgestellt":
            _set_status(db, app, "zurueckgestellt", "T08", actor, reason=open_fus[0].reason if open_fus else None)
            return "zurueckgestellt"
    return None


def decide(
    db: Session,
    principal: Principal,
    application_id: uuid.UUID,
    inp: DecisionInput,
    expected_version: int,
    assignment_id: uuid.UUID | None = None,
) -> Application:
    if inp.type not in ("einladung", "ablehnung", "vertagung"):
        _required({"type": "Einladung, Ablehnung oder Vertagung"})
    app = lock_application(db, principal, "application.decide", application_id)
    check_version(db, app, expected_version)
    if app.status not in ("im_fachbereich", "zurueckgestellt"):
        raise conflict(
            f"Im Status „{STATUS_LABELS[app.status]}“ ist keine Fachbereichsentscheidung möglich.",
            extra={"current_status": app.status, "current_version": app.version},
        )
    _check_not_pending(app, TRANSITIONS["T06"])
    own = own_assignments(db, principal, app.id)
    if assignment_id is not None:
        own = [a for a in own if a.id == assignment_id]
    if not own:
        raise forbidden("Sie haben keine aktive Zuweisung für diese Bewerbung.")
    if len(own) > 1:
        _required({"assignment_id": "Bitte wählen Sie, für welche Zuweisung Sie entscheiden"})
    a = own[0]
    actor = principal.actor

    follow_up: FollowUp | None = None
    f: FollowUpInput | None = None
    if inp.type == "vertagung":
        if inp.send_direct:
            _required({"send_direct": "Eine Vertagung wird nicht direkt versendet"})
        f = _validate_follow_up(db, app, inp.follow_up)
    direct_key = {"einladung": "T12", "ablehnung": "T15"}.get(inp.type) if inp.send_direct else None
    if direct_key:
        if not can_application(db, principal, "application.send_direct", app.id):
            raise forbidden("Ihnen fehlt das Recht zum Direktversand; bitte geben Sie einen Vorschlag ab.")
        if not app.email:
            raise bad_request("Für die Bewerbung ist keine E-Mail-Adresse hinterlegt.", {"email": "Fehlt"})
        others = [o for o in _active_assignments(db, app.id) if o.id != a.id]
        current = _current_decisions(db, app.id)
        if any(o.id not in current or current[o.id].type != inp.type for o in others):
            raise conflict(
                "Direktversand ist nicht möglich, solange andere zuständige Fachbereiche nicht einheitlich "
                "entschieden haben. Bitte geben Sie einen Vorschlag ab."
            )
        if direct_key == "T12":
            inp.appointment = _validate_appointment(db, inp.appointment)

    _supersede_decisions(db, app.id, a.id)
    if f is not None:
        follow_up = _create_follow_up(db, app, f, actor, assignment_id=a.id)
    decision = Decision(
        application_id=app.id,
        assignment_id=a.id,
        decided_by=principal.user.id,
        type=inp.type,
        reason_internal=(inp.reason_internal or "").strip() or None,
        remark=(inp.remark or "").strip() or None,
        proposed_slots=(inp.proposed_slots or "").strip() or None,
        location=(inp.location or "").strip() or None,
        participants=(inp.participants or "").strip() or None,
        follow_up_id=follow_up.id if follow_up else None,
        sent_directly=bool(direct_key),
    )
    db.add(decision)
    a.state = "vertagt" if inp.type == "vertagung" else "entschieden"
    db.flush()
    _cancel_tasks(
        db,
        (Task.application_id == app.id) & (Task.type == "fachbereich_sichten") & (Task.source_id.startswith(str(a.id))),
    )
    if inp.type != "vertagung":
        complete_tasks(db, app.id, ("wiedervorlage",), actor.user_id)
    audit.record(
        db,
        "decision.recorded",
        actor,
        object_type="decision",
        object_id=decision.id,
        details={"application_id": str(app.id), "type": inp.type, "direct": bool(direct_key)},
    )
    if direct_key:
        _finish_follow_ups(db, app.id)
        _start_coupled(db, app, TRANSITIONS[direct_key], inp, actor, sent_directly=True)
        _notify_hr(
            db,
            app,
            "direktversand",
            f"{'Einladung' if inp.type == 'einladung' else 'Absage'} zu {app.number} "
            "direkt durch den Fachbereich versendet",
            f"direkt:{app.id}:{decision.id}",
        )
    else:
        _aggregate(db, app, actor)
    if follow_up is not None:
        _notify_follow_up(db, app, follow_up)
    db.flush()
    return app


# --------------------------------------------------------------------------- Wiedervorlagen (WF-05, §9)


def _notify_follow_up(db: Session, app: Application, fu: FollowUp) -> None:
    if fu.responsible_user_id:
        notify(
            db,
            [fu.responsible_user_id],
            type="wiedervorlage_angelegt",
            text=f"Wiedervorlage zu {app.number} am {fu.due_date.strftime('%d.%m.%Y')}",
            dedup_key=f"wiedervorlage-neu:{fu.id}",
            application_id=app.id,
        )


def process_due_follow_ups(db: Session, today: date | None = None) -> int:
    """Stündlicher Job: fällige Wiedervorlagen genau einmal melden (AT-14)."""
    today = today or berlin_today()
    settings = get_system_settings(db)
    rows = list(
        db.execute(
            select(FollowUp)
            .where(FollowUp.status == "offen", FollowUp.due_date <= today)
            .order_by(FollowUp.due_date)
            .limit(200)
            .with_for_update(skip_locked=True)
        ).scalars()
    )
    for fu in rows:
        app = db.get(Application, fu.application_id)
        fu.status = "faellig"
        fu.due_processed_at = utcnow()
        if app is None or app.status in CLOSED_STATUSES:
            fu.status = "aufgehoben"
            continue
        create_task(
            db,
            type="wiedervorlage",
            source_type="follow_up",
            source_id=str(fu.id),
            application_id=app.id,
            due_at=_task_due(db, "wiedervorlage"),
            assignee_user_id=fu.responsible_user_id,
            title=f"Wiedervorlage {app.number}: {fu.reason[:200]}",
        )
        notify(
            db,
            [fu.responsible_user_id],
            type="wiedervorlage_faellig",
            text=f"Wiedervorlage zu {app.number} ist fällig",
            dedup_key=f"wiedervorlage:{fu.id}",
            application_id=app.id,
        )
        user = db.get(User, fu.responsible_user_id)
        if user is not None and user.email and user.is_active:
            try:
                rendered = templates.render(
                    db,
                    "erinnerung",
                    {
                        "aufgabe": "Wiedervorlage",
                        "bewerbungsnummer": app.number,
                        "frist": fu.due_date.strftime("%d.%m.%Y"),
                        "link": f"{settings.app_base_url}/app/bewerbungen/{app.id}" if settings.app_base_url else None,
                    },
                )
            except templates.TemplateError:
                rendered = None
            if rendered is not None:
                outbox.enqueue(
                    db,
                    idempotency_key=f"wiedervorlage:{fu.id}",
                    to_address=user.email,
                    rendered=rendered,
                    audience="intern",
                    application_id=app.id,
                    recipient_user_id=user.id,
                )
        audit.record(db, "follow_up.due", audit.SYSTEM, object_type="follow_up", object_id=fu.id, system=True)
    db.commit()
    return len(rows)


# --------------------------------------------------------------------------- Vorstellungsgespräche (VG-01, 0.4.0)


def _record_interview(db: Session, app: Application, inp: TransitionInput, actor: audit.Actor) -> Interview:
    """T17: Gespräch als durchgeführt dokumentieren; Aufgabe „Abschließende Entscheidung“ an HR."""
    from app.models.applications import INTERVIEW_RESULTS

    current = [iv for iv in interviews.planned(db, app.id) if not iv.invitation_pending]
    if inp.interview_id is not None:
        current = [iv for iv in current if iv.id == inp.interview_id]
    errors: dict[str, str] = {}
    if not current:
        errors["interview_id"] = "Kein geplanter Termin"
    elif current[0].starts_at > utcnow():
        errors["interview_id"] = "Der Termin liegt in der Zukunft"
    if inp.result not in INTERVIEW_RESULTS:
        errors["result"] = "Positiv, negativ oder offen"
    if inp.notes is not None and len(inp.notes) > 20000:
        errors["notes"] = "Text zu lang"
    _required(errors)
    iv = current[0]
    iv.status = "durchgefuehrt"
    iv.result = inp.result
    iv.notes = (inp.notes or "").strip() or None
    iv.recorded_by = actor.user_id
    iv.recorded_at = utcnow()
    create_task(
        db,
        type="abschliessende_entscheidung",
        source_type="interview",
        source_id=str(iv.id),
        application_id=app.id,
        due_at=_task_due(db, "abschliessende_entscheidung"),
        assignee_org_unit_id=app.owning_org_unit_id,
        title=f"Abschließende Entscheidung zu {app.number}",
    )
    _notify_hr(db, app, "gespraech_dokumentiert", f"Gespräch zu {app.number} dokumentiert", f"gespraech:{iv.id}")
    audit.record(
        db,
        "interview.recorded",
        actor,
        object_type="interview",
        object_id=iv.id,
        details={"application_id": str(app.id), "result": inp.result},
    )
    return iv


def _cancel_interviews_with_message(db: Session, app: Application, inp: TransitionInput, actor: audit.Actor) -> None:
    """T18: geplante Termine absagen; auf Wunsch Terminabsage mit Kalender-Absage an Bewerbende."""
    current = [iv for iv in interviews.planned(db, app.id) if not iv.invitation_pending]
    if not current:
        raise conflict("Es gibt keinen geplanten Termin.")
    rendered = None
    if inp.notify and app.email:
        rendered = _apply_override(_render(db, app, "terminabsage", interviews.values_of(current[0])), inp.message)
    reason = (inp.reason or "").strip()
    for iv in current:
        interviews.cancel(db, app, iv, reason, actor, inform_staff=True)
        if rendered is not None and app.email:
            outbox.enqueue(
                db,
                idempotency_key=f"terminabsage:{iv.id}:{iv.ics_sequence}",
                to_address=app.email,
                rendered=rendered,
                audience="extern",
                application_id=app.id,
                created_by_user_id=actor.user_id,
                ics_content=interviews.applicant_ics(db, app, iv, cancel=True),
            )


def _lock_interview(
    db: Session, principal: Principal, permission: str, application_id: uuid.UUID, interview_id: uuid.UUID
) -> tuple[Application, Interview]:
    app = lock_application(db, principal, permission, application_id)
    iv = db.execute(
        select(Interview)
        .where(Interview.id == interview_id, Interview.application_id == app.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if iv is None:
        raise not_found()
    return app, iv


def reschedule_preview(
    db: Session,
    principal: Principal,
    application_id: uuid.UUID,
    interview_id: uuid.UUID,
    appointment: AppointmentInput,
) -> Preview:
    if not can_application(db, principal, "interview.manage", application_id):
        raise not_found()
    app = db.get(Application, application_id)
    iv = db.get(Interview, interview_id)
    if app is None or iv is None or iv.application_id != app.id:
        raise not_found()
    appointment = _validate_appointment(db, appointment)
    rendered = _render(db, app, "terminverschiebung", interviews.values_of_input(appointment))
    return Preview("terminverschiebung", app.email, rendered.subject, rendered.body, [])


def reschedule(
    db: Session,
    principal: Principal,
    application_id: uuid.UUID,
    interview_id: uuid.UUID,
    appointment: AppointmentInput,
    *,
    notify_applicant: bool,
    message: MessageOverride | None,
    expected_version: int,
) -> Interview:
    """Termin verschieben (VG-01): Kalenderdatei als Aktualisierung (gleiche UID, höhere SEQUENCE)."""
    app, iv = _lock_interview(db, principal, "interview.manage", application_id, interview_id)
    if iv.version != expected_version:
        raise conflict("Der Termin wurde zwischenzeitlich geändert.", extra={"current_version": iv.version})
    if iv.status != "geplant" or app.status != "eingeladen" or iv.invitation_pending:
        raise conflict("Nur ein versendeter, geplanter Termin einer eingeladenen Bewerbung kann verschoben werden.")
    appointment = _validate_appointment(db, appointment)
    old = {"starts_at": iv.starts_at.isoformat(), "location": iv.location}
    removed = set(iv.participant_user_ids) - set(appointment.participant_user_ids)
    if removed:
        # Wer nicht mehr teilnimmt, erhält eine Absage für den bisherigen Termin.
        snapshot = list(iv.participant_user_ids)
        iv.participant_user_ids = list(removed)
        iv.ics_sequence += 1
        interviews.notify_participants(db, app, iv, "abgesagt")
        iv.participant_user_ids = snapshot
    iv.starts_at = appointment.starts_at
    iv.duration_minutes = appointment.duration_minutes
    iv.location = appointment.location.strip()
    iv.video_url = appointment.video_url
    iv.contact_name = appointment.contact_name
    iv.participant_user_ids = appointment.participant_user_ids
    iv.ics_sequence += 1
    db.flush()
    sent = False
    if notify_applicant and app.email:
        rendered = _apply_override(
            _render(db, app, "terminverschiebung", interviews.values_of(iv)),
            message,
        )
        outbox.enqueue(
            db,
            idempotency_key=f"terminverschiebung:{iv.id}:{iv.ics_sequence}",
            to_address=app.email,
            rendered=rendered,
            audience="extern",
            application_id=app.id,
            created_by_user_id=principal.user.id,
            ics_content=interviews.applicant_ics(db, app, iv),
        )
        sent = True
    interviews.notify_participants(db, app, iv, "verschoben")
    audit.record(
        db,
        "interview.rescheduled",
        principal.actor,
        object_type="interview",
        object_id=iv.id,
        details={"application_id": str(app.id), "old": old, "applicant_informed": sent},
    )
    db.flush()
    return iv


def update_interview_record(
    db: Session,
    principal: Principal,
    application_id: uuid.UUID,
    interview_id: uuid.UUID,
    *,
    result: str,
    notes: str | None,
    expected_version: int,
) -> Interview:
    """Gesprächsnotizen und Ergebnis eines durchgeführten Gesprächs nachträglich ergänzen."""
    from app.models.applications import INTERVIEW_RESULTS

    app, iv = _lock_interview(db, principal, "interview.record", application_id, interview_id)
    if iv.version != expected_version:
        raise conflict("Der Termin wurde zwischenzeitlich geändert.", extra={"current_version": iv.version})
    if iv.status != "durchgefuehrt":
        raise conflict("Notizen und Ergebnis gibt es nur für durchgeführte Gespräche.")
    if result not in INTERVIEW_RESULTS:
        _required({"result": "Positiv, negativ oder offen"})
    iv.result = result
    iv.notes = (notes or "").strip() or None
    iv.recorded_by = principal.user.id
    iv.recorded_at = utcnow()
    audit.record(
        db,
        "interview.record.updated",
        principal.actor,
        object_type="interview",
        object_id=iv.id,
        details={"application_id": str(app.id), "result": result},
    )
    db.flush()
    return iv


# --------------------------------------------------------------------------- Zuständigkeit (P4-06)


def notify_responsible(db: Session, app: Application, user_id: uuid.UUID, actor: audit.Actor) -> bool:
    """Benachrichtigt die neu zuständige Person (In-App und E-Mail), sofern sie es nicht selbst übernommen hat.

    Liefert True, wenn eine E-Mail in die Outbox gestellt wurde. Ohne Basisadresse (sys → Einstellungen)
    entsteht nur der In-App-Hinweis, weil die Nachricht einen Link enthalten muss.
    """
    if user_id == actor.user_id:
        return False
    notify(
        db,
        [user_id],
        type="zustaendigkeit",
        text=f"Sie sind jetzt zuständig für {app.number}",
        dedup_key=f"zustaendig:{app.id}:{app.version}:{user_id}",
        application_id=app.id,
    )
    user = db.get(User, user_id)
    base = get_system_settings(db).app_base_url
    if user is None or not user.email or not user.is_active or not base:
        return False
    try:
        rendered = templates.render(
            db,
            "interne_zuweisung",
            {
                "bewerbungsnummer": app.number,
                "stellenbezeichnung": app.job_title or "Initiativbewerbung",
                "link": f"{base}/app/bewerbungen/{app.id}",
            },
        )
    except templates.TemplateError:
        return False
    return (
        outbox.enqueue(
            db,
            idempotency_key=f"zustaendig:{app.id}:{app.version}:{user_id}",
            to_address=user.email,
            rendered=rendered,
            audience="intern",
            application_id=app.id,
            recipient_user_id=user_id,
        )
        is not None
    )


# --------------------------------------------------------------------------- Kommunikation (P4-03)

MANUAL_TEMPLATES = {
    "zwischenbescheid": "Zwischenbescheid",
    "bfd_externe_stelle": "Bundesfreiwilligendienst: Hinweis auf die externe Stelle",
}

#: Rubriken einer Bewerbung (0.5.6); werden von der Personalabteilung gesetzt, nie automatisch.
RUBRICS = {"bfd": "Bundesfreiwilligendienst"}

#: Vorlagen, die nur für Bewerbungen einer bestimmten Rubrik angeboten werden.
_TEMPLATE_RUBRIC = {"bfd_externe_stelle": "bfd"}


def manual_templates_for(app: Application) -> dict[str, str]:
    """Einzeln versendbare Vorlagen für diese Bewerbung (BFD-Hinweis nur in der Rubrik „bfd“)."""
    return {key: name for key, name in MANUAL_TEMPLATES.items() if _TEMPLATE_RUBRIC.get(key) in (None, app.rubric)}


def _check_manual_template(app: Application, template_key: str) -> None:
    if template_key not in manual_templates_for(app):
        raise bad_request("Diese Vorlage kann nicht einzeln versendet werden.", {"template_key": "unzulässig"})


def _incomplete_template(rendered: templates.Rendered) -> bool:
    """True, solange die Vorlage noch den Platzhaltertext für die Kontaktdaten der externen Stelle enthält."""
    return BFD_MARKER in rendered.body or BFD_MARKER in rendered.subject


def _manual_app(db: Session, principal: Principal, application_id: uuid.UUID) -> Application:
    app = lock_application(db, principal, "application.communication.send", application_id)
    if app.status in CLOSED_STATUSES:
        raise conflict("Das Verfahren ist beendet. Es werden keine Nachrichten mehr versendet.")
    if not app.email:
        raise bad_request("Für diese Bewerbung ist keine E-Mail-Adresse hinterlegt.", {"email": "fehlt"})
    return app


def manual_message_preview(db: Session, principal: Principal, application_id: uuid.UUID, template_key: str) -> Preview:
    if template_key not in MANUAL_TEMPLATES:
        raise bad_request("Diese Vorlage kann nicht einzeln versendet werden.", {"template_key": "unzulässig"})
    if not can_application(db, principal, "application.communication.send", application_id):
        raise not_found()
    app = db.get(Application, application_id)
    assert app is not None
    _check_manual_template(app, template_key)
    rendered = _render(db, app, template_key, {})
    warnings = []
    if _incomplete_template(rendered):
        warnings.append(
            "Die Vorlage ist noch nicht vervollständigt: Bitte die Kontaktdaten der externen Stelle in "
            "sys → E-Mail-Vorlagen eintragen oder hier im Text ersetzen. So wird die Nachricht nicht versendet."
        )
    return Preview(template_key, app.email, rendered.subject, rendered.body, warnings)


def send_manual_message(
    db: Session,
    principal: Principal,
    application_id: uuid.UUID,
    template_key: str,
    message: MessageOverride | None,
    expected_version: int,
) -> uuid.UUID:
    """Einzelne Nachricht ohne Statuswechsel (z. B. Zwischenbescheid), vor dem Versand bearbeitbar."""
    if template_key not in MANUAL_TEMPLATES:
        raise bad_request("Diese Vorlage kann nicht einzeln versendet werden.", {"template_key": "unzulässig"})
    app = _manual_app(db, principal, application_id)
    _check_manual_template(app, template_key)
    check_version(db, app, expected_version)
    rendered = _apply_override(_render(db, app, template_key, {}), message)
    if _incomplete_template(rendered):
        raise bad_request(
            "Die Nachricht enthält noch den Platzhalter für die Kontaktdaten der externen Stelle. "
            "Bitte vor dem Versand ersetzen.",
            {"message.body": "Platzhalter nicht ersetzt"},
        )
    assert app.email is not None
    count = db.execute(
        select(func.count())
        .select_from(EmailMessage)
        .where(EmailMessage.application_id == app.id, EmailMessage.template_key == template_key)
    ).scalar_one()
    msg_id = outbox.enqueue(
        db,
        idempotency_key=f"manuell:{app.id}:{template_key}:{count + 1}",
        to_address=app.email,
        rendered=rendered,
        audience="extern",
        application_id=app.id,
        created_by_user_id=principal.user.id,
    )
    if msg_id is None:
        raise conflict("Die Nachricht wurde soeben bereits angelegt.")
    audit.record(
        db,
        "email.manual_queued",
        principal.actor,
        object_type="application",
        object_id=app.id,
        details={"template": template_key, "edited": message is not None},
    )
    return msg_id


def resend_message(db: Session, principal: Principal, application_id: uuid.UUID, message_id: uuid.UUID) -> uuid.UUID:
    """Bereits übergebene Nachricht erneut senden: neue Kopie mit eigenem Versandauftrag, Status bleibt."""
    app = lock_application(db, principal, "application.communication.send", application_id)
    msg = db.execute(
        select(EmailMessage).where(
            EmailMessage.id == message_id, EmailMessage.application_id == app.id, EmailMessage.audience == "extern"
        )
    ).scalar_one_or_none()
    if msg is None:
        raise not_found()
    if msg.status != "an_smtp_uebergeben":
        raise conflict("Nur bereits versendete Nachrichten können erneut gesendet werden.")
    if not app.email:
        raise bad_request("Für diese Bewerbung ist keine E-Mail-Adresse hinterlegt.", {"email": "fehlt"})
    count = db.execute(
        select(func.count()).select_from(EmailMessage).where(EmailMessage.idempotency_key.like(f"erneut:{msg.id}:%"))
    ).scalar_one()
    new_id = outbox.enqueue(
        db,
        idempotency_key=f"erneut:{msg.id}:{count + 1}",
        to_address=app.email,
        rendered=templates.Rendered(msg.subject, msg.body_text, msg.template_key or "", msg.template_version or 0),
        audience="extern",
        application_id=app.id,
        created_by_user_id=principal.user.id,
        ics_content=msg.ics_content,
    )
    if new_id is None:
        raise conflict("Die Nachricht wurde soeben bereits erneut angelegt.")
    audit.record(
        db,
        "email.resent",
        principal.actor,
        object_type="email_message",
        object_id=msg.id,
        details={"copy": str(new_id)},
    )
    return new_id


notify_hr = _notify_hr  # öffentlich für die Beteiligung (Phase 5)
