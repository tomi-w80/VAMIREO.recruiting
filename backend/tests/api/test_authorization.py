"""Objektbezogene Berechtigungen (AT-10, AT-42, AT-50, AT-57, AT-59, AT-60, AT-61)."""

import pytest
from sqlalchemy import select

from tests.conftest import login, make_application, make_unit, make_user

APPS = "/api/internal/v1/applications"


@pytest.fixture
def world(db):
    """Zwei Einrichtungen mit je einer fiktiven Bewerbung."""
    a = make_unit(db, "Einrichtung A")
    a_sub = make_unit(db, "Fachbereich A1", "fachbereich", parent=a)
    b = make_unit(db, "Einrichtung B")
    return {
        "a": a,
        "a_sub": a_sub,
        "b": b,
        "app_a": make_application(db, a),
        "app_a_sub": make_application(db, a_sub),
        "app_b": make_application(db, b),
        "app_b2": make_application(db, b),
    }


def _assign(db, app, user=None, unit=None, state="offen"):
    from app.models import Assignment

    db.add(
        Assignment(
            application_id=app.id, user_id=user.id if user else None, org_unit_id=unit.id if unit else None, state=state
        )
    )
    db.commit()


@pytest.mark.at("AT-42")
def test_admin_without_business_role_has_no_applicant_access(admin, world):
    c = admin.client
    assert c.get(APPS).status_code == 403
    for key in ("app_a", "app_b"):
        r = c.get(f"{APPS}/{world[key].id}")
        assert r.status_code == 403
        assert world[key].last_name not in r.text


@pytest.mark.at("AT-60")
def test_user_without_role_has_no_access_even_via_api(db, client, world):
    make_user(db, "ohne.rolle")
    s = login(client, "ohne.rolle")
    assert s.me["permissions"] == [] and s.me["has_business_role"] is False
    assert client.get(APPS).status_code == 403
    r = client.get(f"{APPS}/{world['app_a'].id}")
    assert r.status_code == 403 and world["app_a"].email not in r.text
    for admin_url in ("/api/internal/v1/admin/users", "/api/internal/v1/admin/audit", "/api/internal/v1/admin/ldap"):
        assert client.get(admin_url).status_code == 403


@pytest.mark.at("AT-10")
def test_foreign_application_by_url_is_not_disclosed(db, client, world):
    make_user(db, "hr.a", roles=[("personalabteilung", "org_unit", world["a"].id)])
    login(client, "hr.a")
    listed = {x["id"] for x in client.get(APPS).json()}
    assert listed == {str(world["app_a"].id), str(world["app_a_sub"].id)}  # Teilbaum eingeschlossen
    r = client.get(f"{APPS}/{world['app_b'].id}")
    assert r.status_code == 404
    assert world["app_b"].last_name not in r.text
    # Nicht existierende und fremde Bewerbung sind nicht unterscheidbar
    import uuid

    unknown = client.get(f"{APPS}/{uuid.uuid4()}")
    assert unknown.status_code == 404 and unknown.json()["message"] == r.json()["message"]


def test_assigned_scope_only_sees_active_assignments(db, client, world):
    lead = make_user(db, "fb.leitung", roles=[("fachbereichsleitung", "assigned", None)])
    _assign(db, world["app_b"], user=lead)
    _assign(db, world["app_b2"], user=lead, state="entzogen")
    login(client, "fb.leitung")
    assert {x["id"] for x in client.get(APPS).json()} == {str(world["app_b"].id)}
    assert client.get(f"{APPS}/{world['app_b2'].id}").status_code == 404
    assert client.get(f"{APPS}/{world['app_a'].id}").status_code == 404


def test_assigned_scope_via_org_unit_membership(db, client, world):
    from app.models import OrgUnitMember

    member = make_user(db, "fb.mitglied", roles=[("fachbereichsmitarbeiter", "assigned", None)])
    db.add(OrgUnitMember(org_unit_id=world["a_sub"].id, user_id=member.id, function="mitarbeiter"))
    db.commit()
    _assign(db, world["app_a_sub"], unit=world["a_sub"])
    login(client, "fb.mitglied")
    assert {x["id"] for x in client.get(APPS).json()} == {str(world["app_a_sub"].id)}


def test_deputy_sees_assignments_of_represented_person(db, client, world):
    from datetime import timedelta

    from app.core.time import berlin_today
    from app.models import Deputy

    lead = make_user(db, "vertreten.person", roles=[("fachbereichsleitung", "assigned", None)])
    deputy = make_user(db, "vertretung.person", roles=[("fachbereichsleitung", "assigned", None)])
    _assign(db, world["app_b"], user=lead)
    today = berlin_today()
    db.add(Deputy(user_id=lead.id, deputy_user_id=deputy.id, valid_from=today, valid_to=today + timedelta(days=3)))
    db.commit()
    login(client, "vertretung.person")
    assert {x["id"] for x in client.get(APPS).json()} == {str(world["app_b"].id)}


@pytest.mark.at("AT-57")
def test_multiple_roles_combine_per_scope(db, client, world):
    """Geschäftsführung (global, nur Übersicht) + Fachbereichsleitung (zugewiesen, lesen):
    Übersicht über alles, Detailzugriff nur auf die zugewiesene Bewerbung."""
    person = make_user(
        db,
        "mehr.rollen",
        roles=[("geschaeftsfuehrung", "global", None), ("fachbereichsleitung", "assigned", None)],
    )
    _assign(db, world["app_b"], user=person)
    login(client, "mehr.rollen")
    listed = {x["id"] for x in client.get(APPS).json()}
    assert listed == {str(world[k].id) for k in ("app_a", "app_a_sub", "app_b", "app_b2")}
    assert client.get(f"{APPS}/{world['app_b'].id}").status_code == 200
    assert client.get(f"{APPS}/{world['app_a'].id}").status_code == 404
    assert client.get(f"{APPS}/{world['app_b2'].id}").status_code == 404


@pytest.mark.at("AT-50")
@pytest.mark.at("AT-59")
def test_role_grant_and_revoke_effective_on_next_request(db, admin, client_factory, world):
    from app.models import Role

    make_user(db, "wechsel.person")
    other = client_factory()
    login(other, "wechsel.person")
    assert other.get(APPS).status_code == 403

    users = admin.client.get("/api/internal/v1/admin/users").json()
    uid = next(u["id"] for u in users if u["username"] == "wechsel.person")
    role_id = str(db.execute(select(Role.id).where(Role.key == "personalabteilung")).scalar_one())
    body = {"role_id": role_id, "scope_type": "org_unit", "org_unit_id": str(world["b"].id)}
    r = admin.client.post(f"/api/internal/v1/admin/users/{uid}/roles", json=body)
    assert r.status_code == 400 and r.json()["field_errors"]["reason"]  # Begründung Pflicht
    r = admin.client.post(f"/api/internal/v1/admin/users/{uid}/roles", json=body | {"reason": "Vertretung HR"})
    assert r.status_code == 201, r.text
    assignment_id = r.json()["assignments"][0]["id"]

    assert {x["id"] for x in other.get(APPS).json()} == {str(world["app_b"].id), str(world["app_b2"].id)}
    assert other.get(f"{APPS}/{world['app_b'].id}").status_code == 200

    r = admin.client.delete(f"/api/internal/v1/admin/users/{uid}/roles/{assignment_id}")
    assert r.status_code == 200, r.text
    assert other.get(APPS).status_code == 403
    assert other.get(f"{APPS}/{world['app_b'].id}").status_code == 403


@pytest.mark.at("AT-61")
def test_internal_deactivation_ends_session(db, admin, client_factory, world):
    make_user(db, "deakt.person", roles=[("personalabteilung", "global", None)])
    other = client_factory()
    login(other, "deakt.person")
    assert other.get(APPS).status_code == 200
    detail = next(u for u in admin.client.get("/api/internal/v1/admin/users").json() if u["username"] == "deakt.person")
    full = admin.client.get(f"/api/internal/v1/admin/users/{detail['id']}").json()
    r = admin.client.patch(
        f"/api/internal/v1/admin/users/{detail['id']}", json={"version": full["version"], "is_active": False}
    )
    assert r.status_code == 200, r.text
    assert other.get(APPS).status_code == 401
    retry = client_factory().post(
        "/api/internal/v1/auth/login",
        json={"account_type": "local", "username": "deakt.person", "password": "Sicheres-Test-Passwort-1"},
    )
    assert retry.status_code == 401


def test_application_detail_access_is_audited(db, client, world):
    from app.models import AuditEntry

    make_user(db, "hr.global", roles=[("personalabteilung", "global", None)])
    login(client, "hr.global")
    assert client.get(f"{APPS}/{world['app_a'].id}").status_code == 200
    entry = db.execute(select(AuditEntry).where(AuditEntry.action == "application.viewed")).scalar_one()
    assert entry.object_id == str(world["app_a"].id)
    assert world["app_a"].last_name not in str(entry.details)
