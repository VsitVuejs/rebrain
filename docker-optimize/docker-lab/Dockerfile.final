# Финальный Dockerfile: multi-stage, runtime = chiselled ubuntu/python.
# Решения 3-7 в decisions.md. Замеры всех промежуточных вариантов — в bench-results.md,
# вклад приёмов — в README, таблица «приём -> размер -> Δ».
#
# builder: ubuntu:24.04 + build-essential (задание: build-stage со сборочными зависимостями)
#          зависимости по uv.lock, тесты гоняются здесь же
# runtime: chiselled ubuntu/python:3.12-24.04_stable (пин по digest) — без шелла, без apt,
#          non-root UID из коробки, Pebble-ENTRYPOINT переопределён

# ---------- builder ----------
# пин тег+digest (решение 14): digest снят docker image inspect, тег оставлен для читаемости
FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391 AS builder

ENV UV_PYTHON=/usr/bin/python3.12
ENV UV_LINK_MODE=copy
# байткод компилируется при установке, а не при первом импорте: быстрее холодный старт
# контейнера (важно для HEALTHCHECK start-period и scale-out). В runtime ENV не нужна.
ENV UV_COMPILE_BYTECODE=1
ENV PYTHONUNBUFFERED=1

# DL3008: версии apt-пакетов не пиним — образ-фундамент всё равно зафиксирован выше;
# DL3009: apt-списки удаляем здесь же (rm -rf /var/lib/apt/lists/*)
# DL3008 закрываем жёстким пином (решение 12): ubuntu:24.04 пиннут по digest, версии apt
# сняты apt-cache policy на момент сборки. Оговорка в decisions.md: при обновлении
# noble-updates старые версии исчезают из репозитория — сборка упадёт громко и потребует
# осознанного обновления пина (осознанный trade-off выбора пользователя).
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3=3.12.3-0ubuntu2.1 \
    python3-pip=24.0+dfsg-1ubuntu1.3 \
    build-essential=12.10ubuntu1 \
    ca-certificates=20261130ubuntu0.24.04.1 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir --break-system-packages uv==0.13.9

WORKDIR /app

# слои под кэш: зависимости ставятся ДО копирования исходников.
# правка одной строки кода не инвалидирует этот слой -> тёплая пересборка без переустановки.
COPY pyproject.toml uv.lock ./
# cache-mount: кэш wheel'ов живёт вне слоёв и переживает пересборки — при изменении
# зависимостей докачивается только дельта (замечание из ревью; решение 8 в decisions.md)
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --extra dev

COPY app/ app/
COPY tests/ tests/

# тесты в builder (решение 3): прогон, затем prune dev-зависимостей из .venv.
# второй sync выравнивает venv под [dependencies] без extras -> pytest/httpx уходят.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --extra dev \
    && .venv/bin/python -m pytest -q \
    && uv sync --frozen

# app/ копируется в runtime мимо pip, поэтому UV_COMPILE_BYTECODE его не компилирует —
# делаем явно (замечание пользователя, решение 10): -q тихо, -f принудительно, -j 0 параллельно
RUN .venv/bin/python -m compileall -q -f -j 0 app/

# ---------- runtime ----------
# пин: тег + digest (digest снят с тега 3.12-24.04_stable, docker inspect подтверждён)
FROM ubuntu/python:3.12-24.04_stable@sha256:a5d62cd654c7e51cccba6796022406e9fd81e1290ac18a773d9f0f97e8e0df1e

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/app /app/app

ENV PYTHONUNBUFFERED=1
# Секрета ADMIN_TOKEN в образе нет: код приложения его не использует (проверено grep по app/).
# Если понадобится в будущем — передавать при запуске: docker run -e ADMIN_TOKEN=...

# chiselled не имеет шелла и curl: HEALTHCHECK через python из stdlib
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD ["/app/.venv/bin/python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"]

# chiselled: ENTRYPOINT по умолчанию pebble enter — переопределяем, JSON-формат
ENTRYPOINT ["/app/.venv/bin/python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

EXPOSE 8000
