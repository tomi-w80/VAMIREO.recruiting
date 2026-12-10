"""Versionierte Datenschutzhinweise und Impressum (DS-02.3, OE-09). Veröffentlichte Fassungen sind unveränderlich."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PrivacyNotice
from app.services import richtext


def current(db: Session, scope: str) -> PrivacyNotice | None:
    return db.execute(
        select(PrivacyNotice)
        .where(PrivacyNotice.scope == scope, PrivacyNotice.published_at.is_not(None))
        .order_by(PrivacyNotice.version.desc())
        .limit(1)
    ).scalar_one_or_none()


def as_html(notice: PrivacyNotice) -> str:
    """Fassungen vor 0.3.1 sind reiner Text; sie werden unverändert gespeichert und erst bei der Ausgabe umgewandelt."""
    if notice.text_format == "text":
        return richtext.plain_to_html(notice.text)
    return richtext.sanitize(notice.text)
