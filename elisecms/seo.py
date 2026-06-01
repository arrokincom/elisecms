from __future__ import annotations

from html import escape
from urllib.parse import quote

from elisecms.config import DEFAULT_LANG, LANGUAGES


def build_page_url(base_url: str, page_name: str, page_entry: dict, lang: str) -> str:
    site = base_url.rstrip("/")
    if page_name == "home":
        return f"{site}/{lang}/"

    slug = page_entry.get("config", {}).get("slug", {}).get(lang, "")
    if not slug:
        raise ValueError(f"Missing slug for page '{page_name}' in lang '{lang}'")
    return f"{site}/{lang}/{quote(slug)}/"


def canonical_url(base_url: str, page_name: str, page_entry: dict, lang: str) -> str:
    return build_page_url(base_url, page_name, page_entry, lang)


def hreflang_links(base_url: str, page_name: str, page_entry: dict) -> list[dict[str, str]]:
    links: list[dict[str, str]] = []
    for lang in LANGUAGES:
        links.append(
            {
                "hreflang": lang,
                "href": build_page_url(base_url, page_name, page_entry, lang),
            }
        )
    links.append(
        {
            "hreflang": "x-default",
            "href": build_page_url(base_url, "home", page_entry={"config": {}}, lang=DEFAULT_LANG),
        }
    )
    return links


def page_is_indexable(page_entry: dict) -> bool:
    sitemap_cfg = page_entry.get("config", {}).get("sitemap", {})
    return bool(sitemap_cfg.get("indexable", True))


def build_sitemap_xml(base_url: str, pages: dict[str, dict]) -> str:
    lines = ['<?xml version="1.0" encoding="UTF-8"?>']
    lines.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">')

    for page_name in sorted(pages.keys()):
        entry = pages[page_name]
        if not page_is_indexable(entry):
            continue

        sitemap_cfg = entry.get("config", {}).get("sitemap", {})
        priority = sitemap_cfg.get("priority")
        changefreq = sitemap_cfg.get("changefreq")

        # Canonical loc uses default language URL.
        loc = build_page_url(base_url, page_name, entry, DEFAULT_LANG)
        lines.append("  <url>")
        lines.append(f"    <loc>{escape(loc)}</loc>")

        for alt in hreflang_links(base_url, page_name, entry):
            if alt["hreflang"] == "x-default":
                continue
            lines.append(
                f'    <xhtml:link rel="alternate" hreflang="{escape(alt["hreflang"])}"'
                f' href="{escape(alt["href"])}" />'
            )

        if changefreq:
            lines.append(f"    <changefreq>{escape(str(changefreq))}</changefreq>")
        if priority is not None:
            lines.append(f"    <priority>{float(priority):.1f}</priority>")

        lines.append("  </url>")

    lines.append("</urlset>")
    return "\n".join(lines)


def build_robots_txt(base_url: str) -> str:
    root = base_url.rstrip("/")
    return "\n".join(
        [
            "User-agent: *",
            "Allow: /",
            f"Sitemap: {root}/sitemap.xml",
            "",
        ]
    )
