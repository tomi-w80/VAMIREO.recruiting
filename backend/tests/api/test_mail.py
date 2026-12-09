"""E-Mail-Versand über die Outbox, Wiederholung, SMTP-Konfiguration (EM-01, AT-06, AT-07, AT-43).

Der Mailserver ist ein lokaler Testserver (aiosmtpd) mit eigener Test-CA – eine Simulation, kein
realer Mailserver des Auftraggebers.
"""

import time
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.time import utcnow
from tests.api.test_intake import submit
from tests.api.test_jobs import create_published, hr, org  # noqa: F401 – Fixtures
from tests.conftest import login, make_user, set_settings
from tests.smtp_server import PASSWORD, USER, SmtpTestServer

SMTP = "/api/internal/v1/admin/smtp"


@pytest.fixture(autouse=True)
def quick_form(db):  # noqa: ANN001
    set_settings(db, form_min_fill_seconds=0)


@pytest.fixture
def it_admin(db, client_factory):  # noqa: ANN001, ANN201
    user = make_user(db, "it.admin", roles=[("administrator", "global", None)], mfa=True)
    return login(client_factory(), "it.admin", totp_secret=user.totp_secret_for_tests)


def configure(db, server: SmtpTestServer | None, *, port=None, password=PASSWORD, security="starttls"):  # noqa: ANN001, ANN201
    from app.core.crypto import encrypt_secret
    from app.services import smtp

    cfg = smtp.get_config(db)
    cfg.enabled = True
    cfg.host = "localhost"
    cfg.port = port or (server.port if server else 1)
    cfg.security = security
    cfg.username = USER
    cfg.password_enc = encrypt_secret(password, smtp.password_context())
    cfg.from_address = "bewerbung@example.org"
    cfg.from_name = "Personalabteilung (Test)"
    cfg.ca_certificates_pem = server.ca_pem if server else ""
    cfg.timeout_seconds = 5
    db.commit()
    return cfg


@pytest.mark.at("AT-06")
def test_confirmation_handed_over_within_60_seconds(db, hr, org, client, tmp_path):  # noqa: F811
    """AT-06: erster Versandversuch binnen 60 s bei verfügbarem SMTP (hier: sofortiger Dispatcher-Lauf)."""
    from app.models import EmailMessage
    from app.services.outbox import dispatch_due

    with SmtpTestServer(tmp_path) as server:
        configure(db, server)
        job = create_published(hr, org["care"].id)
        start = time.monotonic()
        assert submit(client, job["public_slug"]).status_code == 201
        counts = dispatch_due(db)
        elapsed = time.monotonic() - start
        assert counts["sent"] == 1 and elapsed < 60
        msg = db.execute(select(EmailMessage).where(EmailMessage.audience == "extern")).scalar_one()
        assert msg.status == "an_smtp_uebergeben" and msg.handed_over_at is not None
        assert len(server.messages) == 1
        envelope = server.messages[0]
        assert envelope.rcpt_tos == ["frieda.fiktiva@example.org"]
        raw = envelope.content.decode()
        assert msg.message_id_header in raw and "Auto-Submitted: auto-generated" in raw


@pytest.mark.at("AT-07")
def test_smtp_outage_keeps_application_and_retries(db, hr, org, client, tmp_path):  # noqa: F811
    """AT-07: SMTP nicht erreichbar – Bewerbung gespeichert, Nachricht wird begrenzt wiederholt."""
    from app.models import Application, EmailMessage, Task
    from app.services.outbox import dispatch_due

    configure(db, None, port=1)
    job = create_published(hr, org["care"].id)
    assert submit(client, job["public_slug"]).status_code == 201
    app = db.execute(select(Application)).scalar_one()
    msg = db.execute(select(EmailMessage).where(EmailMessage.audience == "extern")).scalar_one()
    for attempt in range(1, msg.max_attempts + 1):
        counts = dispatch_due(db)
        db.refresh(msg)
        assert msg.attempts == attempt
        if attempt < msg.max_attempts:
            assert counts["retry"] == 1 and msg.status == "ausstehend"
            assert msg.next_attempt_at > utcnow()  # gestaffelte Wiederholung, keine Dauerschleife
            assert dispatch_due(db)["retry"] == 0  # nicht vor Fälligkeit
            msg.next_attempt_at = utcnow() - timedelta(seconds=1)
            db.commit()
    assert msg.status == "fehlgeschlagen" and msg.last_error and "Connection" in msg.last_error
    assert PASSWORD not in msg.last_error
    assert dispatch_due(db) == {"sent": 0, "retry": 0, "failed": 0}
    task = db.execute(select(Task).where(Task.type == "versand_fehlgeschlagen")).scalar_one()
    assert task.application_id == app.id
    # Sichtbar für berechtigte Mitarbeiter, inklusive Wiederaufnahme
    detail = hr.client.get(f"/api/internal/v1/applications/{app.id}").json()
    assert detail["messages"][0]["status"] == "fehlgeschlagen" and detail["can_requeue"] is True
    tasks = hr.client.get("/api/internal/v1/tasks").json()
    failed = next(t for t in tasks if t["type"] == "versand_fehlgeschlagen")
    r = hr.client.post(f"/api/internal/v1/applications/{app.id}/messages/{msg.id}/requeue")
    assert r.status_code == 200 and r.json()["status"] == "ausstehend"
    with SmtpTestServer(tmp_path) as server:
        configure(db, server)
        assert dispatch_due(db)["sent"] >= 1
    assert hr.client.post(f"/api/internal/v1/tasks/{failed['id']}/complete").status_code == 204


def test_disabled_smtp_leaves_messages_pending(db, hr, org, client):  # noqa: F811
    from app.models import EmailMessage
    from app.services.outbox import dispatch_due

    job = create_published(hr, org["care"].id)
    submit(client, job["public_slug"])
    assert dispatch_due(db) == {"sent": 0, "retry": 0, "failed": 0}
    msg = db.execute(select(EmailMessage).where(EmailMessage.audience == "extern")).scalar_one()
    assert msg.status == "ausstehend" and msg.attempts == 0


def test_tls_certificate_is_verified(db, hr, org, client, tmp_path):  # noqa: F811
    """Fremde CA bzw. falscher Hostname: kein Versand, kein Rückfall auf unverschlüsselt."""
    from app.models import EmailMessage
    from app.services.outbox import dispatch_due

    with SmtpTestServer(tmp_path) as server:
        cfg = configure(db, server)
        cfg.ca_certificates_pem = ""  # Test-CA nicht hinterlegt
        db.commit()
        job = create_published(hr, org["care"].id)
        submit(client, job["public_slug"])
        assert dispatch_due(db)["retry"] == 1
        msg = db.execute(select(EmailMessage).where(EmailMessage.audience == "extern")).scalar_one()
        assert "Zertifikat" in msg.last_error
        assert server.messages == []


def test_unencrypted_relay_forbids_login(db, tmp_path):
    from app.services import smtp

    cfg = configure(db, None, security="none_internal_relay")
    with pytest.raises(smtp.SmtpError, match="ohne Verschlüsselung"):
        with SmtpTestServer(tmp_path, starttls=False) as server:
            cfg.port = server.port
            smtp.send(cfg, smtp.OutgoingMail("x@example.org", "Test", "Test", "<a@example.org>"))


@pytest.mark.at("AT-43")
def test_smtp_admin_never_returns_password(db, it_admin, tmp_path):
    """AT-43: Konfiguration ohne Klartextgeheimnis; Testversand mit Ergebnis ohne Zugangsdaten."""
    from app.models import AuditEntry

    cfg = it_admin.client.get(SMTP).json()
    assert "password" not in cfg and cfg["password_set"] is False
    with SmtpTestServer(tmp_path) as server:
        body = {
            "version": cfg["version"],
            "enabled": True,
            "host": "localhost",
            "port": server.port,
            "security": "starttls",
            "username": USER,
            "password": "Falsches-Passwort-1",
            "from_address": "bewerbung@example.org",
            "from_name": "Personalabteilung (Test)",
            "reply_to": None,
            "ca_certificates_pem": server.ca_pem,
            "timeout_seconds": 5,
            "max_attempts": 6,
        }
        r = it_admin.client.put(SMTP, json=body)
        assert r.status_code == 200, r.text
        saved = r.json()
        assert saved["password_set"] is True and "Falsches-Passwort-1" not in r.text
        test = it_admin.client.post(f"{SMTP}/test", json={"to": "pruefung@example.org"}).json()
        assert test["ok"] is False and "Falsches-Passwort-1" not in test["message"] and "535" in test["message"]
        r = it_admin.client.put(SMTP, json={**body, "password": PASSWORD, "version": saved["version"]})
        test = it_admin.client.post(f"{SMTP}/test", json={"to": "pruefung@example.org"}).json()
        assert test["ok"] is True, test
        assert len(server.messages) == 1
    # Passwort unverändert lassen (None) und nicht im Audit-Log
    r2 = it_admin.client.put(SMTP, json={**body, "password": None, "version": r.json()["version"]})
    assert r2.json()["password_set"] is True
    logs = " ".join(str(e.details) for e in db.execute(select(AuditEntry)).scalars())
    assert PASSWORD not in logs and "Falsches-Passwort-1" not in logs


def test_smtp_validation(it_admin):
    cfg = it_admin.client.get(SMTP).json()
    base = {
        "version": cfg["version"],
        "enabled": True,
        "host": "relay.example.org",
        "port": 25,
        "security": "none_internal_relay",
        "username": None,
        "from_address": "bewerbung@example.org",
    }
    assert it_admin.client.put(SMTP, json=base).status_code == 422  # ohne ausdrückliche Bestätigung
    assert it_admin.client.put(SMTP, json={**base, "confirm_unencrypted": True}).status_code == 200


def test_smtp_config_requires_system_right(db, hr):  # noqa: F811
    assert hr.client.get(SMTP).status_code == 403


def test_template_editing_rules(db, client_factory):
    make_user(db, "hr.vorlagen", roles=[("personalabteilung", "global", None)])
    s = login(client_factory(), "hr.vorlagen")
    catalog = s.client.get("/api/internal/v1/admin/email-templates").json()
    t = next(t for t in catalog["templates"] if t["key"] == "eingangsbestaetigung")
    url = f"/api/internal/v1/admin/email-templates/{t['id']}"
    r = s.client.put(
        url, json={"version": t["version"], "subject": t["subject"], "body_text": "Hallo {{geburtsdatum}}"}
    )
    assert r.status_code == 400 and "Unbekannte Platzhalter" in r.json()["message"]
    r = s.client.put(
        url, json={"version": t["version"], "subject": t["subject"], "body_text": "Hallo {{vorname}}, danke."}
    )
    assert r.status_code == 400 and "Pflichtplatzhalter" in r.json()["message"]
    # Interne Links gehören nie in Nachrichten an Bewerbende.
    r = s.client.put(
        url, json={"version": t["version"], "subject": t["subject"], "body_text": t["body_text"] + "\n{{link}}"}
    )
    assert r.status_code == 400 and "Nur in internen Nachrichten" in r.json()["message"]
    internal = next(t for t in catalog["templates"] if t["audience"] == "intern")
    assert "{{link}}" in internal["body_text"] or "{{ link }}" in internal["body_text"]
    body = t["body_text"].replace("vielen Dank", "herzlichen Dank")
    r = s.client.put(url, json={"version": t["version"], "subject": t["subject"], "body_text": body})
    assert r.status_code == 200 and r.json()["version"] == t["version"] + 1


@pytest.mark.at("AT-08")
def test_manual_intake(db, hr, org, client_factory):  # noqa: F811
    """AT-08: Manuelle Erfassung mit Herkunft und Eingangsdatum, Bestätigung wählbar, Geltungsbereich geprüft."""
    from app.models import Application, ApplicationDocument, EmailMessage, Task
    from tests.conftest import PDF_BYTES

    job = create_published(hr, org["care"].id)
    key = uuid.uuid4()
    up = hr.client.post(
        "/api/internal/v1/applications/uploads",
        data={"category": "lebenslauf", "submission_key": str(key)},
        files={"file": ("lebenslauf.pdf", PDF_BYTES, "application/pdf")},
    )
    assert up.status_code == 201, up.text
    received = (utcnow() - timedelta(days=3)).isoformat()
    body = {
        "submission_key": str(key),
        "job_posting_id": job["id"],
        "source": "post",
        "source_detail": "Briefpost",
        "received_at": received,
        "first_name": "Bruno",
        "last_name": "Briefschreiber",
        "documents": [up.json()["token"]],
        "privacy_provided": True,
        "send_confirmation": False,
    }
    r = hr.client.post("/api/internal/v1/applications/manual", json=body)
    assert r.status_code == 201, r.text
    app = db.execute(select(Application)).scalar_one()
    assert app.source == "post" and app.email is None and app.created_by_user_id is not None
    assert abs((app.received_at - (utcnow() - timedelta(days=3))).total_seconds()) < 60
    assert app.privacy_notice_id is not None
    assert db.execute(select(EmailMessage).where(EmailMessage.audience == "extern")).first() is None
    assert db.execute(select(Task).where(Task.type == "eingang_pruefen")).scalar_one()
    assert db.execute(select(ApplicationDocument.scan_status)).scalar() == "pending"
    assert hr.client.post("/api/internal/v1/applications/manual", json=body).status_code == 409

    # Mit Bestätigung
    body2 = {
        **body,
        "submission_key": str(uuid.uuid4()),
        "documents": [],
        "email": "bruno@example.org",
        "send_confirmation": True,
        "source": "email",
    }
    assert hr.client.post("/api/internal/v1/applications/manual", json=body2).status_code == 201
    assert db.execute(select(EmailMessage).where(EmailMessage.audience == "extern")).scalar_one()
    # Bestätigung ohne E-Mail-Adresse ist nicht möglich
    bad = {**body2, "submission_key": str(uuid.uuid4()), "email": None}
    assert hr.client.post("/api/internal/v1/applications/manual", json=bad).status_code == 400
    # Eingangsdatum in der Zukunft
    future = {**body2, "submission_key": str(uuid.uuid4()), "received_at": (utcnow() + timedelta(days=1)).isoformat()}
    assert hr.client.post("/api/internal/v1/applications/manual", json=future).status_code == 400

    # Personalabteilung einer anderen Einheit darf hier nicht erfassen
    make_user(db, "hr.sued", roles=[("personalabteilung", "org_unit", org["other"].id)])
    other = login(client_factory(), "hr.sued")
    r = other.client.post(
        "/api/internal/v1/applications/manual",
        json={**body2, "submission_key": str(uuid.uuid4()), "job_posting_id": None, "org_unit_id": str(org["care"].id)},
    )
    assert r.status_code == 403
    r = other.client.post("/api/internal/v1/applications/manual", json={**body2, "submission_key": str(uuid.uuid4())})
    assert r.status_code == 404  # fremde Stelle ist nicht sichtbar


def test_application_list_detail_scope(db, hr, org, client, client_factory):  # noqa: F811
    from app.models import Application

    job = create_published(hr, org["care"].id)
    submit(client, job["public_slug"])
    app = db.execute(select(Application)).scalar_one()
    rows = hr.client.get("/api/internal/v1/applications", params={"job_posting_id": job["id"]}).json()
    assert [r["number"] for r in rows] == [app.number]
    detail = hr.client.get(f"/api/internal/v1/applications/{app.id}").json()
    assert detail["email"] == "frieda.fiktiva@example.org" and detail["history"][0]["transition_key"] == "T01"
    assert detail["privacy_notice_version"] == 1
    lead = make_user(db, "fb.leitung", roles=[("fachbereichsleitung", "assigned", None)])
    assert lead
    s = login(client_factory(), "fb.leitung")
    assert s.client.get(f"/api/internal/v1/applications/{app.id}").status_code == 404
