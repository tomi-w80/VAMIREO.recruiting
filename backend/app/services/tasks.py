"""Aufgaben und In-App-Benachrichtigungen (DB-01, WF-01 Schritte 5 und 6).

Aufgaben ohne persönliche Zuständigkeit sind einer Organisationseinheit zugeordnet und für alle
sichtbar, die das passende Recht für die Bewerbung im Geltungsbereich halten.
"""

import uuid
from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.time import berlin_today
from app.models import (
    Notification,
    OrgUnit,
    Role,
    RolePermission,
    Task,
    User,
    UserRoleAssignment,
)

# Recht, das eine nicht persönlich zugewiesene Aufgabe sichtbar macht (Prüfung im Geltungsbereich der Bewerbung).
TASK_PERMISSION: dict[str, str] = {
    "eingang_pruefen": "application.transition",
    "versand_fehlgeschlagen": "application.communication.send",
    "dokument_pruefung_fehlgeschlagen": "application.documents.quarantine",
    "freigabe_einladung": "application.release",
    "freigabe_absage": "application.release",
    "widerspruch_klaeren": "application.transition",
    "unterlagen_ausstehend": "application.transition",
}
# Aufgaben eines Fachbereichs (Zuweisung an eine Organisationseinheit): sichtbar für deren Mitglieder
UNIT_MEMBER_TASKS = frozenset({"fachbereich_sichten"})
TASK_TITLES: dict[str, str] = {
    "eingang_pruefen": "Neue Bewerbung prüfen",
    "versand_fehlgeschlagen": "E-Mail konnte nicht zugestellt werden",
    "dokument_pruefung_fehlgeschlagen": "Virenprüfung eines Dokuments fehlgeschlagen",
}


def create_task(
    db: Session,
    *,
    type: str,
    source_type: str,
    source_id: str,
    application_id: uuid.UUID | None,
    due_at: datetime | None = None,
    assignee_user_id: uuid.UUID | None = None,
    assignee_org_unit_id: uuid.UUID | None = None,
    title: str | None = None,
) -> None:
    """Idempotent: dieselbe Quelle erzeugt höchstens eine Aufgabe je Typ."""
    db.execute(
        insert(Task)
        .values(
            id=uuid.uuid4(),
            type=type,
            title=title or TASK_TITLES.get(type, type),
            application_id=application_id,
            due_at=due_at,
            assignee_user_id=assignee_user_id,
            assignee_org_unit_id=assignee_org_unit_id,
            status="offen",
            source_type=source_type,
            source_id=source_id,
        )
        .on_conflict_do_nothing(constraint="uq_tasks_source")
    )


def notify(
    db: Session, user_ids: list[uuid.UUID], *, type: str, text: str, dedup_key: str, application_id: uuid.UUID | None
) -> None:
    for uid in user_ids:
        db.execute(
            insert(Notification)
            .values(
                id=uuid.uuid4(), user_id=uid, type=type, text=text, dedup_key=dedup_key, application_id=application_id
            )
            .on_conflict_do_nothing(constraint="uq_notifications_dedup")
        )


def users_with_permission_for_unit(db: Session, permission: str, unit: OrgUnit) -> list[User]:
    """Aktive Personen, die das Recht global oder für die Einheit bzw. eine übergeordnete Einheit halten.

    Zuweisungsbezogene Geltungsbereiche zählen nicht: Sie sind an konkrete Bewerbungen gebunden.
    """
    ancestors = [uuid.UUID(part) for part in unit.path.strip("/").split("/") if part]
    today = berlin_today()
    stmt = (
        select(User)
        .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
        .join(Role, Role.id == UserRoleAssignment.role_id)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .where(
            User.is_active.is_(True),
            RolePermission.permission_key == permission,
            UserRoleAssignment.revoked_at.is_(None),
            or_(UserRoleAssignment.valid_until.is_(None), UserRoleAssignment.valid_until >= today),
            or_(
                UserRoleAssignment.scope_type == "global",
                (UserRoleAssignment.scope_type == "org_unit") & UserRoleAssignment.scope_org_unit_id.in_(ancestors),
            ),
        )
        .distinct()
        .order_by(User.id)
    )
    return list(db.execute(stmt).scalars())
