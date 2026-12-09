"""Fiktive Demodaten für Entwicklung und Vorführung (nicht in Produktion).

Alle Namen, Adressen und Organisationseinheiten sind erfunden. E-Mail-Adressen verwenden die
reservierte Domain example.invalid und können nicht zugestellt werden.
"""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authn import passwords
from app.core.time import utcnow
from app.models import Application, Assignment, JobPosting, OrgUnit, Role, User, UserRoleAssignment
from app.services import audit

DEMO_PASSWORD = "Demo-Passwort-2026!"  # noqa: S105 – nur Demodaten; Produktionsstart verweigert seed-demo


def _unit(db: Session, type_: str, name: str, code: str, parent: OrgUnit | None) -> OrgUnit:
    unit = OrgUnit(type=type_, name=name, code=code, parent_id=parent.id if parent else None, path="", active=True)
    db.add(unit)
    db.flush()
    unit.path = f"{parent.path if parent else '/'}{unit.id}/"
    return unit


def _user(db: Session, username: str, first: str, last: str) -> User:
    user = User(
        account_type="local",
        username=username,
        first_name=first,
        last_name=last,
        email=f"{username}@example.invalid",
        is_active=True,
        password_hash=passwords.hash_password(DEMO_PASSWORD),
        must_change_password=False,
        password_changed_at=utcnow(),
    )
    db.add(user)
    db.flush()
    return user


def _job(
    db: Session, title: str, company: OrgUnit, facility: OrgUnit, dept: OrgUnit, place: str, now: datetime
) -> JobPosting:
    from app.services.jobs import new_slug, next_posting_number

    job = JobPosting(
        posting_number=next_posting_number(db),
        public_slug=new_slug(db, title),
        title=title,
        company_id=company.id,
        facility_id=facility.id,
        responsible_department_id=dept.id,
        work_location=place,
        description="Fiktive Demostelle für Vorführung und Test. Es handelt sich um keine echte Ausschreibung.",
        requirements="Freude an der Arbeit mit Menschen.",
        employment_scope="Teilzeit, 30 Stunden pro Woche",
        contract_type="unbefristet",
        status="veroeffentlicht",
        publish_at=now,
        published_at=now,
        cv_required=True,
    )
    db.add(job)
    db.flush()
    return job


def seed(db: Session) -> list[str]:
    if db.execute(select(OrgUnit.id).where(OrgUnit.code == "DEMO")).first():
        return ["Demodaten sind bereits vorhanden – nichts geändert."]
    roles = {r.key: r for r in db.execute(select(Role)).scalars()}

    company = _unit(db, "gesellschaft", "Muster-Gesellschaft gGmbH (Demo)", "DEMO", None)
    home = _unit(db, "einrichtung", "Wohnstätte Musterstadt (Demo)", "DEMO-WS", company)
    workshop = _unit(db, "einrichtung", "Werkstatt Beispieldorf (Demo)", "DEMO-WB", company)
    care = _unit(db, "fachbereich", "Fachbereich Betreuung (Demo)", "DEMO-WS-FB", home)

    hr = _user(db, "demo.personal", "Paula", "Personal")
    lead = _user(db, "demo.fachbereich", "Fabian", "Fachmann")
    _user(db, "demo.ohnerechte", "Olga", "Ohnerecht")
    db.add_all(
        [
            UserRoleAssignment(
                user_id=hr.id,
                role_id=roles["personalabteilung"].id,
                scope_type="org_unit",
                scope_org_unit_id=home.id,
                reason="Demodaten",
            ),
            UserRoleAssignment(
                user_id=lead.id, role_id=roles["fachbereichsleitung"].id, scope_type="assigned", reason="Demodaten"
            ),
        ]
    )

    now = utcnow()
    job_care = _job(db, "Heilerziehungspfleger (m/w/d)", company, home, care, "Musterstadt", now)
    job_workshop = _job(db, "Gruppenleitung Werkstatt (m/w/d)", company, workshop, workshop, "Beispieldorf", now)
    samples = [
        ("Mara", "Musterbewerberin", job_care, "im_fachbereich"),
        ("Tom", "Testbewerber", job_care, "in_pruefung"),
        ("Ida", "Irgendwer", job_workshop, "neu_eingegangen"),
    ]
    apps = []
    for i, (first, last, job, status) in enumerate(samples, start=1):
        app = Application(
            number=f"DEMO-{now:%Y}-{i:05d}",
            status=status,
            owning_org_unit_id=job.responsible_department_id,
            job_posting_id=job.id,
            job_title=job.title,
            first_name=first,
            last_name=last,
            email=f"{first.lower()}.{last.lower()}@example.invalid",
            received_at=now - timedelta(days=10 - i),
        )
        db.add(app)
        apps.append(app)
    db.flush()
    db.add(Assignment(application_id=apps[0].id, user_id=lead.id, org_unit_id=care.id, state="offen"))
    audit.record(db, "demo.seeded", audit.SYSTEM, details={"applications": len(apps)}, system=True)
    db.commit()
    return [
        "Fiktive Demodaten angelegt:",
        "  4 Organisationseinheiten, 3 Bewerbungen (example.invalid)",
        f"  Benutzer demo.personal, demo.fachbereich, demo.ohnerechte – Passwort {DEMO_PASSWORD}",
    ]
