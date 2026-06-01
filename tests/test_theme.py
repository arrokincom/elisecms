"""Tests for the frozen theme contract (issue #23)."""
import jinja2
import pytest

from elisecms.content import (
    MAX_SCHEMA_VERSION,
    MIN_SCHEMA_VERSION,
    load_shared,
)
from elisecms.errors import SchemaValidationError
from elisecms.render import build_render_context, create_jinja_env
from elisecms.theme import (
    DEFAULT_THEME_DIR,
    JINJA_GLOBAL_NAMES,
    RENDER_CONTEXT_KEYS,
)

FULL_SEO = {
    "title": "Contract Title",
    "description": "desc",
    "canonical": "https://example.com/en/",
    "alternates": [],
    "og_title": "Contract Title",
    "og_description": "desc",
    "og_type": "website",
    "og_url": "https://example.com/en/",
    "og_image": "",
    "twitter_handle": "",
}


# -------------------------------------------------------- contract definitions


def test_render_context_keys_match_contract(tmp_path):
    ctx = build_render_context(
        request=None,
        lang="en",
        page_name="home",
        page={},
        site={},
        year=2026,
        seo={},
    )
    assert set(ctx) == set(RENDER_CONTEXT_KEYS)


def test_create_jinja_env_injects_exactly_the_contract_globals(tmp_path):
    """The env must add exactly the documented globals — no more, no less."""
    builtin = set(jinja2.Environment().globals)
    env = create_jinja_env(tmp_path, static_dir=tmp_path, pages={})
    added = set(env.globals) - builtin
    assert added == set(JINJA_GLOBAL_NAMES)


# ------------------------------------------------------------ default theme


def test_default_theme_ships_baseline_templates():
    for name in ("_layouts/base.html", "home.html", "404.html"):
        assert (DEFAULT_THEME_DIR / name).exists(), f"missing default theme {name}"


def test_default_theme_is_fallback_when_site_has_no_templates(tmp_path):
    """An empty site templates dir falls back to the packaged default theme."""
    empty = tmp_path / "templates"
    empty.mkdir()
    env = create_jinja_env(empty, static_dir=tmp_path, pages={})

    home = env.get_template("home.html").render(lang="en", seo=FULL_SEO)
    assert "Contract Title" in home
    assert 'lang="en"' in home

    not_found = env.get_template("404.html").render(lang="fr", seo={"title": "Introuvable"})
    assert "Introuvable" in not_found
    assert 'lang="fr"' in not_found


def test_site_templates_take_precedence_over_default_theme(tmp_path):
    site = tmp_path / "templates"
    site.mkdir()
    (site / "home.html").write_text("SITE HOME", encoding="utf-8")
    env = create_jinja_env(site, static_dir=tmp_path, pages={})
    assert env.get_template("home.html").render() == "SITE HOME"


# ---------------------------------------------- schema_version <-> contract


def test_schema_version_range_is_coherent():
    assert MIN_SCHEMA_VERSION <= MAX_SCHEMA_VERSION


def test_unsupported_schema_version_fails_with_explicit_message(tmp_path):
    shared = tmp_path / "pages" / "_shared"
    shared.mkdir(parents=True)
    (shared / "schema.toml").write_text(
        f"schema_version = {MAX_SCHEMA_VERSION + 1}\n", encoding="utf-8"
    )
    (shared / "fr.toml").write_text('[site]\nname = "Nom"\n', encoding="utf-8")
    (shared / "en.toml").write_text('[site]\nname = "Name"\n', encoding="utf-8")

    with pytest.raises(SchemaValidationError, match="schema_version"):
        load_shared(tmp_path / "pages")


def test_non_integer_schema_version_is_rejected(tmp_path):
    shared = tmp_path / "pages" / "_shared"
    shared.mkdir(parents=True)
    (shared / "schema.toml").write_text('schema_version = "1"\n', encoding="utf-8")
    (shared / "fr.toml").write_text('[site]\nname = "Nom"\n', encoding="utf-8")
    (shared / "en.toml").write_text('[site]\nname = "Name"\n', encoding="utf-8")

    with pytest.raises(SchemaValidationError):
        load_shared(tmp_path / "pages")


def _write_shared(tmp_path, version: int):
    shared = tmp_path / "pages" / "_shared"
    shared.mkdir(parents=True)
    (shared / "schema.toml").write_text(f"schema_version = {version}\n", encoding="utf-8")
    (shared / "fr.toml").write_text('[site]\nname = "Nom"\n', encoding="utf-8")
    (shared / "en.toml").write_text('[site]\nname = "Name"\n', encoding="utf-8")
    return tmp_path / "pages"


def test_too_new_content_points_upgrade_direction(tmp_path):
    """Content authored for a newer contract tells the operator to upgrade the pin."""
    pages = _write_shared(tmp_path, MAX_SCHEMA_VERSION + 1)
    with pytest.raises(SchemaValidationError, match="requires elisecms >="):
        load_shared(pages)


def test_too_old_content_points_downgrade_direction(tmp_path):
    """Content targeting an older contract tells the operator to pin an older engine."""
    if MIN_SCHEMA_VERSION <= 0:
        pytest.skip("no schema_version below the supported minimum to test")
    pages = _write_shared(tmp_path, MIN_SCHEMA_VERSION - 1)
    with pytest.raises(SchemaValidationError, match="requires elisecms <="):
        load_shared(pages)
