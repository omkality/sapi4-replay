# SAPI4 Replay

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/windows/)
[![Windows](https://img.shields.io/badge/Windows-x64-0078D4)](#быстрый-старт)
[![C#](https://img.shields.io/badge/C%23-.NET_Framework_x86-512BD4?logo=dotnet&logoColor=white)](sapi4_replay/native/Host.cs)
[![SAPI 4](https://img.shields.io/badge/SAPI_4-51_режим-19765F)](docs/voices.md)

Старые голоса Windows в одном окне. Выбери Бориса, Светлану, Microsoft Sam или другой голос из каталога, введи текст и сохрани результат в WAV. Речь синтезируется на компьютере оригинальными движками SAPI 4.

<p align="center">
  <img src="docs/readme/replay.png" width="920" alt="Окно SAPI4 Replay с голосом Boris, настройками скорости и высоты и звуковой волной готовой фразы">
</p>

[Все голоса и источники](docs/voices.md) · [Каталог с SHA-256](sapi4_replay/catalog.json) · [Проверки](.github/workflows/checks.yml)

## Быстрый старт

Нужны Windows x64, Python 3.12+ с Tk и .NET Framework 4.x. Проверено на Windows 10 x64. Для обычного запуска хватает стандартной библиотеки Python.

Открой `Replay.pyw` двойным щелчком или выполни в папке проекта

```powershell
py -m sapi4_replay
```

1. Выбери голос слева. Если пакета ещё нет, нажми **Загрузить пакет**.
2. Введи свою фразу или нажми **Вставить пример**.
3. Нажми **Прослушать** (`Ctrl+Enter`) или **Сохранить WAV** (`Ctrl+S`). Клавиша `Esc` остановит воспроизведение.

У Бориса в окне сразу выставлены скорость `128` и высота `77`. Рядом есть быстрый вариант `144 / 77`. Кнопка **Сброс** вернёт заводские `128 / 84`.

## Командная строка

```powershell
py -m sapi4_replay fetch boris
py -m sapi4_replay say "Тестирование. Выберите дверь." -v boris --speed 128 --pitch 77 -o boris.wav
```

| Команда после `py -m sapi4_replay` | Что делает |
| --- | --- |
| `voices` | Показывает идентификаторы голосов. Знак `+` отмечает загруженные пакеты |
| `fetch all` | Загружает все 14 архивов, около 39 МБ |
| `fetch boris --from "D:\SAPI4"` | Ищет оригинальные EXE в указанной папке без выхода в сеть |
| `say -v svetlana -i text.txt -o result.wav` | Читает текст в UTF-8 и записывает WAV |
| `say -v sam "Hello, world!"` | Сразу проигрывает фразу |
| `check` | Сверяет идентификаторы установленных локально режимов с каталогом |

## Из Python

```python
from pathlib import Path

from sapi4_replay import synthesize

wav = synthesize("Сделайте выбор сейчас.", voice="boris", speed=128, pitch=77)
Path("voice.wav").write_bytes(wav)
```

Пакет нужно один раз подготовить через `fetch` или окно программы. В Python и CLI пропущенные параметры оставляют заводские значения. Один запрос принимает до 10 000 символов.

## Как это работает

Python проверяет SHA-256 установщиков и извлечённых файлов. Встроенный в Windows `expand.exe` распаковывает CAB. Старые установщики не запускаются. Для первого синтеза программа собирает небольшой [процесс x86](sapi4_replay/native/) штатным компилятором C#. Он выбирает голос по GUID и возвращает PCM WAV.

Компоненты лежат в `.local/` и исключены из Git. Программа не регистрирует голоса в Windows. Для каждого вызова она временно создаёт настройки в профиле пользователя и удаляет их после работы. Подробности, ограничения и команды для разработки есть в [каталоге](docs/voices.md).
