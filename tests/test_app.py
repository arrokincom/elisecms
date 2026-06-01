from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from elisecms.errors import InvalidContentReferenceError, MalformedTomlError, SchemaValidationError
from tests.conftest import FIXTURES_DIR, make_client

# ---------------------------------------------------------- root redirect


def test_root_redirects_to_en(minimal_client):
    response = minimal_client.get("/", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/en/"


def test_root_uses_cookie_when_present(minimal_client):
    """preferred_lang cookie wins over Accept-Language and over the default."""
    response = minimal_client.get(
        "/",
        headers={"Cookie": "preferred_lang=en", "Accept-Language": "fr-FR,fr;q=0.9"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["location"] == "/en/"

    response = minimal_client.get(
        "/",
        headers={"Cookie": "preferred_lang=fr"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["location"] == "/fr/"


def test_root_accept_language_fallback(minimal_client):
    """No cookie -> Accept-Language is honored."""
    response = minimal_client.get(
        "/",
        headers={"Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["location"] == "/fr/"


# ---------------------------------------------------------- home pages


def test_get_home_fr(minimal_client):
    response = minimal_client.get("/fr/")
    assert response.status_code == 200
    assert 'lang="fr"' in response.text
    assert "Titre FR" in response.text


def test_get_home_en(minimal_client):
    response = minimal_client.get("/en/")
    assert response.status_code == 200
    assert 'lang="en"' in response.text
    assert "Heading EN" in response.text


# ---------------------------------------------------------- disabled page


def test_off_page_returns_404(off_page_client):
    assert off_page_client.get("/fr/a-propos/").status_code == 404
    assert off_page_client.get("/en/about/").status_code == 404


# ---------------------------------------------------------- unknown lang


def test_unknown_lang_returns_404(minimal_client):
    assert minimal_client.get("/de/").status_code == 404


# ---------------------------------------------------------- app boots with minimal pages


def test_app_boots_with_minimal_pages():
    with make_client("minimal") as client:
        assert client.get("/en/").status_code == 200
        assert client.get("/fr/").status_code == 200


# ---------------------------------------------------------- no OpenAPI


def test_no_openapi_exposed(minimal_client):
    assert minimal_client.get("/openapi.json").status_code == 404
    assert minimal_client.get("/docs").status_code == 404


# ---------------------------------------------------------- health and 404


def test_healthz_returns_ok(minimal_client):
    response = minimal_client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_post_home_returns_405(minimal_client):
    response = minimal_client.post("/fr/")
    assert response.status_code == 405


def test_404_prefers_url_prefix_language(minimal_client):
    response = minimal_client.get("/fr/introuvable/")
    assert response.status_code == 404
    assert "Page introuvable" in response.text
    assert 'lang="fr"' in response.text


def test_404_falls_back_to_accept_language_when_no_prefix(minimal_client):
    response = minimal_client.get(
        "/missing",
        headers={"Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8"},
    )
    assert response.status_code == 404
    assert "Page introuvable" in response.text
    assert 'lang="fr"' in response.text


# ---------------------------------------------------------- startup loads once


def test_content_loads_once_at_startup_not_per_request():
    """
    Lifespan must read TOML files at startup. Subsequent requests must not
    re-parse content. We spy on `load_toml` and assert no calls occur after
    the lifespan has completed.
    """
    from elisecms import content as content_module
    from elisecms.app import create_app

    real_load = content_module.load_toml
    calls = {"during_startup": 0, "after_startup": 0}
    started = {"value": False}

    def spy(path):
        if started["value"]:
            calls["after_startup"] += 1
        else:
            calls["during_startup"] += 1
        return real_load(path)

    with patch.object(content_module, "load_toml", side_effect=spy):
        app = create_app(
            pages_dir=FIXTURES_DIR / "minimal" / "pages",
            templates_dir=FIXTURES_DIR / "minimal" / "templates",
        )
        with TestClient(app) as client:
            started["value"] = True
            for _ in range(3):
                assert client.get("/en/").status_code == 200
                assert client.get("/fr/").status_code == 200

    assert calls["during_startup"] > 0, "Expected TOML to be loaded during startup"
    assert calls["after_startup"] == 0, (
        f"Expected zero TOML reads after startup, got {calls['after_startup']}"
    )


# ---------------------------------------------------------- startup fails clearly on malformed TOML


def test_startup_fails_on_malformed_toml():
    """A malformed required tracer-bullet file must cause lifespan to raise clearly."""
    from elisecms.app import create_app

    app = create_app(
        pages_dir=FIXTURES_DIR / "malformed" / "pages",
        templates_dir=FIXTURES_DIR / "malformed" / "templates",
    )
    with pytest.raises(MalformedTomlError, match="fr.toml"):
        with TestClient(app):
            pass


def test_startup_fails_on_invalid_internal_target():
    from elisecms.app import create_app

    app = create_app(
        pages_dir=FIXTURES_DIR / "invalid_target" / "pages",
        templates_dir=FIXTURES_DIR / "invalid_target" / "templates",
    )
    with pytest.raises(InvalidContentReferenceError, match="target 'about' is not an enabled page"):
        with TestClient(app):
            pass


def test_startup_fails_on_invalid_shared_schema():
    from elisecms.app import create_app

    app = create_app(
        pages_dir=FIXTURES_DIR / "invalid_schema" / "pages",
        templates_dir=FIXTURES_DIR / "invalid_schema" / "templates",
    )
    with pytest.raises(SchemaValidationError, match="schema_version must be 1"):
        with TestClient(app):
            pass


# ---------------------------------------------------------- missing static dir fails


def test_missing_static_dir_fails_startup(tmp_path):
    """A missing static directory must fail app construction, not silently 404."""
    from elisecms.app import create_app

    with pytest.raises(RuntimeError, match="Static directory not found"):
        create_app(
            pages_dir=FIXTURES_DIR / "minimal" / "pages",
            templates_dir=FIXTURES_DIR / "minimal" / "templates",
            static_dir=tmp_path / "does-not-exist",
        )


def test_request_observability_logs_exceptions(capsys):
    from elisecms.app import create_app

    app = create_app(
        pages_dir=FIXTURES_DIR / "minimal" / "pages",
        templates_dir=FIXTURES_DIR / "minimal" / "templates",
    )

    @app.get("/boom")
    async def boom():
        raise RuntimeError("boom")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/boom", headers={"X-Request-ID": "req-123"})

    captured = capsys.readouterr()
    assert response.status_code == 500
    assert "path=/boom" in captured.err
    assert "request_id=req-123" in captured.err


# ---------------------------------------------------------- partials rendering


def test_partials_rendered_in_response(with_partials_client):
    """Menu, footer, and language switcher partials are included from the layout."""
    response = with_partials_client.get("/fr/")
    assert response.status_code == 200
    body = response.text
    assert 'class="site-menu"' in body
    assert 'class="site-footer"' in body
    assert 'class="lang-switcher"' in body
    # Menu link to home
    assert 'href="/fr/"' in body
    # Footer copyright is rendered via str.format(year=...): the literal
    # `{year}` placeholder must not leak through to the response body.
    assert "{year}" not in body
    assert "Test Site" in body


def test_menu_order_follows_toml_menu_section(with_partials_client):
    """Menu items render in the order declared in pages/_shared/<lang>.toml [menu]."""
    response = with_partials_client.get("/fr/")
    assert response.status_code == 200
    body = response.text
    # [menu] order in fr.toml is: home, profile, about (about is disabled and omitted).
    home_pos = body.find('href="/fr/"')
    profile_pos = body.find('href="/fr/profil/"')
    assert home_pos != -1 and profile_pos != -1
    assert home_pos < profile_pos, (
        "Menu must follow the [menu] key order from the shared TOML, "
        "not alphabetical discovery order."
    )


def test_menu_hides_disabled_page(with_partials_client):
    """Disabled pages must not appear in the rendered menu."""
    response = with_partials_client.get("/fr/")
    assert response.status_code == 200
    body = response.text
    # Enabled pages present
    assert 'href="/fr/profil/"' in body
    # Disabled `about` page must not be linked from the menu
    assert 'href="/fr/a-propos/"' not in body
    assert 'href="/fr/about/"' not in body


def test_lang_switcher_links(with_partials_client):
    """Switcher mirrors the current page in the target language; falls back to root otherwise."""
    response = with_partials_client.get("/fr/profil/")
    assert response.status_code == 200
    body = response.text
    # FR profile -> EN profile mirrored URL passed via the `next` query parameter
    # (Jinja's urlencode filter leaves slashes unescaped — they are path-safe.)
    assert "/lang/en/?next=/en/profile/" in body
    # On the same page, the FR switcher points back to the FR profile
    assert "/lang/fr/?next=/fr/profil/" in body


# ---------------------------------------------------------- language switch endpoint


def test_lang_switch_sets_cookie(with_partials_client):
    """GET /lang/{target}/ redirects to `next` and sets preferred_lang cookie.

    Note on C5: starlette TestClient strips `Secure` cookies from outbound
    requests on http://testserver, so we inspect the raw Set-Cookie header
    here rather than relying on round-tripping the cookie.
    """
    response = with_partials_client.get(
        "/lang/en/?next=/en/profile/", follow_redirects=False
    )
    assert response.status_code == 302
    assert response.headers["location"] == "/en/profile/"
    set_cookie = response.headers.get("set-cookie", "")
    assert "preferred_lang=en" in set_cookie


def test_lang_switch_cookie_flags(with_partials_client):
    """Set-Cookie must include Secure, HttpOnly, SameSite=Lax, Path=/, Max-Age=31536000.

    See C5 note in test_lang_switch_sets_cookie: header inspection is the
    authoritative check because TestClient does not surface Secure cookies
    via response.cookies on plain http.
    """
    response = with_partials_client.get(
        "/lang/en/?next=/en/profile/", follow_redirects=False
    )
    assert response.status_code == 302
    set_cookie = response.headers.get("set-cookie", "")
    assert "preferred_lang=en" in set_cookie
    assert "Secure" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie or "SameSite=Lax" in set_cookie
    assert "Path=/" in set_cookie
    assert "Max-Age=31536000" in set_cookie


def test_lang_switch_falls_back_to_root_for_invalid_next(with_partials_client):
    """Open-redirect-style or out-of-prefix `next` values must be ignored."""
    # protocol-relative URL
    response = with_partials_client.get(
        "/lang/en/?next=//evil.example.com/", follow_redirects=False
    )
    assert response.status_code == 302
    assert response.headers["location"] == "/en/"

    # absolute URL
    response = with_partials_client.get(
        "/lang/en/?next=https://evil.example.com/", follow_redirects=False
    )
    assert response.status_code == 302
    assert response.headers["location"] == "/en/"


def test_lang_switch_rejects_cross_language_next(with_partials_client):
    """`next` must start with /{target}/ — clicking EN with a /fr/ next must reset to /en/."""
    response = with_partials_client.get(
        "/lang/en/?next=/fr/profil/", follow_redirects=False
    )
    assert response.status_code == 302
    assert response.headers["location"] == "/en/"

    # Other arbitrary site paths are also rejected.
    response = with_partials_client.get(
        "/lang/en/?next=/admin/", follow_redirects=False
    )
    assert response.status_code == 302
    assert response.headers["location"] == "/en/"


def test_lang_switch_unknown_target_returns_404(with_partials_client):
    response = with_partials_client.get("/lang/de/", follow_redirects=False)
    assert response.status_code == 404


def test_lang_switch_default_next_is_target_root(with_partials_client):
    """No `next` -> redirect to /<target>/ and still set the cookie."""
    response = with_partials_client.get("/lang/fr/", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/fr/"
    assert "preferred_lang=fr" in response.headers.get("set-cookie", "")
