"""Bewerbungsworkflow Phase 3 (WF-02 bis WF-06, DB-02): Statusmaschine, Zuweisungen, Entscheidungen,
versandgekoppelte Freigaben, Wiedervorlagen, Eskalationen.

Alle Personen und Bewerbungen sind frei erfunden. Der Mailserver ist ein lokaler Testserver (Simulation).
"""

import re
import uuid
from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select, update

from app.core.time import BERLIN, berlin_today, utcnow
from app.models.applications import Application
from tests.api.test_jobs import hr, org  # noqa: F401 – Fixtures
from tests.api.test_mail import configure
from tests.conftest import login, make_application, make_user, set_settings
from tests.smtp_server import SmtpTestServer

API = "/api/internal/v1/applications"


def member(db, user, unit, function="mitarbeiter"):  # noqa: ANN001, ANN201
    from app.models import OrgUnitMember

    db.add(OrgUnitMember(org_unit_id=unit.id, user_id=user.id, function=function))
    db.commit()


@pytest.fixture
def fb(db, org, client_factory):  # noqa: ANN001, ANN201, F811
    """Fachbereichsleitung mit zuweisungsbezogenem Geltungsbereich, Mitglied im Fachbereich Betreuung."""
    user = make_user(db, "fb.leitung", roles=[("fachbereichsleitung", "assigned", None)], first_name="Fenja")
    member(db, user, org["care"], "verantwortlich")
    s = login(client_factory(), "fb.leitung")
    s.user = user
    return s


@pytest.fixture
def fb2(db, org, client_factory):  # noqa: ANN001, ANN201, F811
    user = make_user(db, "fb.werkstatt", roles=[("fachbereichsleitung", "assigned", None)], first_name="Falk")
    member(db, user, org["other"], "verantwortlich")
    s = login(client_factory(), "fb.werkstatt")
    s.user = user
    return s


def detail(s, app_id):  # noqa: ANN001, ANN201
    r = s.client.get(f"{API}/{app_id}")
    assert r.status_code == 200, r.text
    return r.json()


def go(s, app_id, key, **body):  # noqa: ANN001, ANN003, ANN201
    version = body.pop("version", None)
    if version is None:
        version = detail(s, app_id)["version"]
    return s.client.post(f"{API}/{app_id}/transitions/{key}", json={"expected_version": version, **body})


def assign(s, app_id, *targets, **body):  # noqa: ANN001, ANN003, ANN201
    version = detail(s, app_id)["version"]
    return s.client.post(
        f"{API}/{app_id}/assignments", json={"expected_version": version, "targets": list(targets), **body}
    )


def decide(s, app_id, type_, **body):  # noqa: ANN001, ANN003, ANN201
    version = detail(s, app_id)["version"]
    return s.client.post(f"{API}/{app_id}/decisions", json={"expected_version": version, "type": type_, **body})


def tasks_of(db, app_id, type_=None, status="offen"):  # noqa: ANN001, ANN201
    from app.models import Task

    db.expire_all()
    stmt = select(Task).where(Task.application_id == app_id, Task.status == status)
    if type_:
        stmt = stmt.where(Task.type == type_)
    return list(db.execute(stmt).scalars())


def external_messages(db, app_id):  # noqa: ANN001, ANN201
    from app.models import EmailMessage

    db.expire_all()
    return list(
        db.execute(
            select(EmailMessage).where(EmailMessage.application_id == app_id, EmailMessage.audience == "extern")
        ).scalars()
    )


def in_review(db, hr, org):  # noqa: ANN001, ANN201, F811
    app = make_application(db, org["care"])
    assert go(hr, app.id, "T02").status_code == 200
    return app


FUTURE = (date.today() + timedelta(days=14)).isoformat()
APPOINTMENT = {"starts_at": f"{FUTURE}T10:00:00+01:00", "duration_minutes": 45, "location": "Raum 1 (fiktiv)"}


# --------------------------------------------------------------------------- Matrix und Statusmaschine


def test_matrix_document_matches_code():
    """CLAUDE.md Regel 4: Die Übergänge im Code stehen so in docs/WORKFLOW_STATUSMATRIX.md."""
    from app.workflow.transitions import STATUS_LABELS, TRANSITIONS

    doc = (Path(__file__).parents[3] / "docs" / "WORKFLOW_STATUSMATRIX.md").read_text(encoding="utf-8")
    rows = {m.group(1): m.group(0) for m in re.finditer(r"^\| (T\d\d) \|.*$", doc, flags=re.M)}
    for key, t in TRANSITIONS.items():
        assert key in rows, f"{key} fehlt in der Matrix"
        row = rows[key]
        for target in t.targets:
            assert f"`{target}`" in row, f"{key}: Ziel {target} nicht in der Matrix"
        assert t.permission in row, f"{key}: Recht {t.permission} nicht in der Matrix"
        if len(t.sources) < 5:
            for source in t.sources:
                assert f"`{source}`" in row, f"{key}: Ausgang {source} nicht in der Matrix"
    for status in STATUS_LABELS:
        assert f"`{status}`" in doc


@pytest.mark.at("AT-27")
def test_illegal_transitions_are_rejected(db, hr, org, fb):  # noqa: F811
    app = make_application(db, org["care"])
    # Absage aus „Neu eingegangen“ ist nicht vorgesehen
    r = go(hr, app.id, "T14")
    assert r.status_code == 409 and r.json()["current_status"] == "neu_eingegangen"
    # späterer Übergang (Gespräch dokumentieren) ist aus „Neu eingegangen“ nicht zulässig
    assert go(hr, app.id, "T17").status_code == 409
    # unbekannter Übergang
    assert go(hr, app.id, "T99").status_code == 400
    # Fachbereich ohne Zuweisung sieht die Bewerbung nicht (AT-10)
    assert go(fb, app.id, "T02", version=1).status_code == 404
    assert fb.client.get(f"{API}/{app.id}").status_code == 404
    # Status unverändert
    assert detail(hr, app.id)["status"] == "neu_eingegangen"


@pytest.mark.at("AT-26")
def test_optimistic_lock_reports_conflict(db, hr, org):  # noqa: F811
    app = make_application(db, org["care"])
    stale = detail(hr, app.id)["version"]
    assert go(hr, app.id, "T02", version=stale).status_code == 200
    r = go(
        hr,
        app.id,
        "T09",
        version=stale,
        follow_up={"due_date": FUTURE, "reason": "x", "responsible_user_id": str(uuid.uuid4())},
    )
    assert r.status_code == 409
    body = r.json()
    assert body["current_status"] == "in_pruefung"
    assert "zwischenzeitlich" in body["message"] and "In Prüfung" in body["message"]


def test_start_review_sets_responsible_and_closes_intake_task(db, hr, org):  # noqa: F811
    from app.services.tasks import create_task

    app = make_application(db, org["care"])
    create_task(db, type="eingang_pruefen", source_type="application", source_id=str(app.id), application_id=app.id)
    db.commit()
    assert go(hr, app.id, "T02").status_code == 200
    d = detail(hr, app.id)
    assert d["status"] == "in_pruefung"
    assert d["workflow"]["responsible_hr"]["label"]
    assert not tasks_of(db, app.id, "eingang_pruefen")
    assert d["history"][-1]["transition_key"] == "T02"


def test_request_documents_sends_mail_and_creates_task(db, hr, org):  # noqa: F811
    app = in_review(db, hr, org)
    r = go(hr, app.id, "T03", requested_documents="Arbeitszeugnis", response_deadline=berlin_today().isoformat())
    assert r.status_code == 400 and "response_deadline" in r.json()["field_errors"]
    r = go(hr, app.id, "T03", requested_documents="Arbeitszeugnis (fiktiv)", response_deadline=FUTURE)
    assert r.status_code == 200, r.text
    msgs = external_messages(db, app.id)
    assert len(msgs) == 1 and msgs[0].template_key == "unterlagenanforderung"
    assert "Arbeitszeugnis (fiktiv)" in msgs[0].body_text
    assert tasks_of(db, app.id, "unterlagen_ausstehend")
    assert go(hr, app.id, "T04").status_code == 200
    assert not tasks_of(db, app.id, "unterlagen_ausstehend")


# --------------------------------------------------------------------------- Zuweisung und Entscheidungen


@pytest.mark.at("AT-09")
@pytest.mark.at("AT-11")
def test_assignment_decision_and_release_flow(db, hr, org, fb, tmp_path):  # noqa: F811
    from app.models import StatusHistory
    from app.services.outbox import dispatch_due

    set_settings(db, app_base_url="https://recruiting.example.org")
    app = in_review(db, hr, org)
    r = assign(hr, app.id, {"org_unit_id": str(org["care"].id)}, note="Bitte bis Freitag sichten")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "im_fachbereich"
    # Fachbereich sieht die Akte, Aufgabe und Benachrichtigung
    d = detail(fb, app.id)
    assert d["workflow"]["can_decide"] and d["workflow"]["assignments"][0]["is_mine"]
    assert any(t["type"] == "fachbereich_sichten" for t in fb.client.get("/api/internal/v1/tasks").json())
    assert any("zur Sichtung" in n["text"] for n in fb.client.get("/api/internal/v1/notifications").json())
    # interne Weiterleitung ohne Anhänge und ohne Bewerberdaten
    from app.models import EmailMessage

    internal = (
        db.execute(select(EmailMessage).where(EmailMessage.template_key == "interne_weiterleitung")).scalars().all()
    )
    assert internal and all(app.last_name not in m.body_text and app.first_name not in m.body_text for m in internal)
    assert all(f"/app/bewerbungen/{app.id}" in m.body_text for m in internal)

    # Einladungsvorschlag (AT-11): HR erhält Aufgabe, Bewerber noch keine Nachricht
    r = decide(fb, app.id, "einladung", remark="Guter Eindruck (fiktiv)")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "einladung_vorgeschlagen"
    assert tasks_of(db, app.id, "freigabe_einladung")
    assert not external_messages(db, app.id)
    assert not tasks_of(db, app.id, "fachbereich_sichten")

    # Freigabe durch HR: versandgekoppelt – Status erst nach SMTP-Übergabe (AT-16 im Kern)
    preview = hr.client.post(
        f"{API}/{app.id}/transitions/T12/preview", json={"expected_version": 0, "appointment": APPOINTMENT}
    )
    assert preview.status_code == 200 and "Raum 1 (fiktiv)" in preview.json()["body"]
    r = go(hr, app.id, "T12", appointment=APPOINTMENT)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "einladung_vorgeschlagen" and r.json()["pending_transition"]["to"] == "eingeladen"
    # Weitere Übergänge gesperrt, solange der Versand aussteht
    assert go(hr, app.id, "T13", target="in_pruefung", reason="x").status_code == 409

    with SmtpTestServer(tmp_path) as server:
        configure(db, server)
        dispatch_due(db)
    d = detail(hr, app.id)
    assert d["status"] == "eingeladen" and d["workflow"]["pending_transition"] is None
    h = (
        db.execute(
            select(StatusHistory).where(StatusHistory.application_id == app.id).order_by(StatusHistory.id.desc())
        )
        .scalars()
        .first()
    )
    assert h.actor_type == "system" and h.initiated_by_user_id is not None and h.transition_key == "T12"
    assert not tasks_of(db, app.id, "freigabe_einladung")


@pytest.mark.at("AT-12")
def test_rejection_proposal_sends_nothing(db, hr, org, fb):  # noqa: F811
    app = in_review(db, hr, org)
    assert assign(hr, app.id, {"user_id": str(fb.user.id)}).status_code == 200
    r = decide(fb, app.id, "ablehnung", reason_internal="Interner Grund (fiktiv)")
    assert r.status_code == 200 and r.json()["status"] == "ablehnung_vorgeschlagen"
    assert not external_messages(db, app.id)
    assert tasks_of(db, app.id, "freigabe_absage")
    # interne Gründe gelangen nicht in die Absage (§6)
    r = go(hr, app.id, "T14")
    assert r.status_code == 200
    msgs = external_messages(db, app.id)
    assert len(msgs) == 1 and "Interner Grund" not in msgs[0].body_text
    assert detail(hr, app.id)["status"] == "ablehnung_vorgeschlagen"  # bis zur SMTP-Übergabe


def test_conflicting_decisions_never_reject_automatically(db, hr, org, fb, fb2):  # noqa: F811
    app = in_review(db, hr, org)
    assert (
        assign(hr, app.id, {"org_unit_id": str(org["care"].id)}, {"org_unit_id": str(org["other"].id)}).status_code
        == 200
    )
    r = decide(fb, app.id, "einladung")
    assert r.json()["status"] == "im_fachbereich"  # Teilentscheidung
    r = decide(fb2, app.id, "ablehnung")
    assert r.status_code == 200 and r.json()["status"] == "im_fachbereich"
    assert tasks_of(db, app.id, "widerspruch_klaeren")
    assert not external_messages(db, app.id)
    # Revidierte Entscheidung ersetzt die alte, löscht sie aber nicht
    r = decide(fb2, app.id, "einladung")
    assert r.json()["status"] == "einladung_vorgeschlagen"
    decisions = detail(hr, app.id)["workflow"]["decisions"]
    assert len(decisions) == 3 and sum(1 for d in decisions if d["superseded_at"]) == 1
    assert not tasks_of(db, app.id, "widerspruch_klaeren")


def test_direct_send_requires_right_and_uniform_decisions(db, hr, org, fb, fb2):  # noqa: F811
    from app.models import Role, RolePermission

    role = db.execute(select(Role).where(Role.key == "fachbereichsleitung")).scalar_one()
    db.add(RolePermission(role_id=role.id, permission_key="application.send_direct"))
    db.commit()
    app = in_review(db, hr, org)
    assign(hr, app.id, {"org_unit_id": str(org["care"].id)}, {"org_unit_id": str(org["other"].id)})
    r = decide(fb, app.id, "ablehnung", send_direct=True)
    assert r.status_code == 409  # anderer Fachbereich hat noch nicht entschieden
    assert decide(fb2, app.id, "ablehnung").status_code == 200
    r = decide(fb, app.id, "ablehnung", send_direct=True)
    assert r.status_code == 200, r.text
    assert r.json()["pending_transition"]["key"] == "T15"
    assert len(external_messages(db, app.id)) == 1


def test_direct_send_without_right_is_forbidden(db, hr, org, fb):  # noqa: F811
    app = in_review(db, hr, org)
    assign(hr, app.id, {"user_id": str(fb.user.id)})
    r = decide(fb, app.id, "einladung", send_direct=True, appointment=APPOINTMENT)
    assert r.status_code == 403
    assert detail(hr, app.id)["status"] == "im_fachbereich"


@pytest.mark.at("AT-10")
def test_revoked_assignment_removes_access(db, hr, org, fb):  # noqa: F811
    app = in_review(db, hr, org)
    assign(hr, app.id, {"user_id": str(fb.user.id)})
    a = detail(hr, app.id)["workflow"]["assignments"][0]
    version = detail(hr, app.id)["version"]
    r = hr.client.delete(f"{API}/{app.id}/assignments/{a['id']}", params={"expected_version": version})
    assert r.status_code == 200, r.text
    assert fb.client.get(f"{API}/{app.id}").status_code == 404
    assert not tasks_of(db, app.id, "fachbereich_sichten")
    # Rückholung in die Prüfung (T27, OE-33)
    assert go(hr, app.id, "T27", reason="Neu zu entscheiden").json()["status"] == "in_pruefung"


def test_assignment_requires_reader_role(db, hr, org):  # noqa: F811
    nobody = make_user(db, "ohne.rechte")
    app = in_review(db, hr, org)
    r = assign(hr, app.id, {"user_id": str(nobody.id)})
    assert r.status_code == 400 and "targets.0.user_id" in r.json()["field_errors"]


# --------------------------------------------------------------------------- Wiedervorlagen (WF-05)


@pytest.mark.at("AT-13")
def test_deferral_requires_future_date_reason_and_responsible(db, hr, org, fb):  # noqa: F811
    app = in_review(db, hr, org)
    assign(hr, app.id, {"user_id": str(fb.user.id)})
    stranger = make_user(db, "fremd.hr", roles=[("personalabteilung", "org_unit", org["other"].id)])
    cases = [
        ({"due_date": berlin_today().isoformat(), "reason": "x", "responsible_user_id": str(fb.user.id)}, "due_date"),
        ({"due_date": FUTURE, "reason": " ", "responsible_user_id": str(fb.user.id)}, "reason"),
        ({"due_date": FUTURE, "reason": "Später", "responsible_user_id": str(stranger.id)}, "responsible_user_id"),
    ]
    for follow_up, field in cases:
        r = decide(fb, app.id, "vertagung", follow_up=follow_up)
        assert r.status_code in (400, 422), r.text
        assert any(field in k for k in r.json()["field_errors"]), r.json()
    r = decide(
        fb,
        app.id,
        "vertagung",
        follow_up={"due_date": FUTURE, "reason": "Nach Budgetklärung", "responsible_user_id": str(fb.user.id)},
    )
    assert r.status_code == 200 and r.json()["status"] == "zurueckgestellt"
    fus = detail(hr, app.id)["workflow"]["follow_ups"]
    assert len(fus) == 1 and fus[0]["status"] == "offen"


@pytest.mark.at("AT-14")
def test_due_follow_up_notifies_exactly_once(db, hr, org):  # noqa: F811
    from app.models import FollowUp, Notification
    from app.workflow.engine import process_due_follow_ups

    app = in_review(db, hr, org)
    hr_user = hr.me["user"]["id"]
    r = go(
        hr, app.id, "T09", follow_up={"due_date": FUTURE, "reason": "Rückruf abwarten", "responsible_user_id": hr_user}
    )
    assert r.status_code == 200, r.text
    fu = db.execute(select(FollowUp).where(FollowUp.application_id == app.id)).scalar_one()
    later = date.fromisoformat(FUTURE)
    assert process_due_follow_ups(db, today=later - timedelta(days=1)) == 0
    assert process_due_follow_ups(db, today=later) == 1
    assert process_due_follow_ups(db, today=later) == 0  # Wiederholung des Jobs
    db.expire_all()
    assert db.get(FollowUp, fu.id).status == "faellig"
    assert len(tasks_of(db, app.id, "wiedervorlage")) == 1
    count = db.execute(
        select(func.count()).select_from(Notification).where(Notification.type == "wiedervorlage_faellig")
    ).scalar_one()
    assert count == 1
    # Wiederaufnahme erledigt die Wiedervorlage
    assert go(hr, app.id, "T10").status_code == 200
    db.expire_all()
    assert db.get(FollowUp, fu.id).status == "erledigt"


# --------------------------------------------------------------------------- Eskalation (DB-02)


def _age_task(db, task, days):  # noqa: ANN001
    task.created_at = utcnow() - timedelta(days=days)
    db.commit()


@pytest.mark.at("AT-15")
def test_escalation_levels_fire_once_per_level(db, hr, org):  # noqa: F811
    from app.models import EscalationEvent, Notification, Task
    from app.services import escalation
    from app.services.tasks import create_task

    app = make_application(db, org["care"])
    create_task(
        db,
        type="eingang_pruefen",
        source_type="application",
        source_id=str(app.id),
        application_id=app.id,
        assignee_org_unit_id=org["care"].id,
    )
    db.commit()
    task = db.execute(select(Task).where(Task.application_id == app.id)).scalar_one()
    _age_task(db, task, 8)  # mindestens 5 Arbeitstage, weniger als 10
    assert escalation.run(db) == 2
    assert escalation.run(db) == 0  # idempotent
    levels = sorted(db.execute(select(EscalationEvent.level).where(EscalationEvent.task_id == task.id)).scalars())
    assert levels == [1, 2]
    notes = (
        db.execute(select(Notification).where(Notification.dedup_key.like(f"eskalation:{task.id}:%"))).scalars().all()
    )
    assert notes and all("Bewerbung" not in n.text or app.last_name not in n.text for n in notes)


def test_business_days_skip_weekends_and_holidays():
    from datetime import datetime

    from app.core.time import add_business_days, business_days_between

    friday = datetime(2026, 12, 18, 12, tzinfo=BERLIN)
    holidays = {date(2026, 12, 25), date(2026, 12, 26)}
    # Fr 18.12. + 5 Arbeitstage: Mo 21., Di 22., Mi 23., Do 24., (Fr 25. Feiertag) Mo 28.
    assert add_business_days(friday, 5, holidays).astimezone(BERLIN).date() == date(2026, 12, 28)
    assert business_days_between(friday, datetime(2026, 12, 28, 9, tzinfo=BERLIN), holidays) == 5
    assert business_days_between(friday, datetime(2026, 12, 28, 9, tzinfo=BERLIN)) == 6


@pytest.mark.at("AT-45")
def test_closing_cancels_tasks_follow_ups_and_escalations(db, hr, org):  # noqa: F811
    from app.models import EscalationEvent, FollowUp, Task
    from app.services import escalation

    app = in_review(db, hr, org)
    hr_user = hr.me["user"]["id"]
    go(hr, app.id, "T09", follow_up={"due_date": FUTURE, "reason": "Später prüfen", "responsible_user_id": hr_user})
    r = go(hr, app.id, "T25", reason="Stelle entfallen (fiktiv)", informed="telefonisch informiert")
    assert r.status_code == 200 and r.json()["status"] == "abgeschlossen"
    db.expire_all()
    assert db.execute(select(FollowUp.status).where(FollowUp.application_id == app.id)).scalar_one() == "aufgehoben"
    for task in db.execute(select(Task).where(Task.application_id == app.id)).scalars():
        assert task.status != "offen"
        _age_task(db, task, 30)
    assert escalation.run(db) == 0
    assert not db.execute(select(EscalationEvent)).scalars().all()
    # Keine Wiedereröffnung beendeter Verfahren
    assert go(hr, app.id, "T02").status_code == 409


# --------------------------------------------------------------------------- versandgekoppelte Übergänge


@pytest.mark.at("AT-16")
def test_failed_rejection_keeps_status_and_can_be_cancelled(db, hr, org, tmp_path):  # noqa: F811
    from app.models import EmailMessage
    from app.services.outbox import dispatch_due

    app = in_review(db, hr, org)
    assert go(hr, app.id, "T14").status_code == 200
    configure(db, None, port=1)  # kein Server erreichbar
    msg = external_messages(db, app.id)[0]
    msg.max_attempts = 1
    db.commit()
    dispatch_due(db)
    d = detail(hr, app.id)
    assert d["status"] == "in_pruefung"
    assert d["workflow"]["pending_transition"]["failed"] is True
    assert tasks_of(db, app.id, "versand_fehlgeschlagen")
    r = hr.client.post(f"{API}/{app.id}/pending/cancel", json={"expected_version": d["version"]})
    assert r.status_code == 200 and r.json()["pending_transition"] is None
    db.expire_all()
    assert db.get(EmailMessage, msg.id).status == "abgebrochen"
    assert detail(hr, app.id)["status"] == "in_pruefung"


@pytest.mark.at("AT-17")
def test_rejection_closes_procedure_after_handover(db, hr, org, fb, tmp_path):  # noqa: F811
    from app.models import Assignment
    from app.services.outbox import dispatch_due

    app = in_review(db, hr, org)
    assign(hr, app.id, {"user_id": str(fb.user.id)})
    decide(fb, app.id, "ablehnung")
    assert go(hr, app.id, "T14").status_code == 200
    with SmtpTestServer(tmp_path) as server:
        configure(db, server)
        dispatch_due(db)
        assert len(server.messages) == 1
    d = detail(hr, app.id)
    assert d["status"] == "abgelehnt"
    db.expire_all()
    assert db.execute(select(Assignment.state).where(Assignment.application_id == app.id)).scalar_one() == "beendet"
    assert not tasks_of(db, app.id)
    # Fachbereich verliert mit dem Abschluss den Zugriff
    assert fb.client.get(f"{API}/{app.id}").status_code == 404


def test_rejection_without_email_only_when_enabled(db, hr, org):  # noqa: F811
    app = in_review(db, hr, org)
    body = {"channel": "telefon", "occurred_on": berlin_today().isoformat()}
    assert go(hr, app.id, "T26", **body).status_code == 409
    set_settings(db, rejection_without_email_enabled=True)
    r = go(hr, app.id, "T26", **body)
    assert r.status_code == 200 and r.json()["status"] == "abgelehnt"
    assert not external_messages(db, app.id)


def test_withdrawal_allowed_while_pending(db, hr, org):  # noqa: F811
    app = in_review(db, hr, org)
    go(hr, app.id, "T14")
    r = go(hr, app.id, "T23", occurred_on=berlin_today().isoformat(), channel="E-Mail")
    assert r.status_code == 200 and r.json()["status"] == "zurueckgezogen"
    assert external_messages(db, app.id)[0].status == "abgebrochen"


def test_preview_warns_about_internal_remarks(db, hr, org):  # noqa: F811
    app = in_review(db, hr, org)
    r = hr.client.post(f"{API}/{app.id}/notes", json={"text": "vielen Dank für Ihr Interesse an einer Mitarbeit"})
    assert r.status_code == 201
    p = hr.client.post(f"{API}/{app.id}/transitions/T14/preview", json={"expected_version": 0}).json()
    assert p["warnings"]
    # Bearbeiteter Text wird so versendet; Platzhalter sind dann nicht mehr erlaubt
    bad = go(hr, app.id, "T14", message={"subject": "Ihre Bewerbung", "body": "Hallo {{vorname}}"})
    assert bad.status_code == 400
    ok = go(hr, app.id, "T14", message={"subject": "Ihre Bewerbung", "body": "Individueller Text (fiktiv)."})
    assert ok.status_code == 200
    assert external_messages(db, app.id)[0].body_text == "Individueller Text (fiktiv)."


# --------------------------------------------------------------------------- Akte: Notizen, Bewertungen, Korrekturen


def test_notes_visibility_and_ratings(db, hr, org, fb):  # noqa: F811
    app = in_review(db, hr, org)
    assign(hr, app.id, {"user_id": str(fb.user.id)})
    assert (
        hr.client.post(
            f"{API}/{app.id}/notes", json={"text": "Nur HR (fiktiv)", "visibility": "personal_hr"}
        ).status_code
        == 201
    )
    assert hr.client.post(f"{API}/{app.id}/notes", json={"text": "Für alle (fiktiv)"}).status_code == 201
    r = fb.client.post(f"{API}/{app.id}/notes", json={"text": "x", "visibility": "personal_hr"})
    assert r.status_code == 403
    fb_notes = [n["text"] for n in detail(fb, app.id)["workflow"]["notes"]]
    assert fb_notes == ["Für alle (fiktiv)"]
    assert len(detail(hr, app.id)["workflow"]["notes"]) == 2
    # Bewertung: nur konfigurierte Kriterien, Skala 1–5
    assert fb.client.put(f"{API}/{app.id}/rating", json={"criteria": {"Unbekannt": 3}}).status_code == 400
    assert fb.client.put(f"{API}/{app.id}/rating", json={"criteria": {"Berufserfahrung": 6}}).status_code == 400
    r = fb.client.put(f"{API}/{app.id}/rating", json={"criteria": {"Berufserfahrung": 4}, "comment": "fiktiv"})
    assert r.status_code == 204
    ratings = detail(hr, app.id)["workflow"]["ratings"]
    assert len(ratings) == 1 and ratings[0]["criteria"] == {"Berufserfahrung": 4}


def test_corrections_are_audited_without_values(db, hr, org):  # noqa: F811
    from app.models import AuditEntry

    app = in_review(db, hr, org)
    version = detail(hr, app.id)["version"]
    r = hr.client.patch(
        f"{API}/{app.id}",
        json={"expected_version": version, "phone": "0000 111111", "city": "Fiktivstadt", "reason": "Telefonat"},
    )
    assert r.status_code == 200, r.text
    entry = db.execute(select(AuditEntry).where(AuditEntry.action == "application.edited")).scalar_one()
    assert sorted(entry.details["fields"]) == ["city", "phone"]
    assert "Fiktivstadt" not in str(entry.details) and "0000" not in str(entry.details)
    r = hr.client.patch(f"{API}/{app.id}", json={"expected_version": version, "city": "X", "reason": "y"})
    assert r.status_code == 409


def test_duplicate_hint(db, hr, org):  # noqa: F811
    a = make_application(db, org["care"])
    b = make_application(db, org["care"])
    b.email = a.email
    db.commit()
    d = detail(hr, a.id)
    assert d["workflow"]["duplicates"]["count"] == 1 and d["workflow"]["duplicates"]["numbers"] == [b.number]


# --------------------------------------------------------------------------- Dashboard, Kalender, Filter, Profilbilder


def test_dashboard_calendar_and_saved_filters(db, hr, org):  # noqa: F811
    app = in_review(db, hr, org)
    make_application(db, org["care"])
    hr_user = hr.me["user"]["id"]
    go(hr, app.id, "T09", follow_up={"due_date": FUTURE, "reason": "Rückfrage", "responsible_user_id": hr_user})
    d = hr.client.get("/api/internal/v1/dashboard").json()
    counts = {c["status"]: c["count"] for c in d["status_counts"]}
    assert counts["zurueckgestellt"] == 1 and counts["neu_eingegangen"] == 1 and d["active_total"] == 2
    assert d["failed_messages"] == 0 and d["open_jobs"] == 0
    cal = hr.client.get("/api/internal/v1/calendar", params={"month": FUTURE[:7]}).json()
    assert any(e["kind"] == "wiedervorlage" and e["application_number"] == app.number for e in cal)
    r = hr.client.post(
        "/api/internal/v1/saved-filters", json={"name": "Zurückgestellt", "query": {"status": "zurueckgestellt"}}
    )
    assert r.status_code == 201
    assert (
        hr.client.post("/api/internal/v1/saved-filters", json={"name": "Zurückgestellt", "query": {}}).status_code
        == 409
    )
    assert (
        hr.client.post("/api/internal/v1/saved-filters", json={"name": "X", "query": {"sql": "1"}}).status_code == 400
    )
    assert [f["name"] for f in hr.client.get("/api/internal/v1/saved-filters").json()] == ["Zurückgestellt"]
    # Liste mit Filtern und Namen nur bei Leserecht
    rows = hr.client.get(API, params={"status": "zurueckgestellt"}).json()
    assert [r["number"] for r in rows] == [app.number] and rows[0]["applicant_name"]


def test_dashboard_requires_business_rights(admin):
    assert admin.client.get("/api/internal/v1/dashboard").status_code == 403


PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


@pytest.mark.at("OE-32")
def test_avatars_of_assigned_people_are_visible_to_colleagues(db, hr, org, fb):  # noqa: F811
    r = fb.client.put("/api/internal/v1/auth/me/avatar", files={"file": ("bild.png", PNG, "image/png")})
    assert r.status_code == 200, r.text
    app = in_review(db, hr, org)
    assign(hr, app.id, {"user_id": str(fb.user.id)})
    person = detail(hr, app.id)["workflow"]["assignments"][0]["person"]
    assert person["avatar_url"].startswith(f"/api/internal/v1/users/{fb.user.id}/avatar")
    img = hr.client.get(person["avatar_url"])
    assert img.status_code == 200 and img.content == PNG
    assert fb.client.get(f"/api/internal/v1/users/{uuid.uuid4()}/avatar").status_code == 404


# --------------------------------------------------------------------------- Konfiguration


def test_holidays_and_task_rules_admin(admin):
    year = date.today().year + 1
    r = admin.client.post(
        "/api/internal/v1/admin/workflow/holidays", json={"date": f"{year}-08-15", "name": "Betriebsfeier (fiktiv)"}
    )
    assert r.status_code == 201
    assert (
        admin.client.post(
            "/api/internal/v1/admin/workflow/holidays", json={"date": f"{year}-08-15", "name": "x"}
        ).status_code
        == 409
    )
    listed = admin.client.get("/api/internal/v1/admin/workflow/holidays", params={"year": year}).json()
    assert [h["name"] for h in listed] == ["Betriebsfeier (fiktiv)"]
    rules = admin.client.get("/api/internal/v1/admin/workflow/task-rules").json()
    assert {r["task_type"] for r in rules} >= {"eingang_pruefen", "fachbereich_sichten"}
    rule = next(r for r in rules if r["task_type"] == "fachbereich_sichten")
    rule["level1_business_days"] = 6
    r = admin.client.put("/api/internal/v1/admin/workflow/task-rules", json=[rule])
    assert r.status_code == 422  # Stufe 1 muss vor Stufe 2 liegen
    rule["level2_business_days"], rule["level3_business_days"] = 8, 12
    r = admin.client.put("/api/internal/v1/admin/workflow/task-rules", json=[rule])
    assert r.status_code == 200
    assert next(x for x in r.json() if x["task_type"] == "fachbereich_sichten")["level3_business_days"] == 12


def test_hr_cannot_manage_holidays(hr):  # noqa: F811
    assert hr.client.get("/api/internal/v1/admin/workflow/holidays", params={"year": 2027}).status_code == 403


@pytest.mark.at("AT-27")
def test_every_illegal_status_transition_pair_is_rejected(db, hr, org):  # noqa: F811
    """Alle Paare aus Status und Übergang, die die Matrix nicht vorsieht, werden abgewiesen (WF-06.2)."""
    from app.workflow.transitions import STATUS_LABELS, TRANSITIONS

    app = make_application(db, org["care"])
    checked = 0
    for status in STATUS_LABELS:
        db.execute(update(Application).where(Application.id == app.id).values(status=status, pending_transition=None))
        db.commit()
        for key, t in TRANSITIONS.items():
            if status in t.sources:
                continue
            r = go(hr, app.id, key)
            if t.kind in ("status", "release"):
                assert r.status_code == 409, (status, key, r.status_code, r.text)
                assert r.json()["current_status"] == status
            else:  # Zuweisung/Entscheidung nur über die eigenen Endpunkte
                assert r.status_code in (400, 409), (status, key, r.status_code, r.text)
            assert detail(hr, app.id)["status"] == status
            checked += 1
    assert checked > 200
    db.execute(update(Application).where(Application.id == app.id).values(status="neu_eingegangen"))
    db.commit()


def test_mine_filter_covers_unit_assignments(db, hr, org, fb):  # noqa: F811
    app = in_review(db, hr, org)
    other = make_application(db, org["care"])
    assert assign(hr, app.id, {"org_unit_id": str(org["care"].id)}).status_code == 200
    mine = fb.client.get(API, params={"responsible": "me"}).json()
    assert [a["number"] for a in mine] == [app.number]
    hr_mine = {a["number"] for a in hr.client.get(API, params={"responsible": "me"}).json()}
    assert app.number in hr_mine and other.number not in hr_mine
