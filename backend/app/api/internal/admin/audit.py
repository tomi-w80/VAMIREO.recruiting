"""Audit-Log (SI-02): nur Referenzen, keine Inhalte."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authn.deps import require_system
from app.authz.principal import Principal
from app.db.session import get_db
from app.models import AuditEntry, User
from app.schemas.admin import AuditEntryOut, AuditPage
from app.services import audit

router = APIRouter(prefix="/admin/audit", tags=["Administration: Protokoll"])
_audit = require_system("audit.read")


@router.get("", response_model=AuditPage)
def list_entries(
    action: str | None = Query(default=None, max_length=100),
    object_id: str | None = Query(default=None, max_length=100),
    actor_user_id: str | None = Query(default=None, max_length=100),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    actor: Principal = Depends(_audit),
    db: Session = Depends(get_db),
) -> AuditPage:
    stmt = select(AuditEntry, User).outerjoin(User, User.id == AuditEntry.actor_user_id)
    count = select(func.count()).select_from(AuditEntry)
    if action:
        cond = AuditEntry.action.startswith(action)
        stmt, count = stmt.where(cond), count.where(cond)
    if object_id:
        stmt, count = stmt.where(AuditEntry.object_id == object_id), count.where(AuditEntry.object_id == object_id)
    if actor_user_id:
        stmt = stmt.where(AuditEntry.actor_user_id == actor_user_id)
        count = count.where(AuditEntry.actor_user_id == actor_user_id)
    rows = db.execute(stmt.order_by(AuditEntry.id.desc()).offset(offset).limit(limit)).all()
    items = []
    for e, u in rows:
        item = AuditEntryOut.model_validate(e)
        item.actor_name = u.display_name if u else None
        items.append(item)
    return AuditPage(items=items, total=db.execute(count).scalar_one())


@router.post("/verify")
def verify(actor: Principal = Depends(_audit), db: Session = Depends(get_db)) -> dict:
    ok, checked, broken = audit.verify_chain(db)
    audit.record(db, "audit.verified", actor.actor, details={"valid": ok, "checked": checked})
    db.commit()
    return {"valid": ok, "checked": checked, "first_invalid_id": broken}
