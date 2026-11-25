"""Конфигурация сервиса: настройки читаются из .env и переменных окружения."""

import os
from pathlib import Path

# Путь к файлу .env в корне проекта
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def _load_env_file(path: Path) -> None:
    """Загружает переменные из .env, не перезаписывая уже заданные в окружении."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


_load_env_file(ENV_FILE)

# Base URL внешнего API Open-Meteo
OPEN_METEO_BASE_URL = os.environ.get(
    "OPEN_METEO_BASE_URL",
    "https://api.open-meteo.com/v1/forecast",
)

# Таймаут внешних запросов в секундах
EXTERNAL_TIMEOUT_SECONDS = float(os.environ.get("EXTERNAL_TIMEOUT_SECONDS", "10"))
