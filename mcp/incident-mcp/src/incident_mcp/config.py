"""Настройки сервера: окружение и .env, ничего не хардкодим."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Корень проекта incident-mcp: src/incident_mcp/config.py -> parents[2]
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# .env из корня проекта; переменные окружения, заданные явно, имеют приоритет.
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    database_url: str
    runbooks_dir: Path


def get_settings() -> Settings:
    database_url = os.getenv("STAND_DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError(
            "STAND_DATABASE_URL не задан: скопируйте .env.example в .env "
            "(или экспортируйте переменную окружения)"
        )

    runbooks_dir = Path(os.getenv("STAND_RUNBOOKS_DIR", "runbooks"))
    if not runbooks_dir.is_absolute():
        runbooks_dir = (PROJECT_ROOT / runbooks_dir).resolve()

    return Settings(database_url=database_url, runbooks_dir=runbooks_dir)
