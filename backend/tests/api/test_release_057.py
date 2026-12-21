"""0.5.7: Karriereportal wie die Website der Gesellschaft – Verweise im Band, Seitennavigation mit Bild,
Fußzeile mit Symbolen, Anschrift im Kopf abschaltbar. Alle Adressen sind fiktiv (example.org)."""

from sqlalchemy import select

from app.models import AuditEntry

API = "/api/internal/v1/admin"
INFO = "/api/public/v1/portal/info"
SITE = "https://www.example.org"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def _put(admin, values: dict):
    s = admin.client.get(f"{API}/settings").json()
    return admin.client.put(f"{API}/settings", json={"version": s["version"], "values": values})


def test_defaults_show_no_website_frame(client):
    info = client.get(INFO).json()
    assert info["home_url"] == ""
    assert info["band_links"] == []
    assert info["sidebar_heading"] == ""
    assert info["sidebar_links"] == []
    assert info["sidebar_box_links"] == []
    assert info["footer_links"] == []
    assert info["sidebar_image_url"] is None
    # Bisheriges Verhalten bleibt: Name und Anschrift der Gesellschaft im Kopf
    assert info["header_contact"] is True


def test_website_links_are_saved_normalized_and_published(admin, client):
    r = _put(
        admin,
        {
            "portal_home_url": f"  {SITE}/startseite.html ",
            "portal_band_links": [{"label": " Aktuelles ", "url": f"{SITE}/aktuelles.html"}],
            "portal_sidebar_heading": "  Das   sind wir ",
            "portal_sidebar_links": [
                {"label": "Unser  Verein", "url": f"{SITE}/verein.html"},
                {"label": "Unsere Stellenangebote", "url": "/karriere/"},
            ],
            "portal_sidebar_box_links": [{"label": "Ansprechpartner", "url": f"{SITE}/ansprechpartner.html?aid=0"}],
            "portal_footer_links": [
                {"label": "Kontakt", "url": f"{SITE}/kontakt.html", "icon": "telefon"},
                {"label": "Schreiben Sie uns", "url": "mailto:info@example.org"},
            ],
            "portal_header_contact": False,
        },
    )
    assert r.status_code == 200, r.text
    info = client.get(INFO).json()
    assert info["home_url"] == f"{SITE}/startseite.html"
    assert info["band_links"] == [{"label": "Aktuelles", "url": f"{SITE}/aktuelles.html", "icon": None}]
    assert info["sidebar_heading"] == "Das sind wir"
    assert [link["label"] for link in info["sidebar_links"]] == ["Unser Verein", "Unsere Stellenangebote"]
    assert info["sidebar_links"][1]["url"] == "/karriere/"
    assert info["sidebar_box_links"][0]["url"].endswith("?aid=0")
    assert info["footer_links"][0]["icon"] == "telefon"
    assert info["footer_links"][1]["url"] == "mailto:info@example.org"
    assert info["header_contact"] is False


def test_unsafe_or_invalid_links_are_rejected(admin):
    bad_urls = [
        "javascript:alert(1)",
        "data:text/html,x",
        "ftp://example.org",
        "www.example.org",
        "https://ex ample.org",
    ]
    for url in bad_urls:
        r = _put(admin, {"portal_band_links": [{"label": "X", "url": url}]})
        assert r.status_code == 400, url
        assert "Adresse im Format" in r.json()["field_errors"]["portal_band_links.0.url"]
    assert _put(admin, {"portal_home_url": "javascript:alert(1)"}).status_code == 400
    assert _put(admin, {"portal_footer_links": [{"label": "X", "url": "/x", "icon": "rakete"}]}).status_code == 400
    assert _put(admin, {"portal_sidebar_links": [{"label": "   ", "url": "/x"}]}).status_code == 400
    too_many = [{"label": f"L{i}", "url": f"/l{i}"} for i in range(7)]
    assert _put(admin, {"portal_band_links": too_many}).status_code == 400
    assert _put(admin, {"portal_sidebar_box_links": too_many[:4]}).status_code == 400


def test_sidebar_image_upload_is_public_and_audited(db, admin, client):
    assert client.get("/api/public/v1/portal/sidebar-image").status_code == 404
    r = admin.client.put(f"{API}/settings/portal-sidebar-image", files={"file": ("s.png", PNG, "image/png")})
    assert r.status_code == 200, r.text
    assert r.json()["message"] == "Das Bild der Seitennavigation wurde gespeichert."
    info = client.get(INFO).json()
    assert info["sidebar_image_url"].startswith("/api/public/v1/portal/sidebar-image?v=")
    got = client.get("/api/public/v1/portal/sidebar-image")
    assert got.status_code == 200 and got.content == PNG
    assert admin.client.get(f"{API}/settings").json()["portal_sidebar_image_custom"] is True
    svg = {"file": ("x.svg", b"<svg/>", "image/svg+xml")}
    bad = admin.client.put(f"{API}/settings/portal-sidebar-image", files=svg)
    assert bad.status_code == 400
    assert admin.client.delete(f"{API}/settings/portal-sidebar-image").status_code == 200
    assert client.get(INFO).json()["sidebar_image_url"] is None
    actions = set(
        db.execute(select(AuditEntry.action).where(AuditEntry.action.like("config.portal_sidebar_image.%"))).scalars()
    )
    assert actions == {"config.portal_sidebar_image.updated", "config.portal_sidebar_image.reset"}


def test_sidebar_image_needs_settings_permission(db, client):
    from tests.conftest import login, make_user

    make_user(db, "ohne.rechte.057")
    user = login(client, "ohne.rechte.057")
    put = user.client.put(f"{API}/settings/portal-sidebar-image", files={"file": ("s.png", PNG, "image/png")})
    assert put.status_code == 403
    assert user.client.delete(f"{API}/settings/portal-sidebar-image").status_code == 403
