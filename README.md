# elisecms

A flat-file, bilingual, server-rendered CMS engine built on FastAPI and Jinja2.

`elisecms` renders a repo-site: content lives in TOML files, templates live in
the site (a versioned **theme contract** is what the engine guarantees to those
templates), and the engine serves it. It is consumed as a git-pinned dependency
so a site can be upgraded by bumping a tag.

## Install

Pin an exact release in your repo-site's `requirements.txt`:

```
elisecms @ git+https://github.com/arrokincom/elisecms@v1.0.0
```

Releases follow [Semantic Versioning](https://semver.org) and are tagged
`vX.Y.Z`. See [CHANGELOG.md](CHANGELOG.md) for the versioning convention and
[docs/runbooks/engine-upgrade.md](docs/runbooks/engine-upgrade.md) for the
upgrade/rollback procedure.

## Configuration

The engine is driven by a `cms.toml` file at the root of the repo-site:

```toml
content_dir = "./pages"          # page content (TOML)
templates_dir = "./templates"    # Jinja2 templates
static_dir = "./static"          # static assets served at /static
site_url = "https://example.com" # absolute URL for canonical/sitemap links
default_lang = "en"              # language used when none is requested
languages = ["fr", "en"]         # enabled languages
```

All keys are optional (defaults shown). Each can be overridden at runtime by an
environment variable that takes precedence over `cms.toml`: `CMS_CONTENT_DIR`,
`CMS_TEMPLATES_DIR`, `CMS_STATIC_DIR`, `CMS_SITE_URL`, `CMS_DEFAULT_LANG`,
`CMS_LANGUAGES` (comma-separated). Relative paths resolve against `cms.toml`.

## Running a site

```bash
uvicorn elisecms.app:app --host 0.0.0.0 --port 8000
```

- `GET /` redirects to the resolved language home (`/en/` by default).
- `GET /healthz` returns `{"status":"ok"}`.
- `GET /sitemap.xml` and `GET /robots.txt` are generated dynamically.
- Unknown routes return a localized 404.

## Theme contract

Templates live in the repo-site, not in this package. The engine guarantees a
fixed set of render-context variables and Jinja globals (frozen in
[`elisecms/theme.py`](elisecms/theme.py)), versioned by `schema_version` in the
site's `pages/_shared/schema.toml`.

The engine's MAJOR version tracks the `schema_version` it freezes
(`elisecms 1.x` ⇒ `schema_version = 1`). At startup it validates the content's
`schema_version` against its supported range and **refuses to boot** (non-zero
exit, explicit log indicating which way to move the pin) on a mismatch — so an
engine upgrade can never silently break a theme. Any breaking contract change is
marked `BREAKING` in the changelog.

A minimal fallback theme ships in [`elisecms/default_theme/`](elisecms/default_theme/)
and relies only on the contract, so a fresh repo-site renders a baseline before
it provides its own templates (site templates always take precedence).

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .[dev]

pytest          # run the test suite
ruff check .    # lint
```

## License

MIT.
