from __future__ import annotations

import re

from pydantic_settings import BaseSettings, SettingsConfigDict

_TOPIC_RE = re.compile(r"topic/([A-Za-z]+)")


class Settings(BaseSettings):
    """Конфигурация из переменных окружения / .env. Ничего не хардкодится."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    redis_url: str = "redis://redis:6379/0"
    news_channel: str = "news:channel"
    postgres_dsn: str = "postgresql://rss:rss_secret@postgres:5432/rss"
    poll_interval_seconds: int = 300
    rss_feeds: str = ""

    @property
    def feeds(self) -> list[tuple[str, str]]:
        """Список лент как пары (topic, url). Топик извлекается из URL Google News."""
        result: list[tuple[str, str]] = []
        for raw in self.rss_feeds.split(","):
            url = raw.strip()
            if not url:
                continue
            match = _TOPIC_RE.search(url)
            topic = match.group(1).upper() if match else "OTHER"
            result.append((topic, url))
        return result


settings = Settings()
