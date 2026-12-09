"""Stellenverwaltung, Geltungsbereich, Veröffentlichung und Annahmeregel (ST-01, AT-01, AT-20).

Alle Daten sind fiktiv.
"""

from datetime import timedelta

import pytest

from app.core.time import berlin_today, utcnow
from tests.conftest import login, make_unit, make_user

API = "/api/internal/v1/jobs"


@pytest.fixture
def org(db):  # noqa: ANN001, ANN201
    company = make_unit(db, "Testgesellschaft (fiktiv)", "gesellschaft")
    home = make_unit(db, "Wohnstätte Nord (fiktiv)", "einrichtung", company)
    care = make_unit(db, "Fachbereich Betreuung (fiktiv)", "fachbereich", home)
    other = make_unit(db, "Werkstatt Süd (fiktiv)", "einrichtung", company)
    return {"company": company, "home": home, "care": care, "other": other}


@pytest.fixture
def hr(db, org, client_factory):  # noqa: ANN001, ANN201
    make_user(db, "hr.nord", roles=[("personalabteilung", "org_unit", org["home"].id)])
    return login(client_factory(), "hr.nord")


def job_body(unit_id, **over):  # noqa: ANN001, ANN003, ANN201
    body = {
        "title": "Heilerziehungspfleger (m/w/d)",
        "company_id": None,
        "responsible_department_id": str(unit_id),
        "work_location": "Musterstadt",
        "description": "Fiktive Stellenbeschreibung für automatisierte Tests.",
        "requirements": "Fiktive Anforderungen.",
        "employment_scope": "Teilzeit 30 Std./Woche",
        "contract_type": "unbefristet",
        "cv_required": True,
    }
    body.update(over)
    return body


def create_published(s, unit_id, **over):  # noqa: ANN001, ANN003, ANN201
    r = s.client.post(API, json=job_body(unit_id, **over))
    assert r.status_code == 201, r.text
    job = r.json()
    r = s.client.post(f"{API}/{job['id']}/status", json={"action": "publish", "version": job["version"]})
    assert r.status_code == 200, r.text
    return r.json()


def test_create_publish_and_public_visibility(hr, org, client):
    r = hr.client.post(API, json=job_body(org["care"].id, company_id=str(org["company"].id)))
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["status"] == "entwurf" and job["posting_number"].startswith("ST-")
    assert client.get(f"/api/public/v1/portal/jobs/{job['public_slug']}").status_code == 404
    published = hr.client.post(f"{API}/{job['id']}/status", json={"action": "publish", "version": job["version"]})
    assert published.status_code == 200 and published.json()["accepting"] is True
    listing = client.get("/api/public/v1/portal/jobs").json()
    assert [j["slug"] for j in listing] == [job["public_slug"]]
    assert listing[0]["company"] == "Testgesellschaft (fiktiv)"
    detail = client.get(f"/api/public/v1/portal/jobs/{job['public_slug']}").json()
    assert "created_by" not in detail and "id" not in detail


def test_scope_other_unit_invisible_and_forbidden(db, hr, org, client_factory):
    make_user(db, "hr.sued", roles=[("personalabteilung", "org_unit", org["other"].id)])
    other = login(client_factory(), "hr.sued")
    job = create_published(hr, org["care"].id)
    assert other.client.get(f"{API}/{job['id']}").status_code == 404
    assert all(j["id"] != job["id"] for j in other.client.get(API).json())
    r = other.client.post(API, json=job_body(org["care"].id))
    assert r.status_code == 403


def test_user_without_rights_cannot_manage_jobs(db, org, client_factory):
    make_user(db, "ohne.rechte")
    s = login(client_factory(), "ohne.rechte")
    assert s.client.get(API).status_code == 403
    assert s.client.post(API, json=job_body(org["care"].id)).status_code == 403


def test_schedule_deactivate_archive_and_qr(db, hr, org, client):
    job = hr.client.post(API, json=job_body(org["care"].id)).json()
    when = (utcnow() + timedelta(hours=2)).isoformat()
    r = hr.client.post(f"{API}/{job['id']}/status", json={"action": "schedule", "publish_at": when, "version": 1})
    assert r.status_code == 200 and r.json()["status"] == "geplant"
    assert client.get("/api/public/v1/portal/jobs").json() == []
    qr = hr.client.get(f"{API}/{job['id']}/qr.svg")
    assert qr.status_code == 200 and qr.headers["content-type"].startswith("image/svg+xml") and b"<svg" in qr.content
    r = hr.client.post(f"{API}/{job['id']}/status", json={"action": "archive", "version": r.json()["version"]})
    assert r.json()["status"] == "archiviert"
    stale = hr.client.put(f"{API}/{job['id']}", json={**job_body(org["care"].id), "version": r.json()["version"]})
    assert stale.status_code == 409


@pytest.mark.at("AT-20")
def test_scheduler_publishes_and_expires(db, hr, org, client):
    from app.models import JobPosting
    from app.services.jobs import run_schedule

    job = hr.client.post(API, json=job_body(org["care"].id)).json()
    hr.client.post(
        f"{API}/{job['id']}/status",
        json={"action": "schedule", "publish_at": (utcnow() + timedelta(minutes=5)).isoformat(), "version": 1},
    )
    row = db.get(JobPosting, job["id"])
    row.publish_at = utcnow() - timedelta(minutes=1)
    db.commit()
    assert run_schedule(db)["published"] == 1
    assert len(client.get("/api/public/v1/portal/jobs").json()) == 1
    db.refresh(row)
    row.application_deadline = berlin_today() - timedelta(days=1)
    db.commit()
    assert run_schedule(db)["expired"] == 1
    assert client.get("/api/public/v1/portal/jobs").json() == []


def test_deadline_is_end_of_day_berlin(db, hr, org):
    from app.models import JobPosting
    from app.services.jobs import is_accepting

    job = create_published(hr, org["care"].id, application_deadline=berlin_today().isoformat())
    row = db.get(JobPosting, job["id"])
    assert is_accepting(row, utcnow())
    tomorrow = utcnow() + timedelta(days=1, hours=1)
    assert not is_accepting(row, tomorrow)


@pytest.mark.at("AT-20")
def test_publish_with_past_deadline_is_rejected(hr, org):
    job = hr.client.post(
        API, json=job_body(org["care"].id, application_deadline=(berlin_today() - timedelta(days=1)).isoformat())
    ).json()
    r = hr.client.post(f"{API}/{job['id']}/status", json={"action": "publish", "version": job["version"]})
    assert r.status_code == 400


def test_duplicate_creates_draft(hr, org):
    job = create_published(hr, org["care"].id)
    r = hr.client.post(f"{API}/{job['id']}/duplicate")
    assert r.status_code == 201
    copy = r.json()
    assert copy["status"] == "entwurf" and copy["public_slug"] != job["public_slug"] and "(Kopie)" in copy["title"]
