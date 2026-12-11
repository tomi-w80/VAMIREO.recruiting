"""Effektive Rechte einer angemeldeten Person – wird bei jeder Anfrage neu aus der Datenbank geladen."""

import uuid
from dataclasses import dataclass, field, replace

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.authz.permissions import SYSTEM_PERMISSIONS, admin_permissions
from app.core.time import berlin_today
from app.models import Deputy, OrgUnit, OrgUnitMember, User, UserRoleAssignment, UserSession
from app.services.audit import Actor


@dataclass(frozen=True)
class Grant:
    assignment_id: uuid.UUID
    role_id: uuid.UUID
    role_key: str
    role_name: str
    permissions: frozenset[str]
    scope_type: str
    org_unit_id: uuid.UUID | None
    org_unit_path: str | None


@dataclass
class Principal:
    user: User
    session: UserSession | None
    grants: list[Grant]
    member_unit_ids: frozenset[uuid.UUID]
    deputized_user_ids: frozenset[uuid.UUID]
    deputized_member_unit_ids: frozenset[uuid.UUID]
    ip: str | None = None
    _perm_cache: frozenset[str] | None = field(default=None, repr=False)

    @property
    def actor(self) -> Actor:
        return Actor(self.user.id, self.ip)

    @property
    def active_session(self) -> UserSession:
        """Sitzung der Anfrage; Endpunkte mit Sitzungsbezug werden nur mit Sitzung aufgerufen."""
        if self.session is None:
            raise RuntimeError("Anfrage ohne Sitzung")
        return self.session

    @property
    def permissions(self) -> frozenset[str]:
        if self._perm_cache is None:
            self._perm_cache = frozenset(p for g in self.grants for p in g.permissions)
        return self._perm_cache

    def has_system(self, permission: str) -> bool:
        """Systemrechte gelten unabhängig vom Geltungsbereich der Rollenzuweisung."""
        assert permission in SYSTEM_PERMISSIONS, f"{permission} ist kein Systemrecht"
        return permission in self.permissions

    def holds(self, permission: str) -> bool:
        """Hält die Person das Recht in irgendeinem Geltungsbereich? (Objektprüfung folgt separat.)"""
        return permission in self.permissions

    def grants_for(self, permission: str) -> list[Grant]:
        return [g for g in self.grants if permission in g.permissions]


def load_grants(db: Session, user_id: uuid.UUID) -> list[Grant]:
    today = berlin_today()
    rows = db.execute(
        select(UserRoleAssignment, OrgUnit.path)
        .outerjoin(OrgUnit, OrgUnit.id == UserRoleAssignment.scope_org_unit_id)
        .where(
            UserRoleAssignment.user_id == user_id,
            UserRoleAssignment.revoked_at.is_(None),
            or_(UserRoleAssignment.valid_until.is_(None), UserRoleAssignment.valid_until >= today),
        )
    ).all()
    return [
        Grant(
            a.id,
            a.role_id,
            a.role.key,
            a.role.name,
            frozenset(a.role.permission_keys),
            a.scope_type,
            a.scope_org_unit_id,
            path,
        )
        for a, path in rows
    ]


def load_principal(db: Session, user: User, session: UserSession | None = None, ip: str | None = None) -> Principal:
    if not user.is_active:
        grants: list[Grant] = []
    else:
        grants = load_grants(db, user.id)
    if user.account_type != "local":
        # Administrationsrechte wirken nur bei lokalen Konten (TA-P01); alte Zuweisungen bleiben sichtbar,
        # verleihen aber keine Rechte.
        grants = [replace(g, permissions=frozenset(g.permissions - admin_permissions(g.permissions))) for g in grants]
    today = berlin_today()
    members = frozenset(db.execute(select(OrgUnitMember.org_unit_id).where(OrgUnitMember.user_id == user.id)).scalars())
    deputized = frozenset(
        db.execute(
            select(Deputy.user_id).where(
                Deputy.deputy_user_id == user.id, Deputy.valid_from <= today, Deputy.valid_to >= today
            )
        ).scalars()
    )
    dep_units = (
        frozenset(db.execute(select(OrgUnitMember.org_unit_id).where(OrgUnitMember.user_id.in_(deputized))).scalars())
        if deputized
        else frozenset()
    )
    return Principal(user, session, grants, members, deputized, dep_units, ip)
