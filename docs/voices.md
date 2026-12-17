# Каталог SAPI4 Replay

В настольном приложении и API доступны **152 режима SAPI 4** для 15 локалей, включая региональные варианты. У каждого режима свой GUID. В число режимов входят эффекты, двуязычные варианты, телефонные профили и настройки по умолчанию. При синтезе примеров из каталога получилось 130 разных последовательностей PCM. По этим данным нельзя определить точное число уникальных тембров.

| Движки | Настольное приложение | Docker |
| --- | ---: | ---: |
| L&H TTS3000 | 20 | 20 |
| Microsoft TTS | 21 | 21 |
| L&H TruVoice | 10 | 10 |
| L&H V6.03 | 12 | 12 |
| IBM ViaVoice 6.6 | 79 | 79 |
| Капитан | 8 | 8 |
| Chatterbox | 2 | 2 |
| **Всего** | **152** | **152** |

Используй идентификатор в поле `voice` HTTP API. В CLI на Windows укажи его после `-v`. В [базовом](../app/resources/catalog/catalog.json) и [дополнительном](../app/resources/catalog/extra.json) каталогах для каждого режима указаны GUID, `speed` и `pitch`. Три числа означают минимальное, исходное и максимальное значения. Ноль оставляет параметр движка без изменений.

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

## L&H V6.03, IBM ViaVoice, Капитан и Chatterbox

| Движок | Локаль | Идентификаторы для поиска и API |
| --- | --- | --- |
| L&H V6.03 | `en-US` | `lh-alex`, `lh-biff`, `lh-deep-douglas`, `lh-eager-eddie`, `lh-grandpa-amos`, `lh-julia`, `lh-melvin`, `lh-michael`, `lh-michelle`, `lh-peter`, `lh-sidney`, `lh-wanda` |
| IBM ViaVoice 6.6 | `en-US` | `ibm-us-default`, `ibm-us-grandma`, `ibm-us-grandpa`, `ibm-us-reed`, `ibm-us-reed-tel`, `ibm-us-sandy`, `ibm-us-shelley`, `ibm-us-shelley-tel` |
| IBM ViaVoice 6.6 | `en-GB` | `ibm-gb-default`, `ibm-gb-gramps`, `ibm-gb-jane`, `ibm-gb-jane-tel`, `ibm-gb-justin`, `ibm-gb-justin-tel`, `ibm-gb-nanny`, `ibm-gb-nicky` |
| IBM ViaVoice 6.6 | `fi-FI` | `ibm-fi-antti`, `ibm-fi-antti-tel`, `ibm-fi-isoisa`, `ibm-fi-isoaiti`, `ibm-fi-pekka`, `ibm-fi-tarja`, `ibm-fi-tarja-tel` |
| IBM ViaVoice 6.6 | `fr-CA` | `ibm-ca-daniel`, `ibm-ca-daniel-tel`, `ibm-ca-default`, `ibm-ca-denis`, `ibm-ca-grand-maman`, `ibm-ca-grand-papa`, `ibm-ca-nicole`, `ibm-ca-nicole-tel` |
| IBM ViaVoice 6.6 | `fr-FR` | `ibm-fr-default`, `ibm-fr-grand-mere`, `ibm-fr-grand-pere`, `ibm-fr-jacqueline`, `ibm-fr-jacqueline-tel`, `ibm-fr-jacques`, `ibm-fr-jacques-tel`, `ibm-fr-marius` |
| IBM ViaVoice 6.6 | `de-DE` | `ibm-de-default`, `ibm-de-gisela`, `ibm-de-gisela-tel`, `ibm-de-matti`, `ibm-de-max`, `ibm-de-max-tel`, `ibm-de-oma`, `ibm-de-opa` |
| IBM ViaVoice 6.6 | `it-IT` | `ibm-it-chicco`, `ibm-it-default`, `ibm-it-enrico`, `ibm-it-enrico-tel`, `ibm-it-lucia`, `ibm-it-lucia-tel`, `ibm-it-nonna`, `ibm-it-nonno` |
| IBM ViaVoice 6.6 | `pt-BR` | `ibm-br-avo`, `ibm-br-avo-m`, `ibm-br-chico`, `ibm-br-claudia`, `ibm-br-claudia-tel`, `ibm-br-default`, `ibm-br-joao`, `ibm-br-joao-tel` |
| IBM ViaVoice 6.6 | `es-ES` | `ibm-es-abuela`, `ibm-es-abuelo`, `ibm-es-carlos`, `ibm-es-carlos-tel`, `ibm-es-default`, `ibm-es-pepe`, `ibm-es-pilar`, `ibm-es-pilar-tel` |
| IBM ViaVoice 6.6 | `es-MX` | `ibm-mx-abuelita`, `ibm-mx-abuelito`, `ibm-mx-default`, `ibm-mx-jose`, `ibm-mx-jose-tel`, `ibm-mx-marisol`, `ibm-mx-marisol-tel`, `ibm-mx-panchito` |
| Капитан | `ru-RU` | `captain`, `captain-ru-en`, `captain-ru-de`, `captain-ru-fr` |
| Капитан | `uk-UA` | `captain-ua`, `captain-ua-en`, `captain-ua-de`, `captain-ua-fr` |
| Chatterbox | `ru-RU` | `dictor`, `john` |

В IBM ViaVoice некоторые режимы дают побайтно одинаковый звук на одной фразе. Например, `ibm-us-default` и `ibm-us-reed`. Совпадения есть и у региональных вариантов испанского и французского. Профили `-tel` оптимизированы для телефонной связи.

Для русской речи попробуй `captain` и `dictor`. В `john` можно чередовать русский и английский. Локаль у смешанных режимов указывает язык кириллицы. «Капитан» использует русские фонемы для украинского текста и комплектный модуль eSpeak для латиницы в двуязычных режимах. У «Капитана» скорость и высота зафиксированы. Для Chatterbox доступны скорость от 1 до 180 и высота от 0 до 180.

## Откуда берутся файлы

- [TMAFE](https://tmafe.com/download-center-tts) и [архив L&H](https://datajake.braillescreen.net/TTS/SAPI/L%26H/) содержат совпадающие копии десяти языковых пакетов и TruVoice.
- Из [архива LouisGameDev](https://github.com/LouisGameDev/Microsoft-Sam-Mary-Mike-TruVoice-WSAPI4) взяты `spchapi.exe` с библиотекой `speech.dll` и `msttsl.exe`. В [архиве Microsoft Voices](https://datajake.braillescreen.net/TTS/SAPI/Microsoft/Voices/) есть копия `msttsl.exe` и дополнительный `msttsv.exe`.
- У 13 из 14 базовых исходных EXE Windows подтвердила цифровую подпись Microsoft. У `msttsv.exe` подписи нет. Из него используются только `brutus.vce` и `freddy.vce`. Они побайтно совпали с файлами из `mstts.exe`. Библиотека `msttssyn.dll` берётся из подписанного `msttsl.exe`.
- Американский пакет `lhttsenu.exe` с Michelle и Michael доступен в [архиве L&H](https://datajake.braillescreen.net/TTS/SAPI/L%26H/). Из [архива IBM](https://datajake.braillescreen.net/TTS/EloquenceAndViaVoice/SAPI4/) используется `IBM-ViaVoice_TTS-SAPI4.zip`.
- В [Мифотеке](https://mifoteka.ru/tts/synths/) сохранились [Капитан](https://mifoteka.ru/tts/synths/captin.htm) и [Chatterbox](https://mifoteka.ru/tts/synths/chatterbox.htm). Установщики не подписаны. Сами установщики не запускаются.
- Полные URL, размеры, SHA-256 архивов и отдельных компонентов указаны в манифестах. Хеши позволяют сверить содержимое с проверенным при составлении каталога экземпляром. Они не гарантируют безопасность старого кода.

Для трёх закреплённых ZIP [карта файлов](../app/resources/catalog/layouts.json) задаёт диапазоны байтов. В IBM это блоки DEFLATE в кабинетах InstallShield. Для «Капитана» и Chatterbox это позиции после распаковки LZMA. Форматы описаны в проектах [unshield](https://github.com/twogood/unshield) и [innoextract](https://github.com/dscharrer/innoextract/blob/master/src/stream/exefilter.hpp). При смене исходного архива нужно заново сверить диапазоны и контрольные суммы всех извлечённых файлов.

Исходные файлы вынесены в [отдельный релиз голосов](https://github.com/omkality/sapi4-replay/releases/tag/voices-v1.0.0). В истории Git, образе Docker и ZIP настольного приложения их нет. Сохраняются входящие в пакеты файлы лицензий. Условия использования определяют правообладатели.

## Резервные источники

В версии 0.4.1 и новее настольное приложение, CLI и подготовка Docker используют один загрузчик. Сначала он проверяет установленные библиотеки и кэш. Для недостающего пакета он перебирает исходные адреса по порядку. Если все они недоступны, отдали неполный файл или другую версию, загрузчик обращается за этим файлом к `voices-v1.0.0` на GitHub. Любой ответ должен совпасть по длине и SHA-256 с локальным каталогом. В кэш попадают только проверенные файлы.

Для переноса на другую машину скачай 15 EXE, 3 ZIP и [SHA256SUMS](https://github.com/omkality/sapi4-replay/releases/download/voices-v1.0.0/SHA256SUMS) в одну папку. Для проверки на Linux выполни в ней `sha256sum -c SHA256SUMS`. Настольному приложению можно передать файлы, скопировав их в папку `downloads` внутри [каталога данных](#настольные-сборки). Параметр CLI `--from` ограничивает поиск указанной папкой и исключает любые обращения к сети.

## Docker и работа без сети

`prepare` сверяет существующие файлы и скачивает недостающее. В томе `voices` хранятся архивы и извлечённые файлы. При первом запуске с чистым томом это около 81,7 и 78,1 МБ соответственно. Для импорта из локальной копии положи исходные EXE или ZIP с именами из URL в `.local/downloads/` перед запуском. Если файлы уже есть на компьютере, Docker не дублирует эти архивы в томе.

`replay` получает библиотеки только для чтения, запускает их через Wine без сети и создаёт временный профиль в `/tmp`. На тестовой системе профиль занимал около 253 МБ в памяти. Запросы к движкам обрабатываются по очереди. `api` передаёт команды через Unix-сокет и публикует порт только на `127.0.0.1`. Для диагностики используй

```sh
docker compose ps -a
docker compose logs --tail 30 prepare replay api
docker compose exec -T replay python -m app check
```

После подготовки голосов контейнер `prepare` завершает работу с кодом 0. Для запуска с уже собранным образом и заполненным томом выполни `docker compose up -d --no-build --pull never --wait`. Команда `docker compose down -v` удалит и локальный том с загруженными голосами.

## Windows и работа без сети

В исходном проекте оригиналы хранятся в `.local/downloads/`, проверенные файлы в `.local/packs/`, собранный процесс x86 в `.local/bin/`. При установке из wheel используется папка `%LOCALAPPDATA%\SAPI4 Replay`. Переменная `SAPI4_REPLAY_HOME` меняет это расположение.

Для переноса на другой компьютер можно указать папку с собственными оригинальными EXE и ZIP. Имя файла может отличаться. Для русского языка понадобятся `spchapi.exe` и `lhttsrur.exe` с известными контрольными суммами.

```powershell
py -m app fetch boris --from "D:\SAPI4"
py -m app check
```

Если проверка файла не проходит, повтори `fetch` для нужного пакета. Если в каталоге пакета есть посторонние файлы, перемести их в другую папку. Replay отказывается загружать такой каталог.

## Границы совместимости

- Программа вызывает только режимы из каталога. Для интеграций доступны WAV, HTTP API и библиотека Python. Список системных голосов SAPI 5 не меняется.
- Проверена Windows 10 x64, сборка 19045. Отдельных прогонов под Windows 11 и Windows on ARM не было. Нужна поддержка 32-разрядных приложений.
- Для Chatterbox важна кодировка Windows-1251. Его отдельный x86-процесс запрашивает русскую кодовую страницу через [activeCodePage](https://learn.microsoft.com/ru-ru/windows/win32/sbscs/application-manifests). Выбор локали для процесса поддерживается с Windows 11. На Windows 10 с другой системной кодировкой «Диктор» и John могут работать некорректно. Приложение не меняет системную локаль.
- В настольной версии Windows движок выполняется в отдельном процессе с правами текущего пользователя. Это не песочница. Временная ветка `HKCU\Software\Sapi4Replay_<GUID>` служит для настроек одного экземпляра движка. «Капитан» и Chatterbox также могут создать собственные настройки в `%APPDATA%\CaptainTTS` и `%APPDATA%\Chatterbox`.
- Синтезатор читает обычный текст. Длинные фразы делятся на части до 220 символов. Обратная косая черта, управляющие символы и символы за пределами основной многоязычной плоскости Unicode заменяются пробелами.

## Проверки для разработки

```powershell
uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run pytest -q -m "not integration"
```

Для нативных тестов подготовь все пакеты голосов. В Linux и macOS потребуется Wine и путь к собранному x86-хосту в `REPLAY_HOST`. На Windows хост собирается автоматически.

```sh
uv run --frozen python -m app fetch all
uv run --frozen pytest -q --native -m "not containers"
```

Для изолированной проверки API и всех 152 режимов достаточно Docker и одной команды.

```sh
uv run --frozen pytest -q --containers -m containers
```

Фикстура Testcontainers создаёт новый проект Compose с отдельными томами, случайным внешним портом и нестандартным портом Granian. После теста она удаляет только этот проект. Скачивание пакетов требует доступа в сеть. Контрольная сумма записи Бориса должна совпасть с эталоном Windows.

## Настольные сборки

На Linux можно использовать [Wine WoW64 от Kron4ek](https://github.com/Kron4ek/Wine-Builds/releases/tag/11.0), на macOS [Wine Stable от Gcenx](https://github.com/Gcenx/macOS_Wine_builds/releases/tag/11.0_1). Загружаемая по подтверждению сборка хранится в каталоге данных приложения. Чтобы выбрать собственный исполняемый файл Wine, задай `REPLAY_WINE_BIN`. Для отдельного префикса используй `REPLAY_PREFIX`.

Данные установленного приложения находятся в `%LOCALAPPDATA%\SAPI4 Replay`, `~/.local/share/SAPI4 Replay` или `~/Library/Application Support/SAPI4 Replay`. Архивы и голосовые библиотеки не входят в ZIP настольного приложения.

[Обратно к запуску](../README.md)
