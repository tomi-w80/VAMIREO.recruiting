"""Fortlaufende Bewerbungsnummern (OE-17, Vorschlag `BW-{YYYY}-{NNNNNN}`).

Vergabe unter Zeilensperre innerhalb der Eingangstransaktion: keine Dubletten, Lücken bei
Rollback sind zulässig (docs/DATENMODELL.md).
"""

from datetime import datetime

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.time import to_berlin
from app.models import NumberRange

APPLICATION_SCOPE = "application"


def next_application_number(db: Session, received_at: datetime) -> str:
    year = to_berlin(received_at).year
    stmt = (
        insert(NumberRange)
        .values(scope=APPLICATION_SCOPE, year=year, last_value=1)
        .on_conflict_do_update(
            index_elements=[NumberRange.scope, NumberRange.year], set_={"last_value": NumberRange.last_value + 1}
        )
        .returning(NumberRange.last_value)
    )
    value = db.execute(stmt).scalar_one()
    return f"BW-{year}-{value:06d}"
