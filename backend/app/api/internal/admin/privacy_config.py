"""Konfiguration: Aufbewahrungsregeln (DS-01) und Beteiligungsregeln (BET-01)."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authn.deps import require_system
from app.authz.principal import Principal
from app.core.errors import conflict, not_found
from app.db.session import get_db
from app.models import ApprovalRequest, ApprovalRule, OrgUnit, RetentionRule, Role
from app.services import audit
from app.services.defaults import RETENTION_DEFAULTS

router = APIRouter(prefix="/admin", tags=["Administration: Datenschutz und Beteiligung"])
_retention = require_system("config.retention.manage")
_approvals = require_system("config.approvals.manage")

CLOSURE_LABELS = {
    "abgelehnt": "Nach Absage",
    "zurueckgezogen": "Nach Rückzug",
    "abgeschlossen": "Nach administrativem Abschluss",
    "eingestellt": "Nach Einstellung (ab Eintrittsdatum)",
    "pool": "Gültigkeit einer Pool-Einwilligung",
}


class RetentionRuleOut(BaseModel):
    closure_type: str
    label: str
    months: int
    description: str
    updated_at: datetime
    version: int


class RetentionRuleIn(BaseModel):
    months: int = Field(ge=1, le=120)
    description: str = Field(default="", max_length=500)
    expected_version: int


def _rule_out(r: RetentionRule) -> RetentionRuleOut:
    return RetentionRuleOut(
        closure_type=r.closure_type,
        label=CLOSURE_LABELS.get(r.closure_type, r.closure_type),
        months=r.months,
        description=r.description,
        updated_at=r.updated_at,
        version=r.version,
    )


@router.get("/retention-rules", response_model=list[RetentionRuleOut])
def list_retention_rules(_: Principal = Depends(_retention), db: Session = Depends(get_db)) -> list[RetentionRuleOut]:
    rules = {r.closure_type: r for r in db.execute(select(RetentionRule)).scalars()}
    order = [k for k, _, _ in RETENTION_DEFAULTS]
    return [_rule_out(rules[k]) for k in order if k in rules]


@router.put("/retention-rules/{closure_type}", response_model=RetentionRuleOut)
def update_retention_rule(
    closure_type: str, body: RetentionRuleIn, actor: Principal = Depends(_retention), db: Session = Depends(get_db)
) -> RetentionRuleOut:
    rule = db.get(RetentionRule, closure_type, with_for_update=True)
    if rule is None:
        raise not_found()
    if rule.version != body.expected_version:
        raise conflict("Die Regel wurde zwischenzeitlich geändert. Bitte laden Sie die Seite neu.")
    old = rule.months
    rule.months = body.months
    rule.description = body.description.strip()
    rule.updated_by = actor.user.id
    audit.record(
        db,
        "config.retention.updated",
        actor.actor,
        object_type="retention_rule",
        object_id=closure_type,
        details={"months_before": old, "months": body.months},
    )
    db.commit()
    return _rule_out(rule)


# --------------------------------------------------------------------------- Beteiligung


class RoleOption(BaseModel):
    id: uuid.UUID
    name: str


class UnitOption(BaseModel):
    id: uuid.UUID
    name: str
    type: str


class ApprovalRuleOut(BaseModel):
    id: uuid.UUID
    name: str
    trigger_transition: str
    approver_role_id: uuid.UUID
    approver_role_name: str
    org_unit_id: uuid.UUID | None
    org_unit_name: str | None
    required: bool
    active: bool
    description: str
    version: int
    open_requests: int


class ApprovalRulesOut(BaseModel):
    rules: list[ApprovalRuleOut]
    roles: list[RoleOption]
    units: list[UnitOption]


class ApprovalRuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    trigger_transition: Literal["T21"] = "T21"
    approver_role_id: uuid.UUID
    org_unit_id: uuid.UUID | None = None
    required: bool = True
    active: bool = True
    description: str = Field(default="", max_length=1000)
    expected_version: int | None = None


def _approval_rules(db: Session) -> ApprovalRulesOut:
    roles = list(db.execute(select(Role).order_by(Role.name)).scalars())
    role_names = {r.id: r.name for r in roles}
    units = list(db.execute(select(OrgUnit).where(OrgUnit.active.is_(True)).order_by(OrgUnit.path)).scalars())
    unit_names = {u.id: u.name for u in units}
    open_counts: dict[uuid.UUID, int] = {}
    for (rule_id,) in db.execute(select(ApprovalRequest.rule_id).where(ApprovalRequest.status == "offen")).all():
        if rule_id:
            open_counts[rule_id] = open_counts.get(rule_id, 0) + 1
    rules = db.execute(select(ApprovalRule).order_by(ApprovalRule.name)).scalars()
    return ApprovalRulesOut(
        rules=[
            ApprovalRuleOut(
                id=r.id,
                name=r.name,
                trigger_transition=r.trigger_transition,
                approver_role_id=r.approver_role_id,
                approver_role_name=role_names.get(r.approver_role_id, "–"),
                org_unit_id=r.org_unit_id,
                org_unit_name=unit_names.get(r.org_unit_id) if r.org_unit_id else None,
                required=r.required,
                active=r.active,
                description=r.description,
                version=r.version,
                open_requests=open_counts.get(r.id, 0),
            )
            for r in rules
        ],
        # Nur Rollen mit dem Recht, Freigaben zu entscheiden, sind als Beteiligte sinnvoll.
        roles=[RoleOption(id=r.id, name=r.name) for r in roles if "approval.decide" in r.permission_keys],
        units=[UnitOption(id=u.id, name=u.name, type=u.type) for u in units],
    )


def _validate(db: Session, body: ApprovalRuleIn) -> None:
    role = db.get(Role, body.approver_role_id)
    if role is None:
        raise not_found()
    if "approval.decide" not in role.permission_keys:
        raise conflict("Die gewählte Rolle hat nicht das Recht, Freigaben zu entscheiden.")
    if body.org_unit_id and db.get(OrgUnit, body.org_unit_id) is None:
        raise not_found()


@router.get("/approval-rules", response_model=ApprovalRulesOut)
def list_approval_rules(_: Principal = Depends(_approvals), db: Session = Depends(get_db)) -> ApprovalRulesOut:
    return _approval_rules(db)


@router.post("/approval-rules", response_model=ApprovalRulesOut, status_code=201)
def create_approval_rule(
    body: ApprovalRuleIn, actor: Principal = Depends(_approvals), db: Session = Depends(get_db)
) -> ApprovalRulesOut:
    _validate(db, body)
    rule = ApprovalRule(
        name=body.name.strip(),
        trigger_transition=body.trigger_transition,
        approver_role_id=body.approver_role_id,
        org_unit_id=body.org_unit_id,
        required=body.required,
        active=body.active,
        description=body.description.strip(),
        updated_by=actor.user.id,
    )
    db.add(rule)
    db.flush()
    audit.record(db, "config.approval_rule.created", actor.actor, object_type="approval_rule", object_id=rule.id)
    db.commit()
    return _approval_rules(db)


@router.put("/approval-rules/{rule_id}", response_model=ApprovalRulesOut)
def update_approval_rule(
    rule_id: uuid.UUID, body: ApprovalRuleIn, actor: Principal = Depends(_approvals), db: Session = Depends(get_db)
) -> ApprovalRulesOut:
    rule = db.get(ApprovalRule, rule_id, with_for_update=True)
    if rule is None:
        raise not_found()
    if body.expected_version is not None and rule.version != body.expected_version:
        raise conflict("Die Regel wurde zwischenzeitlich geändert. Bitte laden Sie die Seite neu.")
    _validate(db, body)
    rule.name = body.name.strip()
    rule.approver_role_id = body.approver_role_id
    rule.org_unit_id = body.org_unit_id
    rule.required = body.required
    rule.active = body.active
    rule.description = body.description.strip()
    rule.updated_by = actor.user.id
    audit.record(db, "config.approval_rule.updated", actor.actor, object_type="approval_rule", object_id=rule.id)
    db.commit()
    return _approval_rules(db)


@router.delete("/approval-rules/{rule_id}", response_model=ApprovalRulesOut)
def delete_approval_rule(
    rule_id: uuid.UUID, actor: Principal = Depends(_approvals), db: Session = Depends(get_db)
) -> ApprovalRulesOut:
    """Löschen nur ohne Anfragen; sonst deaktivieren (Nachvollziehbarkeit)."""
    rule = db.get(ApprovalRule, rule_id)
    if rule is None:
        raise not_found()
    used = db.execute(select(ApprovalRequest.id).where(ApprovalRequest.rule_id == rule.id)).first()
    if used is not None:
        raise conflict("Zu dieser Regel gibt es bereits Anfragen. Bitte deaktivieren Sie sie stattdessen.")
    db.delete(rule)
    audit.record(db, "config.approval_rule.deleted", actor.actor, object_type="approval_rule", object_id=rule_id)
    db.commit()
    return _approval_rules(db)
