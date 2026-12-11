"""Administration nur lokal und immer mit Zwei-Faktor-Anmeldung (0.5.5; TA-P01, TA-P03)."""

from sqlalchemy import select

from tests.conftest import login, make_user


def _role_id(db, key: str) -> str:  # noqa: ANN001
    from app.models import Role

    return str(db.execute(select(Role.id).where(Role.key == key)).scalar_one())


def test_admin_role_cannot_be_assigned_to_domain_account(db, admin):
    ad_user = make_user(db, "erika.domain", account_type="ldap")
    r = admin.client.post(
        f"/api/internal/v1/admin/users/{ad_user.id}/roles",
        json={"role_id": _role_id(db, "administrator"), "scope_type": "global", "reason": "Test"},
    )
    assert r.status_code == 400, r.text
    assert "nur lokalen Konten" in r.json()["message"]


def test_business_role_can_still_be_assigned_to_domain_account(db, admin):
    ad_user = make_user(db, "max.domain", account_type="ldap")
    r = admin.client.post(
        f"/api/internal/v1/admin/users/{ad_user.id}/roles",
        json={"role_id": _role_id(db, "personalabteilung"), "scope_type": "global", "reason": "Test"},
    )
    assert r.status_code == 201, r.text


def test_role_gains_admin_rights_only_without_domain_holders(db, admin):
    created = admin.client.post(
        "/api/internal/v1/admin/roles", json={"name": "Lesende Rolle", "permissions": ["config.templates.manage"]}
    )
    assert created.status_code == 201, created.text
    role = created.json()
    ad_user = make_user(db, "lena.domain", account_type="ldap")
    r = admin.client.post(
        f"/api/internal/v1/admin/users/{ad_user.id}/roles",
        json={"role_id": role["id"], "scope_type": "global", "reason": "Test"},
    )
    assert r.status_code == 201, r.text
    r = admin.client.patch(
        f"/api/internal/v1/admin/roles/{role['id']}",
        json={"version": role["version"], "permissions": ["config.templates.manage", "system.info.read"]},
    )
    assert r.status_code == 400, r.text
    assert "Domänenkonto" in r.json()["message"]


def test_existing_admin_assignment_of_domain_account_grants_no_admin_rights(db, admin):
    from app.authz.principal import load_principal

    ad_user = make_user(db, "alt.domain", account_type="ldap", roles=[("administrator", "global", None)])
    principal = load_principal(db, ad_user)
    assert not any(p.startswith("system.") for p in principal.permissions)
    detail = admin.client.get(f"/api/internal/v1/admin/users/{ad_user.id}").json()
    assert [a["admin_rights_ineffective"] for a in detail["assignments"]] == [True]
    local = make_user(db, "lokal.admin2", roles=[("administrator", "global", None)])
    assert any(p.startswith("system.") for p in load_principal(db, local).permissions)


def test_two_factor_for_admins_cannot_be_switched_off(db, client):
    from app.models import Setting

    # Auch eine alte gespeicherte Einstellung „aus“ (vor 0.5.5) schaltet die Pflicht nicht ab.
    row = db.get(Setting, "system")
    if row is None:
        db.add(Setting(key="system", value={"mfa_required_for_admins": False}))
    else:
        row.value = {**row.value, "mfa_required_for_admins": False}
    db.commit()
    make_user(db, "neuer.admin", roles=[("administrator", "global", None)])
    s = login(client, "neuer.admin")
    assert s.me["session_stage"] == "mfa_setup_required"
    settings = client.get("/api/internal/v1/auth/me")
    assert settings.status_code == 200


def test_admin_cannot_disable_own_two_factor(db, admin):
    from tests.conftest import totp_now

    r = admin.client.post(
        "/api/internal/v1/auth/mfa/disable", json={"code": totp_now(admin.user.totp_secret_for_tests)}
    )
    assert r.status_code == 400
    assert "vorgeschrieben" in r.json()["message"]
