"""Phase 5 – Datenschutz, Pool, Beteiligung und Auswertungen (DS-01, DS-02, BP-01, BET-01, ST-02, SI-02).

Alle Personen und Bewerbungen sind frei erfunden. Der Mailserver ist ein lokaler Testserver (Simulation).
"""

import io
import json
import zipfile
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import func, select, update

from app.core.time import berlin_today, to_berlin
from app.models import (
    Application,
    ApplicationDocument,
    ApplicationFact,
    AuditEntry,
    DeletionLog,
    EmailMessage,
    Interview,
    Note,
    PrivacyNotice,
    Role,
)
from app.services import retention
from tests.api.test_jobs import hr, org  # noqa: F401 – Fixtures
from tests.api.test_phase4 import deliver, invited, mime_parts, past
from tests.api.test_workflow import API, detail, go, in_review, tasks_of
from tests.conftest import login, make_application, make_user, set_settings

BASE = "/api/internal/v1"


@pytest.fixture
def dsb(db, client_factory):  # noqa: ANN001, ANN201
    """Datenschutzbeauftragte (fiktiv), globaler Geltungsbereich."""
    make_user(db, "dsb.person", roles=[("datenschutzbeauftragter", "global", None)], first_name="Dora")
    return login(client_factory(), "dsb.person")


def privacy(s, app_id):  # noqa: ANN001, ANN201
    r = s.client.get(f"{API}/{app_id}/privacy")
    assert r.status_code == 200, r.text
    return r.json()


def rejected(db, hr, org, tmp_path):  # noqa: ANN001, ANN201, F811
    app = in_review(db, hr, org)
    assert go(hr, app.id, "T14").status_code == 200
    deliver(db, tmp_path)
    assert detail(hr, app.id)["status"] == "abgelehnt"
    return app


def gone(db, app_id) -> bool:  # noqa: ANN001
    db.expunge_all()
    return db.execute(select(Application.id).where(Application.id == app_id)).first() is None


def age(db, app_id, *, days: int = 0, retention_until: date | None = None):  # noqa: ANN001, ANN201
    values: dict = {}
    if retention_until is not None:
        values["retention_until"] = retention_until
    if days:
        values["closed_at"] = datetime.now(UTC) - timedelta(days=days)
    db.execute(update(Application).where(Application.id == app_id).values(**values))
    db.commit()


# --------------------------------------------------------------------------- Löschdatum und Löschroutine


@pytest.mark.at("AT-17")
def test_rejection_documents_deletion_date(db, hr, org, tmp_path):  # noqa: F811
    app = rejected(db, hr, org, tmp_path)
    p = privacy(hr, app.id)
    db.expire_all()
    closed = to_berlin(db.get(Application, app.id).closed_at).date()
    assert p["retention_rule"] == "abgelehnt" and p["retention_rule_label"] == "Absage"
    assert p["retention_until"] == retention.add_months(closed, 6).isoformat()
    assert detail(hr, app.id)["workflow"]["retention_until"] == p["retention_until"]


def test_retention_rule_change_applies_to_new_closures(db, hr, org, dsb, client_factory):  # noqa: F811
    rules = dsb.client.get(f"{BASE}/admin/retention-rules")
    assert rules.status_code == 200
    rule = next(r for r in rules.json() if r["closure_type"] == "zurueckgezogen")
    assert rule["months"] == 6
    r = dsb.client.put(
        f"{BASE}/admin/retention-rules/zurueckgezogen", json={"months": 4, "expected_version": rule["version"]}
    )
    assert r.status_code == 200 and r.json()["months"] == 4
    # Personalabteilung darf die Regeln nicht ändern (Systemrecht der Datenschutzbeauftragten)
    assert hr.client.get(f"{BASE}/admin/retention-rules").status_code == 403
    app = in_review(db, hr, org)
    assert go(hr, app.id, "T23", occurred_on=berlin_today().isoformat(), channel="E-Mail").status_code == 200
    assert privacy(hr, app.id)["retention_until"] == retention.add_months(berlin_today(), 4).isoformat()


def test_hired_retention_counts_from_start_date(db, hr, org, tmp_path):  # noqa: F811
    app, _ = invited(db, hr, org, tmp_path)
    [iv] = db.execute(select(Interview).where(Interview.application_id == app.id)).scalars().all()
    past(db, iv.id)
    go(hr, app.id, "T17", interview_id=str(iv.id), result="positiv")
    go(hr, app.id, "T19")
    start = berlin_today() + timedelta(days=40)
    assert go(hr, app.id, "T21", start_date=start.isoformat()).status_code == 200
    deliver(db, tmp_path)
    assert go(hr, app.id, "T22", start_date=start.isoformat()).status_code == 200
    assert privacy(hr, app.id)["retention_until"] == retention.add_months(start, 3).isoformat()


@pytest.mark.at("AT-23")
def test_due_application_is_deleted_completely(db, hr, org, tmp_path, documents_dir):  # noqa: F811
    from tests.api.test_workflow import API as APP_API

    app = rejected(db, hr, org, tmp_path)
    r = hr.client.post(f"{APP_API}/{app.id}/notes", json={"text": "Fiktive Notiz", "visibility": "alle_beteiligten"})
    assert r.status_code == 201, r.text
    # Ein geprüftes Dokument mit Datei
    key = "a" * 64
    (documents_dir / "clean" / key[:2]).mkdir(parents=True, exist_ok=True)
    (documents_dir / "clean" / key[:2] / key).write_bytes(b"%PDF-1.4 fiktiv")
    db.add(
        ApplicationDocument(
            application_id=app.id,
            upload_token_hash="b" * 64,
            category="lebenslauf",
            original_filename="lebenslauf.pdf",
            storage_key=key,
            size_bytes=15,
            sha256="c" * 64,
            detected_type="pdf",
            scan_status="clean",
        )
    )
    db.commit()
    assert db.execute(
        select(func.count()).select_from(EmailMessage).where(EmailMessage.application_id == app.id)
    ).scalar()

    # vor dem Löschdatum passiert nichts
    assert retention.run_daily(db)["deleted"] == 0
    age(db, app.id, retention_until=berlin_today())
    result = retention.run_daily(db)
    assert result["deleted"] == 1
    db.expire_all()
    assert gone(db, app.id)
    for model in (Note, EmailMessage, ApplicationDocument):
        count = db.execute(select(func.count()).select_from(model).where(model.application_id == app.id)).scalar()
        assert count == 0, model
    assert not (documents_dir / "clean" / key[:2] / key).exists()
    # Zurück bleiben: personenfreier Löschnachweis, anonymer Statistikfakt, Journal, Audit
    log = db.execute(select(DeletionLog).where(DeletionLog.application_id == app.id)).scalar_one()
    assert log.kind == "frist" and log.rule == "abgelehnt" and log.items["documents"] == 1
    fact = db.execute(select(ApplicationFact)).scalar_one()
    assert fact.final_status == "abgelehnt" and fact.id != app.id
    assert [e["application_id"] for e in retention.read_journal()] == [str(app.id)]
    entry = db.execute(select(AuditEntry).where(AuditEntry.action == "application.deleted")).scalar_one()
    assert entry.actor_type == "system" and "Fiona" not in json.dumps(entry.details)
    assert hr.client.get(f"{API}/{app.id}").status_code == 404


@pytest.mark.at("AT-24")
def test_legal_hold_prevents_deletion_and_is_traceable(db, hr, org, dsb, tmp_path):  # noqa: F811
    app = rejected(db, hr, org, tmp_path)
    review = berlin_today() + timedelta(days=30)
    r = dsb.client.post(
        f"{API}/{app.id}/holds", json={"reason": "Rechtsstreit (fiktiv)", "review_at": review.isoformat()}
    )
    assert r.status_code == 201, r.text
    hold = r.json()["holds"][0]
    assert r.json()["blockers"] == ["Aktive Löschsperre"] and hold["reason"] == "Rechtsstreit (fiktiv)"
    # Die Personalabteilung hat das Recht ebenfalls (alle application.*) und sieht den Grund
    assert privacy(hr, app.id)["holds"][0]["reason"] == "Rechtsstreit (fiktiv)"
    # Prüfdatum in der Vergangenheit ist unzulässig
    bad = dsb.client.post(f"{API}/{app.id}/holds", json={"reason": "x", "review_at": berlin_today().isoformat()})
    assert bad.status_code == 400

    age(db, app.id, retention_until=berlin_today() - timedelta(days=1))
    assert retention.run_daily(db)["deleted"] == 0
    assert not gone(db, app.id)
    # Auch die vorzeitige Löschung ist gesperrt
    r = dsb.client.post(f"{API}/{app.id}/delete", json={"reason": "Löschverlangen", "confirm_number": app.number})
    assert r.status_code == 409
    # Wiedervorlage der Sperre am Prüfdatum: Aufgabe für die Zuständigen
    retention.run_daily(db, today=review)
    assert tasks_of(db, app.id, "loeschsperre_pruefen")
    actions = [
        a
        for (a,) in db.execute(
            select(AuditEntry.action).where(AuditEntry.object_id == str(app.id)).order_by(AuditEntry.id)
        ).all()
    ]
    assert "application.legal_hold.created" in actions
    # Grund steht nicht im Audit-Log
    details = db.execute(
        select(AuditEntry.details).where(AuditEntry.action == "application.legal_hold.created")
    ).scalar_one()
    assert "Rechtsstreit" not in json.dumps(details)
    # Aufheben (mit Grund) – danach löscht die Routine
    r = dsb.client.post(f"{API}/{app.id}/holds/{hold['id']}/release", json={"reason": "Verfahren beendet"})
    assert r.status_code == 200 and r.json()["holds"] == []
    assert retention.run_daily(db)["deleted"] == 1


def test_manual_deletion_requires_confirmation(db, hr, org, dsb):  # noqa: F811
    app = in_review(db, hr, org)
    number, app_id = app.number, app.id
    r = dsb.client.post(f"{API}/{app.id}/delete", json={"reason": "Löschverlangen", "confirm_number": "falsch"})
    assert r.status_code == 400 and "confirm_number" in r.json()["field_errors"]
    r = dsb.client.post(f"{API}/{app.id}/delete", json={"reason": "Löschverlangen", "confirm_number": app.number})
    assert r.status_code == 200 and r.json()["deleted"]
    assert gone(db, app_id)
    log = db.execute(select(DeletionLog)).scalar_one()
    assert log.kind == "vorzeitig"
    # Löschnachweise nur mit globalem Geltungsbereich; Personalabteilung (Einrichtung) nicht
    page = dsb.client.get(f"{BASE}/retention/deletion-log").json()
    assert page["items"][0]["application_number"] == number
    assert hr.client.get(f"{BASE}/retention/deletion-log").status_code == 403


@pytest.mark.at("AT-31")
def test_deletion_journal_is_reapplied_after_restore(db, hr, org, dsb, owner_engine):  # noqa: F811
    """Simulation einer Wiederherstellung: Die gelöschte Bewerbung wird wieder eingespielt."""
    app = in_review(db, hr, org)
    number, unit = app.number, app.owning_org_unit_id
    assert (
        dsb.client.post(f"{API}/{app.id}/delete", json={"reason": "Test", "confirm_number": number}).status_code == 200
    )
    restored = Application(
        id=app.id,
        number=number,
        status="in_pruefung",
        owning_org_unit_id=unit,
        job_title="Fiktive Stelle (m/w/d)",
        is_initiative=True,
        first_name="Fiona",
        last_name="Wiederhergestellt",
        received_at=datetime.now(UTC),
    )
    db.add(restored)
    db.commit()
    assert retention.reapply_journal(db) == 1
    db.expire_all()
    assert gone(db, app.id)
    assert retention.reapply_journal(db) == 0  # idempotent


def test_restriction_blocks_processing_but_allows_correction(db, hr, org):  # noqa: F811
    app = in_review(db, hr, org)
    r = hr.client.post(f"{API}/{app.id}/restriction", json={"reason": "Richtigkeit bestritten (fiktiv)"})
    assert r.status_code == 200 and r.json()["restricted_at"]
    d = detail(hr, app.id)
    assert d["workflow"]["restricted"] and d["workflow"]["transitions"] == []
    assert not d["workflow"]["can_write_notes"]
    assert go(hr, app.id, "T09").status_code == 409
    r = hr.client.post(f"{API}/{app.id}/notes", json={"text": "x", "visibility": "alle_beteiligten"})
    assert r.status_code == 409
    # Berichtigung bleibt möglich
    body = {"expected_version": d["version"], "phone": "0000 000000", "reason": "Berichtigung (fiktiv)"}
    r = hr.client.patch(f"{API}/{app.id}", json=body)
    assert r.status_code == 200, r.text
    assert hr.client.delete(f"{API}/{app.id}/restriction").status_code == 200
    assert detail(hr, app.id)["workflow"]["transitions"]


def test_data_subject_export(db, hr, org, dsb, documents_dir):  # noqa: F811
    app = in_review(db, hr, org)
    key = "d" * 64
    (documents_dir / "clean" / key[:2]).mkdir(parents=True, exist_ok=True)
    (documents_dir / "clean" / key[:2] / key).write_bytes(b"%PDF-1.4 fiktiv")
    db.add(
        ApplicationDocument(
            application_id=app.id,
            upload_token_hash="e" * 64,
            category="lebenslauf",
            original_filename="lebenslauf.pdf",
            storage_key=key,
            size_bytes=15,
            sha256="f" * 64,
            detected_type="pdf",
            scan_status="clean",
        )
    )
    db.commit()
    r = dsb.client.get(f"{API}/{app.id}/dsr-export")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    data = json.loads(z.read("data.json"))
    assert data["bewerbung"]["number"] == app.number and data["statusverlauf"]
    assert "storage_key" not in data["dokumente"][0]
    assert z.read(data["dokumente"][0]["datei_im_export"]) == b"%PDF-1.4 fiktiv"
    assert db.execute(select(AuditEntry).where(AuditEntry.action == "dsr.exported")).scalar_one()
    # Ohne dsr.manage kein Export (Fachbereich), DSB ohne application.read sieht die Akte nicht
    assert dsb.client.get(f"{API}/{app.id}").status_code in (403, 404)


# --------------------------------------------------------------------------- Bewerberpool


def publish_consent_text(db) -> None:  # noqa: ANN001
    notice = db.execute(select(PrivacyNotice).where(PrivacyNotice.scope == "pool_consent")).scalars().first()
    assert notice is not None and notice.published_at is not None


@pytest.mark.at("AT-21")
def test_pool_requires_consent(db, hr, org, tmp_path):  # noqa: F811
    app = rejected(db, hr, org, tmp_path)
    r = hr.client.post(f"{API}/{app.id}/pool/entry", json={"tags": ["Pflege"]})
    assert r.status_code == 409 and "Einwilligung" in r.json()["message"]
    # Auch eine nur angefragte Einwilligung genügt nicht
    set_settings(db, app_base_url="https://recruiting.example.org")
    assert hr.client.post(f"{API}/{app.id}/pool/consent-request").status_code == 200
    assert hr.client.post(f"{API}/{app.id}/pool/entry", json={}).status_code == 409
    # Laufende Verfahren können nicht in den Pool
    running = in_review(db, hr, org)
    assert hr.client.post(f"{API}/{running.id}/pool/consent-request").status_code == 409


def test_pool_consent_via_portal_link(db, hr, org, tmp_path, client):  # noqa: F811
    publish_consent_text(db)
    set_settings(db, app_base_url="https://recruiting.example.org")
    app = rejected(db, hr, org, tmp_path)
    assert hr.client.post(f"{API}/{app.id}/pool/consent-request").status_code == 200
    messages = deliver(db, tmp_path)
    texts = [mime_parts(m.content).get("text/plain", "") for m in messages]
    text = next(t for t in texts if "/karriere/einwilligung/" in t)
    token = text.split("/karriere/einwilligung/")[1].split()[0].strip().rstrip(".")
    view = client.get(f"/api/public/v1/pool-consent/{token}")
    assert view.status_code == 200, view.text
    assert view.json()["state"] == "angefordert" and "ENTWURF" in view.json()["notice"]["html"]
    assert "Fiona" not in view.text and app.number not in view.text
    r = client.post(f"/api/public/v1/pool-consent/{token}/grant")
    assert r.status_code == 200 and r.json()["state"] == "erteilt"
    assert client.post(f"/api/public/v1/pool-consent/{token}/grant").status_code == 409
    assert client.get("/api/public/v1/pool-consent/ungueltig").status_code == 404
    # Aufnahme durch die Personalabteilung
    r = hr.client.post(f"{API}/{app.id}/pool/entry", json={"tags": ["Pflege", " pflege ", "Nachtdienst"]})
    assert r.status_code == 201, r.text
    assert r.json()["pool_entry"]["tags"] == ["Pflege", "Nachtdienst"]
    found = hr.client.get(f"{BASE}/pool", params={"tag": "Pflege"}).json()
    assert found["total"] == 1 and found["items"][0]["number"] == app.number
    # Gültige Pool-Einwilligung verhindert die Löschung
    age(db, app.id, retention_until=berlin_today())
    assert retention.run_daily(db)["deleted"] == 0


@pytest.mark.at("AT-22")
def test_withdrawal_ends_pool_and_allows_deletion(db, hr, org, tmp_path, client):  # noqa: F811
    app = rejected(db, hr, org, tmp_path)
    r = hr.client.post(
        f"{API}/{app.id}/pool/consents",
        json={"channel": "schriftlich", "granted_on": berlin_today().isoformat(), "reference": "Brief (fiktiv)"},
    )
    assert r.status_code == 201, r.text
    consent = r.json()["consents"][0]
    assert consent["state"] == "erteilt" and consent["notice_version"] is not None
    assert hr.client.post(f"{API}/{app.id}/pool/entry", json={"tags": ["Verwaltung"]}).status_code == 201
    age(db, app.id, retention_until=berlin_today() - timedelta(days=1))
    assert retention.run_daily(db)["deleted"] == 0
    r = hr.client.post(f"{API}/{app.id}/pool/consents/{consent['id']}/withdraw", json={"channel": "email"})
    assert r.status_code == 200
    assert r.json()["pool_entry"] is None and r.json()["consents"][0]["state"] == "widerrufen"
    assert hr.client.get(f"{BASE}/pool").json()["total"] == 0
    # Kein anderer Speichergrund: die nächste Routine löscht
    assert retention.run_daily(db)["deleted"] == 1


def test_pool_consent_expires(db, hr, org, tmp_path):  # noqa: F811
    app = rejected(db, hr, org, tmp_path)
    hr.client.post(
        f"{API}/{app.id}/pool/consents", json={"channel": "schriftlich", "granted_on": berlin_today().isoformat()}
    )
    hr.client.post(f"{API}/{app.id}/pool/entry", json={})
    later = retention.add_months(berlin_today(), 12) + timedelta(days=1)
    # Ablauf beendet Einwilligung und Pool-Eintrag; da das Löschdatum längst erreicht ist, folgt die Löschung.
    result = retention.run_daily(db, today=later)
    assert result["consents_expired"] == 1 and result["deleted"] == 1
    actions = {a for (a,) in db.execute(select(AuditEntry.action).where(AuditEntry.object_id == str(app.id))).all()}
    assert {"pool.consent.expired", "pool.entry.ended", "application.deleted"} <= actions


# --------------------------------------------------------------------------- Beteiligung


@pytest.fixture
def works_council(db, org, client_factory):  # noqa: ANN001, ANN201, F811
    """Betriebsrat (fiktiv) mit Geltungsbereich „Beteiligung“."""
    make_user(db, "br.person", roles=[("interessenvertretung", "participation", None)], first_name="Bruno")
    return login(client_factory(), "br.person")


def test_approval_rule_gates_offer_and_limits_access(db, hr, org, works_council, tmp_path, admin):  # noqa: F811
    role_id = db.execute(select(Role.id).where(Role.key == "interessenvertretung")).scalar_one()
    body = {"name": "Anhörung Betriebsrat (fiktiv)", "approver_role_id": str(role_id), "required": True}
    # Systemrecht config.approvals.manage: Personalabteilung ja, Administration nein (Regel 5)
    assert admin.client.post(f"{BASE}/admin/approval-rules", json=body).status_code == 403
    r = hr.client.post(f"{BASE}/admin/approval-rules", json=body)
    assert r.status_code == 201, r.text
    assert any(o["name"] == "Interessenvertretung" for o in r.json()["roles"])

    app, _ = invited(db, hr, org, tmp_path)
    # vor der Entscheidungsfindung kein Zugriff für den Betriebsrat
    assert works_council.client.get(f"{API}/{app.id}").status_code == 404
    [iv] = db.execute(select(Interview).where(Interview.application_id == app.id)).scalars().all()
    past(db, iv.id)
    go(hr, app.id, "T17", interview_id=str(iv.id), result="positiv")
    assert go(hr, app.id, "T19").status_code == 200
    assert tasks_of(db, app.id, "beteiligung")
    # Zugriff nur, solange die Anfrage offen ist
    assert works_council.client.get(f"{API}/{app.id}").status_code == 200
    keys = {t["key"] for t in detail(hr, app.id)["workflow"]["transitions"]}
    assert "T21" not in keys
    start = (berlin_today() + timedelta(days=40)).isoformat()
    r = go(hr, app.id, "T21", start_date=start)
    assert r.status_code == 409 and "Anhörung Betriebsrat" in r.json()["message"]
    [req] = privacy(works_council, app.id)["approvals"]
    assert req["can_decide"] and not privacy(hr, app.id)["approvals"][0]["can_decide"]
    # Verweigerung braucht eine Begründung
    url = f"{API}/{app.id}/approvals/{req['id']}/decide"
    assert works_council.client.post(url, json={"decision": "verweigert"}).status_code == 400
    assert hr.client.post(url, json={"decision": "erteilt"}).status_code in (403, 404)
    r = works_council.client.post(url, json={"decision": "erteilt", "comment": "Keine Einwände (fiktiv)"})
    assert r.status_code == 200, r.text
    assert works_council.client.get(f"{API}/{app.id}").status_code == 404
    assert not tasks_of(db, app.id, "beteiligung")
    assert go(hr, app.id, "T21", start_date=start).status_code == 200


def test_open_approvals_end_with_the_procedure(db, hr, org, works_council, tmp_path):  # noqa: F811
    role_id = db.execute(select(Role.id).where(Role.key == "interessenvertretung")).scalar_one()
    hr.client.post(f"{BASE}/admin/approval-rules", json={"name": "Anhörung", "approver_role_id": str(role_id)})
    app, _ = invited(db, hr, org, tmp_path)
    [iv] = db.execute(select(Interview).where(Interview.application_id == app.id)).scalars().all()
    past(db, iv.id)
    go(hr, app.id, "T17", interview_id=str(iv.id), result="positiv")
    go(hr, app.id, "T19")
    assert works_council.client.get(f"{API}/{app.id}").status_code == 200
    assert go(hr, app.id, "T23", occurred_on=berlin_today().isoformat(), channel="Telefon").status_code == 200
    assert works_council.client.get(f"{API}/{app.id}").status_code == 404
    assert privacy(hr, app.id)["approvals"][0]["status"] == "zurueckgezogen"


# --------------------------------------------------------------------------- Auswertungen


@pytest.fixture
def stats_people(db, org, client_factory):  # noqa: ANN001, ANN201, F811
    make_user(db, "gf.person", roles=[("geschaeftsfuehrung", "global", None)])
    make_user(db, "gf.sued", roles=[("geschaeftsfuehrung", "org_unit", org["other"].id)])
    return login(client_factory(), "gf.person"), login(client_factory(), "gf.sued")


@pytest.mark.at("AT-29")
def test_statistics_filter_and_scope(db, org, stats_people):  # noqa: F811
    gf, gf_south = stats_people
    for _ in range(6):
        make_application(db, org["care"])
    for _ in range(2):
        make_application(db, org["other"])
    r = gf.client.get(f"{BASE}/stats")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["k"] == 5
    assert data["totals"][0] == {"label": "Bewerbungen", "count": 8}
    units = {c["label"]: c["count"] for c in data["by_unit"]}
    # Kleingruppenschutz: 2 Bewerbungen in der Werkstatt werden nicht ausgewiesen
    assert units["Fachbereich Betreuung (fiktiv)"] == 6 and units["Werkstatt Süd (fiktiv)"] is None
    facilities = {c["label"]: c["count"] for c in data["by_facility"]}
    assert facilities["Wohnstätte Nord (fiktiv)"] == 6
    # Filter nach Fachbereich
    only = gf.client.get(f"{BASE}/stats", params={"org_unit_id": str(org["care"].id)}).json()
    assert only["totals"][0]["count"] == 6
    # Geltungsbereich: Geschäftsführung Süd sieht nur ihre Einrichtung (2 < k → unterdrückt)
    south = gf_south.client.get(f"{BASE}/stats").json()
    assert south["totals"][0]["count"] is None
    assert gf_south.client.get(f"{BASE}/stats", params={"org_unit_id": str(org["care"].id)}).json()["totals"][0][
        "count"
    ] in (0, None)
    # Durchschnitt erst ab k Fällen
    assert all(a["value"] is None for a in data["averages"])


def test_statistics_export_and_deleted_facts(db, org, stats_people, hr, tmp_path):  # noqa: F811
    gf, _ = stats_people
    for _ in range(5):
        a = make_application(db, org["care"])
        db.add(
            ApplicationFact(
                received_month=berlin_today().replace(day=1),
                closed_month=berlin_today().replace(day=1),
                is_initiative=True,
                org_unit_id=org["care"].id,
                source="online",
                final_status="abgelehnt",
                interviews=0,
                days_to_first_decision=3,
                days_total=10,
            )
        )
        assert a
    db.commit()
    data = gf.client.get(f"{BASE}/stats").json()
    assert data["totals"][0]["count"] == 10 and data["includes_deleted"] == 5
    avg = {a["label"]: a["value"] for a in data["averages"]}
    assert avg["Bearbeitungsdauer bis zum Abschluss (Tage)"] == 10.0
    csv_r = gf.client.get(f"{BASE}/stats/export", params={"format": "csv"})
    assert csv_r.status_code == 200 and csv_r.content.startswith("\ufeff".encode())
    assert "Kleingruppenschutz" in csv_r.content.decode("utf-8")
    xlsx = gf.client.get(f"{BASE}/stats/export", params={"format": "xlsx"})
    assert xlsx.status_code == 200
    names = zipfile.ZipFile(io.BytesIO(xlsx.content)).namelist()
    assert "xl/workbook.xml" in names and "xl/worksheets/sheet2.xml" in names
    assert (
        db.execute(select(func.count()).select_from(AuditEntry).where(AuditEntry.action == "stats.exported")).scalar()
        == 2
    )
    # Ohne stats.read keine Auswertung
    assert hr.client.get(f"{BASE}/stats").status_code == 200  # Personalabteilung hat stats.read


# --------------------------------------------------------------------------- Audit


def test_audit_view_filters_and_export(db, admin, dsb):
    r = dsb.client.get(f"{BASE}/admin/audit", params={"date_from": berlin_today().isoformat()})
    assert r.status_code == 200 and r.json()["total"] > 0
    future = (berlin_today() + timedelta(days=2)).isoformat()
    assert dsb.client.get(f"{BASE}/admin/audit", params={"date_from": future}).json()["total"] == 0
    r = dsb.client.get(f"{BASE}/admin/audit/export")
    assert r.status_code == 200 and "Zeitpunkt;Art;Person" in r.content.decode("utf-8")
    # Administration: lesen ja, exportieren nein (audit.export nur Datenschutzbeauftragte)
    assert admin.client.get(f"{BASE}/admin/audit").status_code == 200
    assert admin.client.get(f"{BASE}/admin/audit/export").status_code == 403


def test_purge_audit_log_keeps_chain_valid(db, monkeypatch):  # noqa: ANN001
    from sqlalchemy import text

    from app import cli
    from app.services import audit

    for i in range(3):
        audit.record(db, "test.entry", audit.SYSTEM, details={"i": i}, system=True)
    db.commit()
    # Die Laufzeitrolle darf keine Audit-Einträge löschen
    with pytest.raises(Exception):  # noqa: B017
        db.execute(text("DELETE FROM audit_log"))
    db.rollback()
    assert cli.main(["purge-audit-log"]) == 0
    assert db.execute(select(func.count()).select_from(AuditEntry).where(AuditEntry.action == "test.entry")).scalar()
    # 30 Monate später: Einträge älter als 24 Monate werden entfernt, die Kette bleibt prüfbar
    later = datetime.now(UTC) + timedelta(days=30 * 31)
    monkeypatch.setattr(cli, "utcnow", lambda: later)
    assert cli.main(["purge-audit-log", "--dry-run"]) == 0
    assert cli.main(["purge-audit-log"]) == 0
    db.expire_all()
    actions = [a for (a,) in db.execute(select(AuditEntry.action)).all()]
    assert "test.entry" not in actions and "audit.purged" in actions
    assert audit.verify_chain(db)[0]
