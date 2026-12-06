FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY pyproject.toml ./
# Устанавливаем зависимости вместе с моделью ru_core_news_sm (в слой образа,
# чтобы не скачивать её при каждом старте контейнера)
RUN uv pip install --system --no-cache -r pyproject.toml

COPY shared/ shared/
COPY worker/ worker/

CMD ["faststream", "run", "worker.main:app"]
