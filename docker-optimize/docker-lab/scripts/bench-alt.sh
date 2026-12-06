#!/usr/bin/env bash
# Копия логики bench.sh с поддержкой произвольного Dockerfile.
# Данный scripts/bench.sh флаг -f игнорирует (см. decisions.md, запись 6), поэтому
# промежуточные stepN-Dockerfile'ы меряем этим скриптом: та же методология замера.
#
#   ./scripts/bench-alt.sh <tag> [Dockerfile]   # по умолчанию Dockerfile
set -euo pipefail

TAG="${1:-baseline}"
DOCKERFILE="${2:-Dockerfile}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

IMAGE="launch-control:${TAG}"
RESULTS="bench-results.md"
TOUCHED="app/main.py"

cleanup() {
  if [ -n "${BACKUP:-}" ] && [ -f "$BACKUP" ]; then
    cp "$BACKUP" "$TOUCHED"
    rm -f "$BACKUP"
    echo "  правка в $TOUCHED откачена"
  fi
}
trap cleanup EXIT

secs() { date +%s; }
human_mb() { echo $(( $1 / 1000 / 1000 )); }

echo
echo "=== bench-alt: $IMAGE (dockerfile: $DOCKERFILE) ==="
echo

echo "[1/3] холодная сборка (--no-cache)"
start=$(secs)
if ! docker build --no-cache -f "$DOCKERFILE" -t "$IMAGE" . >/tmp/bench-cold.log 2>&1; then
  echo "  СБОРКА УПАЛА. Хвост лога:"
  tail -n 30 /tmp/bench-cold.log
  exit 1
fi
cold=$(( $(secs) - start ))
echo "  ${cold}s"

size_bytes=$(docker image inspect -f '{{.Size}}' "$IMAGE")
size_mb=$(human_mb "$size_bytes")
total_layers=$(docker history -q "$IMAGE" | wc -l | tr -d ' ')
echo "[2/3] размер ${size_mb} MB, слоёв в истории: ${total_layers}"

echo "[3/3] тёплая пересборка после правки одной строки в $TOUCHED"
BACKUP="$(mktemp)"
cp "$TOUCHED" "$BACKUP"
printf '\n# bench touch: %s\n' "$TAG" >>"$TOUCHED"

start=$(secs)
if ! docker build -f "$DOCKERFILE" -t "${IMAGE}-warm" . >/tmp/bench-warm.log 2>&1; then
  echo "  ПЕРЕСБОРКА УПАЛА. Хвост лога:"
  tail -n 30 /tmp/bench-warm.log
  exit 1
fi
warm=$(( $(secs) - start ))
echo "  ${warm}s"

docker image rm -f "${IMAGE}-warm" >/dev/null 2>&1 || true

top_layers=$(docker history --no-trunc --format '{{.Size}}|{{.CreatedBy}}' "$IMAGE" \
  | head -n 40 \
  | awk -F'|' '$1 !~ /^0B$/ {printf "%-10s %s\n", $1, substr($2,1,70)}' \
  | head -n 5)

{
  echo
  echo "## ${TAG}"
  echo
  echo "| Метрика | Значение |"
  echo "| --- | --- |"
  echo "| Размер образа | ${size_mb} MB |"
  echo "| Холодная сборка | ${cold} s |"
  echo "| **Тёплая пересборка** | **${warm} s** |"
  echo "| Слоёв в истории | ${total_layers} |"
  echo
  echo "Самые тяжёлые шаги:"
  echo
  echo '```'
  echo "$top_layers"
  echo '```'
} >>"$RESULTS"

echo
echo "--------------------------------------------------"
printf '  Размер образа        %s MB\n' "$size_mb"
printf '  Холодная сборка      %s s\n'  "$cold"
printf '  Тёплая пересборка    %s s\n'  "$warm"
printf '  Слоёв в истории      %s\n'    "$total_layers"
echo "--------------------------------------------------"
echo
echo "Дописано в $RESULTS"
