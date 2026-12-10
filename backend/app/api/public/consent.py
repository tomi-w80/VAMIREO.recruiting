"""Öffentlicher Einwilligungslink für den Bewerberpool (BP-01).

Der Link enthält ein zufälliges Token (nur als Hash gespeichert). Angezeigt werden nur der Einwilligungstext,
die Stelle und der Zustand – keine weiteren Bewerberdaten. Begrenzung der Anfragen erfolgt im Reverse Proxy.
"""

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.public.portal import PrivacyOut, _privacy_out
from app.db.session import get_db
from app.models import Application, PrivacyNotice
from app.services import org as org_svc
from app.services import pool
from app.services.retention import months_for

router = APIRouter(prefix="/pool-consent", tags=["Öffentlich: Pool-Einwilligung"])


class ConsentView(BaseModel):
    state: str
    company: str | None
    job_title: str | None
    valid_months: int
    valid_until: date | None
    notice: PrivacyOut


def _view(db: Session, token: str) -> ConsentView:
    consent = pool.by_token(db, token)
    app = db.get(Application, consent.application_id)
    notice = db.get(PrivacyNotice, consent.privacy_notice_id)
    assert app is not None and notice is not None
    company = org_svc.portal_company(db)
    return ConsentView(
        state=pool.portal_state(consent),
        company=company.name if company else None,
        job_title=app.job_title if not app.is_initiative else "Initiativbewerbung",
        valid_months=months_for(db, "pool", 12),
        valid_until=consent.valid_until if consent.state == "erteilt" else None,
        notice=_privacy_out(notice),
    )


@router.get("/{token}", response_model=ConsentView)
def show(token: str, db: Session = Depends(get_db)) -> ConsentView:
    view = _view(db, token)
    db.rollback()  # Sperre aus by_token freigeben
    return view


@router.post("/{token}/grant", response_model=ConsentView)
def grant(token: str, db: Session = Depends(get_db)) -> ConsentView:
    pool.grant_via_portal(db, pool.by_token(db, token))
    db.commit()
    return _view(db, token)


@router.post("/{token}/decline", response_model=ConsentView)
def decline(token: str, db: Session = Depends(get_db)) -> ConsentView:
    pool.decline_via_portal(db, pool.by_token(db, token))
    db.commit()
    return _view(db, token)


@router.post("/{token}/withdraw", response_model=ConsentView)
def withdraw(token: str, db: Session = Depends(get_db)) -> ConsentView:
    pool.withdraw_via_portal(db, pool.by_token(db, token))
    db.commit()
    return _view(db, token)
