"""Configuration resolution for the elisecms engine.

Values are resolved with the precedence: built-in defaults < ``cms.toml`` <
environment variables. ``cms.toml`` lives at the root of the repo-site and lets
the engine serve content from arbitrary directories.
"""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

# Fallback base when no cms.toml is found (preserves the historical layout
# where content lives next to the installed package).
PACKAGE_ROOT = Path(__file__).parent.parent

DEFAULT_CONTENT_DIR = "./pages"
DEFAULT_TEMPLATES_DIR = "./templates"
DEFAULT_STATIC_DIR = "./static"
DEFAULT_SITE_URL = ""
DEFAULT_LANGUAGES: list[str] = ["fr", "en"]
DEFAULT_DEFAULT_LANG = "en"

CONFIG_FILENAME = "cms.toml"

# CDN assets — SRI integrity hashes deferred to Slice 4 (security headers).
ALPINE_JS_URL = "https://cdn.jsdelivr.net/npm/@alpinejs/csp@3.14.9/dist/cdn.min.js"
HTMX_JS_URL = "https://unpkg.com/htmx.org@1.9.12/dist/htmx.min.js"


@dataclass(frozen=True)
class Config:
    content_dir: Path
    templates_dir: Path
    static_dir: Path
    site_url: str
    default_lang: str
    languages: list[str]


def _find_config_file(start: Path) -> Path | None:
    for directory in (start, *start.parents):
        candidate = directory / CONFIG_FILENAME
        if candidate.is_file():
            return candidate
    return None


def _resolve_dir(value: str, base: Path) -> Path:
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    return (base / path).resolve()


def _parse_languages(value: object) -> list[str] | None:
    if isinstance(value, str):
        langs = [item.strip() for item in value.split(",") if item.strip()]
        return langs or None
    if isinstance(value, (list, tuple)):
        langs = [str(item).strip() for item in value if str(item).strip()]
        return langs or None
    return None


def resolve_config(
    start_dir: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Config:
    """Resolve engine configuration.

    ``start_dir`` is where the search for ``cms.toml`` begins (defaults to the
    current working directory). ``env`` defaults to ``os.environ``.
    """
    env = os.environ if env is None else env
    search_root = (start_dir or Path.cwd()).resolve()

    config_file = _find_config_file(search_root)
    if config_file is not None:
        base = config_file.parent
        with config_file.open("rb") as fh:
            data = tomllib.load(fh)
    else:
        base = start_dir.resolve() if start_dir is not None else PACKAGE_ROOT
        data = {}

    content = env.get("CMS_CONTENT_DIR") or data.get("content_dir") or DEFAULT_CONTENT_DIR
    templates = env.get("CMS_TEMPLATES_DIR") or data.get("templates_dir") or DEFAULT_TEMPLATES_DIR
    static = env.get("CMS_STATIC_DIR") or data.get("static_dir") or DEFAULT_STATIC_DIR

    site_url = env.get("CMS_SITE_URL") or data.get("site_url") or DEFAULT_SITE_URL
    default_lang = env.get("CMS_DEFAULT_LANG") or data.get("default_lang") or DEFAULT_DEFAULT_LANG

    languages = (
        _parse_languages(env.get("CMS_LANGUAGES"))
        or _parse_languages(data.get("languages"))
        or list(DEFAULT_LANGUAGES)
    )

    return Config(
        content_dir=_resolve_dir(content, base),
        templates_dir=_resolve_dir(templates, base),
        static_dir=_resolve_dir(static, base),
        site_url=site_url,
        default_lang=default_lang,
        languages=languages,
    )


# Module-level resolved config and backwards-compatible aliases. Imported by
# app.py, lang.py, and seo.py.
CONFIG = resolve_config()

PAGES_DIR = CONFIG.content_dir
TEMPLATES_DIR = CONFIG.templates_dir
STATIC_DIR = CONFIG.static_dir
SITE_URL = CONFIG.site_url
LANGUAGES = CONFIG.languages
DEFAULT_LANG = CONFIG.default_lang
