"""E-Mail-Eingang (0.5.2, BW-04, OE-52): Abruf per IMAP, Übernahme per Klick, Zuordnen, Verwerfen.

Der Mailserver ist ein lokaler IMAP-Testserver mit eigener Test-CA (deploy/test-imap) – eine Simulation,
kein Test gegen das reale Kopano-Postfach des Auftraggebers. Alle Nachrichten sind fiktiv.
"""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.time import utcnow
from tests.api.test_intake import needs_clamav
from tests.api.test_jobs import create_published, hr, org  # noqa: F401 – Fixtures
from tests.conftest import EICAR, PDF_BYTES, docx_bytes, login, make_application, make_user, set_settings
from tests.imap_server import PASSWORD, USER, ImapTestServer, make_mail

ADMIN = "/api/internal/v1/admin/mail-intake"
INBOX = "/api/internal/v1/mail-intake"
MANUAL = "/api/internal/v1/applications/manual"
DONE = "VAMIREO-uebernommen"


@pytest.fixture(autouse=True)
def quick_form(db):  # noqa: ANN001
    set_settings(db, form_min_fill_seconds=0)


def configure(db, server: ImapTestServer, **over):  # noqa: ANN001, ANN003, ANN201
    from app.core.crypto import encrypt_secret
    from app.services import mail_intake

    cfg = mail_intake.get_config(db)
    cfg.enabled = True
    cfg.host = "localhost"
    cfg.port = server.port
    cfg.security = "tls" if server.implicit_tls else "starttls"
    cfg.username = USER
    cfg.password_enc = encrypt_secret(over.pop("password", PASSWORD), mail_intake.password_context())
    cfg.ca_certificates_pem = server.ca_pem
    cfg.timeout_seconds = 5
    for key, value in over.items():
        setattr(cfg, key, value)
    db.commit()
    return cfg


def fetch(db):  # noqa: ANN001, ANN201
    from app.services import mail_intake

    return mail_intake.fetch(db)


def application_mail() -> bytes:
    return make_mail(
        attachments=[
            ("Lebenslauf Frieda.pdf", "application/pdf", PDF_BYTES),
            (
                "Anschreiben.docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                docx_bytes(),
            ),
            ("Unterlagen.zip", "application/zip", b"PK\x05\x06" + b"\0" * 18),
        ]
    )


# --------------------------------------------------------------------------- Zerlegen


def test_parse_plain_html_inline_and_dates():
    from app.services import mail_intake

    raw = make_mail(
        body="",
        html="<html><head><style>p{color:red}</style></head><body><p>Guten Tag,</p><p>anbei&nbsp;meine "
        "Bewerbung.<br>Viele Grüße</p><script>alert(1)</script></body></html>",
        message_id=None,
        date=False,
    )
    parsed = mail_intake.parse(raw)
    assert parsed.body_text == "Guten Tag,\nanbei meine Bewerbung.\nViele Grüße"
    assert "alert" not in parsed.body_text and "color" not in parsed.body_text
    assert parsed.from_address == "frieda.fiktiva@example.org" and parsed.from_name == "Frieda Fiktiva"
    assert abs((parsed.received_at - utcnow()).total_seconds()) < 60  # ohne Date: Abrufzeitpunkt
    # Ohne Message-ID dient der Inhalt als Schlüssel; gleiche Nachricht, gleicher Schlüssel
    assert mail_intake.parse(raw).message_key == parsed.message_key

    # Eingebettete Signaturbilder sind keine Anhänge; Datum in der Zukunft wird nicht übernommen
    from email.message import EmailMessage
    from email.utils import format_datetime

    msg = EmailMessage()
    msg["From"] = "kein-name@example.org"
    msg["Subject"] = "Initiativbewerbung"
    msg["Date"] = format_datetime(utcnow() + timedelta(days=2))
    msg["Message-ID"] = "<fiktiv-1@example.org>"
    msg.set_content("Text")
    msg.add_alternative("<p>Text <img src='cid:logo'></p>", subtype="html")
    msg.get_payload()[1].add_related(b"\x89PNG\r\n\x1a\n", maintype="image", subtype="png", cid="<logo>")
    msg.add_attachment(PDF_BYTES, maintype="application", subtype="pdf", filename="zeugnis.pdf")
    parsed = mail_intake.parse(msg.as_bytes())
    assert [a.filename for a in parsed.attachments] == ["zeugnis.pdf"]
    assert parsed.received_at <= utcnow() and parsed.from_name is None


# --------------------------------------------------------------------------- Abruf


def test_fetch_over_imaps_moves_messages_and_checks_attachments(db, hr, tmp_path):  # noqa: F811
    from app.models import ApplicationDocument, AuditEntry, InboundMail

    with ImapTestServer(tmp_path) as server:
        configure(db, server)
        server.store.add(application_mail())
        server.store.add(make_mail(subject="Newsletter (fiktiv)", attachments=[]))
        from app.services import mail_intake

        version = mail_intake.get_config(db).version
        result = fetch(db)
        assert result.ok and result.imported == 2, result.message
        assert server.folder("INBOX") == [] and len(server.folder(DONE)) == 2
        mails = db.execute(select(InboundMail).order_by(InboundMail.created_at)).scalars().all()
        assert {m.status for m in mails} == {"neu"}
        app_mail = next(m for m in mails if m.subject and m.subject.startswith("Bewerbung"))
        docs = (
            db.execute(select(ApplicationDocument).where(ApplicationDocument.inbound_mail_id == app_mail.id))
            .scalars()
            .all()
        )
        assert sorted(d.detected_type for d in docs) == ["docx", "pdf"]
        assert {d.scan_status for d in docs} == {"pending"} and all(d.application_id is None for d in docs)
        assert app_mail.rejected_attachments == [
            {"filename": "Unterlagen.zip", "reason": app_mail.rejected_attachments[0]["reason"]}
        ]
        assert "PDF, DOCX" in app_mail.rejected_attachments[0]["reason"]

        # Dieselbe Nachricht erneut im Posteingang (z. B. zurückverschoben): kein zweiter Eintrag
        server.store.add(server.folder(DONE)[0].data)
        again = fetch(db)
        assert again.ok and again.imported == 0 and again.skipped == 1
        assert db.query(InboundMail).count() == 2

        cfg = mail_intake.get_config(db)
        db.refresh(cfg)
        assert cfg.last_fetch_ok is True and cfg.last_fetch_count == 0
        # Der Abrufstatus erhöht die Version nicht (sonst Konflikt beim Speichern der Einstellungen)
        assert cfg.version == version
        # Protokoll ohne Absender, Betreff oder Text
        entries = db.execute(select(AuditEntry).where(AuditEntry.action == "mail_intake.received")).scalars().all()
        assert len(entries) == 2
        assert all("example.org" not in str(e.details) and "Bewerbung" not in str(e.details) for e in entries)

    # Nicht berechtigt: Administration sieht keine Nachrichten
    assert hr.client.get(INBOX).json()["open_count"] == 2


def test_fetch_starttls_without_move_and_delete_mode(db, tmp_path):  # noqa: ANN001
    with ImapTestServer(tmp_path, implicit_tls=False) as server:
        server.store.move_supported = False
        server.store.uidplus = False
        configure(db, server)
        server.store.add(make_mail())
        assert fetch(db).imported == 1
        # Ohne MOVE: kopieren, als gelöscht markieren, löschen
        assert server.folder("INBOX") == [] and len(server.folder(DONE)) == 1

    with ImapTestServer(tmp_path / "zwei", implicit_tls=False) as server:
        configure(db, server, processed_action="delete")
        server.store.add(make_mail(subject="Zweite Bewerbung"))
        assert fetch(db).imported == 1
        assert server.folder("INBOX") == [] and DONE not in server.store.folders


def test_tls_certificate_and_password_are_checked(db, tmp_path):  # noqa: ANN001
    from app.models import InboundMail

    with ImapTestServer(tmp_path) as server:
        server.store.add(make_mail())
        other = ImapTestServer(tmp_path / "fremd")  # andere Test-CA
        configure(db, server, ca_certificates_pem=other.ca_pem)
        result = fetch(db)
        assert not result.ok and "TLS-Zertifikat ungültig" in result.message
        configure(db, server, password="Falsches-Passwort-9")
        result = fetch(db)
        assert not result.ok and "Falsches-Passwort-9" not in result.message and PASSWORD not in result.message
        assert server.store.logins == 0 and len(server.folder("INBOX")) == 1
        assert db.query(InboundMail).count() == 0
        # Falscher Ordner
        configure(db, server, folder="Gibt-es-nicht")
        assert "nicht gefunden" in fetch(db).message


def test_oversized_message_stays_in_mailbox_in_delete_mode(db, tmp_path, monkeypatch):  # noqa: ANN001
    from app.models import InboundMail
    from app.services import mail_intake

    monkeypatch.setattr(mail_intake, "_max_message_bytes", lambda _db: 500)
    with ImapTestServer(tmp_path) as server:
        configure(db, server, processed_action="delete")
        server.store.add(application_mail())
        assert fetch(db).imported == 1
        mail = db.execute(select(InboundMail)).scalar_one()
        assert mail.subject and mail.rejected_attachments[0]["filename"] == "(gesamte Nachricht)"
        assert len(server.folder("INBOX")) == 1  # bleibt unverändert im Postfach
        assert fetch(db).imported == 0 and db.query(InboundMail).count() == 1


def test_disabled_config_does_nothing(db):  # noqa: ANN001
    result = fetch(db)
    assert result.ok and result.imported == 0 and "ausgeschaltet" in result.message


# --------------------------------------------------------------------------- Konfiguration


def test_admin_config_api(admin, hr, db, tmp_path):  # noqa: F811
    from app.models import AuditEntry

    cfg = admin.client.get(ADMIN).json()
    assert cfg["enabled"] is False and cfg["password_set"] is False and cfg["processed_folder"] == DONE
    assert hr.client.get(ADMIN).status_code == 403
    # Administratoren sehen den Eingang nicht (keine fachlichen Rechte)
    assert admin.client.get(INBOX).status_code == 403
    body = {
        "version": cfg["version"],
        "enabled": True,
        "host": "localhost",
        "port": 993,
        "security": "tls",
        "username": USER,
        "folder": "INBOX",
        "processed_action": "move",
        "processed_folder": DONE,
        "ca_certificates_pem": "",
        "timeout_seconds": 10,
    }
    r = admin.client.put(ADMIN, json=body)
    assert r.status_code == 400 and r.json()["field_errors"]["password"] == "Pflichtfeld"
    assert admin.client.put(ADMIN, json={**body, "password": "x", "folder": "Eingang/Ü"}).status_code == 422
    assert admin.client.put(ADMIN, json={**body, "password": "x", "processed_folder": "inbox"}).status_code == 422
    with ImapTestServer(tmp_path) as server:
        r = admin.client.put(
            ADMIN, json={**body, "password": PASSWORD, "port": server.port, "ca_certificates_pem": server.ca_pem}
        )
        assert r.status_code == 200, r.text
        out = r.json()
        assert out["password_set"] is True and "password" not in out and PASSWORD not in r.text
        server.store.add(make_mail())
        test = admin.client.post(f"{ADMIN}/test").json()
        assert test == {"ok": True, "message": "Verbindung erfolgreich. Im Ordner „INBOX“ liegen 1 Nachricht."}
        assert len(server.folder("INBOX")) == 1  # der Test ruft nichts ab
    assert admin.client.post(f"{ADMIN}/fetch").status_code == 202
    actions = set(db.execute(select(AuditEntry.action)).scalars())
    assert {"config.mail_intake.updated", "config.mail_intake.tested"} <= actions


# --------------------------------------------------------------------------- Bearbeitung


def _import(db, tmp_path, raw: bytes):  # noqa: ANN001, ANN202
    with ImapTestServer(tmp_path) as server:
        configure(db, server)
        server.store.add(raw)
        assert fetch(db).imported == 1


def test_takeover_creates_application_and_clears_message(db, hr, org, tmp_path):  # noqa: F811
    from app.models import Application, ApplicationDocument, InboundMail

    job = create_published(hr, org["care"].id)
    _import(db, tmp_path, application_mail())
    listing = hr.client.get(INBOX).json()
    assert listing["open_count"] == 1
    item = listing["items"][0]
    assert item["attachment_count"] == 2 and item["rejected_count"] == 1
    detail = hr.client.get(f"{INBOX}/{item['id']}").json()
    assert "anbei meine Unterlagen" in detail["body_text"]
    assert [j["id"] for j in detail["suggested_jobs"]] == [job["id"]]  # Stellentitel im Betreff
    pdf = next(a for a in detail["attachments"] if a["detected_type"] == "pdf")
    docx = next(a for a in detail["attachments"] if a["detected_type"] == "docx")
    # Ungeprüfte Anhänge lassen sich nicht öffnen
    assert hr.client.get(f"{INBOX}/{item['id']}/attachments/{pdf['id']}/download").status_code == 409

    body = {
        "submission_key": str(uuid.uuid4()),
        "job_posting_id": job["id"],
        "source": "email",
        "source_detail": "bewerbung@ (E-Mail-Eingang)",
        "received_at": detail["received_at"],
        "first_name": "Frieda",
        "last_name": "Fiktiva",
        "email": detail["from_address"],
        "privacy_provided": False,
        "send_confirmation": False,
        "inbound_mail_id": item["id"],
        "mail_documents": [{"id": pdf["id"], "category": "lebenslauf"}],
    }
    assert hr.client.post(MANUAL, json={**body, "source": "post"}).status_code == 400
    r = hr.client.post(MANUAL, json=body)
    assert r.status_code == 201, r.text
    app = db.execute(select(Application)).scalar_one()
    assert app.source == "email" and app.email == "frieda.fiktiva@example.org"
    docs = db.execute(select(ApplicationDocument)).scalars().all()
    assert [(d.application_id, d.category, d.inbound_mail_id) for d in docs] == [(app.id, "lebenslauf", None)]
    mail = db.get(InboundMail, uuid.UUID(item["id"]))
    db.refresh(mail)
    assert mail.status == "uebernommen" and mail.application_id == app.id
    assert mail.subject is None and mail.body_text is None and mail.from_address is None
    assert mail.purge_after is not None
    assert docx["id"] not in {str(d.id) for d in docs}
    # Kein zweites Mal
    assert hr.client.post(MANUAL, json={**body, "submission_key": str(uuid.uuid4())}).status_code == 409
    assert hr.client.get(f"{INBOX}/{item['id']}").status_code == 404
    assert hr.client.get(INBOX).json()["open_count"] == 0


def test_takeover_requires_mail_permission(db, hr, org, tmp_path, client_factory):  # noqa: F811
    job = create_published(hr, org["care"].id)
    _import(db, tmp_path, make_mail())
    mail_id = hr.client.get(INBOX).json()["items"][0]["id"]
    # Eigene Rolle mit manueller Erfassung, aber ohne E-Mail-Eingang
    from app.models import Role, RolePermission

    role = Role(key="erfassung", name="Erfassung (Test)", description="", is_system=False)
    db.add(role)
    db.flush()
    db.add_all([RolePermission(role_id=role.id, permission_key=p) for p in ("application.create_manual", "job.read")])
    db.commit()
    make_user(db, "erfasser", roles=[("erfassung", "global", None)])
    s = login(client_factory(), "erfasser")
    assert s.client.get(INBOX).status_code == 403
    body = {
        "submission_key": str(uuid.uuid4()),
        "job_posting_id": job["id"],
        "source": "email",
        "received_at": utcnow().isoformat(),
        "first_name": "Frieda",
        "last_name": "Fiktiva",
        "inbound_mail_id": mail_id,
    }
    assert s.client.post(MANUAL, json=body).status_code == 403


def test_attach_to_existing_application(db, hr, org, tmp_path, client_factory):  # noqa: F811
    from app.models import ApplicationDocument, InboundMail

    existing = make_application(db, org["care"])
    existing.email = "frieda.fiktiva@example.org"
    db.commit()
    raw = make_mail(
        subject=f"Nachreichung zu {existing.number}",
        attachments=[("Zeugnis.pdf", "application/pdf", PDF_BYTES)],
    )
    _import(db, tmp_path, raw)
    mail_id = hr.client.get(INBOX).json()["items"][0]["id"]
    detail = hr.client.get(f"{INBOX}/{mail_id}").json()
    assert detail["can_attach"] is True
    assert [(a["number"], a["reason"]) for a in detail["suggested_applications"]] == [
        (existing.number, "Bewerbungsnummer in der Nachricht")
    ]
    doc_id = detail["attachments"][0]["id"]

    # Personalabteilung ohne Zuständigkeit für diese Bewerbung: nicht auffindbar
    make_user(db, "hr.sued", roles=[("personalabteilung", "org_unit", org["other"].id)])
    other = login(client_factory(), "hr.sued")
    payload = {"application_id": str(existing.id), "documents": [{"id": doc_id, "category": "zeugnis"}]}
    assert other.client.post(f"{INBOX}/{mail_id}/attach", json=payload).status_code == 404
    assert other.client.get(f"{INBOX}/{mail_id}").json()["suggested_applications"] == []

    r = hr.client.post(f"{INBOX}/{mail_id}/attach", json=payload)
    assert r.status_code == 200, r.text
    assert r.json() == {"application_id": str(existing.id), "number": existing.number, "documents": 1}
    doc = db.get(ApplicationDocument, uuid.UUID(doc_id))
    db.refresh(doc)
    assert doc.application_id == existing.id and doc.category == "zeugnis" and doc.inbound_mail_id is None
    mail = db.get(InboundMail, uuid.UUID(mail_id))
    db.refresh(mail)
    assert mail.status == "zugeordnet" and mail.subject is None
    assert hr.client.post(f"{INBOX}/{mail_id}/attach", json=payload).status_code == 409


def test_discard_restore_and_purge(db, hr, tmp_path, documents_dir):  # noqa: F811
    from app.models import ApplicationDocument, InboundMail
    from app.services import mail_intake

    _import(db, tmp_path, make_mail(attachments=[("lebenslauf.pdf", "application/pdf", PDF_BYTES)]))
    mail_id = hr.client.get(INBOX).json()["items"][0]["id"]
    assert hr.client.post(f"{INBOX}/{mail_id}/discard", json={"reason": "unbekannt"}).status_code == 422
    r = hr.client.post(f"{INBOX}/{mail_id}/discard", json={"reason": "spam"})
    assert r.status_code == 200 and r.json()["discard_label"] == "Spam oder Werbung"
    assert hr.client.get(INBOX).json()["open_count"] == 0
    discarded = hr.client.get(f"{INBOX}?status=verworfen").json()
    assert [m["id"] for m in discarded["items"]] == [mail_id] and discarded["discarded_count"] == 1
    assert hr.client.post(f"{INBOX}/{mail_id}/discard", json={"reason": "spam"}).status_code == 409
    assert hr.client.post(f"{INBOX}/{mail_id}/restore").json()["status"] == "neu"
    hr.client.post(f"{INBOX}/{mail_id}/discard", json={"reason": "keine_bewerbung"})

    files = [f for f in documents_dir.rglob("*") if f.is_file()]
    assert len(files) == 1
    assert mail_intake.purge(db) == 0  # Frist läuft noch
    assert mail_intake.purge(db, utcnow() + timedelta(days=31)) == 1
    assert db.query(InboundMail).count() == 0 and db.query(ApplicationDocument).count() == 0
    assert [f for f in documents_dir.rglob("*") if f.is_file()] == []


def test_attachments_are_scanned_and_infected_ones_blocked(db, hr, org, tmp_path):  # noqa: F811
    needs_clamav()
    from app.models import Task
    from app.services.documents import scan_pending

    _import(
        db,
        tmp_path,
        make_mail(
            attachments=[
                ("lebenslauf.pdf", "application/pdf", PDF_BYTES),
                (
                    "zeugnis.docx",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    docx_bytes({"word/media/x.txt": EICAR}),
                ),
            ]
        ),
    )
    counts = scan_pending(db)
    assert counts["clean"] == 1 and counts["infected"] == 1
    assert db.query(Task).count() == 0  # Sperrvermerk erscheint im E-Mail-Eingang, keine Aufgabe
    mail_id = hr.client.get(INBOX).json()["items"][0]["id"]
    detail = hr.client.get(f"{INBOX}/{mail_id}").json()
    clean = next(a for a in detail["attachments"] if a["scan_status"] == "clean")
    infected = next(a for a in detail["attachments"] if a["scan_status"] == "infected")
    assert detail["blocked_count"] == 1
    r = hr.client.get(f"{INBOX}/{mail_id}/attachments/{clean['id']}/download")
    assert r.status_code == 200 and r.content == PDF_BYTES
    assert hr.client.get(f"{INBOX}/{mail_id}/attachments/{infected['id']}/download").status_code == 409
    job = create_published(hr, org["care"].id)
    body = {
        "submission_key": str(uuid.uuid4()),
        "job_posting_id": job["id"],
        "source": "email",
        "received_at": detail["received_at"],
        "first_name": "Frieda",
        "last_name": "Fiktiva",
        "inbound_mail_id": mail_id,
        "mail_documents": [{"id": infected["id"], "category": "lebenslauf"}],
    }
    r = hr.client.post(MANUAL, json=body)
    assert r.status_code == 400 and "gesperrt" in r.json()["message"]
