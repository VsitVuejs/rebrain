# Отчёт: проверка RSS-лент

Проверка выполнялась **изнутри контейнера monitor** (httpx, follow_redirects=True, timeout=15-30)
и дополнительно feedparser'ом на парсаемость. Дата: 2026-11-29 (батч tasks.md: 2026-12-06).

Итог: в системе **3 ленты из tasks.md** — РИА Новости, ТАСС, Коммерсантъ (см. `RSS_FEEDS` в `.env`).

## ✅ Работают — текущие (из tasks.md)

| Лента | URL | Статус | feedparser |
|---|---|---|---|
| **РИА Новости** | `https://ria.ru/export/rss2/archive/index.xml` | 200, XML | 97 записей, bozo=False |
| **ТАСС** | `https://tass.ru/rss/v2.xml` | 200, XML | 99 записей, bozo=False |
| **Коммерсантъ** | `https://www.kommersant.ru/RSS/news.xml` | 200, XML | 338 записей, bozo=False |

Российские сайты доступны из контейнера напрямую, без прокси (в отличие от Google News).

## ✅ Работали (промежуточный выбор — казахстанские ленты)

| Лента | URL | Статус | feedparser |
|---|---|---|---|
| Kursiv | `https://kursiv.kz/rss/` | 200, XML | 100 записей, bozo=False |
| InBusiness | `https://inbusiness.kz/ru/rss` | 200, XML | 65 записей, bozo=False |

## ✅ Работает (проверена, не выбрана — не из РФ/КЗ)

| Лента | URL | Статус | feedparser |
|---|---|---|---|
| Al Jazeera | `https://www.aljazeera.com/xml/rss/all.xml` | 200, XML | — |

## ❌ Не работают

| Лента | URL | Причина |
|---|---|---|
| Tengrinews | `https://tengrinews.kz/rss.xml` | 404 |
| Tengrinews (alt) | `https://tengrinews.kz/rss` | ReadTimeout (таймаут чтения) |
| Zakon.kz | `https://www.zakon.kz/rss.xml` | 404 (отдаёт HTML) |
| Zakon.kz (alt) | `https://www.zakon.kz/rss/all/` | 404 (HTML) |
| Kazinform | `https://kazinform.kz/rus/rss.rss` | 403 |
| Inform.kz | `https://inform.kz/rss.rss` | 403 |
| 365info | `https://365info.kz/feed/` | SSL: UNEXPECTED_EOF (обрыв TLS) |
| Kapital | `https://kapital.kz/rss` | incomplete chunked read (обрыв ответа) |
| Vlast.kz | `https://vlast.kz/rss/` | 404 (HTML) |
| Vesti.kz | `https://www.vesti.kz/rss.xml` | 404 (HTML) |
| Sputnik KZ | `https://sputnik.kz/rss/` | 200, но HTML вместо XML (0 записей) |
| DKNews | `https://dknews.kz/rss` | 200, но HTML вместо XML (0 записей) |
| Kazpravda | `https://kazpravda.kz/rss/` | 404 |
| Azattyq (РСЕ/РФ) | `https://rus.azattyq.org/rss` | DNS: имя не резолвится |
| DW (рус.) | `https://rss.dw.com/rdf/rss-ru-all` | DNS: имя не резолвится |

## Контекст: Google News (исходный вариант задания)

Топики `WORLD / BUSINESS / TECHNOLOGY / SCIENCE / SPORTS` с `hl=ru&gl=RU&ceid=RU:ru`
на хосте отвечают (302 → редирект), но **из контейнера напрямую недоступны**:
`httpx.ConnectTimeout: TLS handshake timed out` — хост ходит через локальный
прокси/VPN-клиент (127.0.0.1:2080), который контейнеры не используют. Поэтому
перешли на казахстанские ленты, доступные без прокси. Если нужно вернуть Google News:
включить «Allow LAN» в прокси-клиенте и задать контейнеру `HTTPS_PROXY=http://host.docker.internal:2080`.

## Как перепроверить

Скрипт-диагностика: `check_feeds.py`. Запуск из корня проекта:

```bash
Get-Content check_feeds.py -Raw | docker compose exec -T monitor python -
```
