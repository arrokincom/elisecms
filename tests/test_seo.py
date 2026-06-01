import shutil
import xml.etree.ElementTree as ET

from fastapi.testclient import TestClient

from elisecms.app import create_app
from tests.conftest import FIXTURES_DIR


def test_get_sitemap_xml(with_partials_client):
    response = with_partials_client.get("/sitemap.xml")
    assert response.status_code == 200
    assert "application/xml" in response.headers["content-type"]
    root = ET.fromstring(response.text)
    ns = {
        "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
        "xhtml": "http://www.w3.org/1999/xhtml",
    }
    urls = root.findall("sm:url", ns)
    assert urls, "Sitemap should contain at least one <url> entry"

    loc_values = {node.findtext("sm:loc", default="", namespaces=ns) for node in urls}
    assert "http://testserver/en/" in loc_values
    assert "http://testserver/en/profile/" in loc_values

    # Ensure bilingual alternates are emitted for routable URLs.
    about_entry = next(
        node
        for node in urls
        if node.findtext("sm:loc", default="", namespaces=ns) == "http://testserver/en/profile/"
    )
    alternates = {
        (node.attrib.get("hreflang"), node.attrib.get("href"))
        for node in about_entry.findall("xhtml:link", ns)
    }
    assert ("en", "http://testserver/en/profile/") in alternates
    assert ("fr", "http://testserver/fr/profil/") in alternates


def test_get_robots_txt(with_partials_client):
    response = with_partials_client.get("/robots.txt")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    assert "Sitemap: http://testserver/sitemap.xml" in response.text


def test_sitemap_excludes_noindex(tmp_path):
    repo_root = tmp_path / "repo"
    pages_dir = repo_root / "pages"
    templates_dir = repo_root / "templates"
    shutil.copytree(FIXTURES_DIR / "with_partials" / "pages", pages_dir, dirs_exist_ok=True)
    shutil.copytree(
        FIXTURES_DIR / "with_partials" / "templates", templates_dir, dirs_exist_ok=True
    )
    profile_page_toml = pages_dir / "profile" / "page.toml"
    content = profile_page_toml.read_text(encoding="utf-8")
    profile_page_toml.write_text(content + "\n[sitemap]\nindexable = false\n", encoding="utf-8")

    app = create_app(
        pages_dir=pages_dir,
        templates_dir=templates_dir,
    )
    with TestClient(app, raise_server_exceptions=True) as client:
        response = client.get("/sitemap.xml")
    assert response.status_code == 200
    assert "http://testserver/en/profile/" not in response.text


def test_sitemap_excludes_off_page(off_page_client):
    response = off_page_client.get("/sitemap.xml")
    assert response.status_code == 200
    assert "http://testserver/en/about/" not in response.text
    assert "http://testserver/fr/about/" not in response.text


def test_security_headers_response(minimal_client):
    response = minimal_client.get("/en/")
    assert response.status_code == 200
    assert response.headers["content-security-policy"] == (
        "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net https://unpkg.com; "
        "style-src 'self'; font-src 'self'; img-src 'self' data:; object-src 'none'; "
        "base-uri 'self'; frame-ancestors 'none';"
    )
    assert response.headers["strict-transport-security"] == "max-age=63072000; includeSubDomains"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
