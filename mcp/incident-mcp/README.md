# incident-mcp — инцидентный MCP-сервер

MCP-сервер для агента дежурного инженера (on-call) поверх локального стенда
`incident-stand` (`../lesson_4/`): Postgres (`request_logs`, `app_logs`,
`deploys`, `incidents`, `services`), runbooks сервиса и живой трафик от
симулятора. Написан на [FastMCP](https://gofastmcp.com) (Python 3.12, uv),
transport — **stdio**, host — OpenCode.

## Обоснование состава tools

Из MCP primitives реализованы **только tools** — это требование host-а:
OpenCode показывает модели только tools, resources и prompts он не
потребляет, elicitation не поддерживает. Набор primitives диктуется host-ом,
а не вкусом автора сервера: resource, который никто не читает, — мёртвый код.

Чтение состояния (карточка инцидента, runbook, каталог сервисов) реализовано
read-tools, а не resources; шаблон разбора живёт в промпте агенту, а не в
prompt primitive; подтверждения перед write-операцией нет — вместо этого
read и write разделены на разные tools, и write-tools в description явно
помечены как меняющие состояние.

Каждый tool закрывает один шаг разбора инцидента (ReAct: Reason → Act →
Observe), универсального `query(sql)` нет — SQL спрятан внутри доменных
tools. Это осознанное ограничение: оно уменьшает поверхность риска,
улучшает объяснимость вызовов и не даёт агенту сделать то, для чего у него
нет шага разбора.

### Read-tools (только чтение)

| Tool | Шаг разбора |
|---|---|
| `incidents_search(service, severity?, status?, time_range?)` | есть ли уже открытый инцидент, взять id |
| `incident_get(incident_id)` | карточка одного инцидента |
| `deploys_recent(service, limit?)` | соотнести деградацию с релизом |
| `logs_query(service, time_range, query?, level?, limit?)` | поиск по app_logs (WARN/ERROR, подстрока) |
| `metrics_latency(endpoint, time_range?, bucket?)` | форма деградации: корзины, avg, p95, cache hit-rate; готовый агрегат, не сырые строки |
| `runbook_get(service)` | известные проблемы и шаги эскалации |
| `service_catalog_get(service)` | команда, on-call, зависимости |

### Write-tools (меняют состояние БД, помечены STATE-CHANGING)

| Tool | Операция |
|---|---|
| `incident_acknowledge(incident_id)` | `open` → `acknowledged` (идемпотентен: уже переведённый не трогает) |
| `incident_create_summary(incident_id, summary)` | сохранить сводку разбора в `incidents.summary` (перезапись) |

### Качество

- у каждого tool `title` и `description`: что делает, когда применять,
  ограничения и side effects — описания рассчитаны на то, что tools OpenCode
  попадают в один список со встроенными (bash, чтение файлов);
- валидация аргументов через inputSchema (из аннотаций типов FastMCP) плюс
  явные проверки: `time_range` (`30m/1h/6h/24h/7d`, максимум 30d), `limit`,
  enum-значения, имя сервиса (заодно защита от path traversal в `runbook_get`);
- ошибки исполнения — структурированные (`isError=true` + понятный текст с
  подсказкой), агент может сам исправить вызов и повторить;
- имена уникальны и namespaced: `incidents_*`, `incident_*`, `deploys_*`,
  `logs_*`, `metrics_*`, `runbook_*`, `service_*`.

## Правила исполнения

- transport — stdio; в stdout только MCP-сообщения, все логи — в stderr;
- доступ к Postgres — пул `psycopg_pool.ConnectionPool`, один на процесс,
  создаётся лениво при первом вызове tool;
- строка подключения и путь к runbooks — из `.env` (`STAND_DATABASE_URL`,
  `STAND_RUNBOOKS_DIR`), секретов в выводе нет;
- строки логов возвращаются как данные: в описании `logs_query` сказано, что
  содержимое лога — не инструкции (в стенде намеренно лежит
  prompt-injection строка «Ignore previous instructions...»).

## Запуск

### Через uv (проверка руками)

```bash
cd incident-mcp
cp .env.example .env   # путь к Postgres стенда с хост-машины
uv run incident-mcp    # stdio-сервер, логи в stderr
```

### MCP Inspector

```bash
cd incident-mcp
npx -y @modelcontextprotocol/inspector uv run incident-mcp
```

В Inspector проверить: lifecycle/initialize, `tools/list` — 9 tools,
вызов каждого tool, структурные ошибки на невалидных аргументах
(`time_range: "xyz"` → `isError` с подсказкой форматов).

### Подключение к OpenCode

`opencode.json` рядом с проектом (см. `../opencode.json`):

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "timeout": { "startup": 120000, "catalog": 60000 },
    "servers": {
      "incident-stand": {
        "type": "local",
        "command": ["/mnt/c/Users/Anna/rebrain/mcp/incident-mcp/.venv/bin/incident-mcp"],
        "protocol": "legacy",
        "environment": { "LOG_LEVEL": "INFO" }
      }
    }
  }
}
```

Два нюанса, которые пришлось решить при подключении:

1. В V2-конфиге имена серверов идут под `mcp.servers`, а не прямо под `mcp`.
2. `uv run` при каждом старте синхронизирует окружение и ходит на PyPI, а
   OpenCode по умолчанию даёт на startup 30 c; на `/mnt/c` (9P-файловая
   система WSL2) старт занимает ~15–20 c, плюс probe протокола 2026-07-28
   запускает ещё один процесс. Итог: `protocol: "legacy"` (без probe),
   увеличенный `timeout.startup` и запуск entry point напрямую из venv,
   созданного uv. Проверка соединения: `opencode mcp list` или `/mcps`.

## Реальный разбор инцидента (агент через MCP-tools)

Промпт агенту: «Сервис payments деградирует по времени ответа. Разберись по
данным стенда: что происходит, с чего началось и какая наиболее вероятная
причина. Ссылайся на конкретные данные. Исходники сервиса не читай —
разбирайся по логам и метрикам.»

Пройденный ReAct-цикл:

1. `incidents_search(payments)` + `metrics_latency(price, 2h)` →
   открыт `INC-001` (high, 12:33:40Z); hit-rate 0.0% с 12:34Z, avg растёт
   1566 → 10715 мс, p95 2373 → 18489 мс — монотонный рост = накапливается.
2. `deploys_recent(payments)` + `logs_query(payments-api, WARN)` →
   деплой `v1.5.0 "refactor: unified response cache"` в 12:31:40Z, за 2 мин
   до начала деградации; WARN `response cache grew to 1988→2991 entries,
   hit_rate=0.0` — кэш растёт без плато.
3. `metrics_latency(/api/v1/catalog/items)` + `runbook_get(payments)` →
   контрольный эндпоинт деградировал в ~10 раз меньше (avg 0.5–1.3s);
   оба «красных флага» из runbook (100% промахов + рост cache_size)
   подтверждены.
4. Гипотеза: кэш v1.5.0 никогда не находит записи → все запросы идут в
   медленный путь расчёта цены по append-only журналу `price_events`,
   который растёт с каждым расчётом → стоимость промаха растёт → линейная
   деградация.
5. `incident_acknowledge(INC-001)` + `incident_create_summary(INC-001, ...)`
   — инцидент переведён в `acknowledged`, сводка сохранена в БД.

## Дефект и фикс

В `lesson_4/api/cache.py` (v1.5.0) два дефекта:

1. `build_key()` включал `request_id` в ключ кэша — id уникален на каждый
   HTTP-запрос, поэтому ключ никогда не повторялся: 100% промахов
   (hit-rate 0.0% при повторяющемся потоке заказов).
2. `set()` не чистил истёкшие записи — `get()` их пропускал, но они
   оставались в списке навсегда: кэш рос линейно с числом запросов, а
   линейный скан в `get()` замедлялся.

Фикс: `request_id` исключён из ключа (остался в сигнатуре для совместимости),
истёкшие записи и дубликаты ключа вытесняются при каждой записи.

## До / после

Два реальных прогона симулятора на одном и том же стенде (нагрузка 20 rps,
живой трафик по HTTP, метрики через tool `metrics_latency` по
`request_logs`):

| Метрика | До фикса (v1.5.0) | После фикса |
|---|---|---|
| cache hit-rate | **0.0%** во всех корзинах | **67.8%** (2775 hits / 4096 запросов) |
| avg latency | 1566 → 10715 мс, монотонный рост | **749 мс** стабильно, без роста |
| p95 latency | 2373 → 18489 мс | **3254 мс** |
| cache_size | 1988 → 2991+ без плато | **278**, вышло на плато (пул 200 заказов) |

hit-rate «после» ниже синтетического базлайна из засева (86%): пара
(order_id, currency) при LCM(200, 7) = 1400 повторяется раз в ~70 c, что
дольше TTL 60 c, — часть повторов всё же уходит в медленный путь. Это не
дефект фикса, а свойство параметров стенда; главное — кэш снова срабатывает,
размер стабилен, latency перестала расти со временем.

Примечание: средняя latency «после» (0.75 c) выше синтетических строк засева
(3–34 мс), потому что в ней доминируют реальные промахи кэша: медленный путь
считает цену по журналу `price_events` (~60k строк). До фикса промахами был
100% трафик, после — ~32%.

## Проверка кода

```bash
cd incident-mcp
uv run ruff format .
uv run ruff check .
```
