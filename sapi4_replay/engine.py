"""Run one 32-bit SAPI 4 process for each request. Audio never leaves the PC."""

import contextlib
import hashlib
import io
import json
import os
import subprocess
import tempfile
import textwrap
import unicodedata
import uuid
import wave
from pathlib import Path

from .catalog import PACKS, Pack, ReplayError, get_voice
from .engines import settings
from .packages import HIDDEN, HOME, WINDOWS, folder, verify

NATIVE = Path(__file__).with_name("native")
COMPILER = WINDOWS / "Microsoft.NET/Framework/v4.0.30319/csc.exe"
MAX_TEXT = 10000


def build_host() -> Path:
    if os.name != "nt" or not COMPILER.is_file():
        raise ReplayError("Нужна Windows с 32-разрядным компилятором .NET Framework 4.x (csc.exe).")
    sources = [NATIVE / "Host.cs", NATIVE / "Sapi4.cs"]
    version = hashlib.sha256(b"".join(p.read_bytes() for p in sources)).hexdigest()[:16]
    out = HOME / "bin" / f"Replay-{version}.exe"
    if out.is_file():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        temp = Path(tmp) / out.name
        args = [
            COMPILER,
            "/nologo",
            "/codepage:65001",
            "/optimize+",
            "/platform:x86",
            "/r:System.Windows.Forms.dll",
            "/r:System.Web.Extensions.dll",
            f"/out:{temp}",
            *sources,
        ]
        result = subprocess.run(args, cwd=tmp, capture_output=True, creationflags=HIDDEN, timeout=60)
        if result.returncode:
            log = (result.stdout + result.stderr).decode("mbcs", errors="replace")
            raise ReplayError(f"Ошибка сборки Replay x86.\n{log}")
        try:
            temp.rename(out)
        except FileExistsError:  # Another request finished the same build.
            pass
    return out


def _cleanup(session: uuid.UUID) -> None:
    """On a timeout or crash the worker may not have reached its finally block."""
    import winreg

    def remove(root, name):
        with winreg.OpenKey(root, name, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
            for _ in range(winreg.QueryInfoKey(key)[0]):
                remove(key, winreg.EnumKey(key, 0))
        winreg.DeleteKey(root, name)

    with contextlib.suppress(FileNotFoundError):
        remove(winreg.HKEY_CURRENT_USER, rf"Software\Sapi4Replay_{session.hex}")


def _invoke(pack: Pack, **params) -> bytes:
    speech = PACKS["spchapi"]
    verify(speech)
    verify(pack)
    if os.environ.get("REPLAY_WINE") == "1":
        from .wine import invoke

        return invoke(pack, speech, settings(pack), params)
    host = build_host()
    session = uuid.uuid4()
    request = {
        "Session": str(session),
        "Folder": str(folder(pack)),
        "Speech": str(folder(speech) / "speech.dll"),
        "Library": pack.library,
        "ClassId": pack.class_id,
        "Keys": settings(pack),
        **params,
    }
    with tempfile.TemporaryDirectory() as temp:
        try:
            proc = subprocess.run(
                [host],
                cwd=temp,
                env={**os.environ, "TEMP": temp, "TMP": temp},
                input=json.dumps(request).encode(),
                capture_output=True,
                creationflags=HIDDEN,
                timeout=55 + 5 * len(params.get("Text", [])),
            )
        except subprocess.TimeoutExpired as exc:
            raise ReplayError(f"Превышено время ожидания {pack.id}. Попробуй более короткий текст.") from exc
        finally:
            _cleanup(session)
    if proc.returncode:
        reason = proc.stderr.decode("utf-8", errors="replace").strip() or f"0x{proc.returncode & 0xFFFFFFFF:08X}"
        raise ReplayError(f"Ошибка {pack.id} при вызове SAPI 4. {reason}")
    return proc.stdout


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
