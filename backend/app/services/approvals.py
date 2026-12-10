"""Beteiligungs- und Freigabeprozesse (BET-01).

Regeln legen fest, welche Rolle (z. B. Betriebsrat, Schwerbehindertenvertretung, Geschäftsführung) vor der
Zusage (T21) zu beteiligen ist. Beim Beginn der Entscheidungsfindung (T19) entstehen die Anfragen. Personen der
beteiligten Rolle erhalten mit dem Geltungsbereich „Beteiligung“ Zugriff nur, solange die Anfrage offen ist.
Erforderliche Freigaben müssen vor T21 erteilt sein.
"""

import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, forbidden
from app.core.time import utcnow
from app.models import (
    Application,
    ApprovalRequest,
    ApprovalRule,
    OrgUnit,
    Role,
    User,
    UserRoleAssignment,
)
from app.services import audit, outbox, templates
from app.services.settings import get_system_settings
from app.services.tasks import create_task, notify

DECIDE = "approval.decide"


def requests_of(db: Session, application_id: uuid.UUID) -> list[ApprovalRequest]:
    return list(
        db.execute(
            select(ApprovalRequest)
            .where(ApprovalRequest.application_id == application_id)
            .order_by(ApprovalRequest.requested_at)
        ).scalars()
    )


def _matching_rules(db: Session, app: Application, transition: str) -> list[ApprovalRule]:
    unit = db.get(OrgUnit, app.owning_org_unit_id)
    assert unit is not None
    ancestors = [uuid.UUID(p) for p in unit.path.strip("/").split("/") if p]
    return list(
        db.execute(
            select(ApprovalRule)
            .where(
                ApprovalRule.active.is_(True),
                ApprovalRule.trigger_transition == transition,
                or_(ApprovalRule.org_unit_id.is_(None), ApprovalRule.org_unit_id.in_(ancestors)),
            )
            .order_by(ApprovalRule.name)
        ).scalars()
    )


def approvers(db: Session, role_id: uuid.UUID) -> list[User]:
    """Aktive Personen mit der Rolle (beliebiger Geltungsbereich) und dem Recht, Freigaben zu entscheiden."""
    role = db.get(Role, role_id)
    if role is None or DECIDE not in role.permission_keys:
        return []
    return list(
        db.execute(
            select(User)
            .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
            .where(
                User.is_active.is_(True),
                UserRoleAssignment.role_id == role_id,
                UserRoleAssignment.revoked_at.is_(None),
            )
            .distinct()
            .order_by(User.id)
        ).scalars()
    )


def create_requests(db: Session, app: Application, actor: audit.Actor) -> list[ApprovalRequest]:
    """Beim Beginn der Entscheidungsfindung (T19): Anfragen für alle passenden Regeln zu T21 anlegen."""
    existing = {r.rule_id for r in requests_of(db, app.id) if r.status in ("offen", "erteilt")}
    created = []
    settings = get_system_settings(db)
    for rule in _matching_rules(db, app, "T21"):
        if rule.id in existing:
            continue
        req = ApprovalRequest(
            application_id=app.id,
            rule_id=rule.id,
            rule_name=rule.name,
            approver_role_id=rule.approver_role_id,
            required=rule.required,
            transition_key="T21",
            requested_by=actor.user_id,
        )
        db.add(req)
        db.flush()
        people = approvers(db, rule.approver_role_id)
        for person in people:
            create_task(
                db,
                type="beteiligung",
                source_type="approval_request",
                source_id=f"{req.id}:{person.id}",
                application_id=app.id,
                assignee_user_id=person.id,
                title=f"{rule.name}: {app.number}",
            )
            if person.email:
                from app.workflow.engine import base_values

                values = base_values(db, app) | {
                    "freigabe": rule.name,
                    "link": f"{settings.app_base_url}/app/bewerbungen/{app.id}" if settings.app_base_url else None,
                }
                try:
                    rendered = templates.render(db, "beteiligung_anfrage", values)
                except templates.TemplateError:
                    continue  # ohne öffentliche Adresse nur Aufgabe und Benachrichtigung
                outbox.enqueue(
                    db,
                    idempotency_key=f"beteiligung:{req.id}:{person.id}",
                    to_address=person.email,
                    rendered=rendered,
                    audience="intern",
                    application_id=app.id,
                    recipient_user_id=person.id,
                )
        notify(
            db,
            [p.id for p in people],
            type="beteiligung",
            text=f"{rule.name} zu {app.number} erbeten",
            dedup_key=f"approval:{req.id}",
            application_id=app.id,
        )
        audit.record(
            db,
            "approval.requested",
            actor,
            object_type="application",
            object_id=app.id,
            details={"request_id": str(req.id), "rule": rule.name, "required": rule.required},
        )
        created.append(req)
    return created


def missing_for(db: Session, application_id: uuid.UUID, transition: str) -> list[ApprovalRequest]:
    """Erforderliche Freigaben, die vor dem Übergang noch nicht erteilt sind."""
    return [
        r
        for r in requests_of(db, application_id)
        if r.transition_key == transition and r.required and r.status not in ("erteilt", "zurueckgezogen")
    ]


def can_decide(principal: Principal, req: ApprovalRequest) -> bool:
    return req.status == "offen" and any(g.role_id == req.approver_role_id for g in principal.grants_for(DECIDE))


def decide(
    db: Session, principal: Principal, req: ApprovalRequest, decision: str, comment: str | None
) -> ApprovalRequest:
    if not can_decide(principal, req):
        if req.status != "offen":
            raise conflict("Über diese Anfrage wurde bereits entschieden.")
        raise forbidden("Sie gehören nicht zur beteiligten Rolle.")
    if decision not in ("erteilt", "verweigert"):
        raise bad_request("Ungültige Entscheidung.", {"decision": "Ungültig"})
    comment = (comment or "").strip() or None
    if decision == "verweigert" and not comment:
        raise bad_request("Bitte begründen Sie die Verweigerung.", {"comment": "Pflichtfeld"})
    req.status = decision
    req.decided_by = principal.user.id
    req.decided_at = utcnow()
    req.comment = comment
    from app.workflow.engine import complete_tasks_by_source

    complete_tasks_by_source(db, "approval_request", f"{req.id}:", principal.user.id)
    app = db.get(Application, req.application_id)
    assert app is not None
    from app.workflow.engine import notify_hr

    notify_hr(
        db,
        app,
        "beteiligung",
        f"{req.rule_name} zu {app.number}: {'erteilt' if decision == 'erteilt' else 'verweigert'}",
        f"approval-decided:{req.id}",
    )
    audit.record(
        db,
        f"approval.{decision}",
        principal.actor,
        object_type="application",
        object_id=req.application_id,
        details={"request_id": str(req.id), "rule": req.rule_name},
    )
    return req


def withdraw_open(db: Session, application_id: uuid.UUID, actor: audit.Actor) -> None:
    """Offene Anfragen enden mit dem Verfahren (Abschluss) – der Zugriff der Beteiligten endet damit ebenfalls."""
    from app.workflow.engine import complete_tasks_by_source

    for req in requests_of(db, application_id):
        if req.status == "offen":
            req.status = "zurueckgezogen"
            req.decided_at = utcnow()
            complete_tasks_by_source(db, "approval_request", f"{req.id}:", actor.user_id, cancel=True)
