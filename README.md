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

[Скачать приложение](https://github.com/omkality/sapi4-replay/releases/latest) · [Архивы голосов](https://github.com/omkality/sapi4-replay/releases/tag/voices-v1.0.0) · [Каталог голосов](docs/voices.md) · [HTTP API](#http-api) · [Проверки](docs/voices.md#проверки-для-разработки) · [Сборка и релизы](docs/releases.md)

## Настольное приложение

Скачай ZIP для своей системы из [последнего релиза](https://github.com/omkality/sapi4-replay/releases/latest) и распакуй целиком. Запусти `SAPI4Replay`. Python, Docker и работающий API для этого не нужны. Приложение и API используют один каталог из **152 режимов SAPI 4**. В него входят IBM ViaVoice 6.6, L&H V6.03, «Капитан» и Chatterbox.

1. Выбери голос и нажми **Загрузить пакет**. Для установки всего каталога нажми **Загрузить все** под списком. Архивы и распакованные файлы занимают около 160 МБ без учёта Wine.
2. Введи текст и нажми **Прослушать** (`Ctrl+Enter`). Клавиша `Esc` остановит воспроизведение.
3. Нажми **Сохранить WAV** (`Ctrl+S`). У Бориса выбраны скорость `128` и высота `77`. **Сброс** вернёт заводские `128 / 84`.

Начиная с 0.4.1 при недоступности исходных сайтов или несовпадении SHA-256 приложение автоматически загружает нужный файл из [резервного релиза](https://github.com/omkality/sapi4-replay/releases/tag/voices-v1.0.0). Установщики вручную запускать не нужно.

На Windows работает встроенный x86-процесс с .NET Framework 4.x. На Linux x86-64 и macOS нужен Wine с WoW64. Если его нет, приложение предложит загрузить проверенную по SHA-256 сборку в собственную папку. Для Apple Silicon требуется Rosetta 2. Сведения о проверенных платформах и подписи смотри в описании конкретного релиза.

## HTTP API

[Синтез речи](#post-apisynthesize) · [Список голосов](#get-apivoices) · [Проверка готовности](#get-healthz) · [Ошибки](#ошибки) · [Настройка Docker Compose](#настройка-docker-compose)

Для запуска API нужен Docker Compose с поддержкой `linux/386`. В папке проекта выполни

```sh
docker compose up -d --build --wait
```

При первом запуске Compose загружает 18 архивов. Вместе с распакованными файлами они занимают около 160 МБ. Команда `docker compose down` останавливает сервисы и сохраняет голоса в томе Docker.

По умолчанию API доступен по адресу `http://127.0.0.1:8764`. Открой [интерактивную документацию](http://127.0.0.1:8764/docs) или скачай [схему OpenAPI](http://127.0.0.1:8764/docs/openapi.json). Авторизация не требуется, поэтому оставь доступ только с локального компьютера.

### POST /api/synthesize

Отправь JSON в UTF-8 с заголовком `Content-Type: application/json`. Для первого запроса достаточно `{"text":"Привет!"}`. Пример для Bash сохраняет речь Бориса с настройками из настольного приложения в `boris.wav`.

```sh
curl -fsS http://127.0.0.1:8764/api/synthesize \
  -H 'Content-Type: application/json' \
  -o boris.wav --data-binary @- <<'JSON'
{
  "text": "Тестирование. Выберите дверь. Сделайте выбор сейчас.",
  "voice": "boris",
  "speed": 128,
  "pitch": 77
}
JSON
```

При успехе сервер возвращает `200 OK`, `Content-Type: audio/wav` и `Cache-Control: no-store`. Тело ответа можно сразу записать в файл. Это монофонический WAV с 16-битным PCM. Частота дискретизации зависит от режима, у Бориса она равна 11 025 Гц.

<details>
<summary>Пример для PowerShell</summary>

```powershell
$body = @{
    text = 'Тестирование. Выберите дверь. Сделайте выбор сейчас.'
    voice = 'boris'
    speed = 128
    pitch = 77
} | ConvertTo-Json

Invoke-RestMethod -Uri 'http://127.0.0.1:8764/api/synthesize' -Method Post `
    -ContentType 'application/json; charset=utf-8' -Body $body -OutFile 'boris.wav'
```

Если в PowerShell 7 запрос к локальному серверу зависает из-за системного прокси, добавь к `Invoke-RestMethod` параметр `-NoProxy`.

</details>

<details>
<summary>Пример для Python без дополнительных зависимостей</summary>

```python
import json
from pathlib import Path
from urllib.request import Request, urlopen

data = {"text": "Привет!", "voice": "svetlana"}
request = Request(
    "http://127.0.0.1:8764/api/synthesize",
    data=json.dumps(data).encode("utf-8"),
    headers={"Content-Type": "application/json"},
)
with urlopen(request, timeout=60) as response:
    Path("svetlana.wav").write_bytes(response.read())
```

</details>

| Поле | Тип | Значение |
| --- | --- | --- |
| `text` | Строка | Единственное обязательное поле. Обычный текст без команд SAPI, от 1 до 10 000 символов после нормализации и удаления лишних пробелов. |
| `voice` | Строка | Идентификатор `id` из [каталога API](#get-apivoices). По умолчанию `boris`. |
| `speed` | Целое число или `null` | Скорость речи. У Бориса от 80 до 218, по умолчанию 128. |
| `pitch` | Целое число или `null` | Высота голоса. У Бориса от 68 до 105, по умолчанию 84. |

Если пропустить `speed` или `pitch` либо передать `null`, движок применит исходное значение этого параметра. Чтобы Борис звучал как в приложении, явно передай `"pitch": 77`.

### GET /api/voices

```sh
curl -fsS http://127.0.0.1:8764/api/voices
```

Ответ `200 OK` содержит JSON-массив из 152 режимов. Найди нужную локаль в `locale` и передай `id` выбранного режима в поле `voice`. В `example` есть фраза для проверки произношения. Так выглядит запись Бориса в массиве.

```json
{
  "id": "boris",
  "name": "Boris",
  "engine": "L&H TTS3000",
  "locale": "ru-RU",
  "language": "Русский",
  "example": "Тестирование. Выберите дверь. Сделайте выбор сейчас.",
  "speed": [80, 128, 218],
  "pitch": [68, 84, 105]
}
```

Числа в `speed` и `pitch` идут в порядке **минимум, значение по умолчанию, максимум**. Границы включены. У каждого режима свой диапазон. Например, для Светланы допустимая высота от 125 до 200, поэтому значение 77 вернёт ошибку `422`.

### GET /healthz

```sh
curl -fsS http://127.0.0.1:8764/healthz
```

В Docker ответ `200 OK` с телом `{"status":"ok","modes":152}` означает, что синтезатор готов и число режимов совпадает с каталогом API. Если синтезатор недоступен или количество режимов отличается, API возвращает `503`.

### Ошибки

Перед сохранением WAV проверь HTTP-статус. При ошибке синтеза причину можно прочитать в поле `error`, например `{"error":"Введи текст для озвучивания."}`. Ошибки проверки HTTP-запроса содержат `status_code` и `detail`. У таких ответов заголовок `Content-Type` может остаться `audio/wav`, хотя тело содержит JSON.

| Код | Причина и действие |
| --- | --- |
| `400` | Проверь JSON, наличие `text` и типы значений. Лишние поля запрещены. |
| `403` | Если передан `Origin`, его схема, хост и порт должны совпадать с адресом API. |
| `413` | Размер всего тела запроса превышает 128 КиБ. Сократи запрос или раздели текст на части. |
| `415` | Укажи `Content-Type: application/json`. |
| `422` | Проверь текст, идентификатор голоса и диапазоны параметров. Если движок не смог озвучить текст, подробности будут в `error`. |
| `429` | Очередь заполнена. Повтори запрос через секунду согласно заголовку `Retry-After: 1`. |
| `503` | Синтезатор недоступен. Проверь `/healthz` и логи `docker compose logs replay api`. |

### Настройка Docker Compose

Чтобы изменить настройки, скопируй [`.env.example`](.env.example) в `.env` перед запуском. `REPLAY_BIND` и `REPLAY_PORT` задают адрес и порт компьютера. Если меняешь их, подставь новый адрес в примеры выше. `API_HOST` и `API_PORT` управляют Granian внутри контейнера. `WORKERS_NUM` задаёт число процессов API. Синтез остаётся последовательным из-за общих словарей и памяти старых движков.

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
