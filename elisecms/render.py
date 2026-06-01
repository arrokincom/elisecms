import json
import logging
from pathlib import Path

import jinja2

from elisecms.config import ALPINE_JS_URL, HTMX_JS_URL, STATIC_DIR
from elisecms.theme import DEFAULT_THEME_DIR

logger = logging.getLogger(__name__)


def build_render_context(
    *,
    request,
    lang: str,
    page_name: str | None,
    page: dict,
    site: dict,
    year: int,
    seo: dict,
) -> dict:
    """Assemble the per-render template context (the theme contract).

    Single source of truth for the variables every template receives. The keys
    returned here must match ``elisecms.theme.RENDER_CONTEXT_KEYS``.
    """
    return {
        "request": request,
        "lang": lang,
        "page_name": page_name,
        "page": page,
        "site": site,
        "year": year,
        "seo": seo,
    }


def _resolve_asset(static_dir: Path, filename: str) -> str:
    """
    Resolve a static asset filename to its URL path.
    Reads static/manifest.json if present (written by the CSS build step).
    Falls back to the literal filename when no manifest exists.
    """
    manifest_path = static_dir / "manifest.json"
    if manifest_path.exists():
        try:
            manifest: dict = json.loads(manifest_path.read_text(encoding="utf-8"))
            if filename in manifest:
                return f"/static/{manifest[filename]}"
        except (OSError, json.JSONDecodeError):
            logger.warning("Failed to read static/manifest.json, using fallback")
    return f"/static/{filename}"


def make_url_for(pages: dict[str, dict]):
    """Build a url_for(page, lang) helper bound to an enabled-pages index.

    The returned closure captures `pages` by reference. The app builds the
    Jinja env once at lifespan startup, after the page index is finalized,
    and never mutates it afterwards (TOML is reloaded only on full process
    restart). If that invariant ever changes — e.g. hot-reload during dev —
    callers must rebuild the env, not mutate `pages` in place, otherwise
    helpers may return stale URLs.
    """

    def url_for(page: str, lang: str) -> str:
        entry = pages.get(page)
        if entry is None:
            enabled = ", ".join(sorted(pages.keys())) or "(none)"
            raise ValueError(
                f"url_for: '{page}' is not an enabled page; "
                f"only enabled pages are routable. "
                f"Enabled pages: {enabled}"
            )
        # The home page is the single page that lives at /{lang}/.
        # Empty slugs are validated to be reserved for home at content-load time
        # (see elisecms/content.build_page_index), so this is unambiguous.
        if page == "home":
            return f"/{lang}/"
        slug = entry["config"].get("slug", {}).get(lang, "")
        if not slug:
            raise ValueError(
                f"url_for: page '{page}' has no slug for lang '{lang}'"
            )
        return f"/{lang}/{slug}/"

    return url_for


def make_alt_lang_url(pages: dict[str, dict]):
    """
    Build an alt_lang_url(current_page, current_lang, target_lang) helper.

    If current_page is a routable enabled page, returns the equivalent URL
    in target_lang. Otherwise falls back to the target-language root.

    The spec signature is `current_page: str`. We deliberately accept
    `str | None` so non-routable render contexts (e.g. a future localized
    404 page that has no `page_name`) can pass `None` explicitly without
    forcing callers to invent a sentinel string. `None` and any unknown
    page name behave identically: fall back to /{target_lang}/.
    """
    url_for = make_url_for(pages)

    def alt_lang_url(
        current_page: str | None, current_lang: str, target_lang: str
    ) -> str:
        if current_page and current_page in pages:
            return url_for(current_page, target_lang)
        return f"/{target_lang}/"

    return alt_lang_url


def create_jinja_env(
    templates_dir: Path,
    static_dir: Path | None = None,
    pages: dict[str, dict] | None = None,
) -> jinja2.Environment:
    _static_dir = static_dir or STATIC_DIR
    _pages = pages if pages is not None else {}

    # Site templates win; the bundled default theme fills any gaps so the
    # engine can always render a baseline (see elisecms/default_theme).
    loader = jinja2.ChoiceLoader(
        [
            jinja2.FileSystemLoader(str(templates_dir)),
            jinja2.FileSystemLoader(str(DEFAULT_THEME_DIR)),
        ]
    )
    env = jinja2.Environment(
        loader=loader,
        autoescape=jinja2.select_autoescape(["html"]),
        undefined=jinja2.StrictUndefined,
    )

    def asset_url(filename: str) -> str:
        return _resolve_asset(_static_dir, filename)

    env.globals["asset_url"] = asset_url
    env.globals["url_for"] = make_url_for(_pages)
    env.globals["alt_lang_url"] = make_alt_lang_url(_pages)
    env.globals["enabled_pages"] = list(_pages.keys())
    env.globals["ALPINE_JS_URL"] = ALPINE_JS_URL
    env.globals["HTMX_JS_URL"] = HTMX_JS_URL

    return env
