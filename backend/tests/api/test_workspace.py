"""Kopfzeile im VAMIREO-Design: Organisationsname, App-Umschalter, eigenes Profilbild (UI-01)."""

from tests.conftest import login, make_user, set_settings

ME = "/api/internal/v1/auth/me"
AVATAR = "/api/internal/v1/auth/me/avatar"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_workspace_in_me_shows_org_and_only_configured_links(db, client_factory):
    make_user(db, "kopf.zeile")
    s = login(client_factory(), "kopf.zeile")
    ws = s.client.get(ME).json()["workspace"]
    assert ws == {"organization_name": "Lebenshilfe Harzkreis-Quedlinburg gGmbH", "app_links": [], "avatar_url": None}
    set_settings(db, link_erp_url="https://erp.example.invalid/", link_doku_url="")
    ws = s.client.get(ME).json()["workspace"]
    assert ws["app_links"] == [{"key": "erp", "label": "erp", "url": "https://erp.example.invalid"}]


def test_app_links_must_be_web_addresses(db, admin):
    current = admin.client.get("/api/internal/v1/admin/settings").json()
    r = admin.client.put(
        "/api/internal/v1/admin/settings",
        json={"version": current["version"], "values": {"link_doku_url": "javascript:alert(1)"}},
    )
    assert r.status_code == 400 and "link_doku_url" in r.json()["field_errors"]


def test_no_workspace_before_full_login(db, client_factory):
    make_user(db, "mfa.offen", roles=[("administrator", "global", None)], mfa=True)
    s = login(client_factory(), "mfa.offen")
    assert s.me["session_stage"] == "mfa_required"
    assert s.me["workspace"] is None
    assert s.client.get(AVATAR).status_code in (401, 403)


def test_own_avatar_upload_read_delete(db, client_factory):
    from app.models import AuditEntry

    make_user(db, "mit.bild")
    make_user(db, "ohne.bild")
    s = login(client_factory(), "mit.bild")
    other = login(client_factory(), "ohne.bild")
    assert s.client.get(AVATAR).status_code == 404

    bad = s.client.put(AVATAR, files={"file": ("bild.svg", b"<svg/>", "image/svg+xml")})
    assert bad.status_code == 400
    big = s.client.put(AVATAR, files={"file": ("bild.png", PNG + b"\x00" * 1_000_001, "image/png")})
    assert big.status_code == 400

    assert s.client.put(AVATAR, files={"file": ("bild.png", PNG, "image/png")}).status_code == 200
    url = s.client.get(ME).json()["workspace"]["avatar_url"]
    assert url.startswith(AVATAR + "?v=")
    r = s.client.get(url)
    assert r.status_code == 200 and r.content == PNG and r.headers["content-type"] == "image/png"
    assert "private" in r.headers["cache-control"]
    # Nur das eigene Bild ist abrufbar; andere Personen sehen ihres (hier: keines).
    assert other.client.get(AVATAR).status_code == 404
    assert db.query(AuditEntry).filter(AuditEntry.action == "user.avatar.updated").count() == 1

    assert s.client.delete(AVATAR).status_code == 200
    assert s.client.get(AVATAR).status_code == 404
    assert s.client.get(ME).json()["workspace"]["avatar_url"] is None


def test_avatar_requires_csrf_and_login(db, client_factory):
    anonymous = client_factory()
    assert anonymous.get(AVATAR).status_code == 401
    make_user(db, "ohne.csrf")
    s = login(client_factory(), "ohne.csrf")
    del s.client.headers["X-CSRF-Token"]
    assert s.client.put(AVATAR, files={"file": ("bild.png", PNG, "image/png")}).status_code == 403
