"""Organisationsstruktur (ORG-01)."""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, not_found
from app.models import OrgUnit, OrgUnitMember, User
from app.services import audit
from app.services.settings import get_system_settings


def get_unit(db: Session, unit_id: uuid.UUID) -> OrgUnit:
    unit = db.get(OrgUnit, unit_id)
    if unit is None:
        raise not_found("Organisationseinheit nicht gefunden.")
    return unit


def _check_code(db: Session, code: str | None, exclude: uuid.UUID | None = None) -> None:
    if code and db.execute(select(OrgUnit.id).where(OrgUnit.code == code, OrgUnit.id != exclude)).first():
        raise bad_request("Dieses Kürzel ist bereits vergeben.", {"code": "Bereits vergeben"})


def create_unit(
    db: Session,
    actor: Principal,
    *,
    type_: str,
    name: str,
    code: str | None,
    parent_id: uuid.UUID | None,
    escalation_target_user_id: uuid.UUID | None,
    contact: dict[str, str | None] | None = None,
) -> OrgUnit:
    _check_code(db, code)
    parent = get_unit(db, parent_id) if parent_id else None
    unit = OrgUnit(
        type=type_,
        name=name.strip(),
        code=code or None,
        parent_id=parent.id if parent else None,
        path="",
        escalation_target_user_id=escalation_target_user_id,
        active=True,
        **{k: (str(v) if v is not None else None) for k, v in (contact or {}).items()},
    )
    db.add(unit)
    db.flush()
    unit.path = f"{parent.path if parent else '/'}{unit.id}/"
    audit.record(
        db,
        "org_unit.created",
        actor.actor,
        object_type="org_unit",
        object_id=unit.id,
        details={"type": type_, "parent_id": str(parent_id) if parent_id else None},
    )
    db.commit()
    return unit


def update_unit(
    db: Session,
    actor: Principal,
    unit: OrgUnit,
    expected_version: int,
    *,
    name: str | None,
    code: str | None,
    code_set: bool,
    type_: str | None,
    active: bool | None,
    parent_id: uuid.UUID | None,
    parent_set: bool,
    escalation_target_user_id: uuid.UUID | None,
    escalation_set: bool,
    contact: dict[str, str | None] | None = None,
) -> OrgUnit:
    if unit.version != expected_version:
        raise conflict(extra={"current_version": unit.version})
    changed: list[str] = []
    if name is not None and name.strip() != unit.name:
        unit.name = name.strip()
        changed.append("name")
    if code_set and code != unit.code:
        _check_code(db, code, unit.id)
        unit.code = code or None
        changed.append("code")
    if type_ is not None and type_ != unit.type:
        unit.type = type_
        changed.append("type")
    if active is not None and active != unit.active:
        unit.active = active
        changed.append("active")
    if escalation_set and escalation_target_user_id != unit.escalation_target_user_id:
        if escalation_target_user_id and db.get(User, escalation_target_user_id) is None:
            raise bad_request("Person für die Eskalation nicht gefunden.")
        unit.escalation_target_user_id = escalation_target_user_id
        changed.append("escalation_target")
    for key, value in (contact or {}).items():
        new_value = str(value) if value is not None else None
        if getattr(unit, key) != new_value:
            setattr(unit, key, new_value)
            changed.append(key)
    if parent_set and parent_id != unit.parent_id:
        new_parent = get_unit(db, parent_id) if parent_id else None
        if new_parent and new_parent.path.startswith(unit.path):
            raise bad_request(
                "Eine Einheit kann nicht unter sich selbst oder einer Untereinheit eingeordnet werden.",
                {"parent_id": "Zyklus"},
            )
        old_path = unit.path
        new_path = f"{new_parent.path if new_parent else '/'}{unit.id}/"
        db.execute(
            update(OrgUnit)
            .where(OrgUnit.path.startswith(old_path, autoescape=True))
            .values(path=func.concat(new_path, func.substr(OrgUnit.path, len(old_path) + 1)))
            .execution_options(synchronize_session=False)
        )
        db.refresh(unit)
        unit.parent_id = new_parent.id if new_parent else None
        changed.append("parent")
    if changed:
        audit.record(
            db, "org_unit.updated", actor.actor, object_type="org_unit", object_id=unit.id, details={"changed": changed}
        )
    db.commit()
    return unit


def add_member(
    db: Session, actor: Principal, unit: OrgUnit, user_id: uuid.UUID, function: str, note: str | None
) -> OrgUnitMember:
    if db.get(User, user_id) is None:
        raise bad_request("Benutzer nicht gefunden.", {"user_id": "Unbekannt"})
    exists = db.execute(
        select(OrgUnitMember.id).where(
            OrgUnitMember.org_unit_id == unit.id, OrgUnitMember.user_id == user_id, OrgUnitMember.function == function
        )
    ).first()
    if exists:
        raise bad_request("Diese Zuordnung besteht bereits.")
    member = OrgUnitMember(org_unit_id=unit.id, user_id=user_id, function=function, note=note)
    db.add(member)
    db.flush()
    audit.record(
        db,
        "org_unit.member.added",
        actor.actor,
        object_type="org_unit",
        object_id=unit.id,
        details={"user_id": str(user_id), "function": function},
    )
    db.commit()
    return member


def remove_member(db: Session, actor: Principal, unit: OrgUnit, member_id: uuid.UUID) -> None:
    member = db.get(OrgUnitMember, member_id)
    if member is None or member.org_unit_id != unit.id:
        raise not_found("Zuordnung nicht gefunden.")
    db.delete(member)
    audit.record(
        db,
        "org_unit.member.removed",
        actor.actor,
        object_type="org_unit",
        object_id=unit.id,
        details={"user_id": str(member.user_id), "function": member.function},
    )
    db.commit()


def departments_without_responsible(db: Session) -> list[uuid.UUID]:
    """Aktive Fachbereiche ohne zuständige oder verantwortliche Person (Hinweis in der Administration)."""
    covered = select(OrgUnitMember.org_unit_id).where(OrgUnitMember.function.in_(("zustaendig", "verantwortlich")))
    return list(
        db.execute(
            select(OrgUnit.id).where(
                OrgUnit.type == "fachbereich", OrgUnit.active.is_(True), OrgUnit.id.notin_(covered)
            )
        ).scalars()
    )


def portal_company(db: Session) -> OrgUnit | None:
    """Gesellschaft für den Kopf des Karriereportals: Einstellung, sonst die erste aktive Gesellschaft."""
    configured = get_system_settings(db).portal_company_id
    if configured is not None:
        unit = db.get(OrgUnit, configured)
        if unit is not None and unit.active:
            return unit
    return db.execute(
        select(OrgUnit).where(OrgUnit.type == "gesellschaft", OrgUnit.active.is_(True)).order_by(OrgUnit.name).limit(1)
    ).scalar_one_or_none()
