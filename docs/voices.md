# Каталог SAPI4 Replay

На Windows 10 x64 проверен **51 режим на 10 языках**. В это число входят 35 именных голосов и 16 вариантов Microsoft. Британский и американский Peter используют разные движки. Для каждого режима сверены GUID и результат синтеза тестовой фразы.

В [catalog.json](../sapi4_replay/catalog.json) у каждого режима указаны имя, GUID и тройки значений `speed` и `pitch` в порядке «минимум, заводское, максимум». Пределы получены через `ITTSAttributes` самих движков.

## L&H TTS3000

| Язык | Пакет | Идентификаторы для `-v` |
| --- | --- | --- |
| Русский | `lhttsrur` | `boris`, `svetlana` |
| Английский, Великобритания | `lhttseng` | `carol`, `peter-uk` |
| Немецкий | `lhttsged` | `anna`, `stefan` |
| Французский | `lhttsfrf` | `veronique`, `pierre` |
| Испанский | `lhttsspe` | `carmen`, `julio` |
| Итальянский | `lhttsiti` | `barbara`, `stefano` |
| Нидерландский | `lhttsdun` | `karen`, `hans` |
| Португальский, Бразилия | `lhttsptb` | `juliana`, `alexandre` |
| Японский | `lhttsjpj` | `naoko`, `kenji` |
| Корейский | `lhttskok` | `shin-ah`, `jun-ho` |

У русского **Adult Male #1 Russian (L&H)** имя Boris и GUID `06377f81-d48e-11d1-b17b-0020afed142e`. Его диапазон скорости от 80 до 218, высоты от 68 до 105. У Светланы при том же диапазоне скорости высота меняется от 125 до 200. Вывод L&H идёт с частотой 11 025 Гц.

## Американский английский

| Движок и пакет | Идентификаторы для `-v` |
| --- | --- |
| L&H TruVoice, `tv_enua` | `peter-us`, `sidney`, `eddie`, `douglas`, `biff`, `amos`, `melvin`, `alex`, `wanda`, `julia` |
| Microsoft, `msttsl` | `sam`, `mary`, `mike` |
| Microsoft Extra Voices, `msttsv` | `brutus`, `freddy` |
| Телефон и шёпот | `mary-phone`, `mike-phone`, `female-whisper`, `male-whisper` |
| Эффекты Mary | `mary-hall`, `mary-space`, `mary-stadium` |
| Эффекты Mike | `mike-hall`, `mike-space`, `mike-stadium` |
| RoboSoft | `robosoft-one`, `robosoft-two`, `robosoft-three`, `robosoft-four`, `robosoft-five`, `robosoft-six` |

Эффекты, шёпот, телефонные режимы и RoboSoft входят в `msttsl`. Частота WAV у TruVoice равна 11 025 Гц, у телефонных режимов 8 000 Гц, у остальных режимов Microsoft 22 050 Гц. Все проверенные режимы выдают 16-битный монофонический PCM.

## Откуда берутся файлы

- [TMAFE](https://tmafe.com/download-center-tts) и [архив L&H](https://datajake.braillescreen.net/TTS/SAPI/L%26H/) содержат совпадающие копии десяти языковых пакетов и TruVoice.
- Из [архива LouisGameDev](https://github.com/LouisGameDev/Microsoft-Sam-Mary-Mike-TruVoice-WSAPI4) взяты `spchapi.exe` с библиотекой `speech.dll` и `msttsl.exe`. В [архиве Microsoft Voices](https://datajake.braillescreen.net/TTS/SAPI/Microsoft/Voices/) есть копия `msttsl.exe` и дополнительный `msttsv.exe`.
- У 13 из 14 проверенных исходных EXE Windows подтвердила цифровую подпись Microsoft. У `msttsv.exe` подписи нет. Из него используются только `brutus.vce` и `freddy.vce`. Они побайтно совпали с файлами из `mstts.exe`. Библиотека `msttssyn.dll` берётся из подписанного `msttsl.exe`.
- Полные URL, размеры, SHA-256 архивов и отдельных компонентов указаны в [манифесте](../sapi4_replay/catalog.json). При загрузке Replay сверяет контрольные суммы. Подписи проверялись при составлении каталога.

Сторонние установщики и библиотеки не входят в репозиторий. На эти компоненты действуют условия их правообладателей. Тексты `License.txt` из пакетов L&H сохраняются рядом с библиотеками. Используй компоненты, на которые у тебя есть права.

### Другие находки

Следующие архивы не включены в `fetch all`. Проект их не запускает. У трёх найденных русских установщиков нет цифровой подписи. Для них ещё предстоит проверить происхождение библиотек и способ загрузки. У американского L&H другой модуль `LHSAPI40.dll`. Совместимость с FlexTalk пока не проверялась.

| Материалы | SHA-256 исследованного архива |
| --- | --- |
| [Иван](https://mifoteka.ru/tts/synths/ivan.htm), `ivan.zip` | `2925d28c2b685a771f7170480a393936c458aa46e81790c823564bbe6b161c07` |
| [Капитан](https://mifoteka.ru/tts/synths/captin.htm), `captin.zip` | `52dbe035b35d4a8e1eb45aea0a47b176ea89cfd0c19d468d2dfb440e1163fb4b` |
| [Chatterbox](https://mifoteka.ru/tts/synths/chatterbox.htm), `chatterbox.zip` | `12f0d000c361678ab21e58ff55b9b5085307fbf6ec00cc3a61580fa4d40b1e43` |
| [Michelle и Michael](https://datajake.braillescreen.net/TTS/SAPI/L%26H/), `lhttsenu.exe` | `407572e399b767da41565deff3a801432ff746dea8a6c72e321f9f11a95da5c4` |
| [AT&T FlexTalk](https://datajake.braillescreen.net/TTS/SAPI/Various/), `flextalk.zip` | `7d036040f45cb9dbfb25eb72663596cfae508d00bea6d1d37564a6447b5795c7` |

Ещё один русскоязычный вариант с поддержкой SAPI 4 описан на странице [Elan Tempo Multimedia, Nicolai 16 kHz](https://mifoteka.ru/tts/synths/elan_tempo_multimedia.htm). Пакет не проверялся.

## Работа без сети

В исходном проекте оригиналы хранятся в `.local/downloads/`, проверенные файлы в `.local/packs/`, собранный процесс x86 в `.local/bin/`. При установке из wheel используется папка `%LOCALAPPDATA%\SAPI4 Replay`. Переменная `SAPI4_REPLAY_HOME` меняет это расположение.

Для переноса на другой компьютер можно указать папку с собственными оригинальными EXE. Имя файла может отличаться. Для русского языка понадобятся `spchapi.exe` и `lhttsrur.exe` с известными контрольными суммами.

```powershell
py -m sapi4_replay fetch boris --from "D:\SAPI4"
py -m sapi4_replay check
```

Если проверка файла не проходит, повтори `fetch` для нужного пакета. Если в каталоге пакета есть посторонние файлы, перемести их в другую папку. Replay отказывается загружать такой каталог.

## Границы совместимости

- Программа вызывает только режимы из каталога. Для работы в других приложениях используй WAV или Python API. Список системных голосов SAPI 5 не меняется.
- Проверена Windows 10 x64, сборка 19045. Отдельных прогонов под Windows 11 и Windows on ARM не было. Нужна поддержка 32-разрядных приложений.
- Движок выполняется в отдельном процессе с правами текущего пользователя. Это не песочница. Временная ветка `HKCU\Software\Sapi4Replay_<GUID>` служит для настроек одного экземпляра движка.
- Синтезатор читает обычный текст. Длинные фразы делятся на части до 220 символов. Обратная косая черта, управляющие символы и символы за пределами основной многоязычной плоскости Unicode заменяются пробелами.

## Проверки для разработки

```powershell
uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run pytest -q -m "not integration"
```

Для полного прогона сначала подготовь все пакеты. Тесты сверяют GUID, параметры WAV, эталонный звук Бориса и работу разных движков одновременно.

```powershell
uv run python -m sapi4_replay fetch all
$env:REPLAY_INTEGRATION = "1"
uv run pytest -q
```

[Обратно к запуску](../README.md)
