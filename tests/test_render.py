from pathlib import Path

import pytest

from core.content import build_page_index, deep_merge, load_shared
from core.render import create_jinja_env

FIXTURES = Path(__file__).parent / "fixtures" / "repos"
MINIMAL = FIXTURES / "minimal"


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
