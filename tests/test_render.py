from pathlib import Path

import pytest

from elisecms.content import build_page_index, deep_merge, load_shared
from elisecms.render import create_jinja_env, make_alt_lang_url, make_url_for

FIXTURES = Path(__file__).parent / "fixtures" / "repos"
MINIMAL = FIXTURES / "minimal"
WITH_PARTIALS = FIXTURES / "with_partials"


def _build_partials_index() -> dict:
    return build_page_index(
        WITH_PARTIALS / "pages", WITH_PARTIALS / "templates"
    )


def _render_home(lang: str) -> str:
    pages_dir = MINIMAL / "pages"
    templates_dir = MINIMAL / "templates"
    shared = load_shared(pages_dir)
    pages = build_page_index(pages_dir, templates_dir)
    env = create_jinja_env(templates_dir)
    page_entry = pages["home"]
    merged = deep_merge(shared[lang], page_entry[lang])
    return env.get_template(page_entry["config"]["template"]).render(
        lang=lang,
        page_name="home",
        page=merged,
        site=merged.get("site", {}),
        year=2026,
        request=None,
    )


def test_render_home_fr():
    html = _render_home("fr")
    assert "Titre FR" in html
    assert 'lang="fr"' in html


def test_render_home_en():
    html = _render_home("en")
    assert "Heading EN" in html
    assert 'lang="en"' in html


def test_render_html_lang_attribute_matches_language():
    fr_html = _render_home("fr")
    en_html = _render_home("en")
    assert 'lang="fr"' in fr_html
    assert 'lang="en"' in en_html
    assert 'lang="en"' not in fr_html
    assert 'lang="fr"' not in en_html


# ---------------------------------------------------------- url_for


def test_url_for_home_fr():
    pages = _build_partials_index()
    url_for = make_url_for(pages)
    assert url_for("home", "fr") == "/fr/"


def test_url_for_slugged_page_en():
    pages = _build_partials_index()
    url_for = make_url_for(pages)
    assert url_for("profile", "en") == "/en/profile/"
    assert url_for("profile", "fr") == "/fr/profil/"


def test_url_for_disabled_page_raises():
    """Disabled pages are not in the enabled-page index, so url_for must fail."""
    pages = _build_partials_index()
    assert "about" not in pages, "fixture sanity: about must be disabled"
    url_for = make_url_for(pages)
    with pytest.raises(ValueError, match="about"):
        url_for("about", "fr")


# ---------------------------------------------------------- alt_lang_url


def test_alt_lang_url_existing():
    pages = _build_partials_index()
    alt = make_alt_lang_url(pages)
    assert alt("profile", "fr", "en") == "/en/profile/"
    assert alt("profile", "en", "fr") == "/fr/profil/"
    assert alt("home", "fr", "en") == "/en/"


def test_alt_lang_url_non_routable_context_returns_root():
    pages = _build_partials_index()
    alt = make_alt_lang_url(pages)
    # Page name not in enabled index -> fall back to target-language root
    assert alt("missing", "fr", "en") == "/en/"
    assert alt("about", "fr", "en") == "/en/"  # disabled page is non-routable
    assert alt(None, "fr", "en") == "/en/"
