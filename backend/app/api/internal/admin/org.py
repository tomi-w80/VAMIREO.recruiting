"""Organisationsstruktur (ORG-01)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authn.deps import require_system
from app.authz.principal import Principal
from app.db.session import get_db
from app.models import OrgUnit, OrgUnitMember, User
from app.schemas.admin import CONTACT_FIELDS, OrgMemberIn, OrgMemberOut, OrgUnitCreate, OrgUnitOut, OrgUnitUpdate
from app.services import org as svc

router = APIRouter(prefix="/admin/org-units", tags=["Administration: Organisation"])
_org = require_system("system.org.manage")


def _out_all(db: Session) -> list[OrgUnitOut]:
    units = db.execute(select(OrgUnit).order_by(OrgUnit.path)).scalars().all()
    members = db.execute(select(OrgUnitMember, User).join(User, User.id == OrgUnitMember.user_id)).all()
    missing = set(svc.departments_without_responsible(db))
    by_unit: dict[uuid.UUID, list[OrgMemberOut]] = {}
    for m, u in members:
        by_unit.setdefault(m.org_unit_id, []).append(
            OrgMemberOut(id=m.id, user_id=u.id, user_name=u.display_name, function=m.function, note=m.note)
        )
    result = []
    for unit in units:
        out = OrgUnitOut.model_validate(unit)
        out.members = sorted(by_unit.get(unit.id, []), key=lambda x: (x.function, x.user_name))
        out.missing_responsible = unit.id in missing
        result.append(out)
    return result


def _one(db: Session, unit_id: uuid.UUID) -> OrgUnitOut:
    return next(u for u in _out_all(db) if u.id == unit_id)


@router.get("", response_model=list[OrgUnitOut])
def list_units(_: Principal = Depends(_org), db: Session = Depends(get_db)) -> list[OrgUnitOut]:
    return _out_all(db)


@router.post("", response_model=OrgUnitOut, status_code=201)
def create_unit(body: OrgUnitCreate, actor: Principal = Depends(_org), db: Session = Depends(get_db)) -> OrgUnitOut:
    unit = svc.create_unit(
        db,
        actor,
        type_=body.type,
        name=body.name,
        code=body.code,
        parent_id=body.parent_id,
        escalation_target_user_id=body.escalation_target_user_id,
        contact={k: getattr(body, k) for k in CONTACT_FIELDS},
    )
    return _one(db, unit.id)


@router.patch("/{unit_id}", response_model=OrgUnitOut)
def update_unit(
    unit_id: uuid.UUID, body: OrgUnitUpdate, actor: Principal = Depends(_org), db: Session = Depends(get_db)
) -> OrgUnitOut:
    fields = body.model_fields_set
    svc.update_unit(
        db,
        actor,
        svc.get_unit(db, unit_id),
        body.version,
        name=body.name,
        code=body.code,
        code_set="code" in fields,
        type_=body.type,
        active=body.active,
        parent_id=body.parent_id,
        parent_set="parent_id" in fields,
        escalation_target_user_id=body.escalation_target_user_id,
        escalation_set="escalation_target_user_id" in fields,
        contact={k: getattr(body, k) for k in CONTACT_FIELDS if k in fields},
    )
    return _one(db, unit_id)


@router.post("/{unit_id}/members", response_model=OrgUnitOut, status_code=201)
def add_member(
    unit_id: uuid.UUID, body: OrgMemberIn, actor: Principal = Depends(_org), db: Session = Depends(get_db)
) -> OrgUnitOut:
    svc.add_member(db, actor, svc.get_unit(db, unit_id), body.user_id, body.function, body.note)
    return _one(db, unit_id)


@router.delete("/{unit_id}/members/{member_id}", response_model=OrgUnitOut)
def remove_member(
    unit_id: uuid.UUID, member_id: uuid.UUID, actor: Principal = Depends(_org), db: Session = Depends(get_db)
) -> OrgUnitOut:
    svc.remove_member(db, actor, svc.get_unit(db, unit_id), member_id)
    return _one(db, unit_id)
