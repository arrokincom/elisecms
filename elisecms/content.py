import logging
import tomllib
from pathlib import Path

from elisecms.errors import (
    InvalidContentReferenceError,
    MalformedTomlError,
    MissingKeyError,
    SchemaValidationError,
)

logger = logging.getLogger(__name__)

ALLOWED_STATUSES = frozenset({"on", "off"})

# The content schema version doubles as the theme-contract version: the set of
# variables and Jinja globals the engine guarantees to templates (see
# elisecms/theme.py). Any breaking change to that contract bumps the upper
# bound here. The engine accepts content declaring any schema_version in the
# inclusive [MIN, MAX] range so a site can be upgraded without an immediate
# content rewrite.
MIN_SCHEMA_VERSION = 1
MAX_SCHEMA_VERSION = 1


def _collect_key_paths(data: dict, prefix: str = "") -> set[str]:
    paths: set[str] = set()
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        paths.add(path)
        if isinstance(value, dict):
            paths.update(_collect_key_paths(value, path))
    return paths


def _validate_lang_key_parity(fr_data: dict, en_data: dict, scope: str) -> None:
    fr_paths = _collect_key_paths(fr_data)
    en_paths = _collect_key_paths(en_data)
    only_fr = sorted(fr_paths - en_paths)
    only_en = sorted(en_paths - fr_paths)
    if only_fr or only_en:
        details: list[str] = []
        if only_fr:
            details.append("FR-only keys: " + ", ".join(only_fr))
        if only_en:
            details.append("EN-only keys: " + ", ".join(only_en))
        raise MissingKeyError(f"{scope}: FR/EN key mismatch. " + " | ".join(details))


def _iter_target_references(data: object, prefix: str = ""):
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else key
            if key.endswith("_target"):
                yield path, value
            yield from _iter_target_references(value, path)
    elif isinstance(data, list):
        for index, value in enumerate(data):
            path = f"{prefix}[{index}]"
            yield from _iter_target_references(value, path)


def _validate_target_references(index: dict[str, dict]) -> None:
    enabled_pages = set(index.keys())
    for page_name, entry in index.items():
        for lang in ("fr", "en"):
            for path, target in _iter_target_references(entry[lang]):
                if not isinstance(target, str) or not target:
                    raise InvalidContentReferenceError(
                        f"{page_name}.{lang}.{path}: target must be a non-empty page name"
                    )
                if target not in enabled_pages:
                    raise InvalidContentReferenceError(
                        f"{page_name}.{lang}.{path}: target '{target}' is not an enabled page"
                    )


def _supported_versions_phrase() -> str:
    if MIN_SCHEMA_VERSION == MAX_SCHEMA_VERSION:
        return f"schema_version must be {MIN_SCHEMA_VERSION}"
    return f"schema_version must be between {MIN_SCHEMA_VERSION} and {MAX_SCHEMA_VERSION}"


def _engine_compatibility_hint(version: object) -> str:
    """Directional upgrade guidance for an out-of-range schema_version.

    The engine's major version tracks the theme-contract (schema_version) it
    freezes, so an incompatible content set points the operator at the engine
    pin to change rather than failing obscurely.
    """
    if isinstance(version, int) and version > MAX_SCHEMA_VERSION:
        return (
            f"this content targets a newer theme contract (schema_version {version}); "
            f"it requires elisecms >= the release that supports schema_version {version}. "
            f"Bump the elisecms tag pinned in requirements.txt."
        )
    if isinstance(version, int) and version < MIN_SCHEMA_VERSION:
        return (
            f"this content targets an older theme contract (schema_version {version}); "
            f"it requires elisecms <= the last release that supports schema_version "
            f"{version}. Pin an older elisecms tag in requirements.txt."
        )
    return "declare schema_version as an integer within the supported range."


def _load_shared_schema(shared_dir: Path) -> None:
    schema_path = shared_dir / "schema.toml"
    schema = load_toml(schema_path)
    version = schema.get("schema_version")
    if not isinstance(version, int) or not (
        MIN_SCHEMA_VERSION <= version <= MAX_SCHEMA_VERSION
    ):
        raise SchemaValidationError(
            f"{schema_path}: {_supported_versions_phrase()}; got {version!r}. "
            f"{_engine_compatibility_hint(version)} "
            f"See README, 'Upgrading the engine'."
        )


def load_toml(path: Path) -> dict:
    """Parse a TOML file. Raises MalformedTomlError on missing file or parse failure."""
    try:
        with open(path, "rb") as fh:
            return tomllib.load(fh)
    except FileNotFoundError as exc:
        raise MalformedTomlError(f"{path}: file not found") from exc
    except tomllib.TOMLDecodeError as exc:
        raise MalformedTomlError(f"{path}: {exc}") from exc


def discover_pages(pages_dir: Path) -> list[str]:
    """Sorted page names: subdirs of pages_dir containing page.toml, excluding _shared."""
    return sorted(
        d.name
        for d in pages_dir.iterdir()
        if d.is_dir() and not d.name.startswith("_") and (d / "page.toml").exists()
    )


def build_page_index(pages_dir: Path, templates_dir: Path) -> dict[str, dict]:
    """
    Discover pages, parse TOML, and return an index of enabled pages only.

    Returns: {page_name: {"config": {...}, "fr": {...}, "en": {...}}}
    Raises MalformedTomlError or ValueError on invalid content; caller should exit(1).
    """
    index: dict[str, dict] = {}

    for name in discover_pages(pages_dir):
        page_dir = pages_dir / name
        config = load_toml(page_dir / "page.toml")

        status = config.get("status", "on")
        if status not in ALLOWED_STATUSES:
            raise ValueError(
                f"{page_dir / 'page.toml'}: invalid status '{status}', allowed values: on|off"
            )

        if status == "off":
            logger.info("Page '%s' is disabled (status=off), skipping", name)
            continue

        template_name = config.get("template")
        if not template_name:
            raise ValueError(f"{page_dir / 'page.toml'}: missing required key 'template'")

        template_path = templates_dir / template_name
        if not template_path.exists():
            raise ValueError(
                f"templates/{template_name}: not found"
                f" (referenced by {page_dir / 'page.toml'})"
            )

        # Empty slugs are reserved for the `home` page (which routes at /{lang}/).
        # Any other page with an empty slug would silently collide with home.
        slugs = config.get("slug", {})
        if name != "home":
            for lang_code in ("fr", "en"):
                if slugs.get(lang_code, "") == "":
                    raise ValueError(
                        f"{page_dir / 'page.toml'}: slug.{lang_code} must be non-empty "
                        f"for non-home page '{name}' (empty slug is reserved for home)"
                    )

        index[name] = {
            "config": config,
            "fr": load_toml(page_dir / "fr.toml"),
            "en": load_toml(page_dir / "en.toml"),
        }
        _validate_lang_key_parity(index[name]["fr"], index[name]["en"], str(page_dir))

    _validate_target_references(index)
    return index


def load_shared(pages_dir: Path) -> dict[str, dict]:
    """Load shared content for all languages. Returns {"fr": {...}, "en": {...}}."""
    shared_dir = pages_dir / "_shared"
    _load_shared_schema(shared_dir)
    shared = {
        "fr": load_toml(shared_dir / "fr.toml"),
        "en": load_toml(shared_dir / "en.toml"),
    }
    _validate_lang_key_parity(shared["fr"], shared["en"], str(shared_dir))
    return shared


def deep_merge(base: dict, override: dict) -> dict:
    """
    Merge override into base. For keys where both sides are dicts, merge recursively
    one level deep (section-level). Override wins on scalar conflicts.
    """
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = {**result[key], **value}
        else:
            result[key] = value
    return result
