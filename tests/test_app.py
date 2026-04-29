from pathlib import Path

import pytest

from tests.conftest import make_client

FIXTURES = Path(__file__).parent / "fixtures" / "repos"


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
