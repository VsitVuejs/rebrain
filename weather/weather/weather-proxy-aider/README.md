# weather-proxy

Сервис-прокси к [Open-Meteo](https://open-meteo.com/) на FastAPI: текущая погода и прогноз на несколько дней с нормализованным ответом.

## Эндпоинты

- `GET /health` — health check, возвращает `{"status": "ok"}`.
- `GET /weather?latitude=41.7151&longitude=44.8271` — текущая погода; проксирует запрос в Open-Meteo и возвращает нормализованный JSON (`latitude`, `longitude`, `temperature`, `wind_speed`, `source`).
- `GET /forecast?latitude=41.7151&longitude=44.8271&days=3` — прогноз на указанное число дней.

## Валидация параметров

- `latitude` — от -90 до 90;
- `longitude` — от -180 до 180;
- `days` — от 1 до 7 (только для `/forecast`).

Невалидные параметры дают понятный 4xx-ответ (422).

## Конфигурация

Настройки читаются из файла `.env` (шаблон — `.env.example`):

- `OPEN_METEO_BASE_URL` — base URL внешнего API Open-Meteo;
- `EXTERNAL_TIMEOUT_SECONDS` — таймаут внешних запросов в секундах.

## Запуск

Требуется установленный [UV](https://docs.astral.sh/uv/getting-started/installation/).

1. Создать виртуальное окружение с Python 3.12: `uv venv --python 3.12`.
2. Установить зависимости: `uv sync`.
3. Запустить сервис: `uv run uvicorn app.main:app --reload`.

Swagger-документация после запуска: `http://127.0.0.1:8000/docs`.

## Примеры запросов

- `http://127.0.0.1:8000/health`
- `http://127.0.0.1:8000/weather?latitude=41.7151&longitude=44.8271`
- `http://127.0.0.1:8000/forecast?latitude=41.7151&longitude=44.8271&days=3`

## Линт и форматирование

- Форматирование: `uv run ruff format .`
- Линт: `uv run ruff check .`

## Обработка ошибок

- Внешний API недоступен или ответил таймаутом — ответ `502` с описанием.
- Неожиданный формат ответа внешнего API — ответ `502` с описанием.
- Невалидные параметры запроса — ответ `422`.
