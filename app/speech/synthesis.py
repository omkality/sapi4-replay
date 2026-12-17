"""Select an exact SAPI mode and validate the resulting WAV."""

import io
import os
import textwrap
import unicodedata
import wave

from app.speech.registry import settings
from app.voices.catalog import PACKS, Pack, ReplayError, get_voice
from app.voices.packages import verify

MAX_TEXT = 10000


def _invoke(pack: Pack, **params) -> bytes:
    speech = PACKS["spchapi"]
    verify(speech)
    verify(pack)
    if os.name == "nt":
        from app.speech.windows import invoke
    else:
        from app.speech.wine import invoke
    return invoke(pack, speech, settings(pack), params)


def modes(pack: Pack) -> dict[str, str]:
    """Get actual GUIDs from ITTSEnum, independently of the manifest."""
    lines = _invoke(pack).decode("utf-8").splitlines()
    return {row[0].lower(): row[1] for row in (line.split("\t") for line in lines) if len(row) >= 2}


def chunks(text: str) -> list[str]:
    # Old parsers have short buffers. Use plain text, never embedded SAPI commands.
    clean = unicodedata.normalize("NFC", text).replace("\\", " ")
    clean = "".join(" " if unicodedata.category(c).startswith("C") or ord(c) > 65535 else c for c in clean)
    clean = " ".join(clean.split())
    if not clean:
        raise ReplayError("Введи текст для озвучивания.")
    if len(clean) > MAX_TEXT:
        raise ReplayError(f"На один запрос можно передать до {MAX_TEXT} символов.")
    return textwrap.wrap(clean, width=220, break_on_hyphens=False)


def synthesize(text: str, *, voice: str = "boris", speed: int | None = None, pitch: int | None = None) -> bytes:
    """Return original PCM WAV bytes. Omitted parameters use engine defaults."""
    selected = get_voice(voice)
    for label, value, limits in (("Скорость", speed, selected.speed), ("Высота", pitch, selected.pitch)):
        if value is not None and (type(value) is not int or not limits.low <= value <= limits.high):
            raise ReplayError(f"{label} для {selected.name} должна быть целым числом от {limits.low} до {limits.high}.")
    data = _invoke(selected.pack, Mode=selected.mode, Text=chunks(text), Speed=speed, Pitch=pitch)
    try:
        with wave.open(io.BytesIO(data)) as wav:
            if not wav.getnframes() or wav.getcomptype() != "NONE":
                raise ReplayError("Движок не вернул PCM. Проверь текст и язык голоса.")
    except (wave.Error, EOFError) as exc:
        raise ReplayError("Движок вернул некорректный WAV.") from exc
    return data
