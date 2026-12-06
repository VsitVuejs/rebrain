"""Пул соединений с Postgres: один на процесс, создаётся лениво."""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

from psycopg_pool import ConnectionPool

from incident_mcp.config import get_settings

logger = logging.getLogger(__name__)

_pool: ConnectionPool | None = None


def get_pool() -> ConnectionPool:
    """Вернуть пул соединений, создав его один раз на процесс."""
    global _pool
    if _pool is None:
        settings = get_settings()
        logger.info("создаю пул соединений с Postgres (%s)", _safe_conninfo(settings.database_url))
        _pool = ConnectionPool(
            conninfo=settings.database_url,
            min_size=1,
            max_size=4,
            name="incident-mcp-pool",
            open=True,
        )
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def _safe_conninfo(conninfo: str) -> str:
    """Строка подключения без пароля — для логов."""
    return conninfo.split("@")[-1] if "@" in conninfo else conninfo


def _jsonable(value: Any) -> Any:
    """Привести значения строк к JSON-совместимому виду (datetime -> ISO 8601)."""
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value


def fetch_all(query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    """Выполнить read-запрос и вернуть список строк как словарей."""
    with get_pool().connection() as conn, conn.cursor() as cur:
        cur.execute(query, params)
        if cur.description is None:
            return []
        columns = [col.name for col in cur.description]
        return [
            {name: _jsonable(value) for name, value in zip(columns, row, strict=True)}
            for row in cur.fetchall()
        ]


def fetch_one(query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    """Выполнить read-запрос и вернуть одну строку (или None)."""
    rows = fetch_all(query, params)
    return rows[0] if rows else None


def execute_returning(query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    """Выполнить write-запрос с RETURNING и вернуть обновлённую строку."""
    with get_pool().connection() as conn, conn.cursor() as cur:
        cur.execute(query, params)
        if cur.description is None:
            conn.commit()
            return None
        columns = [col.name for col in cur.description]
        row = cur.fetchone()
        conn.commit()
        if row is None:
            return None
        return {name: _jsonable(value) for name, value in zip(columns, row, strict=True)}
