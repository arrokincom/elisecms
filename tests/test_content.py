from pathlib import Path

import pytest

from core.content import build_page_index, deep_merge, discover_pages, load_toml
from core.errors import MalformedTomlError

FIXTURES = Path(__file__).parent / "fixtures" / "repos"
MINIMAL_PAGES = FIXTURES / "minimal" / "pages"
MINIMAL_TEMPLATES = FIXTURES / "minimal" / "templates"
OFF_PAGE_PAGES = FIXTURES / "with_off_page" / "pages"
OFF_PAGE_TEMPLATES = FIXTURES / "with_off_page" / "templates"


# ------------------------------------------------------------------ load_toml


def test_load_toml_valid(tmp_path):
    f = tmp_path / "valid.toml"
    f.write_text('[hero]\nheading = "Hello"\n', encoding="utf-8")
    result = load_toml(f)
    assert result == {"hero": {"heading": "Hello"}}


def test_load_toml_invalid(tmp_path):
    f = tmp_path / "bad.toml"
    f.write_text("not valid toml ===", encoding="utf-8")
    with pytest.raises(MalformedTomlError, match=str(f)):
        load_toml(f)


def test_load_toml_missing_file(tmp_path):
    with pytest.raises(MalformedTomlError, match="file not found"):
        load_toml(tmp_path / "ghost.toml")


# --------------------------------------------------------------- discover_pages


def test_discover_pages_returns_home():
    pages = discover_pages(MINIMAL_PAGES)
    assert "home" in pages


def test_discover_excludes_shared_prefix():
    pages = discover_pages(MINIMAL_PAGES)
    assert "_shared" not in pages


# ------------------------------------------------------------- build_page_index


def test_app_lifespan_loads_pages():
    index = build_page_index(MINIMAL_PAGES, MINIMAL_TEMPLATES)
    assert "home" in index
    assert "fr" in index["home"]
    assert "en" in index["home"]


def test_discover_excludes_off_pages():
    index = build_page_index(OFF_PAGE_PAGES, OFF_PAGE_TEMPLATES)
    assert "home" in index
    assert "about" not in index, "Disabled page must not appear in the enabled page index"


def test_non_home_page_requires_non_empty_slug(tmp_path):
    """Empty slugs are reserved for the home page (would collide at /{lang}/)."""
    pages = tmp_path / "pages"
    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "broken.html").write_text("ok", encoding="utf-8")

    broken = pages / "broken"
    broken.mkdir(parents=True)
    (broken / "page.toml").write_text(
        'template = "broken.html"\nstatus = "on"\n[slug]\nfr = ""\nen = ""\n',
        encoding="utf-8",
    )
    (broken / "fr.toml").write_text("[meta]\ntitle = \"x\"\n", encoding="utf-8")
    (broken / "en.toml").write_text("[meta]\ntitle = \"x\"\n", encoding="utf-8")

    with pytest.raises(ValueError, match="empty slug is reserved for home"):
        build_page_index(pages, templates)


# ------------------------------------------------------------------ deep_merge


def test_deep_merge_shared_overrides():
    shared = {"site": {"name": "Default"}, "meta": {"description": "shared desc"}}
    page = {"meta": {"title": "Page Title"}, "hero": {"heading": "Hi"}}
    merged = deep_merge(shared, page)

    assert merged["site"] == {"name": "Default"}
    assert merged["meta"]["title"] == "Page Title"
    assert merged["meta"]["description"] == "shared desc"
    assert merged["hero"] == {"heading": "Hi"}


def test_deep_merge_page_value_wins_on_scalar_conflict():
    base = {"site": {"name": "Base"}}
    override = {"site": {"name": "Override"}}
    merged = deep_merge(base, override)
    assert merged["site"]["name"] == "Override"


# ---------------------------------------------------------- shared schema file


def test_shared_schema_version_file():
    """pages/_shared/schema.toml must exist and declare schema_version = 1."""
    repo_root = Path(__file__).parent.parent
    schema_path = repo_root / "pages" / "_shared" / "schema.toml"
    assert schema_path.exists(), f"missing {schema_path}"
    parsed = load_toml(schema_path)
    assert parsed.get("schema_version") == 1
