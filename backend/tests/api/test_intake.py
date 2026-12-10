"""Onlinebewerbung, Uploads, Virenprüfung, Eingangsablauf (BW-01–BW-03, WF-01).

Abnahmetests: AT-01–AT-05, AT-06 (ohne SMTP, siehe test_mail.py), AT-20, AT-44.
Alle Personen- und Bewerberdaten sind frei erfunden. Der Virenscanner ist ein echter clamd
(Docker, mitgelieferte Signaturen), sofern erreichbar; sonst werden die betroffenen Tests übersprungen.
"""

import os
import re
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.time import berlin_today, to_berlin, utcnow
from tests.api.test_jobs import create_published, hr, job_body, org  # noqa: F401 – Fixtures
from tests.conftest import EICAR, PDF_BYTES, clamav_available, docx_bytes, login, make_user, set_settings

PORTAL = "/api/public/v1/portal"
REQUIRE_CLAMAV = os.environ.get("RECRUITING_TEST_REQUIRE_CLAMAV") == "1"


@pytest.fixture(autouse=True)
def quick_form(db):  # noqa: ANN001
    set_settings(db, form_min_fill_seconds=0)


def needs_clamav():  # noqa: ANN201
    if clamav_available():
        return
    if REQUIRE_CLAMAV:
        pytest.fail("Virenscanner (clamd) nicht erreichbar, aber für diesen Lauf vorgeschrieben")
    pytest.skip("Virenscanner (clamd) nicht erreichbar")


def upload(client, key, name="lebenslauf.pdf", data=PDF_BYTES, category="lebenslauf", mime="application/pdf"):  # noqa: ANN001, ANN201
    return client.post(
        f"{PORTAL}/uploads",
        data={"category": category, "submission_key": str(key)},
        files={"file": (name, data, mime)},
    )


def form(client, slug):  # noqa: ANN001, ANN201
    r = client.get(f"{PORTAL}/form", params={"job": slug})
    assert r.status_code == 200, r.text
    return r.json()


def submit(client, slug, *, key=None, docs=None, cfg=None, **over):  # noqa: ANN001, ANN003, ANN201
    cfg = cfg or form(client, slug)
    key = key or uuid.uuid4()
    if docs is None:
        r = upload(client, key)
        assert r.status_code == 201, r.text
        docs = [r.json()["token"]]
    body = {
        "job": slug,
        "submission_key": str(key),
        "form_token": cfg["form_token"],
        "first_name": "Frieda",
        "last_name": "Fiktiva",
        "email": "frieda.fiktiva@example.org",
        "documents": docs,
        "privacy_notice_id": cfg["privacy"]["id"],
        "privacy_acknowledged": True,
    }
    body.update(over)
    return client.post(f"{PORTAL}/applications", json=body)


@pytest.mark.at("AT-01")
@pytest.mark.at("AT-06")
def test_full_online_intake(db, hr, org, client):  # noqa: F811
    """AT-01/AT-02/AT-06: Bewerbung, Nummer, Status, Aufgabe, Bestätigungsauftrag, HR-Hinweis, Audit."""
    from app.models import (
        Application,
        ApplicationDocument,
        AuditEntry,
        EmailMessage,
        Notification,
        StatusHistory,
        Task,
    )

    set_settings(db, app_base_url="https://recruiting.example.invalid")
    job = create_published(hr, org["care"].id, company_id=str(org["company"].id))
    cfg = form(client, job["public_slug"])
    assert cfg["privacy"]["is_draft_text"] is True and "ENTWURF" in cfg["privacy"]["html"]
    r = submit(client, job["public_slug"], cfg=cfg)
    assert r.status_code == 201, r.text
    number = r.json()["number"]
    assert re.fullmatch(rf"BW-{to_berlin(utcnow()).year}-000001", number)

    app = db.execute(select(Application).where(Application.number == number)).scalar_one()
    assert app.status == "neu_eingegangen" and app.source == "online"
    assert app.owning_org_unit_id == org["care"].id and app.job_title == "Heilerziehungspfleger (m/w/d)"
    assert app.privacy_notice_id is not None and app.due_at is not None
    assert (
        db.execute(select(StatusHistory.transition_key).where(StatusHistory.application_id == app.id)).scalar() == "T01"
    )
    task = db.execute(select(Task).where(Task.application_id == app.id)).scalar_one()
    assert task.type == "eingang_pruefen" and task.status == "offen" and task.assignee_org_unit_id == org["care"].id
    mails = db.execute(select(EmailMessage).where(EmailMessage.application_id == app.id)).scalars().all()
    external = [m for m in mails if m.audience == "extern"]
    internal = [m for m in mails if m.audience == "intern"]
    assert len(external) == 1 and external[0].status == "ausstehend"
    assert number in external[0].body_text and "Frieda Fiktiva" in external[0].body_text
    assert "Testgesellschaft (fiktiv)" in external[0].body_text
    assert len(internal) == 1 and internal[0].to_address == "hr.nord@example.invalid"
    # Interne Nachricht ohne Bewerberdaten, nur mit authentifizierungspflichtigem Link
    assert "Fiktiva" not in internal[0].body_text and f"/app/bewerbungen/{app.id}" in internal[0].body_text
    assert db.execute(select(Notification).where(Notification.application_id == app.id)).scalar_one()
    doc = db.execute(select(ApplicationDocument).where(ApplicationDocument.application_id == app.id)).scalar_one()
    assert doc.scan_status == "pending" and doc.detected_type == "pdf"
    audit = db.execute(select(AuditEntry).where(AuditEntry.action == "application.received")).scalar_one()
    assert audit.actor_type == "anonymous" and "Fiktiva" not in str(audit.details)

    # Aufgabe erscheint im Arbeitsbereich der zuständigen Personalabteilung
    tasks = hr.client.get("/api/internal/v1/tasks").json()
    assert [t["application_number"] for t in tasks] == [number]
    assert hr.client.get("/api/internal/v1/notifications").json()[0]["application_id"] == str(app.id)


def test_hr_of_other_unit_gets_no_task_or_notification(db, hr, org, client, client_factory):  # noqa: F811
    make_user(db, "hr.sued", roles=[("personalabteilung", "org_unit", org["other"].id)])
    other = login(client_factory(), "hr.sued")
    job = create_published(hr, org["care"].id)
    assert submit(client, job["public_slug"]).status_code == 201
    assert other.client.get("/api/internal/v1/tasks").json() == []
    assert other.client.get("/api/internal/v1/notifications").json() == []
    assert other.client.get("/api/internal/v1/applications").json() == []


@pytest.mark.at("AT-05")
def test_idempotent_submission(db, hr, org, client):  # noqa: F811
    """AT-05: Mehrfaches Absenden mit demselben Schlüssel erzeugt genau eine Bewerbung."""
    from app.models import Application

    job = create_published(hr, org["care"].id)
    key = uuid.uuid4()
    cfg = form(client, job["public_slug"])
    tok = upload(client, key).json()["token"]
    first = submit(client, job["public_slug"], key=key, docs=[tok], cfg=cfg)
    second = submit(client, job["public_slug"], key=key, docs=[tok], cfg=cfg)
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["number"] == second.json()["number"]
    assert db.execute(select(Application)).scalars().all().__len__() == 1
    # Eine zweite, legitime Bewerbung derselben Person bleibt möglich
    third = submit(client, job["public_slug"])
    assert third.status_code == 201 and third.json()["number"] != first.json()["number"]


@pytest.mark.parametrize(
    "case",
    ["draft", "scheduled", "deadline", "deactivated"],
)
@pytest.mark.at("AT-20")
def test_job_not_accepting_rejects_application(db, hr, org, client, case):  # noqa: F811
    """AT-20: Bewerbungen auf nicht (mehr) veröffentlichte Stellen werden serverseitig abgewiesen."""
    from app.models import Application, JobPosting

    job = create_published(hr, org["care"].id)
    cfg = form(client, job["public_slug"])
    row = db.get(JobPosting, job["id"])
    if case == "draft":
        row.status = "entwurf"
    elif case == "scheduled":
        row.status, row.publish_at = "geplant", utcnow() + timedelta(days=1)
    elif case == "deadline":
        row.application_deadline = berlin_today() - timedelta(days=1)
    else:
        row.status = "deaktiviert"
    db.commit()
    r = submit(client, job["public_slug"], cfg=cfg)
    assert r.status_code == 400 and r.json()["code"] == "job_not_accepting"
    assert db.execute(select(Application)).first() is None


@pytest.mark.at("AT-02")
def test_required_fields_and_cv(db, hr, org, client):  # noqa: F811
    job = create_published(hr, org["care"].id)
    r = submit(client, job["public_slug"], docs=[], first_name=" ", email="kein-mail")
    assert r.status_code == 422
    fields = r.json()["field_errors"]
    assert "first_name" in fields and "email" in fields
    r = submit(client, job["public_slug"], docs=[])
    assert r.status_code == 400 and "documents" in r.json()["field_errors"]
    r = submit(client, job["public_slug"], privacy_acknowledged=False)
    assert r.status_code == 400 and "privacy" in r.json()["field_errors"]


@pytest.mark.at("AT-02")
def test_custom_form_field_required(db, hr, org, client, admin):  # noqa: F811
    r = admin.client.post(
        "/api/internal/v1/admin/form-fields",
        json={
            "key": "fuehrerschein",
            "label": "Führerschein Klasse B vorhanden?",
            "type": "checkbox",
            "required": True,
        },
    )
    assert r.status_code == 403  # Administratoren haben keine fachlichen Rechte (Regel 5)
    make_user(db, "hr.konfig", roles=[("personalabteilung", "global", None)])
    from tests.conftest import login as _login

    conf = _login(client.__class__(client.app, base_url="https://testserver"), "hr.konfig")
    r = conf.client.post(
        "/api/internal/v1/admin/form-fields",
        json={
            "key": "fuehrerschein",
            "label": "Führerschein Klasse B vorhanden?",
            "type": "checkbox",
            "required": True,
        },
    )
    assert r.status_code == 201, r.text
    job = create_published(hr, org["care"].id)
    cfg = form(client, job["public_slug"])
    assert [f["key"] for f in cfg["fields"]] == ["fuehrerschein"]
    r = submit(client, job["public_slug"], cfg=cfg)
    assert r.status_code == 400 and "custom.fuehrerschein" in r.json()["field_errors"]
    r = submit(client, job["public_slug"], cfg=cfg, custom={"fuehrerschein": True, "unbekannt": "x"})
    assert r.status_code == 201
    from app.models import Application

    assert db.execute(select(Application.custom_fields)).scalar() == {"fuehrerschein": True}


def test_spam_protection(db, hr, org, client):  # noqa: F811
    job = create_published(hr, org["care"].id)
    r = submit(client, job["public_slug"], website="http://spam.example.invalid")
    assert r.status_code == 400 and r.json()["code"] == "rejected"
    set_settings(db, form_min_fill_seconds=30)
    r = submit(client, job["public_slug"])
    assert r.status_code == 400 and r.json()["code"] == "too_fast"
    r = submit(client, job["public_slug"], form_token="123.abc")
    assert r.status_code == 400 and r.json()["code"] == "form_expired"


def test_outdated_privacy_notice_rejected(db, hr, org, client):  # noqa: F811
    job = create_published(hr, org["care"].id)
    r = submit(client, job["public_slug"], privacy_notice_id=str(uuid.uuid4()))
    assert r.status_code == 400 and r.json()["code"] == "privacy_outdated"


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        ("programm.pdf", b"MZ\x90\x00" + b"\x00" * 100, "Zulässig sind"),  # ausführbare Datei, umbenannt
        ("bild.pdf", b"\x89PNG\r\n\x1a\n" + b"\x00" * 50, "Dateiendung"),  # Inhalt passt nicht zur Endung
        ("leer.pdf", b"", "leer"),
        ("makro.docx", docx_bytes({"word/vbaProject.bin": b"\x00" * 10}), "Makros"),
        ("kaputt.docx", b"PK\x03\x04kaputt", "kein gültiges Word"),
        ("seite.html", b"<html><script>alert(1)</script></html>", "Zulässig sind"),
    ],
)
@pytest.mark.at("AT-03")
def test_upload_content_validation(client, name, data, message):
    """AT-03: Dateityp wird am Inhalt geprüft, nicht an Endung oder angegebenem MIME-Typ."""
    r = upload(client, uuid.uuid4(), name=name, data=data)
    assert r.status_code == 400, r.text
    assert message in r.json()["message"]


@pytest.mark.at("AT-03")
def test_upload_size_limits(db, client):
    set_settings(db, upload_max_file_mb=1, upload_max_total_mb=2)
    key = uuid.uuid4()
    big = PDF_BYTES + b"0" * (1024 * 1024)
    r = upload(client, key, data=big)
    assert r.status_code == 400 and "größer als 1 MB" in r.json()["message"]
    chunk = PDF_BYTES + b"0" * (900 * 1024)
    assert upload(client, key, data=chunk).status_code == 201
    assert upload(client, key, data=chunk).status_code == 201
    r = upload(client, key, data=chunk)
    assert r.status_code == 400


def test_upload_tokens_bound_to_submission(db, hr, org, client):  # noqa: F811
    job = create_published(hr, org["care"].id)
    foreign = upload(client, uuid.uuid4()).json()["token"]
    r = submit(client, job["public_slug"], docs=[foreign])
    assert r.status_code == 400 and r.json()["code"] == "upload_expired"


def test_staging_cleanup(db, client, documents_dir):
    from app.models import ApplicationDocument
    from app.services.documents import cleanup_staging

    upload(client, uuid.uuid4())
    doc = db.execute(select(ApplicationDocument)).scalar_one()
    doc.staging_expires_at = utcnow() - timedelta(minutes=1)
    db.commit()
    assert cleanup_staging(db) == 1
    assert db.execute(select(ApplicationDocument)).first() is None
    assert not any(p.is_file() for p in documents_dir.rglob("*"))


def _app_with_docs(client, slug, files):  # noqa: ANN001, ANN201
    key = uuid.uuid4()
    tokens = []
    for name, data, cat in files:
        r = upload(client, key, name=name, data=data, category=cat)
        assert r.status_code == 201, r.text
        tokens.append(r.json()["token"])
    r = submit(client, slug, key=key, docs=tokens)
    assert r.status_code == 201, r.text
    return r.json()["number"]


@pytest.mark.at("AT-04")
def test_virus_scan_quarantine_and_download(db, hr, org, client, documents_dir):  # noqa: F811
    """AT-04, AT-44: Infizierte Datei in Quarantäne, ungeprüfte/gesperrte Dateien nicht abrufbar."""
    needs_clamav()
    from app.models import Application, ApplicationDocument, Task
    from app.services.documents import scan_pending

    job = create_published(hr, org["care"].id)
    number = _app_with_docs(
        client,
        job["public_slug"],
        [
            ("lebenslauf.pdf", PDF_BYTES, "lebenslauf"),
            ("zeugnis.docx", docx_bytes({"word/media/x.txt": EICAR}), "zeugnis"),
        ],
    )
    app = db.execute(select(Application).where(Application.number == number)).scalar_one()
    docs = {d.category: d for d in db.execute(select(ApplicationDocument)).scalars()}
    url = f"/api/internal/v1/applications/{app.id}/documents"
    # Vor der Prüfung: gesperrt
    r = hr.client.get(f"{url}/{docs['lebenslauf'].id}/download")
    assert r.status_code == 423 and r.json()["code"] == "document_pending"

    counts = scan_pending(db)
    assert counts["clean"] == 1 and counts["infected"] == 1
    db.expire_all()
    clean, infected = docs["lebenslauf"], docs["zeugnis"]
    db.refresh(clean)
    db.refresh(infected)
    assert clean.scan_status == "clean"
    assert infected.scan_status == "infected" and "Eicar" in (infected.scan_signature or "")
    assert (documents_dir / "quarantine" / infected.storage_key[:2] / infected.storage_key).is_file()
    assert not (documents_dir / "clean" / infected.storage_key[:2] / infected.storage_key).exists()
    task = db.execute(select(Task).where(Task.type == "dokument_pruefung_fehlgeschlagen")).scalar_one()
    assert task.application_id == app.id

    r = hr.client.get(f"{url}/{clean.id}/download")
    assert r.status_code == 200 and r.content == PDF_BYTES
    assert r.headers["content-disposition"].startswith("attachment")
    r = hr.client.get(f"{url}/{infected.id}/download")
    assert r.status_code == 423 and r.json()["code"] == "document_quarantined"
    detail = hr.client.get(f"/api/internal/v1/applications/{app.id}").json()
    assert {d["scan_status"] for d in detail["documents"]} == {"clean", "infected"}


@pytest.mark.at("AT-44")
def test_download_requires_scope(db, hr, org, client, client_factory):  # noqa: F811
    from app.models import Application, ApplicationDocument

    make_user(db, "hr.sued", roles=[("personalabteilung", "org_unit", org["other"].id)])
    other = login(client_factory(), "hr.sued")
    job = create_published(hr, org["care"].id)
    submit(client, job["public_slug"])
    app = db.execute(select(Application)).scalar_one()
    doc = db.execute(select(ApplicationDocument)).scalar_one()
    doc.scan_status = "clean"
    db.commit()
    r = other.client.get(f"/api/internal/v1/applications/{app.id}/documents/{doc.id}/download")
    assert r.status_code == 404
    anon = client.get(f"/api/internal/v1/applications/{app.id}/documents/{doc.id}/download")
    assert anon.status_code == 401


def test_scanner_unavailable_keeps_document_locked(db, hr, org, client, monkeypatch):  # noqa: F811
    from app.core.config import get_settings
    from app.models import ApplicationDocument, Task
    from app.services import documents

    monkeypatch.setattr(get_settings(), "clamav_port", 1)
    job = create_published(hr, org["care"].id)
    submit(client, job["public_slug"])
    for _ in range(documents.MAX_SCAN_ATTEMPTS):
        documents.scan_pending(db)
    doc = db.execute(select(ApplicationDocument)).scalar_one()
    assert doc.scan_status == "error"
    assert db.execute(select(Task).where(Task.type == "dokument_pruefung_fehlgeschlagen")).scalar_one()


def test_initiative_application(db, hr, org, client):  # noqa: F811
    from app.models import Application, EmailMessage

    assert client.get(f"{PORTAL}/info").json()["initiative_enabled"] is False
    assert client.get(f"{PORTAL}/form", params={"initiative": True}).status_code == 404
    set_settings(db, initiative_enabled=True, initiative_org_unit_id=str(org["home"].id))
    cfg = client.get(f"{PORTAL}/form", params={"initiative": True}).json()
    r = submit(client, None, cfg=cfg, job=None, initiative=True, docs=[])
    assert r.status_code == 201, r.text
    app = db.execute(select(Application)).scalar_one()
    assert app.is_initiative and app.job_posting_id is None and app.owning_org_unit_id == org["home"].id
    msg = db.execute(select(EmailMessage).where(EmailMessage.audience == "extern")).scalar_one()
    assert msg.template_key == "eingangsbestaetigung_initiativ"
