# SAPI4 Replay

[![Checks](https://github.com/omkality/sapi4-replay/actions/workflows/checks.yml/badge.svg?branch=main)](https://github.com/omkality/sapi4-replay/actions/workflows/checks.yml)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Litestar](https://img.shields.io/badge/Litestar-Granian-202733)](app/main.py)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](compose.yaml)
[![SAPI 4](https://img.shields.io/badge/SAPI_4-152_режима-19765F)](docs/voices.md)

Оригинальные голоса Windows 95 и XP на современном компьютере. Борис, Светлана, Microsoft Sam и другие старые синтезаторы читают текст и записывают результат в WAV. Можно работать в настольном приложении или подключить синтез к своему проекту через HTTP.

<p align="center">
  <img src="docs/readme/replay.png" width="920" alt="Настольный SAPI4 Replay с голосом Boris и волной готовой записи">
</p>

[Скачать приложение](https://github.com/omkality/sapi4-replay/releases/latest) · [Архивы голосов](https://github.com/omkality/sapi4-replay/releases/tag/voices-v1.0.0) · [Каталог голосов](docs/voices.md) · [Проверки](docs/voices.md#проверки-для-разработки) · [Сборка и релизы](docs/releases.md)

## Настольное приложение

Скачай ZIP для своей системы из [последнего релиза](https://github.com/omkality/sapi4-replay/releases/latest) и распакуй целиком. Запусти `SAPI4Replay`. Python, Docker и работающий API для этого не нужны. Приложение и API используют один каталог из **152 режимов SAPI 4**. В него входят IBM ViaVoice 6.6, L&H V6.03, «Капитан» и Chatterbox.

1. Выбери голос и нажми **Загрузить пакет**. Для установки всего каталога нажми **Загрузить все** под списком. Архивы и распакованные файлы занимают около 160 МБ без учёта Wine.
2. Введи текст и нажми **Прослушать** (`Ctrl+Enter`). Клавиша `Esc` остановит воспроизведение.
3. Нажми **Сохранить WAV** (`Ctrl+S`). У Бориса выбраны скорость `128` и высота `77`. **Сброс** вернёт заводские `128 / 84`.

Начиная с 0.4.1 при недоступности исходных сайтов или несовпадении SHA-256 приложение автоматически загружает нужный файл из [резервного релиза](https://github.com/omkality/sapi4-replay/releases/tag/voices-v1.0.0). Установщики вручную запускать не нужно.

На Windows работает встроенный x86-процесс с .NET Framework 4.x. На Linux x86-64 и macOS нужен Wine с WoW64. Если его нет, приложение предложит загрузить проверенную по SHA-256 сборку в собственную папку. Для Apple Silicon требуется Rosetta 2. Сведения о проверенных платформах и подписи смотри в описании конкретного релиза.

## API в Docker

Для HTTP API нужен Docker Compose с поддержкой `linux/386`. В папке проекта выполни

```sh
docker compose up -d --build --wait
```

Открой [документацию API](http://127.0.0.1:8764/docs). Первый запуск загружает 18 архивов. Архивы и распакованные компоненты занимают около 160 МБ. Команда `docker compose down` останавливает сервисы, сохраняя голоса в томе Docker.

| Метод | Путь | Результат |
| --- | --- | --- |
| GET | `/healthz` | Готовность движка и число режимов |
| GET | `/api/voices` | Идентификаторы, примеры, диапазоны скорости и высоты |
| POST | `/api/synthesize` | Монофонический PCM WAV, до 10 000 символов на запрос |

```sh
curl -fsS http://127.0.0.1:8764/api/synthesize \
  -H 'Content-Type: application/json' \
  -d '{"text":"Тестирование. Выберите дверь.","voice":"boris","speed":128,"pitch":77}' \
  -o boris.wav
```

Без `voice` выбран `boris`. Если пропустить `speed` или `pitch`, движок использует исходное значение параметра.

Для настройки скопируй [`.env.example`](.env.example) в `.env`. `REPLAY_BIND` и `REPLAY_PORT` задают адрес и порт компьютера. `API_HOST` и `API_PORT` управляют Granian внутри контейнера. `WORKERS_NUM` задаёт число процессов API. Синтез остаётся последовательным из-за общих словарей и памяти старых движков. Сервис не требует авторизации, оставь доступ только с локального компьютера.

## Из исходников

```sh
uv sync --frozen
uv run python -m app voices
uv run python -m app fetch boris
uv run python -m app say "Тестирование." -v boris --speed 128 --pitch 77 -o boris.wav
uv run granian --interface asgi app.main:app
```

Команды используют локальные голоса. Для загрузки всех режимов укажи `fetch all`. Для GUI выполни `uv run python -m app`. На Windows можно открыть `Replay.pyw`. На Linux и macOS при работе из исходников укажи путь к собранному `Replay.exe` в `REPLAY_HOST`. В готовых сборках он уже внутри.

## Архитектура

- [`app/voices`](app/voices) загружает каталоги, сверяет SHA-256 и извлекает файлы без запуска установщиков.
- [`app/speech`](app/speech) выбирает режим по GUID и вызывает локальный адаптер Windows или Wine.
- [`app/desktop`](app/desktop) содержит окно Tk, проигрыватель и подготовку Wine. Приложение вызывает синтез напрямую.
- [`app/api`](app/api) и [`app/main.py`](app/main.py) описывают маршруты Litestar и подключение к движку. В Compose API работает на Granian, а [32-битный процесс Wine](app/worker) изолирован от сети и получает задания через Unix-сокет.
- [`app/resources`](app/resources) содержит манифесты голосов и исходники нативных адаптеров.

Движки загружаются отдельно. Источники файлов, особенности лицензий и ограничения совместимости собраны в [каталоге](docs/voices.md).
