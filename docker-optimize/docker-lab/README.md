# docker-lab — вариант B задания «AI-агенты в DevOps»



# 1. Какой вариант выбран

**Multi-stage: builder `ubuntu:24.04` (пин digest) + runtime chiselled
`ubuntu/python:3.12-24.04_stable` (пин digest).**

- **builder**: ubuntu:24.04 + build-essential + uv; зависимости по `uv.lock`
  (`uv sync --frozen`, cache-mount), тесты гоняются в builder, затем prune dev-extras
  из `.venv`, `compileall` для app/.
- **runtime**: chiselled-образ Canonical — без шелла, без apt, non-root UID 584792 из
  коробки; копируются только `.venv` и `app/`; `ENTRYPOINT` в JSON переопределяет
  Pebble (дефолт базового образа, проверено inspect); `HEALTHCHECK` python-однолинейщиком
  (curl/шелла в chiselled нет).
- **Секреты**: `ADMIN_TOKEN` из образа удалён (код его не использует — проверено grep);
  если понадобится — передавать при запуске (`docker run -e`).
- **Кэш**: `.dockerignore` (23 правила), `COPY pyproject+uv.lock` → `uv sync` →
  `COPY app/` — слои под кэш; cache-mount для uv.

Почему chiselled, а не slim/alpine/distroless: решение 4 в [decisions.md](decisions.md).
Итог: **131 MB (−94% от 2074 MB baseline)**, тёплая пересборка **15 s**, score **9/9**.

# 2. Что было не так изначально (с выводом инструментов)

Baseline снят 2026-12-06 до каких-либо правок. Замеры в [bench-results.md](bench-results.md).

| Метрика | Baseline |
|---|---|
| Размер образа | 2074 MB |
| Холодная сборка | 1316 s |
| **Тёплая пересборка (правка 1 строки)** | **174 s** |
| Слоёв в истории | 24 |
| score.sh | 0/9 |

Наблюдения по замеру: холодная сборка 22 минуты на чистой машине — из них значительная часть уходит
на скачивание полной базы `python:3.12` (~700 MB слоя apt-пакетов) и `build-essential`; тёплая
пересборка — 174 s, потому что `COPY . .` идёт **до** установки зависимостей: правка одной строки
сбрасывает кэш и тянет переустановку всех пакетов. Ни один из этих показателей не виден в hadolint.

**score.sh baseline (0/9):**
```
✗ Размер <= 400 MB                     2074 MB
✗ Работает не от root                  root
✗ Есть HEALTHCHECK
✗ Нет компилятора в runtime            найдено: gcc cc g++ make
✗ Нет dev-инструментов                 найдено: git vim wget curl pytest uv
✗ Тесты и мусор не едут в образ        внутри: /app/tests /app/pyproject.toml
✗ Нет секретов в ENV и в истории       ADMIN_TOKEN в Config.Env
✗ .dockerignore есть                   файла нет
✗ hadolint чист (>= warning)           0 error, 6 warning
```

**docker history (baseline), самые тяжёлые слои:**
```
709MB     apt-get install -y --no-install-recommends ... (тело полной python:3.12)
202MB     apt-get install ... (продолжение)
165MB     uv pip install --system -r pyproject.toml --extra dev  (с pandas/numpy/dev)
75.8MB    apt-get install build-essential git vim curl net-tools procps
72.8MB    скачивание и сборка Python из исходников (база python:3.12)
59MB      pip install uv
21.1MB    pip install --upgrade pip
9.24MB    pytest -q (тесты и dev-зависимости в образе)
```

**du внутри образа (`/app/*` и site-packages):**
```
167M  /usr/local/lib/python3.12/site-packages
 45M  pandas          <- не используется рантаймом (см. сверку импортов ниже)
 30M  numpy + 23M numpy.libs  <- не используется рантаймом
 16M  uvloop
 14M  pip             <- dev-инструмент
 5.4M pygments        <- тянется dev-цепочкой
 44K  /app/tests      <- тесты в образе
 188K /app/uv.lock
```

**hadolint (baseline):** 0 error, 6 warning, 4 info.
```
DL3008 warning: Pin versions in apt get install
DL3009 info:    Delete the apt-get lists after installing something
DL3015 info:    Avoid additional packages by specifying --no-install-recommends
DL3013 warning: Pin versions in pip (x2)
DL3042 warning: Avoid use of cache directory with pip (x2)
DL3059 info:    Multiple consecutive RUN instructions (x2)
DL3025 warning: Use arguments JSON notation for CMD and ENTRYPOINT arguments
```

**dive (baseline):** efficiency **98.03%**, wasted space **46.5 MB** (userWastedPercent 3.57%).
```
wastedBytes: 46560102 bytes (47 MB)
userWastedPercent: 3.5698 %
PASS: highestUserWastedPercent
SKIP: highestWastedBytes: rule disabled
PASS: lowestEfficiency
```
Полный вывод: `reports/dive-baseline.txt`. Примечание: dive-настройки по умолчанию
пропускают «раздутые» базовые слои — его метрика про дубликаты и мусор между слоями,
а не про общий размер. Двойную семантику покажем на optimized-образе.

**trivy (baseline, `reports/trivy-baseline.txt`):**
```
debian 13.8 (OS-пакеты):   10 — 8 UNKNOWN (без фикса), 2 LOW
python-pkg:                3 — 1 HIGH (setuptools 70.3.0, CVE-2025-47273, fixed 78.1.1),
                              1 MEDIUM (setuptools, unfixed), 1 LOW
uv/uvx (rust binaries):    2 MEDIUM
итого: 1 HIGH + 4 MEDIUM + 2 LOW + 8 UNKNOWN
```
HIGH в setuptools приехал с пип-цепочкой baseline (pip+uv ставились в системный python);
в optimized setuptools/pip отсутствуют как класс (uv-venv их не содержит).

**trivy (optimized, `reports/trivy-optimized.txt`):**
```
OS-пакеты Ubuntu:          0 (chiselled-минимум, ничего не нашлось)
python-pkg:                1 MEDIUM — opentelemetry-api 1.45.1, CVE-2026-126360
                           (DoS via regex backtracking; фикс 1.45.2) — транзитивная
                           зависимость fastapi, см. техдолг п.8
pebble (gobinary базы):    1 MEDIUM — Go stdlib CVE-2026-97054, зашит в базовый
                           образ Canonical; чинится только новой сборкой базы
итого: 2 MEDIUM, 0 HIGH/CRITICAL
```

**Проверка зависимостей** (`grep -rhE "^(import|from)" app/ tests/` vs `pyproject.toml`):
```
фактические импорты:  fastapi, pydantic, pytest, httpx (тесты), __future__
не импортируются:     pandas, numpy — только офлайн-скрипт tools/analyze_launches.py
не импортируются:     uvicorn — но он точка входа (CMD), остаётся
```
`pandas` + `numpy` — ~98 MB мусора в runtime из 167 MB site-packages. Решение зафиксировано
в [decisions.md](decisions.md) (запись 1).

# 3. Как работали с агентом: промпты, ответы, решения

Регламент: агент предлагает варианты с trade-offs по каждой развилке, пользователь выбирает,
все развилки фиксируются в [decisions.md](decisions.md). Ниже — ключевые фрагменты реального диалога.

### Развилка 1: судьба pandas/numpy (~98 MB)
- **Агент (вопрос с вариантами):** «pandas и numpy не импортируются ни в app/, ни в tests/ —
  только офлайн-скриптом tools/. Убрать совсем / вынести в offline-группу / оставить и не ставить?»
- **Ответ пользователя:** «Вынести в offline-группу» (рекомендованный вариант).
- **Решение:** `[dependency-groups] offline` + `uv lock`. Запись 1 в decisions.md.

### Развилка 2: базовый образ runtime
- **Агент:** рекомендовал `python:3.12-slim`; distroless и alpine разобраны как альтернативы.
- **Ответ пользователя:** «slim + build, и Chiselled для runtime» — затем уточнил:
  builder `ubuntu:24.04`, runtime `ubuntu/python:3.12-24.04_stable`.
- **Агент (проверка, а не вера):** подтвердил риск несовпадения путей интерпретатора
  (снят: обе стадии Ubuntu), затем проверил тег через API и `docker inspect`.
- **Решение:** chiselled принят, slim отклонён. Запись 4 в decisions.md.

### Утверждение пользователя про Pebble — проверено инструментом
- **Пользователь:** «В официальных образах ubuntu/python ENTRYPOINT зашит Pebble —
  обязательно переопределяйте ENTRYPOINT в JSON-формате».
- **Агент:** не принял на веру, сделал `docker pull` + `inspect`:
  `Entrypoint: ["/usr/bin/pebble","enter"]`, `User: "584792"`, `Cmd: null`. Утверждение
  подтвердилось полностью; побочно обнаружен бонус — non-root UID в образе из коробки.

### Развилка 3: куда переехал прогон тестов
- **Контекст:** первая сборка step1 упала (pytest exit 5 — тесты исключены .dockerignore'ом).
- **Агент:** рекомендовал гонять тесты на хосте, вне сборки.
- **Ответ пользователя:** «В builder через !-исключение» — тесты возвращаются в контекст,
  гоняются в builder-стадии, в runtime не копируются.
- **Решение:** вариант пользователя принят, рекомендация агента отклонена. Запись 3.

### Обнаружено при работе: bench.sh не принимает -f
- **Факт:** task.md документирует `bench.sh step1-slim -f Dockerfile.step1`, но скрипт строит
  только основной Dockerfile (аргументы после первого игнорируются). Обе первые попытки
  step1 собирали основной Dockerfile — отсюда «повторный» fail pytest.
- **Решение агента:** данный bench.sh не тронут; написан `scripts/bench-alt.sh` — та же
  методология замера с поддержкой пути Dockerfile. Запись 6 в decisions.md.

# 4. Что агент предложил неверно и почему отклонено (≥2 случая)

Все случаи — реальные, из журнала [decisions.md](decisions.md), каждый закрыт проверкой.

### Случай 1: slim для runtime (решение 2 → ревизия 4)
- **Предложение агента:** `python:3.12-slim` для builder и runtime; alpine/distroless —
  «не стоит риска/сложности».
- **Отклонение пользователя:** builder `ubuntu:24.04`, runtime chiselled
  `ubuntu/python:3.12-24.04_stable`.
- **Почему отклонено:** non-root из коробки (UID 584792), минимальная поверхность атаки
  (без шелла/apt — проверки 4–6 score.sh засчитываются автоматически), те же
  glibc-wheels без musl-рисков alpine.
- **Чем проверено:** docker pull + inspect (Pebble-ENTRYPOINT, User 584792), smoke 5/5,
  score 9/9. Побочно: suspicion агента про несовпадение путей интерпретатора снято выбором
  Ubuntu-builder — риск был реальный, у slim его не было бы.

### Случай 2: тесты на хосте, вне сборки (решение 3)
- **Предложение агента:** после падения step1 — прогонять pytest только на хосте (CI-шаг),
  в сборке тестов нет.
- **Отклонение пользователя:** BuildKit-исключение `tests/` + `!tests/` — тесты возвращаются
  в контекст, гоняются в builder-стадии, в runtime не копируются.
- **Почему отклонено:** host-only прогон зависим от дисциплины CI; тесты в сборке ловят
  поломку до выкатки. Цена — ~7 s тёплой пересборки (замер: pytest 5.4 s + compileall 1.4 s),
  принята осознанно (решение 13).
- **Чем проверено:** pytest в builder проходит при каждой сборке; финальный образ без
  /app/tests; bench-замер цены решения.

### Случай 3: «жёсткие пины apt хрупки» (решение 12)
- **Предложение агента:** закрывать DL3008 inline-игнором с обоснованием, а не пинами
  (apt-версии исчезают из репозитория при обновлениях — сборка упадёт громко).
- **Отклонение пользователя:** жёсткие пины apt (4 пакета) и pip (uv==0.13.9).
- **Почему отклонено:** формальная воспроизводимость важнее удобства; падение сборки при
  обновлении noble-updates — громкий и явный сигнал обновить пин, а не тихое «поехало».
- **Чем проверено:** hadolint чист, полный bench+score+smoke перегнаны на пиннутом
  Dockerfile (131 MB, 9/9). Оговорка о хрупкости зафиксирована в решении 12 как
  осознанный trade-off.

# 5. Цифры «до» и «после»

> TODO: собрано из bench-results.md.

| приём | размер после, MB | Δ | тёплая пересборка, s |
|---|---|---|---|
| baseline | 2074 | — | 174 |
| + .dockerignore | 1935 | −139 | 47 |
| + ubuntu-база (python:3.12 → ubuntu:24.04, вместо «slim-базы» из шаблона — решение 4) | 1196 | −739 | 210 |
| + multi-stage без build-deps (builder ubuntu + runtime chiselled) | 270 | −926 | 20 |
| + без dev- и лишних зависимостей (prune .venv после тестов) | **131** | **−139** | **15** |

**Итог: 2074 → 131 MB (−94%, в 15.8 раза), тёплая пересборка 174 → 15 s, score 0/9 → 9/9.**

**Методологические оговорки (честность замеров):**
- Холодная сборка baseline (1316 s) включала скачивание базового образа по медленной сети;
  последующие холодные сборки этот слой берут из локального кэша — поэтому холодные времена
  между шагами сравнивать некорректно, корректно сравнивать тёплую пересборку и размер.
- Тёплая пересборка baseline (174 s) включает переустановку всех зависимостей после
  сброса кэша (`COPY . .` стоит до установки) + сетевые скачивания; step1 показывает 47 s
  на той же структуре — разброс сетевой. Структурное исправление тёплой пересборки
  (deps до исходников) входит в multi-stage step3 — там и смотреть.
- pandas/numpy уже убраны из pyproject (решение 1) до step1; чтобы Δ-аттрибуция не
  смешивалась, в step2 они добавлены в установку явно, чистка зависимостей отнесена к step4.

Табло (score.sh):

| Проверка | Baseline | Optimized |
|---|---|---|
| Размер ≤ 400 MB | ✗ 2074 MB | ✓ 131 MB |
| Не root | ✗ root | ✓ 584792 |
| HEALTHCHECK | ✗ нет | ✓ есть |
| Нет компилятора | ✗ gcc cc g++ make | ✓ (без шелла) |
| Нет dev-инструментов | ✗ git vim wget curl pytest uv | ✓ (без шелла) |
| Тесты не в образе | ✗ /app/tests | ✓ (без шелла) |
| Нет секретов в ENV/history | ✗ ADMIN_TOKEN | ✓ |
| .dockerignore | ✗ нет | ✓ 23 правила |
| hadolint | ✗ 0 err, 6 warn | ✓ чист |
| **Итого** | **0/9** | **9/9** |

Прочее: pytest 18 passed; smoke 5/5; старт контейнера до готовности 3.1 s; базовые образы
пиннуты тег+digest в обеих стадиях.

Инструменты до/после:

| Инструмент | Baseline | Optimized | Что ловит |
|---|---|---|---|
| hadolint | 0 error, 6 warning | чист (0/0/0) | правила Dockerfile |
| dive | efficiency 98.03%, wasted 46.5 MB | **efficiency 100%, wasted 0 B** | дубликаты и мусор между слоями |
| trivy | 1 HIGH + 4 MEDIUM + 2 LOW + 8 UNKNOWN | **0 HIGH/CRIT, 2 MEDIUM** | CVE в пакетах |

**dive (optimized, полный вывод):**
```
efficiency: 100.0000 %
wastedBytes: 0 bytes (0 B)
userWastedPercent: 0.0000 %
PASS: highestUserWastedPercent
SKIP: highestWastedBytes: rule disabled
PASS: lowestEfficiency
Result: PASS [Total:3] [Passed:2] [Failed:0] [Warn:0] [Skipped:1]
```

**Сохранённые сырые отчёты (директория `reports/`):**

| Файл | Инструмент | Образ |
|---|---|---|
| `dive-baseline.txt` | dive | launch-control:baseline |
| `dive-optimized.txt` | dive | launch-control:optimized |
| `trivy-baseline.txt` | trivy | launch-control:baseline |
| `trivy-optimized.txt` | trivy | launch-control:optimized |

Выводы trivy «до/после» с деталями находок — в разделе 2 (baseline: Debian OS-пакеты
+ setuptools HIGH; optimized: 2 MEDIUM с объяснением в разделе 7, п.8).

# 6. Чем пойман каждый дефект (какой слой проверки его нашёл)

Ключевой раздел: разные слои ловят разные классы проблем, ни один инструмент не заменяет остальные.

| Дефект | Кто поймал | Почему этот слой, а не другой |
|---|---|---|
| Размер 2074 MB, build-essential/git/vim в образе | `docker history` + du внутри образа | history показывает, КАКОЙ слой сколько весит; score.sh видит только итоговое число, hadolint — вообще не про размер |
| Тёплая пересборка 174 s (сброс кэша `COPY . .`) | **только bench-замер** | метрика не видна ни в размере, ни в hadolint, ни в trivy/dive — показывает себя только измерением; самый дорогой дефект для DX |
| Секрет `ADMIN_TOKEN=…` в ENV | `docker image inspect` + BuildKit warning `SecretsUsedInArgOrEnv` при сборке | inspect читает конфиг образа; hadolint DL-правила не знают про секреты; ирония: секрет не используется кодом вовсе (grep app/) |
| Компилятор gcc/cc/make в runtime | `score.sh` (command -v внутри образа) | нужен запуск внутри образа — inspect/history не смотрят содержимое; trivy ищет CVE, а не инструменты |
| Dev-инструменты (git, vim, pytest, uv) | `score.sh` | то же: проверка содержимого, а не метаданных |
| Тесты в образе (/app/tests) | `score.sh` + **упавшая сборка step1** | score нашёл бы напрямую; но pytest-exit-5 при исключении тестов показал СКРЫТУЮ связь: `RUN pytest` в сборке работал ровно потому, что тесты ехали в образ |
| Мёртвые зависимости pandas/numpy (~98 MB) | **grep импортов vs pyproject** (ручной анализ) | dive видел большие слои, но не знает, «нужны» ли они; ни один инструмент не сверяет импорты с манифестом зависимостей |
| ENTRYPOINT Pebble в chiselled-базе | `docker image inspect` + **smoke** (сервис не поднялся бы) | inspect показал entrypoint до сборки; но если бы не проверили — поймал бы smoke: контейнер «стартовал», а /health молчал; trivy/hadolint — слепы |
| Качание всех wheel'ов при изменении deps | **замер пересборки + ревью кода Dockerfile** | ни один инструмент стенда; фиксируется cache-mount'ом (решение 8) |
| PYTHONDONTWRITEBYTECODE / PYTHONOPTIMIZE | ручной анализ ENV и рисков (решение 11) | не ловится никаким инструментом: не дефект «сейчас», а риск рассинхрона builder/runtime |
| bench.sh не принимает `-f` (расхождение task.md ↔ код) | первая же попытка промежуточного замера | класс «документация ≠ код»: пойман воспроизведением, не линтером |

Вывод: замер (bench) — единственный слой, который видит DX-дефекты; inspect/history — конфигурационные;
score.sh — состав; grep/ревью — семантику (мёртвый код); smoke — поведение. Пропуск любого слоя
оставляет целый класс проблем невидимым.

# 7. Что осталось незакрытым и почему

Осознанный технический долг:

1. **Хрупкость apt-пинов** (решение 12): старые версии пакетов исчезают из noble-updates —
   при обновлении репозитория сборка упадёт громко и потребует осознанного обновления пина.
   Принято пользователем как цена «жёстких пинов»; агент предупреждал (случай 3 раздела 4).
2. **Без шелла в runtime**: отладка проблемного контейнера — только через логи и
   `docker run` временного контейнера с шеллом. Цена выбора chiselled; компенсируется
   HEALTHCHECK и smoke.
3. **StarletteDeprecationWarning** (`httpx` → рекомендуемый `httpx2` в
   fastapi.testclient): приложение не трогаем (`app/` менять нельзя), warning не влияет
   на поведение. Обновление зависимости — отдельная задача вне рамок упаковки.
4. **«17 тестов» в задании vs 18 в коде**: расхождение документации и тестов обнаружено
   замером (18 passed); задокументировано, не «починено» — тесты не наши.
5. **Тёплая пересборка ~15 s, а не ~5 s**: цена решения «тесты в builder» (5.4 s pytest +
   1.4 s compileall, решение 13). Возможная оптимизация — отдельная test-стадия с
   `--target test` — отклонена осознанно.
6. **Trivy: два MEDIUM в optimized, 0 HIGH/CRITICAL** — критерий задания выполнен
   («HIGH/CRITICAL — ноль»), но остатки задокументированы:
   - `opentelemetry-api` 1.45.1 (транзитивная зависимость fastapi): CVE-2026-126360,
     фикс 1.45.2 существует — лечится `uv lock --upgrade-package opentelemetry-api`
     + пересборка и re-bench; осознанно отложено, чтобы не менять образ после
     фиксации замеров (сделать можно за один шаг, решение за пользователем);
   - Pebble (gobinary базового образа): CVE-2026-97054 в Go stdlib — зашит в
     chiselled-базу Canonical, фиксится только их новой сборкой базы; наш рычаг —
     отслеживать обновления пиннутого digest.
   Историческая записка: по решению пользователя trivy сначала предполагался только
   на финальном образе (решение 15), затем baseline-скан был всё-таки снят.
7. **Builder остаётся «жирным»** (build-essential ~250 MB): не попадает в runtime, но
   тратит место в кэше CI. Уменьшение (например, без build-essential — все wheels готовы)
   — доступная оптимизация, не сделанная ради буквального соответствия заданию
   («build-stage со сборочными зависимостями»).

# 8. Чек-лист критериев готовности

| Критерий | Статус | Доказательство |
|---|---|---|
| Baseline зафиксирован до правок (bench + score + hadolint/trivy/dive) | ✅ | bench-results.md «baseline»; score 0/9 (раздел 2); hadolint 0 err/6 warn, dive 98.03%, trivy — решение 15 |
| score.sh optimized = 9/9 | ✅ | вывод в разделе 5 |
| pytest проходит, приложение не сломано | ✅ | 18 passed (задание говорило «17» — расхождение задокументировано, раздел 7 п.4) |
| Dockerfile многоступенчатый, build-deps не в runtime | ✅ | builder ubuntu:24.04 + build-essential; runtime chiselled без шелла; `COPY --from=builder` только .venv и app/ |
| Выбор базового образа обоснован, альтернативы названы | ✅ | раздел 1 + решения 2/4 (slim vs alpine/distroless vs chiselled) |
| Слои под кэш: правка строки не переустанавливает зависимости | ✅ | тёплая пересборка 15 s, лог: `uv sync` и `COPY .venv` — CACHED (решение 13) |
| .dockerignore есть и влияние на контекст показано | ✅ | 23 правила; живой замер: контекст 9.10 kB с игнором vs **48.34 MB** без него (.venv не пересылается при каждой сборке); step1 Δ −139 MB в bench-results.md |
| Нет dev-зависимостей, кешей, .git, тестов в образе | ✅ | prune `.venv` после тестов; uv-cache в cache-mount вне слоёв; .git вне контекста; score 9/9 |
| Non-root, пин базовых образов, HEALTHCHECK | ✅ | UID 584792; обе стадии тег+digest (решение 14); HEALTHCHECK exec-form python |
| Smoke-скрипт автоматически падает при ошибке | ✅ | scripts/smoke.sh: 4 эндпоинта + коды + тела, exit 1 при любой несостыковке |
| Таблица «приём → размер → Δ» с промежуточными сборками | ✅ | раздел 5 + bench-results.md (4 промежуточных замера) |
| Сравнение hadolint/trivy/dive до и после | ✅ | hadolint (6 warn → чист), dive (98.03% → 100%), trivy (1 HIGH+4 MED → 0 HIGH/2 MED) — все в разделе 5 |
| Целевые ориентиры достигнуты | ✅ | 131 MB ≤ ¼×2074=518; warm 15 s без переустановки; non-root; hadolint чист; dive 100% > 98.03%; HIGH/CRITICAL = 0 |
| «Что агент предложил неверно» — ≥2 случая | ✅ | 3 случая в разделе 4 (slim, host-тесты, пины) + симметричные материалы решений 8-11 |
