"""Benutzerverwaltung (AUTH-02, §5.5)."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.authn.deps import require_system
from app.authz.permissions import admin_permissions
from app.authz.principal import Principal
from app.db.session import get_db
from app.models import Deputy, OrgUnit, OrgUnitMember, User, UserRoleAssignment
from app.schemas.admin import (
    DeputyIn,
    DeputyOut,
    MembershipOut,
    PasswordReset,
    RoleAssign,
    RoleAssignmentOut,
    UserCreate,
    UserDetail,
    UserListItem,
    UserUpdate,
)
from app.schemas.common import Message
from app.services import users as svc

router = APIRouter(prefix="/admin/users", tags=["Administration: Benutzer"])
_users = require_system("system.users.manage")
_roles = require_system("system.roles.manage")


def _assignment_out(a: UserRoleAssignment) -> RoleAssignmentOut:
    return RoleAssignmentOut(
        id=a.id,
        role_id=a.role_id,
        role_name=a.role.name,
        role_key=a.role.key,
        scope_type=a.scope_type,
        scope_org_unit_id=a.scope_org_unit_id,
        reason=a.reason,
        granted_by=a.granted_by,
        granted_at=a.granted_at,
        valid_until=a.valid_until,
        revoked_at=a.revoked_at,
        admin_rights_ineffective=a.user.account_type != "local" and bool(admin_permissions(a.role.permission_keys)),
    )


def _detail(db: Session, user: User) -> UserDetail:
    assignments = (
        db.execute(
            select(UserRoleAssignment)
            .where(UserRoleAssignment.user_id == user.id)
            .order_by(UserRoleAssignment.granted_at.desc())
        )
        .scalars()
        .all()
    )
    deputies = db.execute(
        select(Deputy, User)
        .join(User, User.id == Deputy.deputy_user_id)
        .where(Deputy.user_id == user.id)
        .order_by(Deputy.valid_from)
    ).all()
    memberships = db.execute(
        select(OrgUnitMember, OrgUnit)
        .join(OrgUnit, OrgUnit.id == OrgUnitMember.org_unit_id)
        .where(OrgUnitMember.user_id == user.id)
    ).all()
    detail = UserDetail.model_validate(user)
    detail.role_names = sorted({a.role.name for a in assignments if a.revoked_at is None})
    detail.assignments = [_assignment_out(a) for a in assignments]
    detail.deputies = [
        DeputyOut(
            id=d.id,
            user_id=d.user_id,
            deputy_user_id=d.deputy_user_id,
            deputy_name=u.display_name,
            valid_from=d.valid_from,
            valid_to=d.valid_to,
        )
        for d, u in deputies
    ]
    detail.memberships = [
        MembershipOut(id=m.id, org_unit_id=o.id, org_unit_name=o.name, function=m.function) for m, o in memberships
    ]
    return detail


@router.get("", response_model=list[UserListItem])
def list_users(
    q: str | None = Query(default=None, max_length=100),
    active: bool | None = None,
    _: Principal = Depends(_users),
    db: Session = Depends(get_db),
) -> list[UserListItem]:
    stmt = select(User).order_by(User.last_name, User.first_name, User.username)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(
                User.username.ilike(like),
                User.first_name.ilike(like),
                User.last_name.ilike(like),
                User.email.ilike(like),
            )
        )
    if active is not None:
        stmt = stmt.where(User.is_active.is_(active))
    result = []
    users = db.execute(stmt.limit(500)).scalars().all()
    roles = db.execute(
        select(UserRoleAssignment).where(
            UserRoleAssignment.revoked_at.is_(None), UserRoleAssignment.user_id.in_([u.id for u in users])
        )
    )
    by_user: dict[uuid.UUID, set[str]] = {}
    for a in roles.scalars():
        by_user.setdefault(a.user_id, set()).add(a.role.name)
    for u in users:
        item = UserListItem.model_validate(u)
        item.role_names = sorted(by_user.get(u.id, set()))
        result.append(item)
    return result


@router.post("", response_model=UserDetail, status_code=201)
def create_user(body: UserCreate, actor: Principal = Depends(_users), db: Session = Depends(get_db)) -> UserDetail:
    user = svc.create_local_user(
        db,
        actor,
        username=body.username,
        first_name=body.first_name,
        last_name=body.last_name,
        email=body.email,
        password=body.password,
    )
    return _detail(db, user)


@router.get("/{user_id}", response_model=UserDetail)
def get_user(user_id: uuid.UUID, _: Principal = Depends(_users), db: Session = Depends(get_db)) -> UserDetail:
    return _detail(db, svc.get_user(db, user_id))


@router.patch("/{user_id}", response_model=UserDetail)
def update_user(
    user_id: uuid.UUID, body: UserUpdate, actor: Principal = Depends(_users), db: Session = Depends(get_db)
) -> UserDetail:
    user = svc.get_user(db, user_id)
    svc.update_user(
        db,
        actor,
        user,
        body.version,
        first_name=body.first_name,
        last_name=body.last_name,
        email=body.email,
        email_set="email" in body.model_fields_set,
        is_active=body.is_active,
    )
    return _detail(db, user)


@router.post("/{user_id}/password-reset", response_model=Message)
def reset_password(
    user_id: uuid.UUID, body: PasswordReset, actor: Principal = Depends(_users), db: Session = Depends(get_db)
) -> Message:
    svc.reset_password(db, actor, svc.get_user(db, user_id), body.password)
    return Message(message="Das Passwort wurde zurückgesetzt. Es muss bei der nächsten Anmeldung geändert werden.")


@router.post("/{user_id}/mfa-reset", response_model=Message)
def reset_mfa(user_id: uuid.UUID, actor: Principal = Depends(_users), db: Session = Depends(get_db)) -> Message:
    svc.reset_mfa(db, actor, svc.get_user(db, user_id))
    return Message(message="Die Zwei-Faktor-Anmeldung wurde zurückgesetzt.")


@router.post("/{user_id}/roles", response_model=UserDetail, status_code=201)
def assign_role(
    user_id: uuid.UUID, body: RoleAssign, actor: Principal = Depends(_roles), db: Session = Depends(get_db)
) -> UserDetail:
    user = svc.get_user(db, user_id)
    svc.assign_role(
        db,
        actor,
        user,
        role_id=body.role_id,
        scope_type=body.scope_type,
        org_unit_id=body.org_unit_id,
        valid_until=body.valid_until,
        reason=body.reason,
    )
    return _detail(db, user)


@router.delete("/{user_id}/roles/{assignment_id}", response_model=UserDetail)
def revoke_role(
    user_id: uuid.UUID, assignment_id: uuid.UUID, actor: Principal = Depends(_roles), db: Session = Depends(get_db)
) -> UserDetail:
    user = svc.get_user(db, user_id)
    svc.revoke_role(db, actor, user, assignment_id)
    return _detail(db, user)


@router.post("/{user_id}/deputies", response_model=UserDetail, status_code=201)
def add_deputy(
    user_id: uuid.UUID, body: DeputyIn, actor: Principal = Depends(_users), db: Session = Depends(get_db)
) -> UserDetail:
    user = svc.get_user(db, user_id)
    svc.add_deputy(db, actor, user, body.deputy_user_id, body.valid_from, body.valid_to)
    return _detail(db, user)


@router.delete("/{user_id}/deputies/{deputy_id}", response_model=UserDetail)
def remove_deputy(
    user_id: uuid.UUID, deputy_id: uuid.UUID, actor: Principal = Depends(_users), db: Session = Depends(get_db)
) -> UserDetail:
    user = svc.get_user(db, user_id)
    svc.remove_deputy(db, actor, user, deputy_id)
    return _detail(db, user)
