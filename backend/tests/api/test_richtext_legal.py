"""Formatierte Texte (WYSIWYG), Impressum, Datenschutzseite und Firmenkopf im Portal (0.3.1).

Alle Daten sind fiktiv.
"""

import uuid

import pytest
from sqlalchemy import select

from app.core.time import utcnow
from app.models import Application, PrivacyNotice
from app.services import richtext
from tests.api.test_jobs import API as JOBS
from tests.api.test_jobs import create_published, hr, job_body, org  # noqa: F401 – Fixtures
from tests.conftest import login, make_user, set_settings

PORTAL = "/api/public/v1/portal"
ADMIN = "/api/internal/v1/admin"
XSS = (
    '<p onclick="alert(1)">Hallo <strong>Welt</strong><script>alert(1)</script></p>'
    '<img src="https://example.org/x.png">'
    '<p style="color:red"><a href="javascript:alert(1)">böse</a> <a href="https://example.org">gut</a></p>'
    "<iframe src='https://example.org'></iframe><h3>Ihre Aufgaben</h3><ul><li>Punkt</li></ul>"
)


@pytest.fixture(autouse=True)
def quick_form(db):  # noqa: ANN001
    set_settings(db, form_min_fill_seconds=0)


@pytest.fixture
def dsb(db, client_factory):  # noqa: ANN001, ANN201
    make_user(db, "dsb.test", roles=[("datenschutzbeauftragter", "global", None)])
    return login(client_factory(), "dsb.test")


def _assert_clean(value: str) -> None:
    lowered = value.lower()
    for bad in ("<script", "onclick", "javascript:", "<img", "<iframe", "style="):
        assert bad not in lowered, (bad, value)


# --------------------------------------------------------------------------- Bereinigung


def test_sanitize_allowlist():
    cleaned = richtext.sanitize(XSS)
    _assert_clean(cleaned)
    assert "<strong>Welt</strong>" in cleaned and "<h3>Ihre Aufgaben</h3>" in cleaned and "<li>Punkt</li>" in cleaned
    assert 'href="https://example.org"' in cleaned and "noopener" in cleaned
    assert richtext.sanitize("<p></p><p>Text</p><p><br></p>") == "<p>Text</p>"
    assert richtext.sanitize_optional("<p> </p>") is None


def test_plain_to_html_escapes():
    assert richtext.plain_to_html("Zeile 1\nZeile 2\n\n<b>Absatz</b> & mehr") == (
        "<p>Zeile 1<br>Zeile 2</p><p>&lt;b&gt;Absatz&lt;/b&gt; &amp; mehr</p>"
    )
    assert richtext.plain_to_html("   ") == ""


# --------------------------------------------------------------------------- Stellentexte


def test_job_texts_are_sanitized_internally_and_in_portal(hr, org, client):  # noqa: F811
    job = create_published(hr, org["care"].id, description=XSS, requirements="<p><em>Freundlichkeit</em></p>")
    _assert_clean(job["description"])
    assert "<em>Freundlichkeit</em>" in job["requirements"]
    detail = client.get(f"{PORTAL}/jobs/{job['public_slug']}").json()
    _assert_clean(detail["description"])
    assert "<strong>Welt</strong>" in detail["description"]


def test_job_description_needs_visible_text(hr, org):  # noqa: F811
    r = hr.client.post(JOBS, json=job_body(org["care"].id, description="<p><script>x</script><br></p>"))
    assert r.status_code == 422 and "description" in r.json()["field_errors"]
    r = hr.client.post(JOBS, json=job_body(org["care"].id, requirements="<p><br></p>"))
    assert r.status_code == 201 and r.json()["requirements"] == ""


# --------------------------------------------------------------------------- Persönliche Nachricht


def test_portal_motivation_is_plain_text_and_escaped(db, hr, org, client):  # noqa: F811
    job = create_published(hr, org["care"].id, cv_required=False)
    cfg = client.get(f"{PORTAL}/form", params={"job": job["public_slug"]}).json()
    body = {
        "job": job["public_slug"],
        "submission_key": str(uuid.uuid4()),
        "form_token": cfg["form_token"],
        "first_name": "Frieda",
        "last_name": "Fiktiva",
        "email": "frieda.fiktiva@example.org",
        "documents": [],
        "privacy_notice_id": cfg["privacy"]["id"],
        "privacy_acknowledged": True,
        "motivation_text": "Hallo,\n<script>alert(1)</script>\n\nViele Grüße",
    }
    assert client.post(f"{PORTAL}/applications", json=body).status_code == 201
    stored = db.execute(select(Application.motivation_text)).scalar_one()
    assert stored == "<p>Hallo,<br>&lt;script&gt;alert(1)&lt;/script&gt;</p><p>Viele Grüße</p>"


def test_manual_motivation_is_sanitized(db, hr, org):  # noqa: F811
    job = create_published(hr, org["care"].id, cv_required=False)
    body = {
        "submission_key": str(uuid.uuid4()),
        "job_posting_id": job["id"],
        "source": "post",
        "received_at": utcnow().isoformat(),
        "first_name": "Bruno",
        "last_name": "Briefschreiber",
        "documents": [],
        "privacy_provided": True,
        "motivation_text": XSS,
    }
    r = hr.client.post("/api/internal/v1/applications/manual", json=body)
    assert r.status_code == 201, r.text
    detail = hr.client.get(f"/api/internal/v1/applications/{r.json()['id']}").json()
    _assert_clean(detail["motivation_text"])
    assert "<strong>Welt</strong>" in detail["motivation_text"]


# --------------------------------------------------------------------------- Impressum und Datenschutz


def test_imprint_lifecycle_and_public_pages(db, dsb, hr, client):  # noqa: F811
    info = client.get(f"{PORTAL}/info").json()
    assert info["imprint_available"] is False and info["privacy_available"] is True
    assert client.get(f"{PORTAL}/legal/impressum").status_code == 404
    # Der mitgelieferte Entwurf ist reiner Text und wird erst bei der Ausgabe umgewandelt
    privacy = client.get(f"{PORTAL}/legal/datenschutz").json()
    assert privacy["is_draft_text"] is True and privacy["html"].startswith("<p>ENTWURF")
    legacy = db.execute(select(PrivacyNotice).where(PrivacyNotice.scope == "portal")).scalar_one()
    assert legacy.text_format == "text" and not legacy.text.startswith("<p>")

    imprint = {
        "scope": "imprint",
        "title": "Impressum",
        "text": "<h3>Angaben gemäß § 5 DDG</h3><p>Fiktive Gesellschaft gGmbH<br>Musterstraße 1</p>"
        "<p>Vertreten durch: Erika Musterfrau (fiktiv)</p>" + XSS,
    }
    assert hr.client.post(f"{ADMIN}/privacy-notices", json=imprint).status_code == 403
    assert dsb.client.post(f"{ADMIN}/privacy-notices", json={**imprint, "text": "<p>zu kurz</p>"}).status_code == 422
    r = dsb.client.post(f"{ADMIN}/privacy-notices", json=imprint)
    assert r.status_code == 201, r.text
    assert r.json()["text_format"] == "html" and r.json()["version"] == 1
    _assert_clean(r.json()["text"])

    assert client.get(f"{PORTAL}/info").json()["imprint_available"] is True
    page = client.get(f"{PORTAL}/legal/impressum").json()
    assert page["title"] == "Impressum" and "<h3>Angaben gemäß § 5 DDG</h3>" in page["html"]
    _assert_clean(page["html"])
    assert "text" not in page

    # Eine neue Fassung ersetzt die alte im Portal; die alte bleibt unverändert erhalten
    second = {**imprint, "text": imprint["text"].replace("Musterstraße 1", "Musterweg 2")}
    assert dsb.client.post(f"{ADMIN}/privacy-notices", json=second).json()["version"] == 2
    assert "Musterweg 2" in client.get(f"{PORTAL}/legal/impressum").json()["html"]
    versions = [n for n in dsb.client.get(f"{ADMIN}/privacy-notices").json() if n["scope"] == "imprint"]
    assert [(n["version"], n["current"]) for n in versions] == [(2, True), (1, False)]


def test_legal_unknown_kind(client):
    assert client.get(f"{PORTAL}/legal/agb").status_code in (400, 404, 422)


# --------------------------------------------------------------------------- Firmenkopf


def test_portal_company_from_organisation(db, admin, org, client):  # noqa: F811
    company = org["company"]
    assert client.get(f"{PORTAL}/info").json()["company"]["name"] == "Testgesellschaft (fiktiv)"
    units = {u["id"]: u for u in admin.client.get(f"{ADMIN}/org-units").json()}
    r = admin.client.patch(
        f"{ADMIN}/org-units/{company.id}",
        json={
            "version": units[str(company.id)]["version"],
            "street": "Musterstraße 1",
            "postal_code": "06484",
            "city": "Musterstadt",
            "phone": "+49 3946 000000",
            "email": "karriere@example.org",
            "website": "https://www.example.org",
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["city"] == "Musterstadt"
    info = client.get(f"{PORTAL}/info").json()["company"]
    assert info == {
        "name": "Testgesellschaft (fiktiv)",
        "street": "Musterstraße 1",
        "postal_code": "06484",
        "city": "Musterstadt",
        "phone": "+49 3946 000000",
        "email": "karriere@example.org",
        "website": "https://www.example.org",
    }
    bad = admin.client.patch(
        f"{ADMIN}/org-units/{company.id}", json={"version": r.json()["version"], "website": "javascript:alert(1)"}
    )
    assert bad.status_code == 422 and "website" in bad.json()["field_errors"]
    # Leere Eingaben löschen die Angabe
    cleared = admin.client.patch(f"{ADMIN}/org-units/{company.id}", json={"version": r.json()["version"], "phone": " "})
    assert cleared.status_code == 200 and cleared.json()["phone"] is None


def test_portal_company_setting(db, admin, org, client):  # noqa: F811
    from tests.conftest import make_unit

    second = make_unit(db, "Zweite Gesellschaft (fiktiv)", "gesellschaft")
    version = admin.client.get(f"{ADMIN}/settings").json()["version"]
    r = admin.client.put(
        f"{ADMIN}/settings", json={"version": version, "values": {"portal_company_id": str(org["home"].id)}}
    )
    assert r.status_code == 400 and "portal_company_id" in r.json()["field_errors"]
    r = admin.client.put(
        f"{ADMIN}/settings", json={"version": version, "values": {"portal_company_id": str(second.id)}}
    )
    assert r.status_code == 200, r.text
    assert client.get(f"{PORTAL}/info").json()["company"]["name"] == "Zweite Gesellschaft (fiktiv)"
