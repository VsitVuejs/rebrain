"""Запись результата в PostgreSQL (asyncpg)."""

from __future__ import annotations

import asyncpg


async def insert_news(
    conn: asyncpg.Connection,
    *,
    source: str,
    topic: str,
    title: str,
    link: str,
    published_at,
    text: str,
) -> int | None:
    """Идемпотентная вставка новости. Возвращает id или None для дубля (link уникален)."""
    return await conn.fetchval(
        """
        INSERT INTO news (source, topic, title, link, published_at, text)
        VALUES ($1, $2, $3, $4, $5, $6)
        ON CONFLICT (link) DO NOTHING
        RETURNING id
        """,
        source,
        topic,
        title,
        link,
        published_at,
        text,
    )


async def insert_entities(
    conn: asyncpg.Connection,
    news_id: int,
    entities: list[tuple[str, str, int]],
) -> None:
    """Записывает извлечённые сущности: (text, label, count)."""
    if not entities:
        return
    await conn.executemany(
        """
        INSERT INTO entities (news_id, text, label, count)
        VALUES ($1, $2, $3, $4)
        """,
        [(news_id, name, label, count) for name, label, count in entities],
    )
