# Проверятор

Локальный тренажёр ударений на Python (FastAPI) + SQLite.

Показываем слово → кликаешь гласную с ударением → копим ★ → после **3★** слово выучено и выбывает из колоды.

![Тренажёр](docs/screenshots/trainer.png)

## Возможности

- Тренажёр с интервальным повторением трудных слов
- Словарь в SQLite: список, поиск, добавление, удаление
- Аналитика: прогресс, точность, трудные слова, активность
- Страница «Как работает»
- Прогресс хранится в `data/proveryator.db`

| Страница | URL |
|----------|-----|
| Тренажёр | `/` |
| Слова | `/words` |
| Аналитика | `/analytics` |
| Как работает | `/how` |
| Healthcheck | `/health` |

![Словарь](docs/screenshots/words.png)

## Формат словаря

Одна строка — одно слово. Ударная гласная в квадратных скобках:

```text
бр[а]ла
звон[и]т
т[о]рты
повтор[ё]нный
```

`words.txt` — источник истины для словаря: при каждом старте приложения БД синхронизируется с файлом (новые слова добавляются, изменённые обновляются, удалённые из файла — из БД). Прогресс по оставшимся словам сохраняется. Правки через `/words` живут до рестарта, если их нет в `words.txt`.

Пример добавления через API:

```bash
curl -X POST http://127.0.0.1:8000/api/words \
  -H 'Content-Type: application/json' \
  -d '{"raw":"катал[о]г"}'
```

Пример ответа тренажёра:

```bash
curl -s http://127.0.0.1:8000/api/trainer/next | jq
curl -s -X POST http://127.0.0.1:8000/api/trainer/answer \
  -H 'Content-Type: application/json' \
  -d '{"word_id":1,"chosen_index":2}' | jq
```

![Аналитика](docs/screenshots/analytics.png)

## Требования

| Компонент | Версия / заметка |
|-----------|------------------|
| Python | 3.11+ (проверено на 3.13) |
| OS | macOS / Linux / Windows |
| Порт | `8000` по умолчанию |
| Хранилище | один файл SQLite, без Postgres/Redis |
| Docker | опционально, Compose v2 |

Зависимости Python — только веб-слой:

- `fastapi`
- `uvicorn`
- `jinja2`
- `python-multipart`

## Быстрый старт (локально)

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

Открой [http://127.0.0.1:8000](http://127.0.0.1:8000).

Переменные окружения (необязательно):

| Переменная | По умолчанию | Назначение |
|------------|--------------|------------|
| `PROVERYATOR_HOST` | `127.0.0.1` | хост bind |
| `PROVERYATOR_PORT` | `8000` | порт |
| `PROVERYATOR_RELOAD` | `1` | hot-reload (`0` в проде/Docker) |
| `PROVERYATOR_DB` | `data/proveryator.db` | путь к SQLite |
| `PROVERYATOR_WORDS` | `words.txt` | словарь (sync при старте) |

## Docker Compose

Нужны Docker Engine + Compose plugin.

```bash
docker compose up --build -d
```

Приложение: [http://127.0.0.1:8000](http://127.0.0.1:8000)

Что монтируется:

- `./data` → SQLite и прогресс на хосте
- `./words.txt` → словарь (read-only, sync при старте)

Остановка:

```bash
docker compose down
```

Сброс прогресса без удаления словаря — кнопка «Сбросить прогресс» в UI, либо:

```bash
curl -X POST http://127.0.0.1:8000/api/progress/reset
```

Полный сброс БД:

```bash
rm -f data/proveryator.db
# затем перезапуск: python run.py  или  docker compose up -d
```

## Архитектура

```text
┌─────────────┐     HTTP      ┌──────────────────┐
│  Browser    │ ────────────► │  FastAPI (uvicorn)│
└─────────────┘               │  templates/static │
                              └────────┬─────────┘
                                       │
                                       ▼
                              ┌──────────────────┐
                              │ SQLite           │
                              │ words            │
                              │ progress         │
                              │ attempts         │
                              └──────────────────┘
```

Структура репозитория:

```text
app/                 # Python-пакет
  main.py            # роуты UI + API
  db.py              # SQLite schema / sync from words.txt
  services.py        # тренажёр, словарь, аналитика
  parsing.py         # парсер бр[а]ла
templates/           # Jinja2
static/              # CSS/JS
words.txt            # словарь (источник истины)
data/                # SQLite (в git не коммитится)
Dockerfile
docker-compose.yml
run.py
```

![Как работает](docs/screenshots/how.png)

## Как устроен прогресс

1. Верный ответ → +1★  
2. Ошибка → −1★ (не ниже 0) + слово чаще возвращается  
3. 3★ → слово выучено и уходит из активной колоды  
4. «Выучено N из M» = слова с 3★ / всего в БД  

Подробности — на странице [/how](http://127.0.0.1:8000/how).

## Инфра «на минималках»

Для локальной учёбы достаточно одного процесса uvicorn и файла SQLite.

Если понадобится вынести дальше:

| Слой | Сейчас | Возможный апгрейд |
|------|--------|-------------------|
| App | 1 контейнер / процесс | несколько реплик за reverse proxy |
| DB | SQLite volume | Postgres (если появятся несколько пользователей) |
| Auth | нет | базовая auth, если сервис публичный |
| Backup | копия `data/proveryator.db` | cron / volume snapshot |

Для одного пользователя и локального запуска текущей схемы достаточно.
