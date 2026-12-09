"""Versionierte Datenschutzhinweise (DS-02.3, OE-09). Veröffentlichte Fassungen sind unveränderlich."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PrivacyNotice


def current(db: Session, scope: str) -> PrivacyNotice | None:
    return db.execute(
        select(PrivacyNotice)
        .where(PrivacyNotice.scope == scope, PrivacyNotice.published_at.is_not(None))
        .order_by(PrivacyNotice.version.desc())
        .limit(1)
    ).scalar_one_or_none()
