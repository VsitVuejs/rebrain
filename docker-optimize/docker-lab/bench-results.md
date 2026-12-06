# Сводная таблица: приём → размер → Δ

| приём | размер после | Δ |
|---|---|---|
| baseline | 2074 MB | — |
| + .dockerignore | 1935 MB | −139 MB |
| + ubuntu-база (в шаблоне задания — «slim-база»; выбрана ubuntu:24.04, решение 4) | 1196 MB | −739 MB |
| + multi-stage без build-deps (builder ubuntu + runtime chiselled) | 270 MB | −926 MB |
| + без dev- и лишних зависимостей (prune .venv после тестов) | 131 MB | −139 MB |

**Итого: 2074 → 131 MB (в 15.8 раза меньше), тёплая пересборка 174 → 15 s, score 0/9 → 9/9.**

Ниже — полные замеры каждого варианта (bench.sh / bench-alt.sh, методология одинаковая:
холодная --no-cache, размер, тёплая пересборка после дописывания строки в app/main.py).

## baseline

| Метрика | Значение |
| --- | --- |
| Размер образа | 2074 MB |
| Холодная сборка | 1316 s |
| **Тёплая пересборка** | **174 s** |
| Слоёв в истории | 24 |

## step1-dockerignore

| Метрика | Значение |
| --- | --- |
| Размер образа | 1935 MB |
| Холодная сборка | 217 s |
| **Тёплая пересборка** | **47 s** |
| Слоёв в истории | 24 |

Самые тяжёлые шаги:

```
9.24MB     RUN /bin/sh -c pytest -q # buildkit
55MB       RUN /bin/sh -c uv pip install --system -r pyproject.toml --extra dev #
246kB      COPY . . # buildkit
8.19kB     WORKDIR /app
59MB       RUN /bin/sh -c pip install uv # buildkit
```

## step2-ubuntu-base

| Метрика | Значение |
| --- | --- |
| Размер образа | 1196 MB |
| Холодная сборка | 851 s |
| **Тёплая пересборка** | **210 s** |
| Слоёв в истории | 15 |

Самые тяжёлые шаги:

```
8.04MB     RUN /bin/sh -c pytest -q # buildkit
165MB      RUN /bin/sh -c uv pip install --system --break-system-packages -r pypr
246kB      COPY . . # buildkit
8.19kB     WORKDIR /app
40.2MB     RUN /bin/sh -c pip install --no-cache-dir --break-system-packages uv #
```

## step3-multistage-chiselled

| Метрика | Значение |
| --- | --- |
| Размер образа | 270 MB |
| Холодная сборка | 605 s |
| **Тёплая пересборка** | **20 s** |
| Слоёв в истории | 15 |

## optimized

| Метрика | Значение |
| --- | --- |
| Размер образа | 131 MB |
| Холодная сборка | 467 s |
| **Тёплая пересборка** | **23 s** |
| Слоёв в истории | 16 |

Самые тяжёлые шаги:

```
49.2kB     COPY /app/app /app/app # buildkit
44.9MB     COPY /app/.venv /app/.venv # buildkit
8.19kB     WORKDIR /app
12.3kB     umoci raw add-layer --image /root/images/python:3.12 /root/images/.tem
           
```

## optimized

| Метрика | Значение |
| --- | --- |
| Размер образа | 131 MB |
| Холодная сборка | 455 s |
| **Тёплая пересборка** | **15 s** |
| Слоёв в истории | 16 |

Самые тяжёлые шаги:

```
49.2kB     COPY /app/app /app/app # buildkit
44.9MB     COPY /app/.venv /app/.venv # buildkit
8.19kB     WORKDIR /app
12.3kB     umoci raw add-layer --image /root/images/python:3.12 /root/images/.tem
           
```
