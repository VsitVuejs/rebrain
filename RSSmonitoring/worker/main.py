"""Worker: FastStream-подписчик очереди Redis -> NER (SpaCy) -> PostgreSQL."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import asyncpg
from faststream import FastStream
from faststream.redis import RedisBroker
from spacy.language import Language

from shared.config import settings
from shared.models import NewsMessage
from worker.db import insert_entities, insert_news
from worker.ner import extract_entities, load_model

logger = logging.getLogger(__name__)

broker = RedisBroker(settings.redis_url)

_pool: asyncpg.Pool | None = None
_nlp: Language | None = None


@asynccontextmanager
async def lifespan(*_: object):
    """Модель SpaCy и пул соединений создаются один раз на старте воркера."""
    global _pool, _nlp
    _pool = await asyncpg.create_pool(settings.postgres_dsn)
    _nlp = load_model()
    logger.info("Worker готов: модель загружена, пул Postgres создан")
    yield
    await _pool.close()


app = FastStream(broker, lifespan=lifespan)


@broker.subscriber(settings.news_channel)
async def handle_message(message: NewsMessage) -> None:
    """Хендлер очереди: валидация сообщения делает FastStream по аннотации NewsMessage.

    Ошибка на одном сообщении не роняет воркер — логируем и продолжаем.
    """
    try:
        assert _pool is not None and _nlp is not None, "lifespan ещё не выполнен"
        news_id = await insert_news(
            _pool,
            source=message.source,
            topic=message.topic,
            title=message.title,
            link=message.link,
            published_at=message.published_at,
            text=message.text,
        )
        if news_id is None:
            logger.info("Дубль пропущен: %s", message.link)
            return

        entities = extract_entities(_nlp, message.title, message.text)
        await insert_entities(_pool, news_id, entities)
        logger.info(
            "Новость %s сохранена (id=%d), сущностей: %d",
            message.link,
            news_id,
            len(entities),
        )
    except Exception:
        logger.exception("Ошибка обработки сообщения %s", message.link)
