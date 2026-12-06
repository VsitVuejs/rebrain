"""Monitor: опрос RSS-лент по расписанию + HTTP API (/health, /refresh).

Никак не знает о воркере — общение только через очередь Redis.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import FastAPI
from faststream.redis import RedisBroker

from monitor.feeds import FeedEntry, fetch_feed_entries
from shared.config import settings
from shared.models import NewsMessage

logger = logging.getLogger(__name__)

SEEN_GUIDS_KEY = "monitor:seen_guids"

broker = RedisBroker(settings.redis_url)
_redis = aioredis.from_url(settings.redis_url, decode_responses=True)


async def _publish_entry(entry: FeedEntry, topic: str) -> None:
    """Публикует сообщение в очередь. sadd вернул 1 только для нового guid."""
    await broker.publish(
        NewsMessage(
            source=entry.source,
            topic=topic,
            title=entry.title,
            link=entry.link,
            published_at=entry.published_at,
            text=entry.text,
        ),
        channel=settings.news_channel,
    )


async def poll_all_feeds() -> int:
    """Опрашивает все ленты, публикует новые записи. Возвращает счётчик новых.

    Упавшая лента или битый XML не роняют опрос остальных — логируем и продолжаем.
    """
    published = 0
    for topic, url in settings.feeds:
        try:
            entries = await fetch_feed_entries(url)
        except Exception:
            logger.exception("Не удалось получить ленту %s (%s)", topic, url)
            continue

        for entry in entries:
            try:
                is_new = await _redis.sadd(SEEN_GUIDS_KEY, entry.guid)
                if not is_new:
                    continue
                await _publish_entry(entry, topic)
                published += 1
            except Exception:
                logger.exception("Не удалось обработать запись %s", entry.link)

    logger.info("Опрос завершён, новых новостей: %d", published)
    return published


async def _scheduler() -> None:
    """Периодический опрос раз в POLL_INTERVAL_SECONDS (по умолчанию 5 минут)."""
    while True:
        try:
            await poll_all_feeds()
        except Exception:
            logger.exception("Плановый опрос завершился ошибкой")
        await asyncio.sleep(settings.poll_interval_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await broker.connect()
    scheduler_task = asyncio.create_task(_scheduler())
    yield
    scheduler_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await scheduler_task
    await broker.close()
    await _redis.aclose()


app = FastAPI(title="RSS Monitor", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/refresh")
async def refresh() -> dict[str, int]:
    """Форсирует внеочередной опрос всех лент."""
    new_count = await poll_all_feeds()
    return {"new_news": new_count}
