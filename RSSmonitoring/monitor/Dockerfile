FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY pyproject.toml ./
RUN uv pip install --system --no-cache -r pyproject.toml

COPY shared/ shared/
COPY monitor/ monitor/

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "monitor.main:app", "--host", "0.0.0.0", "--port", "8000"]
