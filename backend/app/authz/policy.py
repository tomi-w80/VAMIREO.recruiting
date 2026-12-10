"""Objektbezogene Berechtigungsprüfung (AUTH-02, SI-01).

Jede Abfrage fachlicher Objekte wird mit der passenden Bedingung gefiltert. Ein Objekt außerhalb des
Geltungsbereichs ist für die anfragende Person nicht existent (404 statt 403, AT-10).
"""

import uuid

from sqlalchemy import ColumnElement, exists, false, or_, select, true
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.core.errors import not_found
from app.models import Application, ApprovalRequest, Assignment, JobPosting, OrgUnit

_INACTIVE_ASSIGNMENT_STATES = ("entzogen", "beendet")


def _org_subtree(path: str):  # noqa: ANN202
    return select(OrgUnit.id).where(OrgUnit.path.startswith(path, autoescape=True))


def application_condition(principal: Principal, permission: str) -> ColumnElement[bool]:
    conditions: list[ColumnElement[bool]] = []
    assigned = False
    participation_roles: set[uuid.UUID] = set()
    for grant in principal.grants_for(permission):
        if grant.scope_type == "global":
            return true()
        if grant.scope_type == "org_unit" and grant.org_unit_path:
            conditions.append(Application.owning_org_unit_id.in_(_org_subtree(grant.org_unit_path)))
        elif grant.scope_type == "assigned":
            assigned = True
        elif grant.scope_type == "participation":
            participation_roles.add(grant.role_id)
    if participation_roles:
        # Beteiligung (BET-01): nur solange eine offene Anfrage an eine Rolle der Person besteht.
        conditions.append(
            exists(
                select(ApprovalRequest.id).where(
                    ApprovalRequest.application_id == Application.id,
                    ApprovalRequest.status == "offen",
                    ApprovalRequest.approver_role_id.in_(participation_roles),
                )
            )
        )
    if assigned:
        users = {principal.user.id, *principal.deputized_user_ids}
        units = principal.member_unit_ids | principal.deputized_member_unit_ids
        target: ColumnElement[bool] = Assignment.user_id.in_(users)
        if units:
            target = or_(target, Assignment.org_unit_id.in_(units))
        conditions.append(
            exists(
                select(Assignment.id).where(
                    Assignment.application_id == Application.id,
                    Assignment.revoked_at.is_(None),
                    Assignment.state.notin_(_INACTIVE_ASSIGNMENT_STATES),
                    target,
                )
            )
        )
    return or_(*conditions) if conditions else false()


def get_application(db: Session, principal: Principal, permission: str, application_id: uuid.UUID) -> Application:
    app = db.execute(
        select(Application).where(Application.id == application_id, application_condition(principal, permission))
    ).scalar_one_or_none()
    if app is None:
        raise not_found()
    return app


def can_application(db: Session, principal: Principal, permission: str, application_id: uuid.UUID) -> bool:
    return (
        db.execute(
            select(Application.id).where(Application.id == application_id, application_condition(principal, permission))
        ).first()
        is not None
    )


def job_condition(principal: Principal, permission: str) -> ColumnElement[bool]:
    """Stellen gehören zum zuständigen Fachbereich (inklusive übergeordneter Einheiten, ROLLEN_RECHTE §3).

    Bei zuweisungsbezogenem Geltungsbereich sieht die Person die Stellen ihrer eigenen Einheiten.
    """
    conditions: list[ColumnElement[bool]] = []
    for grant in principal.grants_for(permission):
        if grant.scope_type == "global":
            return true()
        if grant.scope_type == "org_unit" and grant.org_unit_path:
            conditions.append(JobPosting.responsible_department_id.in_(_org_subtree(grant.org_unit_path)))
        elif grant.scope_type == "assigned":
            units = principal.member_unit_ids | principal.deputized_member_unit_ids
            if units:
                conditions.append(JobPosting.responsible_department_id.in_(units))
    return or_(*conditions) if conditions else false()


def get_job(db: Session, principal: Principal, permission: str, job_id: uuid.UUID) -> JobPosting:
    job = db.execute(
        select(JobPosting).where(JobPosting.id == job_id, job_condition(principal, permission))
    ).scalar_one_or_none()
    if job is None:
        raise not_found()
    return job


def covers_unit(principal: Principal, permission: str, unit: OrgUnit) -> bool:
    """Hält die Person das Recht global oder für die Einheit bzw. eine übergeordnete Einheit?"""
    for grant in principal.grants_for(permission):
        if grant.scope_type == "global":
            return True
        if grant.scope_type == "org_unit" and grant.org_unit_path and unit.path.startswith(grant.org_unit_path):
            return True
    return False
