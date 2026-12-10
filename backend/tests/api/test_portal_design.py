"""Gestaltung des Karriereportals (0.5.1): Überschrift, Einleitung, Akzentfarbe und eigenes Portal-Logo."""

from sqlalchemy import select

from app.services.settings import contrast_with_white

API = "/api/internal/v1/admin"
INFO = "/api/public/v1/portal/info"


def _put(admin, values: dict):
    s = admin.client.get(f"{API}/settings").json()
    return admin.client.put(f"{API}/settings", json={"version": s["version"], "values": values})


def test_defaults_are_published(client):
    info = client.get(INFO).json()
    assert info["heading"] == "Unsere Stellenangebote"
    assert info["intro_html"] == ""
    assert info["accent_color"] == "#1a73ab"
    assert info["logo_url"] is None


def test_contrast_helper():
    assert round(contrast_with_white("#ffffff"), 2) == 1.0
    assert round(contrast_with_white("#000000"), 1) == 21.0
    assert contrast_with_white("#1a73ab") >= 4.5
    # Das Blau der bisherigen Website (#1f82c0) erreicht mit weißer Schrift nur 4,19 : 1
    assert contrast_with_white("#1f82c0") < 4.5


def test_heading_intro_and_accent_are_validated_and_sanitized(admin, client):
    r = _put(
        admin,
        {
            "portal_heading": "  Arbeiten   bei uns ",
            "portal_intro_html": "<p>Wir freuen uns <strong>auf Sie</strong>.</p><script>alert(1)</script>"
            '<p><a href="javascript:alert(1)">x</a><img src="https://cdn.example.org/a.png"></p>',
            "portal_accent_color": "#0B5A8C",
        },
    )
    assert r.status_code == 200, r.text
    info = client.get(INFO).json()
    assert info["heading"] == "Arbeiten bei uns"
    assert info["accent_color"] == "#0b5a8c"
    assert "<strong>auf Sie</strong>" in info["intro_html"]
    for forbidden in ("<script", "javascript:", "<img", "cdn.example.org"):
        assert forbidden not in info["intro_html"]

    # Nur leere Absätze ergeben eine leere Einleitung
    assert _put(admin, {"portal_intro_html": "<p><br></p>"}).status_code == 200
    assert client.get(INFO).json()["intro_html"] == ""

    too_light = _put(admin, {"portal_accent_color": "#1f82c0"})
    assert too_light.status_code == 400
    assert "nicht ausreichend lesbar" in too_light.json()["field_errors"]["portal_accent_color"]
    assert _put(admin, {"portal_accent_color": "blau"}).status_code == 400
    assert _put(admin, {"portal_heading": "   "}).status_code == 400


def test_portal_logo_upload_is_separate_and_audited(db, admin, client):
    from app.models import AuditEntry

    assert client.get("/api/public/v1/portal/logo").status_code == 404
    png = b"\x89PNG\r\n\x1a\n" + b"\x01" * 64
    r = admin.client.put(f"{API}/settings/portal-logo", files={"file": ("logo.png", png, "image/png")})
    assert r.status_code == 200, r.text
    info = client.get(INFO).json()
    assert info["logo_url"].startswith("/api/public/v1/portal/logo?v=")
    res = client.get(info["logo_url"])
    assert res.content == png and res.headers["content-type"] == "image/png"
    # Das Logo der Anwendung bleibt unverändert (OE-04)
    assert client.get("/api/public/v1/branding").json()["logo_custom"] is False
    assert admin.client.get(f"{API}/settings").json()["portal_logo_custom"] is True

    bad = admin.client.put(f"{API}/settings/portal-logo", files={"file": ("x.svg", b"<svg/>", "image/svg+xml")})
    assert bad.status_code == 400
    assert admin.client.delete(f"{API}/settings/portal-logo").status_code == 200
    assert client.get(INFO).json()["logo_url"] is None
    actions = set(db.execute(select(AuditEntry.action).where(AuditEntry.action.like("config.portal_logo.%"))).scalars())
    assert actions == {"config.portal_logo.updated", "config.portal_logo.reset"}


def test_portal_logo_needs_settings_permission(db, client):
    from tests.conftest import login, make_user

    make_user(db, "ohne.rechte")
    user = login(client, "ohne.rechte")
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
    assert (
        user.client.put(f"{API}/settings/portal-logo", files={"file": ("l.png", png, "image/png")}).status_code == 403
    )
    assert user.client.delete(f"{API}/settings/portal-logo").status_code == 403
