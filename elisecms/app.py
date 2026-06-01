import logging
import logging.config
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from jinja2 import TemplateNotFound

from elisecms.config import DEFAULT_LANG, LANGUAGES, PAGES_DIR, STATIC_DIR, TEMPLATES_DIR
from elisecms.content import build_page_index, deep_merge, load_shared
from elisecms.lang import parse_accept_language, resolve_root_lang
from elisecms.render import build_render_context, create_jinja_env
from elisecms.seo import (
    build_robots_txt,
    build_sitemap_xml,
    canonical_url,
    hreflang_links,
)

logger = logging.getLogger(__name__)

PREFERRED_LANG_COOKIE = "preferred_lang"
PREFERRED_LANG_MAX_AGE = 31536000  # one year

CSP_HEADER = (
    "default-src 'self'; "
    "script-src 'self' https://cdn.jsdelivr.net https://unpkg.com; "
    "style-src 'self'; "
    "font-src 'self'; "
    "img-src 'self' data:; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none';"
)

DEFAULT_404_COPY = {
    "fr": {
        "title": "Page introuvable",
        "message": "La page que vous recherchez n'existe pas.",
        "back_home": "Retour a l'accueil",
    },
    "en": {
        "title": "Page not found",
        "message": "The page you are looking for does not exist.",
        "back_home": "Back to home",
    },
}


def _configure_logging() -> None:
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "default": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                }
            },
            "root": {"level": "INFO", "handlers": ["console"]},
        }
    )


def _set_preferred_lang_cookie(response: RedirectResponse, target: str) -> None:
    response.set_cookie(
        key=PREFERRED_LANG_COOKIE,
        value=target,
        max_age=PREFERRED_LANG_MAX_AGE,
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )


def _apply_security_headers(response: Response) -> None:
    response.headers["Content-Security-Policy"] = CSP_HEADER
    response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"


def create_app(
    pages_dir: Path | None = None,
    templates_dir: Path | None = None,
    static_dir: Path | None = None,
) -> FastAPI:
    _pages_dir = pages_dir or PAGES_DIR
    _templates_dir = templates_dir or TEMPLATES_DIR
    _static_dir = static_dir or STATIC_DIR

    # Per-app-instance state (enables test isolation).
    _state: dict = {"pages": {}, "shared": {}, "env": None}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        _configure_logging()
        logger.info("Startup: loading content from %s", _pages_dir)
        try:
            _state["shared"] = load_shared(_pages_dir)
            _state["pages"] = build_page_index(_pages_dir, _templates_dir)
            _state["env"] = create_jinja_env(
                _templates_dir, _static_dir, pages=_state["pages"]
            )
        except Exception as exc:
            logger.error("Startup failed: %s", exc)
            raise
        logger.info(
            "Loaded %d enabled page(s): %s",
            len(_state["pages"]),
            list(_state["pages"].keys()),
        )
        yield
        logger.info("Shutdown complete.")

    app = FastAPI(
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        _apply_security_headers(response)
        return response

    @app.middleware("http")
    async def request_observability(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or str(uuid4())
        request.state.request_id = request_id
        started_at = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = (perf_counter() - started_at) * 1000
            logger.exception(
                "request method=%s path=%s status=500 duration_ms=%.2f request_id=%s",
                request.method,
                request.url.path,
                duration_ms,
                request_id,
            )
            raise
        duration_ms = (perf_counter() - started_at) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request method=%s path=%s status=%s duration_ms=%.2f request_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            request_id,
        )
        return response

    if not _static_dir.exists():
        logger.error("Static directory not found at %s", _static_dir)
        raise RuntimeError(f"Static directory not found at {_static_dir}")
    app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")

    def _site_url_from_request(request: Request) -> str:
        configured = _state["shared"].get(DEFAULT_LANG, {}).get("site", {}).get("url", "")
        if configured:
            return configured
        return str(request.base_url).rstrip("/")

    # ------------------------------------------------------------------ routes

    @app.get("/")
    async def root_redirect(request: Request) -> RedirectResponse:
        cookie = request.cookies.get(PREFERRED_LANG_COOKIE)
        accept = request.headers.get("accept-language")
        target = resolve_root_lang(cookie, accept)
        return RedirectResponse(url=f"/{target}/", status_code=302)

    @app.get("/sitemap.xml")
    async def sitemap_xml(request: Request) -> Response:
        return Response(
            content=build_sitemap_xml(_site_url_from_request(request), _state["pages"]),
            media_type="application/xml",
        )

    @app.get("/robots.txt")
    async def robots_txt(request: Request) -> PlainTextResponse:
        return PlainTextResponse(content=build_robots_txt(_site_url_from_request(request)))

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/lang/{target}/")
    async def switch_lang(target: str, request: Request) -> RedirectResponse:
        if target not in LANGUAGES:
            raise HTTPException(status_code=404)
        candidate = request.query_params.get("next") or ""
        target_prefix = f"/{target}/"
        if candidate == target_prefix or candidate.startswith(target_prefix):
            next_url = candidate
        else:
            next_url = target_prefix
        logger.info(
            "lang_switch target=%s next=%s candidate=%s",
            target,
            next_url,
            candidate or "(empty)",
        )
        response = RedirectResponse(url=next_url, status_code=302)
        _set_preferred_lang_cookie(response, target)
        return response

    @app.get("/{lang}/")
    async def home(lang: str, request: Request) -> HTMLResponse:
        if lang not in LANGUAGES:
            raise HTTPException(status_code=404)

        page_entry = _state["pages"].get("home")
        if page_entry is None:
            raise HTTPException(status_code=404)

        return _render_page(request, lang, "home", page_entry)

    @app.get("/{lang}/{slug}/")
    async def page(lang: str, slug: str, request: Request) -> HTMLResponse:
        if lang not in LANGUAGES:
            raise HTTPException(status_code=404)

        page_entry, page_name = _resolve_slug(slug, lang)
        if page_entry is None:
            raise HTTPException(status_code=404)

        return _render_page(request, lang, page_name, page_entry)

    # ----------------------------------------------------------------- helpers

    def _resolve_slug(slug: str, lang: str) -> tuple[dict | None, str | None]:
        if not slug:
            return None, None
        for name, entry in _state["pages"].items():
            if entry["config"].get("slug", {}).get(lang) == slug:
                return entry, name
        return None, None

    def _render_page(request: Request, lang: str, page_name: str, page_entry: dict) -> HTMLResponse:
        merged = deep_merge(_state["shared"][lang], page_entry[lang])
        env = _state["env"]
        site = merged.get("site", {})
        meta = merged.get("meta", {})
        site_url = site.get("url") or str(request.base_url).rstrip("/")

        seo = {
            "canonical": canonical_url(site_url, page_name, page_entry, lang),
            "alternates": hreflang_links(site_url, page_name, page_entry),
            "title": meta.get("title", ""),
            "description": meta.get("description") or meta.get("default_description", ""),
            "og_title": meta.get("title", ""),
            "og_description": meta.get("description") or meta.get("default_description", ""),
            "og_type": "website",
            "og_image": meta.get("og_image") or meta.get("default_og_image", ""),
            "og_url": canonical_url(site_url, page_name, page_entry, lang),
            "twitter_handle": meta.get("twitter_handle", ""),
        }

        context = build_render_context(
            request=request,
            lang=lang,
            page_name=page_name,
            page=merged,
            site=site,
            year=datetime.now(UTC).year,
            seo=seo,
        )
        html = env.get_template(page_entry["config"]["template"]).render(**context)
        return HTMLResponse(content=html)

    @app.exception_handler(404)
    async def not_found_handler(request: Request, _exc: HTTPException) -> HTMLResponse:
        path_lang = request.url.path.strip("/").split("/", 1)[0]
        if path_lang in LANGUAGES:
            lang = path_lang
        else:
            lang = DEFAULT_LANG
            for candidate in parse_accept_language(request.headers.get("accept-language", "")):
                if candidate in LANGUAGES:
                    lang = candidate
                    break

        merged = _state["shared"][lang]
        env = _state["env"]
        site = merged.get("site", {})
        meta = merged.get("meta", {})
        site_url = site.get("url") or str(request.base_url).rstrip("/")
        home_entry = _state["pages"].get("home", {"config": {}})
        errors = merged.get("errors", {})
        defaults = DEFAULT_404_COPY.get(lang, DEFAULT_404_COPY[DEFAULT_LANG])
        title = errors.get("not_found_title", defaults["title"])
        message = errors.get("not_found_message", defaults["message"])
        back_home = errors.get("back_home", defaults["back_home"])

        seo = {
            "canonical": canonical_url(site_url, "home", home_entry, lang),
            "alternates": [],
            "title": title,
            "description": meta.get("default_description", ""),
            "og_title": title,
            "og_description": meta.get("default_description", ""),
            "og_type": "website",
            "og_image": meta.get("default_og_image", ""),
            "og_url": canonical_url(site_url, "home", home_entry, lang),
            "twitter_handle": meta.get("twitter_handle", ""),
        }
        context = build_render_context(
            request=request,
            lang=lang,
            page_name=None,
            page=merged,
            site=site,
            year=datetime.now(UTC).year,
            seo=seo,
        )
        try:
            html = env.get_template("404.html").render(**context)
        except TemplateNotFound:
            html = (
                "<!doctype html>"
                f"<html lang=\"{lang}\"><head><meta charset=\"utf-8\"><title>{title}</title></head>"
                f"<body><h1>{title}</h1><p>{message}</p>"
                f"<a href='/{lang}/'>{back_home}</a></body></html>"
            )
        return HTMLResponse(content=html, status_code=status.HTTP_404_NOT_FOUND)

    return app


app = create_app()
