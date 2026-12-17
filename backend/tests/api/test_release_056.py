"""0.5.6 – Rubrik „Bundesfreiwilligendienst“, Hinweis-Mail auf die externe Stelle und Signaturen der
Ansprechpartner.

Alle Personen und Bewerbungen sind frei erfunden. Der Mailserver ist ein lokaler Testserver (Simulation).
"""

import uuid

from sqlalchemy import select, update

from app.core.time import utcnow
from app.models import AuditEntry, EmailMessage, EmailTemplate, User
from app.services.defaults import BFD_MARKER
from tests.api.test_jobs import API as JOBS
from tests.api.test_jobs import create_published, hr, job_body, org  # noqa: F401 – Fixtures
from tests.api.test_workflow import API, detail, in_review
from tests.conftest import login, make_user

BFD = "bfd_externe_stelle"
WORK = "/api/internal/v1"


def set_rubric(s, app_id, rubric):  # noqa: ANN001, ANN201
    version = detail(s, app_id)["version"]
    return s.client.patch(f"{API}/{app_id}", json={"expected_version": version, "rubric": rubric, "reason": "BFD"})


def complete_template(db) -> None:  # noqa: ANN001
    tpl = db.execute(select(EmailTemplate).where(EmailTemplate.key == BFD)).scalar_one()
    db.execute(
        update(EmailTemplate)
        .where(EmailTemplate.id == tpl.id)
        .values(body_text=tpl.body_text.replace(BFD_MARKER, "Partnerorganisation (fiktiv), Tel. 0000 000000"))
    )
    db.commit()


# --------------------------------------------------------------------------- Rubrik


def test_rubric_set_listed_filtered_and_audited(db, hr, org):  # noqa: F811
    bfd = in_review(db, hr, org)
    other = in_review(db, hr, org)
    assert detail(hr, bfd.id)["rubric"] is None
    r = set_rubric(hr, bfd.id, "bfd")
    assert r.status_code == 200, r.text
    d = detail(hr, bfd.id)
    assert d["rubric"] == "bfd" and d["rubric_label"] == "Bundesfreiwilligendienst"
    entry = (
        db.execute(select(AuditEntry).where(AuditEntry.action == "application.edited").order_by(AuditEntry.id.desc()))
        .scalars()
        .first()
    )
    assert entry is not None and entry.details["fields"] == ["rubric"]
    ids = {a["id"] for a in hr.client.get(API, params={"rubric": "bfd"}).json()}
    assert ids == {str(bfd.id)}
    ids = {a["id"] for a in hr.client.get(API, params={"rubric": "keine"}).json()}
    assert str(other.id) in ids and str(bfd.id) not in ids
    # unbekannte Rubriken werden abgewiesen, null entfernt die Rubrik
    assert set_rubric(hr, bfd.id, "fsj").status_code == 422
    assert set_rubric(hr, bfd.id, None).status_code == 200
    assert detail(hr, bfd.id)["rubric"] is None


def test_manual_capture_with_rubric(db, hr, org):  # noqa: F811
    job = create_published(hr, org["care"].id, cv_required=False)
    body = {
        "submission_key": str(uuid.uuid4()),
        "job_posting_id": job["id"],
        "source": "post",
        "received_at": utcnow().isoformat(),
        "first_name": "Bea",
        "last_name": "Freiwillig",
        "documents": [],
        "privacy_provided": True,
        "rubric": "bfd",
    }
    r = hr.client.post(f"{API}/manual", json=body)
    assert r.status_code == 201, r.text
    assert r.json()["rubric"] == "bfd"


# --------------------------------------------------------------------------- Hinweis auf die externe Stelle


def test_bfd_template_only_for_rubric_and_blocked_until_completed(db, hr, org):  # noqa: F811
    app = in_review(db, hr, org)
    assert BFD not in detail(hr, app.id)["manual_templates"]
    assert hr.client.post(f"{API}/{app.id}/messages/preview", json={"template_key": BFD}).status_code == 400
    assert set_rubric(hr, app.id, "bfd").status_code == 200
    assert BFD in detail(hr, app.id)["manual_templates"]
    # Vorlage noch nicht vervollständigt: Vorschau warnt, Versand wird abgewiesen
    preview = hr.client.post(f"{API}/{app.id}/messages/preview", json={"template_key": BFD})
    assert preview.status_code == 200, preview.text
    assert BFD_MARKER in preview.json()["body"] and preview.json()["warnings"]
    version = detail(hr, app.id)["version"]
    r = hr.client.post(f"{API}/{app.id}/messages", json={"template_key": BFD, "expected_version": version})
    assert r.status_code == 400
    # auch ein bearbeiteter Text mit dem Platzhalter wird nicht versendet
    r = hr.client.post(
        f"{API}/{app.id}/messages",
        json={"template_key": BFD, "expected_version": version, "subject": "BFD", "body": f"Hallo\n{BFD_MARKER}"},
    )
    assert r.status_code == 400
    assert not db.execute(select(EmailMessage).where(EmailMessage.template_key == BFD)).first()
    # nach dem Vervollständigen in sys → E-Mail-Vorlagen geht der Versand, ohne Statuswechsel
    complete_template(db)
    preview = hr.client.post(f"{API}/{app.id}/messages/preview", json={"template_key": BFD}).json()
    assert preview["warnings"] == [] and "Partnerorganisation (fiktiv)" in preview["body"]
    r = hr.client.post(f"{API}/{app.id}/messages", json={"template_key": BFD, "expected_version": version})
    assert r.status_code == 201, r.text
    assert detail(hr, app.id)["status"] == "in_pruefung"


# --------------------------------------------------------------------------- Signaturen


def test_signatures_maintained_by_hr_and_offered_in_contacts(db, hr, org, admin, client_factory):  # noqa: F811
    contact = make_user(db, "ap.sonne", first_name="Sina", last_name="Sonne")
    signature = "Sina Sonne (fiktiv)\nPersonalabteilung\nTel. 0000 123456"
    r = hr.client.put(f"{WORK}/contact-signatures/{contact.id}", json={"signature": signature + "\n"})
    assert r.status_code == 200, r.text
    assert r.json()["signature"] == signature
    rows = {row["user_id"]: row for row in hr.client.get(f"{WORK}/contact-signatures").json()}
    assert rows[str(contact.id)]["signature"] == signature
    options = {o["id"]: o for o in hr.client.get(f"{WORK}/lookups/contacts").json()}
    assert options[str(contact.id)]["signature"] == signature
    assert db.execute(select(AuditEntry).where(AuditEntry.action == "user.contact_signature.updated")).first()
    # zu lang
    assert hr.client.put(f"{WORK}/contact-signatures/{contact.id}", json={"signature": "x" * 1001}).status_code == 422
    # Entfernen
    assert hr.client.put(f"{WORK}/contact-signatures/{contact.id}", json={"signature": "  "}).status_code == 200
    db.expire_all()
    assert db.get(User, contact.id).contact_signature is None
    # Administratoren und Personen ohne das Recht pflegen keine Signaturen
    assert admin.client.get(f"{WORK}/contact-signatures").status_code == 403
    plain = login(client_factory(), "ap.sonne")
    assert plain.client.put(f"{WORK}/contact-signatures/{contact.id}", json={"signature": "x"}).status_code == 403


def test_job_contact_display_accepts_signature_length(db, hr, org):  # noqa: F811
    text = ("Ansprechpartnerin (fiktiv)\n" + "Zeile\n" * 200)[:1000]
    r = hr.client.post(JOBS, json=job_body(org["care"].id, contact_display=text))
    assert r.status_code == 201, r.text
    assert r.json()["contact_display"] == text
    r = hr.client.post(JOBS, json=job_body(org["care"].id, contact_display="x" * 1001))
    assert r.status_code == 422
