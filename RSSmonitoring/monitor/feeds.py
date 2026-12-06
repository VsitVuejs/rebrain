"""Загрузка и разбор RSS-лент (Google News, Kursiv, InBusiness и др.)."""

from __future__ import annotations

import html
import logging
import re
import time
from dataclasses import dataclass
from datetime import UTC, datetime

import feedparser
import httpx

logger = logging.getLogger(__name__)

_TAG_RE = re.compile(r"<[^>]+>")
_TIMEOUT = httpx.Timeout(15.0)


@dataclass(frozen=True)
class FeedEntry:
    """Нормализованная запись RSS-ленты."""

    guid: str
    source: str
    title: str
    link: str
    published_at: datetime
    text: str


def _clean_html(raw: str | None) -> str:
    """Убирает HTML-теги и приводит пробелы в порядок."""
    if not raw:
        return ""
    text = html.unescape(_TAG_RE.sub(" ", raw))
    return " ".join(text.split())


def _clean_title(raw: str) -> str:
    """У Google News заголовок заканчивается на ' - Название издания' — отрезаем хвост.

    Иначе название издания попадает в NER как ложная ORG-сущность.
    """
    return raw.rsplit(" - ", 1)[0].strip()


def _parse_published(entry: feedparser.FeedParserDict) -> datetime:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        return datetime.fromtimestamp(time.mktime(parsed), tz=UTC)
    return datetime.now(tz=UTC)


def _parse_source(entry: feedparser.FeedParserDict, feed_title: str) -> str:
    """Источник: поле <source> (формат Google News), иначе заголовок самой ленты."""
    source = entry.get("source")
    if isinstance(source, dict):
        return source.get("title") or feed_title
    return feed_title


async def fetch_feed_entries(url: str) -> list[FeedEntry]:
    """Скачивает RSS и возвращает нормализованные записи.

    Ошибки сети/парсинга не глушим: пусть их перехватывает вызывающий код.
    """
    async with httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True) as client:
        response = await client.get(url)
        response.raise_for_status()

    parsed_feed = feedparser.parse(response.content)
    feed_title = (parsed_feed.feed.get("title") or "RSS").strip()
    entries: list[FeedEntry] = []
    for item in parsed_feed.entries:
        link = item.get("link", "")
        guid = item.get("id", "") or link
        if not guid or not link:
            continue
        source = _parse_source(item, feed_title)
        raw_title = html.unescape(item.get("title", "")).strip()
        # Хвост ' - Издание' режем только у Google News: у прямых лент ' - ' может
        # быть частью заголовка (например, 'Астана - Караганда').
        title = _clean_title(raw_title) if item.get("source") else raw_title
        entries.append(
            FeedEntry(
                guid=guid,
                source=source,
                title=title,
                link=link,
                published_at=_parse_published(item),
                text=_clean_html(item.get("description", "")) or title,
            )
        )
    return entries
