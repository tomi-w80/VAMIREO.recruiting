"""Bewerbungen – in Phase 1 nur lesend als Prüfobjekt der Berechtigungen (AT-42, AT-57, AT-60).

Jede Abfrage wird über app.authz.policy gefiltert; fremde Bewerbungen sind nicht existent (404).
"""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.policy import application_condition, get_application
from app.authz.principal import Principal
from app.db.session import get_db
from app.models import Application
from app.services import audit

router = APIRouter(prefix="/applications", tags=["Bewerbungen"])


class ApplicationSummary(BaseModel):
    id: uuid.UUID
    number: str
    status: str
    job_title: str | None
    received_at: datetime


class ApplicationDetail(ApplicationSummary):
    first_name: str
    last_name: str
    email: str
    owning_org_unit_id: uuid.UUID
    version: int


@router.get("", response_model=list[ApplicationSummary])
def list_applications(
    principal: Principal = Depends(require_object_permission("application.list_summary")), db: Session = Depends(get_db)
) -> list[ApplicationSummary]:
    rows = db.execute(
        select(Application)
        .where(application_condition(principal, "application.list_summary"))
        .order_by(Application.received_at.desc())
        .limit(200)
    ).scalars()
    return [
        ApplicationSummary(id=a.id, number=a.number, status=a.status, job_title=a.job_title, received_at=a.received_at)
        for a in rows
    ]


@router.get("/{application_id}", response_model=ApplicationDetail)
def get_one(
    application_id: uuid.UUID,
    principal: Principal = Depends(require_object_permission("application.read")),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    app = get_application(db, principal, "application.read", application_id)
    audit.record(db, "application.viewed", principal.actor, object_type="application", object_id=app.id)
    db.commit()
    return ApplicationDetail(
        id=app.id,
        number=app.number,
        status=app.status,
        job_title=app.job_title,
        received_at=app.received_at,
        first_name=app.first_name,
        last_name=app.last_name,
        email=app.email,
        owning_org_unit_id=app.owning_org_unit_id,
        version=app.version,
    )
