from elisecms.config import DEFAULT_LANG, LANGUAGES


def parse_accept_language(header: str) -> list[str]:
    """
    Parse an Accept-Language header into a list of base language tags
    ordered by quality factor (q), highest first. Region tags are stripped.

    Example:
      "fr-FR,fr;q=0.9,en-US;q=0.8" -> ["fr", "fr", "en"]
    """
    if not header:
        return []

    items: list[tuple[float, int, str]] = []
    for index, raw in enumerate(header.split(",")):
        token = raw.strip()
        if not token:
            continue
        parts = token.split(";")
        tag = parts[0].strip().lower()
        if not tag or tag == "*":
            continue
        q = 1.0
        for param in parts[1:]:
            param = param.strip()
            if param.startswith("q="):
                try:
                    q = float(param[2:])
                except ValueError:
                    q = 0.0
        base = tag.split("-")[0]
        items.append((q, index, base))

    # Sort by descending q, then by original order to keep stable.
    items.sort(key=lambda t: (-t[0], t[1]))
    # De-duplicate while preserving order: "fr-FR,fr" -> ["fr"], not ["fr","fr"].
    seen: set[str] = set()
    result: list[str] = []
    for q, _index, base in items:
        if q <= 0:
            continue
        if base in seen:
            continue
        seen.add(base)
        result.append(base)
    return result


def resolve_root_lang(cookie: str | None, accept_language: str | None) -> str:
    """
    Resolve the language for the root '/' redirect.

    Order:
      1. preferred_lang cookie if it names a supported language
      2. first supported language from Accept-Language
      3. DEFAULT_LANG (en)
    """
    if cookie in LANGUAGES:
        return cookie
    if accept_language:
        for lang in parse_accept_language(accept_language):
            if lang in LANGUAGES:
                return lang
    return DEFAULT_LANG
