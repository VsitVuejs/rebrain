# weather-proxy

Небольшой прокси-сервис на FastAPI, который обращается к API
[Open-Meteo](https://open-meteo.com/) и возвращает нормализованные ответы.

## Стек

- Python 3.12, пакетный менеджер — [UV](https://docs.astral.sh/uv/)
- Фреймворк — FastAPI
- HTTP-клиент — httpx (`AsyncClient`)
- Форматтер и линтер — ruff

## Эндпоинты

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/health` | Health check, возвращает `{"status": "ok"}` |
| GET | `/weather?latitude=41.7151&longitude=44.8271` | Текущая погода (нормализованный ответ Open-Meteo) |
| GET | `/forecast?latitude=41.7151&longitude=44.8271&days=3` | Прогноз на 1–7 дней |

### Пример ответа `/weather`

```json
{
  "latitude": 41.7151,
  "longitude": 44.8271,
  "temperature": 28.4,
  "wind_speed": 12.1,
  "source": "open-meteo"
}
```

### Валидация параметров

- `latitude` — от -90 до 90
- `longitude` — от -180 до 180
- `days` — от 1 до 7

Невалидные параметры возвращают понятный 4xx-ответ (422). Если внешний API
недоступен, отвечает таймаутом или неожиданным форматом — 502.

## Запуск

```bash
# 1. Установить зависимости (создаст .venv автоматически)
uv sync

# 2. (Опционально) задать конфиг
cp .env.example .env

# 3. Запустить dev-сервер
uv run uvicorn weather_proxy.main:app --reload

# Сервер: http://127.0.0.1:8000
# OpenAPI docs: http://127.0.0.1:8000/docs
```

## Быстрая проверка

```bash
curl http://127.0.0.1:8000/health
curl "http://127.0.0.1:8000/weather?latitude=41.7151&longitude=44.8271"
curl "http://127.0.0.1:8000/forecast?latitude=41.7151&longitude=44.8271&days=3"
```

## Линт и форматирование

```bash
uv run ruff format .
uv run ruff check .
```
