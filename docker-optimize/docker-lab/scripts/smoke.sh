#!/usr/bin/env bash
# Smoke-проверка работоспособности контейнера. Падает с ненулевым кодом при любой ошибке.
#
#   ./scripts/smoke.sh [image]          # по умолчанию launch-control:optimized
#
# Проверяет: старт контейнера, готовность, 4 эндпоинта (код + тело ответа).
set -uo pipefail

IMAGE="${1:-launch-control:optimized}"
NAME="smoke"
PORT=8000
URL="http://localhost:${PORT}"

FAILED=0
fail() { echo "  ✗ $1"; FAILED=1; }
ok()   { echo "  ✓ $1"; }

cleanup() { docker rm -f "$NAME" >/dev/null 2>&1; }
trap cleanup EXIT

cleanup
echo "=== smoke: $IMAGE ==="

# --- старт контейнера ---
if ! docker run -d --name "$NAME" -p "${PORT}:8000" "$IMAGE" >/dev/null 2>&1; then
  echo "  ✗ контейнер не стартовал"
  docker logs "$NAME" 2>/dev/null | tail -n 20
  exit 1
fi
ok "контейнер стартовал"

# --- дождаться готовности (до 30s) ---
ready=0
for _ in $(seq 1 30); do
  status=$(curl -s -o /dev/null -w '%{http_code}' "${URL}/health" || true)
  [ "$status" = "200" ] && { ready=1; break; }
  sleep 1
done
if [ "$ready" -ne 1 ]; then
  fail "сервис не поднялся за 30s (последний статус /health: ${status:-нет})"
  docker logs "$NAME" 2>/dev/null | tail -n 20
  exit 1
fi
ok "GET /health -> 200"

# --- GET /api/v1/launches: 200 и пять миссий ---
body=$(curl -s "${URL}/api/v1/launches")
status=$(curl -s -o /dev/null -w '%{http_code}' "${URL}/api/v1/launches")
if [ "$status" != "200" ]; then
  fail "GET /api/v1/launches -> ${status} (ожидался 200)"
else
  count=$(echo "$body" | jq 'length')
  if [ "$count" = "5" ]; then
    ok "GET /api/v1/launches -> 200, миссий: ${count}"
  else
    fail "GET /api/v1/launches: миссий ${count} (ожидалось 5)"
  fi
fi

# --- POST /api/v1/launches/LC-101/countdown: 200, t_minus_seconds = 600 ---
resp=$(curl -s -X POST -w '\n%{http_code}' "${URL}/api/v1/launches/LC-101/countdown")
status=$(echo "$resp" | tail -n 1)
body=$(echo "$resp" | sed '$d')
if [ "$status" != "200" ]; then
  fail "POST LC-101/countdown -> ${status} (ожидался 200)"
else
  t=$(echo "$body" | jq -r '.t_minus_seconds')
  if [ "$t" = "600" ]; then
    ok "POST LC-101/countdown -> 200, t_minus_seconds=${t}"
  else
    fail "POST LC-101/countdown: t_minus_seconds=${t} (ожидалось 600)"
  fi
fi

# --- POST /api/v1/launches/LC-102/countdown: 409 (no-go по погоде) ---
status=$(curl -s -o /dev/null -w '%{http_code}' -X POST "${URL}/api/v1/launches/LC-102/countdown")
if [ "$status" = "409" ]; then
  ok "POST LC-102/countdown -> 409 (no-go по погоде)"
else
  fail "POST LC-102/countdown -> ${status} (ожидался 409)"
fi

echo
if [ "$FAILED" -ne 0 ]; then
  echo "=== smoke: ПРОВАЛ ==="
  exit 1
fi
echo "=== smoke: ОК ==="
