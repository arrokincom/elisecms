from elisecms.lang import parse_accept_language, resolve_root_lang

# ---------------------------------------------------------- resolve_root_lang


def test_resolve_root_lang_cookie_priority():
    """Cookie wins over Accept-Language and over the default."""
    assert resolve_root_lang("fr", "en-US,en;q=0.9") == "fr"
    assert resolve_root_lang("en", "fr-FR,fr;q=0.9") == "en"


def test_resolve_root_lang_accept_language_fallback():
    """Without a (valid) cookie, resolve via Accept-Language; fall back to en."""
    # No cookie at all -> Accept-Language
    assert resolve_root_lang(None, "fr-FR,fr;q=0.9,en;q=0.8") == "fr"
    assert resolve_root_lang(None, "en-US,en;q=0.9") == "en"
    # Invalid cookie value -> Accept-Language
    assert resolve_root_lang("de", "fr;q=0.9") == "fr"
    # No Accept-Language and no cookie -> default en
    assert resolve_root_lang(None, None) == "en"
    # Empty Accept-Language -> default en
    assert resolve_root_lang(None, "") == "en"
    # Accept-Language with only unsupported langs -> default en
    assert resolve_root_lang(None, "de,it;q=0.5") == "en"


# ---------------------------------------------------------- parse_accept_language


def test_parse_accept_language_orders_by_q():
    parsed = parse_accept_language("en;q=0.5,fr;q=0.9")
    assert parsed[0] == "fr"
    assert parsed[1] == "en"


def test_parse_accept_language_strips_region():
    parsed = parse_accept_language("fr-CA")
    assert parsed == ["fr"]


def test_parse_accept_language_dedups_preserving_order():
    """`fr-FR,fr` collapses to ['fr']; first occurrence (highest q) wins."""
    assert parse_accept_language("fr-FR,fr;q=0.9") == ["fr"]
    assert parse_accept_language("fr-CA,en;q=0.5,fr;q=0.7") == ["fr", "en"]
