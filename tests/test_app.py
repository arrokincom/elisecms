from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from core.errors import MalformedTomlError
from tests.conftest import FIXTURES_DIR, make_client


# ---------------------------------------------------------- root redirect


def test_root_redirects_to_en(minimal_client):
    response = minimal_client.get("/", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/en/"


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


# ---------------------------------------------------------- startup loads once


def test_content_loads_once_at_startup_not_per_request():
    """
    Lifespan must read TOML files at startup. Subsequent requests must not
    re-parse content. We spy on `load_toml` and assert no calls occur after
    the lifespan has completed.
    """
    from core import content as content_module
    from core.app import create_app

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
    from core.app import create_app

    app = create_app(
        pages_dir=FIXTURES_DIR / "malformed" / "pages",
        templates_dir=FIXTURES_DIR / "malformed" / "templates",
    )
    with pytest.raises(MalformedTomlError, match="fr.toml"):
        with TestClient(app):
            pass


# ---------------------------------------------------------- missing static dir fails


def test_missing_static_dir_fails_startup(tmp_path):
    """A missing static directory must fail app construction, not silently 404."""
    from core.app import create_app

    with pytest.raises(RuntimeError, match="Static directory not found"):
        create_app(
            pages_dir=FIXTURES_DIR / "minimal" / "pages",
            templates_dir=FIXTURES_DIR / "minimal" / "templates",
            static_dir=tmp_path / "does-not-exist",
        )
