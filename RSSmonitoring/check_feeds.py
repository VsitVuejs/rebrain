"""Проверка лент из tasks.md: доступность + парсаемость feedparser'ом."""

import feedparser
import httpx

URLS = [
    ("ria", "https://ria.ru/export/rss2/archive/index.xml"),
    ("tass", "https://tass.ru/rss/v2.xml"),
    ("kommersant", "https://www.kommersant.ru/RSS/news.xml"),
]

for name, url in URLS:
    try:
        r = httpx.get(url, follow_redirects=True, timeout=30)
        parsed = feedparser.parse(r.content)
        entries = parsed.entries
        sample = entries[0].get("title", "")[:60] if entries else ""
        print(f"{name}: http={r.status_code} entries={len(entries)} bozo={parsed.bozo} {sample!r}")
    except Exception as exc:
        print(f"{name}: FAIL {type(exc).__name__}: {exc}")
