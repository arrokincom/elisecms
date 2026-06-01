"""The elisecms theme contract.

Templates live entirely in the repo-site (``templates_dir``). This module
freezes what the engine guarantees to those templates so that engine upgrades
do not silently break user themes. The contract has two halves:

* **Render context** — variables passed to ``template.render(...)`` on every
  page render (``RENDER_CONTEXT_KEYS``).
* **Jinja globals** — helpers and constants injected into the Jinja
  environment, available in every template (``JINJA_GLOBAL_NAMES``).

The contract is versioned by ``schema_version`` (see
``elisecms.content.MIN_SCHEMA_VERSION`` / ``MAX_SCHEMA_VERSION``): any breaking
change to the names below bumps the supported schema range. Content declares
its expected contract via ``pages/_shared/schema.toml``; the engine refuses to
boot against a ``schema_version`` it does not support.

The engine also ships a minimal fallback theme (``DEFAULT_THEME_DIR``) that
relies only on this contract, so a repo-site can render before it provides its
own templates.
"""

from __future__ import annotations

from pathlib import Path

# Bundled fallback theme. Site templates take precedence; these fill the gaps.
DEFAULT_THEME_DIR = Path(__file__).parent / "default_theme"

# Variables injected into every page render. See elisecms.app and the README
# section "Creating a theme" for the meaning of each.
RENDER_CONTEXT_KEYS = frozenset(
    {
        "request",
        "lang",
        "page_name",
        "page",
        "site",
        "year",
        "seo",
    }
)

# Helpers and constants available as Jinja globals in every template.
JINJA_GLOBAL_NAMES = frozenset(
    {
        "url_for",
        "alt_lang_url",
        "asset_url",
        "enabled_pages",
        "ALPINE_JS_URL",
        "HTMX_JS_URL",
    }
)
