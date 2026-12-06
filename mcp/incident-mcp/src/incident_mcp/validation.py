"""Парсинг и валидация аргументов tools: time_range, имена сервисов."""

from __future__ import annotations

import re
from datetime import timedelta

# Поддерживаемые форматы: 30m, 1h, 6h, 24h, 7d
_TIME_RANGE_RE = re.compile(r"^(\d+)(m|h|d)$")
_UNIT_SECONDS = {"m": 60, "h": 3600, "d": 86400}
MAX_RANGE_SECONDS = 30 * 86400

_SERVICE_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")


def parse_time_range(value: str) -> timedelta:
    """Разобрать строку вида '30m' | '1h' | '7d' в timedelta.

    Бросает ValueError с понятным текстом — вызывающий код превращает его
    в структурированную ошибку tool (isError), чтобы агент мог исправить вызов.
    """
    match = _TIME_RANGE_RE.match(value.strip().lower())
    if not match:
        raise ValueError(
            f"Invalid time_range {value!r}: use <number><unit>, e.g. 30m, 1h, 6h, 24h, 7d."
        )
    amount, unit = match.groups()
    seconds = int(amount) * _UNIT_SECONDS[unit]
    if seconds == 0:
        raise ValueError("time_range must be at least 1m.")
    if seconds > MAX_RANGE_SECONDS:
        raise ValueError("time_range must not exceed 30d.")
    return timedelta(seconds=seconds)


def validate_service_name(value: str) -> str:
    """Проверить имя сервиса (заодно защита от path traversal в runbook_get)."""
    name = value.strip().lower()
    if not _SERVICE_NAME_RE.match(name):
        raise ValueError(
            f"Invalid service name {value!r}: "
            "expected a short slug like 'payments', 'checkout', 'auth'."
        )
    return name
