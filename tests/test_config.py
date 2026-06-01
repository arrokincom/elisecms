from pathlib import Path

from elisecms.config import resolve_config

CUSTOM_TOML = """\
content_dir = "./content"
templates_dir = "./views"
static_dir = "./assets"
site_url = "https://example.com"
default_lang = "fr"
languages = ["fr", "en", "de"]
"""


def test_defaults_when_no_config_file(tmp_path: Path):
    cfg = resolve_config(start_dir=tmp_path, env={})

    assert cfg.content_dir == (tmp_path / "pages").resolve()
    assert cfg.templates_dir == (tmp_path / "templates").resolve()
    assert cfg.static_dir == (tmp_path / "static").resolve()
    assert cfg.site_url == ""
    assert cfg.default_lang == "en"
    assert cfg.languages == ["fr", "en"]


def test_custom_cms_toml(tmp_path: Path):
    (tmp_path / "cms.toml").write_text(CUSTOM_TOML)

    cfg = resolve_config(start_dir=tmp_path, env={})

    assert cfg.content_dir == (tmp_path / "content").resolve()
    assert cfg.templates_dir == (tmp_path / "views").resolve()
    assert cfg.static_dir == (tmp_path / "assets").resolve()
    assert cfg.site_url == "https://example.com"
    assert cfg.default_lang == "fr"
    assert cfg.languages == ["fr", "en", "de"]


def test_relative_paths_resolve_against_config_dir(tmp_path: Path):
    nested = tmp_path / "site"
    nested.mkdir()
    (nested / "cms.toml").write_text('content_dir = "./pages"\n')
    deeper = nested / "a" / "b"
    deeper.mkdir(parents=True)

    cfg = resolve_config(start_dir=deeper, env={})

    assert cfg.content_dir == (nested / "pages").resolve()


def test_absolute_path_in_cms_toml(tmp_path: Path):
    target = tmp_path / "elsewhere"
    (tmp_path / "cms.toml").write_text(f'content_dir = "{target}"\n')

    cfg = resolve_config(start_dir=tmp_path, env={})

    assert cfg.content_dir == target


def test_env_overrides_cms_toml(tmp_path: Path):
    (tmp_path / "cms.toml").write_text(CUSTOM_TOML)
    override = tmp_path / "override_pages"
    env = {
        "CMS_CONTENT_DIR": str(override),
        "CMS_SITE_URL": "https://env.example",
        "CMS_DEFAULT_LANG": "en",
        "CMS_LANGUAGES": "en, fr",
    }

    cfg = resolve_config(start_dir=tmp_path, env=env)

    assert cfg.content_dir == override
    assert cfg.site_url == "https://env.example"
    assert cfg.default_lang == "en"
    assert cfg.languages == ["en", "fr"]
    # Untouched keys still come from cms.toml.
    assert cfg.templates_dir == (tmp_path / "views").resolve()
