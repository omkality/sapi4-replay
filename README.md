# SAPI4 Replay

[![Docker](https://img.shields.io/badge/Docker-linux%2F386-2496ED?logo=docker&logoColor=white)](compose.yaml)
[![Python](https://img.shields.io/badge/Python-3.12.16_slim-3776AB?logo=python&logoColor=white)](Dockerfile)
[![Windows](https://img.shields.io/badge/Windows-x64-0078D4)](#приложение-для-windows)
[![SAPI 4](https://img.shields.io/badge/SAPI_4-152_режима-19765F)](docs/voices.md)

Старые синтезаторы Windows в браузере. Введи текст, выбери Бориса, Microsoft Sam, IBM Reed или другой голос и сохрани результат в WAV. Речь создают оригинальные движки SAPI 4 на твоём компьютере.

<p align="center">
  <img src="docs/readme/studio.png" width="920" alt="SAPI4 Replay с голосом Boris, настройками скорости и высоты и звуковой волной готовой фразы">
</p>

[Каталог и источники](docs/voices.md) · [Базовые пакеты](sapi4_replay/catalog.json) · [Дополнительные пакеты](sapi4_replay/extra.json)

## Запуск в Docker

В папке проекта выполни

```sh
docker compose up -d --build --wait
```

Открой [127.0.0.1:8764](http://127.0.0.1:8764). Понадобится Docker Compose с поддержкой Linux-контейнеров `linux/386`. Python, Wine и компилятор на компьютере устанавливать не нужно.

- **Прослушать** (`Ctrl+Enter`) озвучит текст. **Сохранить WAV** (`Ctrl+S`) скачает файл. `Esc` остановит воспроизведение.
- У Бориса выбраны скорость `128` и высота `77`. Есть быстрый вариант `144 / 77`. **Сброс** вернёт заводские `128 / 84`.
- Первый запуск требует интернета. Образ занимает около 582 МБ на диске, архивы и извлечённые файлы ещё около 160 МБ. При сборке Docker дополнительно кэширует промежуточные слои.
- Для другого порта задай `REPLAY_PORT`, например `REPLAY_PORT=8765` в файле `.env`. Команда `docker compose down` остановит сервис и сохранит том с голосами.

Проверено в Docker Desktop на Windows x64. На Linux x86-64 требуется поддержка 32-битных приложений. На ARM, включая Apple Silicon, потребуется рабочая [эмуляция x86](https://docs.docker.com/build/building/multi-platform/). Проверить среду можно командой `docker run --rm --platform linux/386 python:3.12.16-slim-bookworm python -V`. Она проверяет запуск Python, для Wine нужна отдельная проверка синтеза.

## HTTP API

`GET /api/voices` возвращает список идентификаторов, примеры и диапазоны параметров. `POST /api/synthesize` принимает JSON с текстом до 10 000 символов и возвращает PCM WAV. Без `voice` выбран `boris`, без `speed` и `pitch` действуют заводские настройки движка.

```powershell
$body = '{"voice":"boris","text":"Тестирование. Выберите дверь.","speed":128,"pitch":77}'
$client = [Net.WebClient]::new()
$client.Proxy = $null
$client.Headers['Content-Type'] = 'application/json'
$wav = $client.UploadData('http://127.0.0.1:8764/api/synthesize', [Text.Encoding]::UTF8.GetBytes($body))
[IO.File]::WriteAllBytes("$PWD\boris.wav", $wav)
$client.Dispose()
```

Интерфейс слушает только `127.0.0.1`. Состояние сервиса доступно по адресу [`/healthz`](http://127.0.0.1:8764/healthz). Авторизации нет, оставь порт локальным.

## Приложение для Windows

[Настольная версия](docs/readme/replay.png) поддерживает 51 базовый режим. Для неё нужны Windows x64, Python 3.12+ с Tk и .NET Framework 4.x. Открой `Replay.pyw` двойным щелчком и нажми **Загрузить пакет** для выбранного голоса. Те же действия доступны в терминале.

```powershell
py -m sapi4_replay voices
py -m sapi4_replay fetch boris
py -m sapi4_replay say "Тестирование. Выберите дверь." -v boris --speed 128 --pitch 77 -o boris.wav
```

После `fetch` можно использовать библиотеку напрямую.

```python
from pathlib import Path
from sapi4_replay import synthesize

wav = synthesize("Сделайте выбор сейчас.", voice="boris", speed=128, pitch=77)
Path("voice.wav").write_bytes(wav)
```

## Как это работает

Replay проверяет SHA-256 архивов и извлечённых файлов, распаковывает их без запуска установщиков и выбирает режим по GUID. В Docker процесс [Wine x86](sapi4_replay/native/WineHost.cpp) работает без сети и общается с локальным веб-сервером через Unix-сокет. На Windows [процесс x86](sapi4_replay/native/Host.cs) собирается штатным компилятором C#. Регистрация голосов в системе не нужна.

Сторонние движки скачиваются отдельно. Их условия использования, ограничения совместимости и инструкции для разработки собраны в [каталоге](docs/voices.md).
