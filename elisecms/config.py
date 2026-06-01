from pathlib import Path

ROOT_DIR = Path(__file__).parent.parent
PAGES_DIR = ROOT_DIR / "pages"
TEMPLATES_DIR = ROOT_DIR / "templates"
STATIC_DIR = ROOT_DIR / "static"

LANGUAGES: list[str] = ["fr", "en"]
DEFAULT_LANG = "en"

# CDN assets — SRI integrity hashes deferred to Slice 4 (security headers).
ALPINE_JS_URL = "https://cdn.jsdelivr.net/npm/@alpinejs/csp@3.14.9/dist/cdn.min.js"
HTMX_JS_URL = "https://unpkg.com/htmx.org@1.9.12/dist/htmx.min.js"
