"""Administration: Schutzregeln, Rollen, Organisation, Einstellungen, Audit (AUTH-02, ORG-01, SI-02, AD-01)."""

import pytest
from sqlalchemy import select, text

from tests.conftest import APP_URL, login, make_unit, make_user

API = "/api/internal/v1/admin"


def _role_id(db, key):
    from app.models import Role

    return str(db.execute(select(Role.id).where(Role.key == key)).scalar_one())


def test_admin_cannot_assign_roles_to_self(db, admin):
    r = admin.client.post(
        f"{API}/users/{admin.user.id}/roles",
        json={"role_id": _role_id(db, "personalabteilung"), "scope_type": "global", "reason": "Selbstvergabe"},
    )
    assert r.status_code == 403


def test_admin_cannot_edit_role_they_hold(db, admin):
    role = admin.client.get(f"{API}/roles/{_role_id(db, 'administrator')}").json()
    r = admin.client.patch(
        f"{API}/roles/{role['id']}",
        json={"version": role["version"], "permissions": role["permissions"] + ["application.read"]},
    )
    assert r.status_code == 403


def test_participation_scope_available_since_phase_5(db, admin):
    """Seit 0.5.0 ist der Geltungsbereich „Beteiligung“ (BET-01) vergebbar."""
    target = make_user(db, "ziel.person")
    r = admin.client.post(
        f"{API}/users/{target.id}/roles",
        json={"role_id": _role_id(db, "interessenvertretung"), "scope_type": "participation", "reason": "Test"},
    )
    assert r.status_code == 201
    r = admin.client.post(
        f"{API}/users/{target.id}/roles",
        json={"role_id": _role_id(db, "interessenvertretung"), "scope_type": "unbekannt", "reason": "Test"},
    )
    assert r.status_code in (400, 422)


def test_last_admin_is_protected(db, admin, client_factory):
    """Ein zweiter, nur befristeter Administrator darf den letzten unbefristeten nicht entmachten."""
    from datetime import timedelta

    from app.core.time import berlin_today
    from app.models import UserRoleAssignment

    detail = admin.client.get(f"{API}/users/{admin.user.id}").json()
    # Eigene Rolle entziehen ist generell nicht möglich
    assert admin.client.delete(f"{API}/users/{admin.user.id}/roles/{detail['assignments'][0]['id']}").status_code == 403

    temp = make_user(db, "befristet.admin", mfa=True)
    db.add(
        UserRoleAssignment(
            user_id=temp.id,
            role_id=_role_id(db, "administrator"),
            scope_type="global",
            valid_until=berlin_today() + timedelta(days=5),
            reason="Test",
        )
    )
    db.commit()
    other = login(client_factory(), "befristet.admin", totp_secret=temp.totp_secret_for_tests)
    r = other.client.delete(f"{API}/users/{admin.user.id}/roles/{detail['assignments'][0]['id']}")
    assert r.status_code == 400 and r.json()["code"] == "last_admin"
    r = other.client.patch(f"{API}/users/{admin.user.id}", json={"version": detail["version"], "is_active": False})
    assert r.status_code == 400 and r.json()["code"] == "last_admin"


def test_new_local_user_has_no_rights_and_must_change_password(db, admin, client_factory):
    r = admin.client.post(
        f"{API}/users",
        json={
            "username": "frisch.person",
            "first_name": "Frieda",
            "last_name": "Frisch",
            "password": "Start-Passwort-2026!",
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["assignments"] == [] and r.json()["must_change_password"] is True
    c = client_factory()
    s = login(c, "frisch.person", "Start-Passwort-2026!")
    assert s.me["session_stage"] == "password_change_required"


def test_weak_password_rejected(admin):
    r = admin.client.post(
        f"{API}/users", json={"username": "schwach.person", "first_name": "S", "last_name": "S", "password": "abc"}
    )
    assert r.status_code == 400


def test_optimistic_locking_on_user_update(db, admin):
    target = make_user(db, "sperr.ziel")
    v = admin.client.get(f"{API}/users/{target.id}").json()["version"]
    assert admin.client.patch(f"{API}/users/{target.id}", json={"version": v, "first_name": "Neu"}).status_code == 200
    r = admin.client.patch(f"{API}/users/{target.id}", json={"version": v, "first_name": "Alt"})
    assert r.status_code == 409


def test_custom_role_lifecycle(db, admin):
    r = admin.client.post(
        f"{API}/roles", json={"name": "Nur Übersicht", "permissions": ["application.list_summary", "job.read"]}
    )
    assert r.status_code == 201, r.text
    role = r.json()
    bad = admin.client.post(f"{API}/roles", json={"name": "Kaputt", "permissions": ["gibt.es.nicht"]})
    assert bad.status_code == 400
    r = admin.client.patch(f"{API}/roles/{role['id']}", json={"version": role["version"], "name": "Übersicht"})
    assert r.status_code == 200 and r.json()["name"] == "Übersicht"
    assert admin.client.delete(f"{API}/roles/{role['id']}").status_code == 200
    system_role = _role_id(db, "personalabteilung")
    assert admin.client.delete(f"{API}/roles/{system_role}").status_code == 400


def test_org_tree_cycle_and_missing_responsible(db, admin):
    root = admin.client.post(f"{API}/org-units", json={"type": "gesellschaft", "name": "Gesellschaft (fiktiv)"}).json()
    child = admin.client.post(
        f"{API}/org-units", json={"type": "fachbereich", "name": "Fachbereich (fiktiv)", "parent_id": root["id"]}
    ).json()
    units = {u["id"]: u for u in admin.client.get(f"{API}/org-units").json()}
    assert units[child["id"]]["missing_responsible"] is True
    r = admin.client.patch(f"{API}/org-units/{root['id']}", json={"version": root["version"], "parent_id": child["id"]})
    assert r.status_code == 400
    person = make_user(db, "verantwortlich.person")
    r = admin.client.post(
        f"{API}/org-units/{child['id']}/members", json={"user_id": str(person.id), "function": "verantwortlich"}
    )
    assert r.status_code == 201, r.text
    units = {u["id"]: u for u in admin.client.get(f"{API}/org-units").json()}
    assert units[child["id"]]["missing_responsible"] is False


def test_ldap_config_never_returns_secret(db, admin):
    cfg = admin.client.get(f"{API}/ldap").json()
    assert cfg["bind_password_set"] is False
    body = {k: v for k, v in cfg.items() if k not in ("bind_password_set", "ca_certificates", "updated_at")}
    body.update(bind_password="Geheim-Dienstkonto-123", bind_dn="CN=svc,DC=example,DC=invalid")
    r = admin.client.put(f"{API}/ldap", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["bind_password_set"] is True
    assert "Geheim-Dienstkonto-123" not in r.text
    assert "Geheim-Dienstkonto-123" not in admin.client.get(f"{API}/audit").text
    from app.models import LdapConfig

    db.expire_all()
    stored = db.get(LdapConfig, 1).bind_password_enc
    assert b"Geheim-Dienstkonto-123" not in stored


def test_ldap_config_rejects_invalid_ca(admin):
    cfg = admin.client.get(f"{API}/ldap").json()
    body = {k: v for k, v in cfg.items() if k not in ("bind_password_set", "ca_certificates", "updated_at")}
    body["ca_certificates_pem"] = "-----BEGIN CERTIFICATE-----\nkaputt\n-----END CERTIFICATE-----"
    assert admin.client.put(f"{API}/ldap", json=body).status_code == 400


def test_ldap_has_no_option_to_disable_certificate_check(admin):
    cfg = admin.client.get(f"{API}/ldap").json()
    assert not any(k for k in cfg if "verify" in k or "insecure" in k or "tls_check" in k)
    assert cfg["security"] in ("ldaps", "starttls")


def test_settings_and_custom_logo(db, admin, client):
    s = admin.client.get(f"{API}/settings").json()
    r = admin.client.put(
        f"{API}/settings",
        json={"version": s["version"], "values": {"branding_primary_color": "#123456"}},
    )
    assert r.status_code == 200, r.text
    assert r.json()["session_idle_minutes"] == s["session_idle_minutes"]  # Teilaktualisierung
    bad = admin.client.put(f"{API}/settings", json={"version": r.json()["version"], "values": {"unbekannt": 1}})
    assert bad.status_code == 400
    assert client.get("/api/public/v1/branding").json()["primary_color"] == "#123456"
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    r = admin.client.put(f"{API}/settings/logo", files={"file": ("logo.png", png, "image/png")})
    assert r.status_code == 200, r.text
    brand = client.get("/api/public/v1/branding").json()
    assert brand["logo_custom"] is True
    assert client.get(brand["logo_url"]).content == png
    bad = admin.client.put(f"{API}/settings/logo", files={"file": ("x.svg", b"<svg/>", "image/svg+xml")})
    assert bad.status_code == 400
    assert admin.client.delete(f"{API}/settings/logo").status_code == 200
    assert client.get("/api/public/v1/branding").json()["logo_custom"] is False


def test_role_grant_and_revoke_are_audited(db, admin):
    from app.models import AuditEntry

    target = make_user(db, "protokoll.ziel")
    r = admin.client.post(
        f"{API}/users/{target.id}/roles",
        json={"role_id": _role_id(db, "personalabteilung"), "scope_type": "global", "reason": "Vertretung HR"},
    )
    assert r.status_code == 201
    assignment = next(a for a in r.json()["assignments"] if a["revoked_at"] is None)
    assert admin.client.delete(f"{API}/users/{target.id}/roles/{assignment['id']}").status_code == 200

    entries = (
        db.execute(
            select(AuditEntry)
            .where(AuditEntry.action.in_(("user.role.granted", "user.role.revoked")))
            .order_by(AuditEntry.id)
        )
        .scalars()
        .all()
    )
    assert [e.action for e in entries] == ["user.role.granted", "user.role.revoked"]
    for e in entries:
        assert e.actor_user_id == admin.user.id and e.object_id == str(target.id)


def test_audit_chain_and_immutability(db, admin):
    admin.client.post(f"{API}/roles", json={"name": "Auditprobe", "permissions": ["job.read"]})
    page = admin.client.get(f"{API}/audit", params={"action": "role."}).json()
    assert page["total"] >= 1
    assert admin.client.post(f"{API}/audit/verify").json()["valid"] is True

    from sqlalchemy import create_engine

    eng = create_engine(APP_URL)
    with eng.connect() as c:
        for stmt in ("DELETE FROM audit_log", "UPDATE audit_log SET action = 'x'", "TRUNCATE audit_log"):
            with pytest.raises(Exception, match="permission denied|unveränderlich"):
                c.execute(text(stmt))
            c.rollback()
    eng.dispose()


def test_audit_tampering_detected(db, admin, owner_engine):
    admin.client.post(f"{API}/roles", json={"name": "Manipulationsprobe", "permissions": ["job.read"]})
    with owner_engine.begin() as c:
        c.execute(text("ALTER TABLE audit_log DISABLE TRIGGER audit_log_immutable"))
        c.execute(
            text("UPDATE audit_log SET details = '{\"manipuliert\": true}' WHERE id = (SELECT min(id) FROM audit_log)")
        )
        c.execute(text("ALTER TABLE audit_log ENABLE TRIGGER audit_log_immutable"))
    assert admin.client.post(f"{API}/audit/verify").json()["valid"] is False


def test_system_info_shows_version_without_secrets(admin):
    info = admin.client.get(f"{API}/system").json()
    assert info["version"] == open(__file__.split("/backend/")[0] + "/VERSION").read().strip()
    assert "master" not in str(info).lower() and "password" not in str(info).lower()


def test_unit_scope_requires_unit(db, admin):
    target = make_user(db, "scope.person")
    r = admin.client.post(
        f"{API}/users/{target.id}/roles",
        json={"role_id": _role_id(db, "personalabteilung"), "scope_type": "org_unit", "reason": "Test"},
    )
    assert r.status_code == 400
    unit = make_unit(db, "Einheit (fiktiv)")
    r = admin.client.post(
        f"{API}/users/{target.id}/roles",
        json={
            "role_id": _role_id(db, "personalabteilung"),
            "scope_type": "org_unit",
            "org_unit_id": str(unit.id),
            "reason": "Test",
        },
    )
    assert r.status_code == 201
