"""Phase 4 – Kommunikation (VG-01, EM-01, WF-06, P4-01 bis P4-06): Gespräche mit Kalenderdatei,
Verschieben und Absagen, Gesprächsdokumentation, Zusage und Einstellung, Kommunikationsverlauf,
Vorlagenvorschau und E-Mail bei Zuständigkeitswechsel.

Alle Personen und Bewerbungen sind frei erfunden. Der Mailserver ist ein lokaler Testserver (Simulation).
"""

import email
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.models import EmailMessage, Interview
from tests.api.test_jobs import hr, org  # noqa: F401 – Fixtures
from tests.api.test_mail import configure
from tests.api.test_workflow import API, detail, external_messages, go, in_review, tasks_of
from tests.conftest import login, make_user, set_settings
from tests.smtp_server import SmtpTestServer

FUTURE = date.today() + timedelta(days=14)
LATER = date.today() + timedelta(days=21)


def appointment(day: date = FUTURE, hour: int = 10, **extra):  # noqa: ANN003, ANN201
    return {
        "starts_at": f"{day.isoformat()}T{hour:02d}:00:00+01:00",
        "duration_minutes": 45,
        "location": "Verwaltung, Raum 1 (fiktiv)",
        "contact_name": "Max Beispiel",
        **extra,
    }


@pytest.fixture
def colleague(db, org, client_factory):  # noqa: ANN001, ANN201, F811
    """Zweite Person der Personalabteilung (fiktiv), teilnehmend und für Zuständigkeitswechsel."""
    user = make_user(db, "hr.kollegin", roles=[("personalabteilung", "org_unit", org["home"].id)], first_name="Klara")
    s = login(client_factory(), "hr.kollegin")
    s.user = user
    return s


def mime_parts(raw: bytes) -> dict[str, str]:
    msg = email.message_from_bytes(raw)
    parts: dict[str, str] = {}
    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue
        payload = part.get_payload(decode=True) or b""
        parts[part.get_content_type()] = payload.decode(part.get_content_charset() or "utf-8")
    return parts


def deliver(db, tmp_path):  # noqa: ANN001, ANN201
    from app.services.outbox import dispatch_due

    with SmtpTestServer(tmp_path) as server:
        configure(db, server)
        for _ in range(3):  # Folgeaufträge (z. B. interne Terminmails) entstehen erst nach der Übergabe
            dispatch_due(db)
        return list(server.messages)


def interview_of(db, app_id):  # noqa: ANN001, ANN201
    db.expire_all()
    return db.execute(select(Interview).where(Interview.application_id == app_id)).scalars().all()


def invited(db, hr, org, tmp_path, **extra):  # noqa: ANN001, ANN003, ANN201, F811
    configure(db, None)  # Absenderadresse ist Organisator der Kalenderdatei
    app = in_review(db, hr, org)
    r = go(hr, app.id, "T12", appointment=appointment(**extra))
    assert r.status_code == 200, r.text
    received = deliver(db, tmp_path)
    assert detail(hr, app.id)["status"] == "eingeladen"
    return app, received


def past(db, iv_id):  # noqa: ANN001, ANN201
    db.execute(update(Interview).where(Interview.id == iv_id).values(starts_at=datetime.now(UTC) - timedelta(hours=2)))
    db.commit()


# --------------------------------------------------------------------------- Einladung, Kalenderdatei, Teilnehmende


@pytest.mark.at("AT-16")
def test_invitation_with_calendar_file_and_participants(db, hr, org, colleague, tmp_path):  # noqa: F811
    set_settings(db, app_base_url="https://recruiting.example.org")
    app, received = invited(
        db,
        hr,
        org,
        tmp_path,
        video_url="https://video.example.invalid/raum-42",
        participant_user_ids=[str(colleague.user.id)],
    )
    [iv] = interview_of(db, app.id)
    assert iv.status == "geplant" and not iv.invitation_pending and iv.ics_sequence == 0
    # Bewerbermail mit Kalenderdatei (METHOD:REQUEST, stabile UID)
    to_applicant = [m for m in received if app.email in m.rcpt_tos]
    assert len(to_applicant) == 1
    parts = mime_parts(to_applicant[0].content)
    ics = parts["text/calendar"]
    assert "METHOD:REQUEST" in ics and f"UID:{iv.ics_uid}" in ics and "SEQUENCE:0" in ics
    assert "DTSTART:" in ics and ics.count("BEGIN:VEVENT") == 1 and "\r\n" in ics
    assert "raum-42" in parts["text/plain"]
    # Teilnehmende Person: interne Mail mit eigener Kalenderdatei, ohne Namen der Bewerberin
    internal = [m for m in received if colleague.user.email in m.rcpt_tos]
    assert len(internal) == 1
    iparts = mime_parts(internal[0].content)
    assert app.last_name not in iparts["text/plain"] and app.last_name not in iparts["text/calendar"]
    assert f"UID:intern-{iv.ics_uid}" in iparts["text/calendar"]
    assert any(app.number in n["text"] for n in colleague.client.get("/api/internal/v1/notifications").json())
    # Akte zeigt den Termin mit Teilnehmenden (mit Profilbild-Verweis, OE-32)
    d = detail(hr, app.id)
    assert d["interviews"][0]["participants"][0]["id"] == str(colleague.user.id)
    assert d["interviews"][0]["video_url"] == "https://video.example.invalid/raum-42"
    # Kalender und Kennzahl
    cal = hr.client.get("/api/internal/v1/calendar", params={"month": FUTURE.strftime("%Y-%m")}).json()
    assert any(e["kind"] == "gespraech" and e["application_id"] == str(app.id) for e in cal)
    assert hr.client.get("/api/internal/v1/dashboard").json()["upcoming_interviews"] == 0
    db.execute(update(Interview).where(Interview.id == iv.id).values(starts_at=datetime.now(UTC) + timedelta(days=2)))
    db.commit()
    assert hr.client.get("/api/internal/v1/dashboard").json()["upcoming_interviews"] == 1
    assert colleague.client.get("/api/internal/v1/dashboard").json()["upcoming_interviews"] == 1


def test_appointment_validation(db, hr, org):  # noqa: F811
    app = in_review(db, hr, org)
    yesterday = date.today() - timedelta(days=1)
    assert go(hr, app.id, "T12", appointment=appointment(yesterday)).status_code == 400
    r = go(hr, app.id, "T12", appointment=appointment(video_url="http://unsicher.example.invalid"))
    assert r.status_code == 400
    r = go(hr, app.id, "T12", appointment=appointment(participant_user_ids=["00000000-0000-7000-8000-000000000000"]))
    assert r.status_code == 400
    assert not interview_of(db, app.id)


# --------------------------------------------------------------------------- Verschieben und Absagen


@pytest.mark.at("AT-39")
def test_reschedule_sends_updated_calendar_file(db, hr, org, colleague, tmp_path):  # noqa: F811
    app, _ = invited(db, hr, org, tmp_path, participant_user_ids=[str(colleague.user.id)])
    [iv] = interview_of(db, app.id)
    url = f"{API}/{app.id}/interviews/{iv.id}/reschedule"
    body = {
        "expected_version": iv.version,
        "appointment": appointment(LATER, 14, participant_user_ids=[str(colleague.user.id)]),
    }
    preview = hr.client.post(url + "/preview", json=body)
    assert preview.status_code == 200 and "14:00" in preview.json()["body"]
    # veraltete Version wird abgewiesen
    assert hr.client.post(url, json={**body, "expected_version": iv.version + 5}).status_code == 409
    r = hr.client.post(url, json=body)
    assert r.status_code == 200, r.text
    received = deliver(db, tmp_path)
    [iv] = interview_of(db, app.id)
    assert iv.ics_sequence == 1 and iv.starts_at.date() == LATER
    msg = next(m for m in received if app.email in m.rcpt_tos)
    ics = mime_parts(msg.content)["text/calendar"]
    assert f"UID:{iv.ics_uid}" in ics and "SEQUENCE:1" in ics and "METHOD:REQUEST" in ics
    assert any(colleague.user.email in m.rcpt_tos for m in received)
    assert detail(hr, app.id)["status"] == "eingeladen"


def test_cancel_appointment_returns_to_review(db, hr, org, tmp_path):  # noqa: F811
    app, _ = invited(db, hr, org, tmp_path)
    assert go(hr, app.id, "T18").status_code == 400  # Grund ist Pflicht
    r = go(hr, app.id, "T18", reason="Terminkollision (fiktiv)")
    assert r.status_code == 200 and r.json()["status"] == "in_pruefung"
    [iv] = interview_of(db, app.id)
    assert iv.status == "abgesagt" and iv.cancelled_at is not None
    received = deliver(db, tmp_path)
    ics = mime_parts(next(m for m in received if app.email in m.rcpt_tos).content)["text/calendar"]
    assert "METHOD:CANCEL" in ics and "STATUS:CANCELLED" in ics and f"UID:{iv.ics_uid}" in ics


def test_withdrawal_cancels_planned_interview(db, hr, org, tmp_path):  # noqa: F811
    app, _ = invited(db, hr, org, tmp_path)
    r = go(
        hr,
        app.id,
        "T23",
        reason="Rückzug per Telefon (fiktiv)",
        channel="Telefon",
        occurred_on=date.today().isoformat(),
    )
    assert r.status_code == 200, r.text
    [iv] = interview_of(db, app.id)
    assert iv.status == "abgesagt"


# --------------------------------------------------------------------------- Gespräch bis Einstellung


@pytest.mark.at("AT-17")
def test_interview_to_hire(db, hr, org, tmp_path):  # noqa: F811
    app, _ = invited(db, hr, org, tmp_path)
    [iv] = interview_of(db, app.id)
    # vor dem Termin kann das Gespräch nicht dokumentiert werden
    keys = {t["key"] for t in detail(hr, app.id)["workflow"]["transitions"]}
    assert "T17" not in keys and "T18" in keys
    assert go(hr, app.id, "T17", interview_id=str(iv.id), result="positiv").status_code in (400, 409)
    past(db, iv.id)
    r = go(hr, app.id, "T17", interview_id=str(iv.id), result="positiv", notes="Sehr gutes Gespräch (fiktiv)")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "gespraech_durchgefuehrt"
    assert tasks_of(db, app.id, "abschliessende_entscheidung")
    [iv] = interview_of(db, app.id)
    assert iv.status == "durchgefuehrt" and iv.result == "positiv" and iv.recorded_by is not None
    # Notiz nachträglich korrigieren
    r = hr.client.put(
        f"{API}/{app.id}/interviews/{iv.id}/record",
        json={"expected_version": iv.version, "result": "positiv", "notes": "Ergänzt (fiktiv)"},
    )
    assert r.status_code == 200, r.text
    assert detail(hr, app.id)["interviews"][0]["notes"] == "Ergänzt (fiktiv)"

    assert go(hr, app.id, "T19").json()["status"] == "in_entscheidungsfindung"
    # Zusage: Eintrittsdatum darf nicht in der Vergangenheit liegen
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    assert go(hr, app.id, "T21", start_date=yesterday).status_code == 400
    start = (date.today() + timedelta(days=45)).isoformat()
    preview = hr.client.post(
        f"{API}/{app.id}/transitions/T21/preview", json={"expected_version": 0, "start_date": start}
    )
    assert preview.status_code == 200 and preview.json()["template_key"] == "zusage"
    r = go(hr, app.id, "T21", start_date=start)
    assert r.status_code == 200 and r.json()["pending_transition"]["to"] == "zusage_erteilt"
    deliver(db, tmp_path)
    d = detail(hr, app.id)
    assert d["status"] == "zusage_erteilt" and d["start_date"] == start
    assert not tasks_of(db, app.id, "abschliessende_entscheidung")
    # Einstellung erfassen
    assert go(hr, app.id, "T22").status_code == 400
    r = go(hr, app.id, "T22", start_date=start)
    assert r.status_code == 200 and r.json()["status"] == "eingestellt"
    assert detail(hr, app.id)["history"][-1]["transition_key"] == "T22"


def test_second_interview_from_decision(db, hr, org, tmp_path):  # noqa: F811
    app, _ = invited(db, hr, org, tmp_path)
    [iv] = interview_of(db, app.id)
    past(db, iv.id)
    assert go(hr, app.id, "T17", interview_id=str(iv.id), result="offen").status_code == 200
    r = go(hr, app.id, "T20", appointment=appointment(LATER))
    assert r.status_code == 200 and r.json()["pending_transition"]["to"] == "eingeladen"
    deliver(db, tmp_path)
    assert detail(hr, app.id)["status"] == "eingeladen"
    assert len(interview_of(db, app.id)) == 2


# --------------------------------------------------------------------------- Kommunikationsverlauf (P4-03)


def test_manual_message_and_resend(db, hr, org, tmp_path):  # noqa: F811
    app = in_review(db, hr, org)
    preview = hr.client.post(f"{API}/{app.id}/messages/preview", json={"template_key": "zwischenbescheid"})
    assert preview.status_code == 200, preview.text
    assert app.first_name in preview.json()["body"]
    assert hr.client.post(f"{API}/{app.id}/messages/preview", json={"template_key": "absage"}).status_code == 400
    version = detail(hr, app.id)["version"]
    r = hr.client.post(
        f"{API}/{app.id}/messages",
        json={
            "template_key": "zwischenbescheid",
            "expected_version": version,
            "subject": "Ihre Bewerbung – Zwischenstand",
            "body": "Guten Tag, wir melden uns in Kürze. (fiktiv)",
        },
    )
    assert r.status_code == 201, r.text
    assert detail(hr, app.id)["status"] == "in_pruefung"  # kein Statuswechsel
    # Platzhalter im bearbeiteten Text werden nicht roh versendet
    r = hr.client.post(
        f"{API}/{app.id}/messages",
        json={"template_key": "zwischenbescheid", "expected_version": version, "subject": "x", "body": "{{vorname}}"},
    )
    assert r.status_code == 400
    deliver(db, tmp_path)
    [msg] = [m for m in external_messages(db, app.id) if m.template_key == "zwischenbescheid"]
    assert msg.status == "an_smtp_uebergeben"
    # Fehlgeschlagene Nachrichten werden über „Erneut versuchen“ behandelt, nicht über „Erneut senden“
    r = hr.client.post(f"{API}/{app.id}/messages/{msg.id}/requeue")
    assert r.status_code == 409
    r = hr.client.post(f"{API}/{app.id}/messages/{msg.id}/resend")
    assert r.status_code == 201, r.text
    assert r.json()["is_copy"] and r.json()["created_by"]
    received = deliver(db, tmp_path)
    assert len([m for m in received if app.email in m.rcpt_tos]) == 1
    history = detail(hr, app.id)["messages"]
    assert len([m for m in history if m["template_key"] == "zwischenbescheid"]) == 2
    assert all(m["body_text"] for m in history)


def test_communication_needs_permission(db, hr, org, client_factory):  # noqa: F811
    from tests.api.test_workflow import assign, member

    app = in_review(db, hr, org)
    user = make_user(db, "fb.ohne", roles=[("fachbereichsleitung", "assigned", None)])
    member(db, user, org["care"], "verantwortlich")
    fb = login(client_factory(), "fb.ohne")
    assert assign(hr, app.id, {"user_id": str(user.id)}).status_code == 200
    r = fb.client.post(f"{API}/{app.id}/messages/preview", json={"template_key": "zwischenbescheid"})
    assert r.status_code in (403, 404)
    d = detail(fb, app.id)
    assert d["can_send_messages"] is False and d["can_manage_interviews"] is False


# --------------------------------------------------------------------------- Vorlagen (P4-01)


def test_template_preview_with_sample_data(db, hr):  # noqa: F811
    catalog = hr.client.get("/api/internal/v1/admin/email-templates").json()
    tpl = next(t for t in catalog["templates"] if t["key"] == "terminverschiebung")
    url = f"/api/internal/v1/admin/email-templates/{tpl['id']}/preview"
    r = hr.client.post(url, json={"subject": tpl["subject"], "body_text": tpl["body_text"]})
    assert r.status_code == 200, r.text
    assert "Musterfrau" in r.json()["body"] and "{{" not in r.json()["body"]
    r = hr.client.post(url, json={"subject": tpl["subject"], "body_text": "Ohne Pflichtplatzhalter"})
    assert r.status_code == 400
    r = hr.client.post(url, json={"subject": "x", "body_text": tpl["body_text"] + " {{link}}"})
    assert r.status_code == 400  # interne Platzhalter nicht in Bewerbermails
    assert {"videolink", "eintrittsdatum"} <= set(catalog["placeholders"])


# --------------------------------------------------------------------------- E-Mail bei Zuständigkeit (P4-06)


def test_new_responsible_person_is_informed(db, hr, org, colleague):  # noqa: F811
    set_settings(db, app_base_url="https://recruiting.example.org")
    app = in_review(db, hr, org)
    version = detail(hr, app.id)["version"]
    r = hr.client.patch(
        f"{API}/{app.id}",
        json={"expected_version": version, "responsible_hr_user_id": str(colleague.user.id), "reason": "Urlaub"},
    )
    assert r.status_code == 200, r.text
    db.expire_all()
    [msg] = db.execute(select(EmailMessage).where(EmailMessage.template_key == "interne_zuweisung")).scalars().all()
    assert msg.to_address == colleague.user.email and msg.audience == "intern"
    assert f"/app/bewerbungen/{app.id}" in msg.body_text and app.last_name not in msg.body_text
    assert any(app.number in n["text"] for n in colleague.client.get("/api/internal/v1/notifications").json())


def test_responsible_without_base_url_gets_notification_only(db, hr, org, colleague):  # noqa: F811
    set_settings(db, app_base_url="")
    app = in_review(db, hr, org)
    version = detail(hr, app.id)["version"]
    r = hr.client.patch(
        f"{API}/{app.id}",
        json={"expected_version": version, "responsible_hr_user_id": str(colleague.user.id), "reason": "Urlaub"},
    )
    assert r.status_code == 200
    db.expire_all()
    assert not db.execute(select(EmailMessage).where(EmailMessage.template_key == "interne_zuweisung")).first()
    assert any(app.number in n["text"] for n in colleague.client.get("/api/internal/v1/notifications").json())


# --------------------------------------------------------------------------- Kalenderdatei (Einheit)


def test_ics_escaping_and_folding():
    from app.services import ics

    text = ics.build(
        uid="abc@vamireo-recruiting",
        sequence=2,
        starts_at=datetime(2026, 12, 15, 9, 0, tzinfo=UTC),
        duration_minutes=30,
        summary="Gespräch; Raum, Nord",
        location="Straße 1\nHaus " + "x" * 120,
    )
    lines = text.split("\r\n")
    assert "SUMMARY:Gespräch\\; Raum\\, Nord" in text
    assert all(len(line.encode()) <= 75 for line in lines)
    assert "DTSTART:20261215T090000Z" in text and "DTEND:20261215T093000Z" in text
    assert "SEQUENCE:2" in text and "METHOD:PUBLISH" in text
