from pathlib import Path

import pytest
from fastapi.testclient import TestClient

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "repos"


def make_client(scenario: str) -> TestClient:
    from elisecms.app import create_app

    app = create_app(
        pages_dir=FIXTURES_DIR / scenario / "pages",
        templates_dir=FIXTURES_DIR / scenario / "templates",
    )
    return TestClient(app, raise_server_exceptions=True)


@pytest.fixture
def minimal_client():
    with make_client("minimal") as client:
        yield client


@pytest.fixture
def off_page_client():
    with make_client("with_off_page") as client:
        yield client


@pytest.fixture
def with_partials_client():
    with make_client("with_partials") as client:
        yield client
