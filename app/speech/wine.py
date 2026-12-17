"""Invoke the Win32 host through Wine, either locally or in an isolated worker."""

import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid
from pathlib import Path

from app.voices.catalog import Pack, ReplayError
from app.voices.packages import HOME, folder

_lock = threading.Lock()
NATIVE = Path(__file__).resolve().parents[1] / "resources/native"


def wine_binary() -> str:
    binary = os.environ.get("REPLAY_WINE_BIN") or shutil.which("wine") or shutil.which("wine64")
    if binary:
        return binary
    for path in (
        HOME / "wine/bin/wine",
        HOME / "wine/Contents/Resources/wine/bin/wine",
        Path("/Applications/Wine Stable.app/Contents/Resources/wine/bin/wine"),
    ):
        if path.is_file():
            return str(path)
    raise ReplayError("Нужен Wine с поддержкой WoW64. Можно указать путь в REPLAY_WINE_BIN.")


def wine_env() -> dict[str, str]:
    env = os.environ.copy()
    env["WINEPREFIX"] = env.get("REPLAY_PREFIX", str(HOME / "prefix"))
    env.setdefault("WINEDEBUG", "-all")
    # SAPI needs no 3D device. Avoid Vulkan enumeration during Wine startup
    # on virtualized Intel Macs, while respecting explicit user overrides.
    disabled = "mscoree,mshtml"
    if sys.platform == "darwin" and platform.machine() == "x86_64":
        disabled += ",winevulkan,vulkan-1"
    env.setdefault("WINEDLLOVERRIDES", disabled + "=")
    if not env.get("REPLAY_PREFIX"):
        env.pop("WINEARCH", None)
    # A frozen Python process changes the dynamic library search path. Do
    # not let its bundled libraries override the system libraries used by Wine.
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
    elif hasattr(sys, "_MEIPASS"):
        env.pop("LD_LIBRARY_PATH", None)
    return env


def prepare_prefix(binary: str, env: dict[str, str]) -> None:
    # A cold Wine install can take longer than a short speech request.
    # The container entrypoint has already prepared its prefix.
    if (Path(env["WINEPREFIX"]) / "drive_c/windows/system32/kernel32.dll").is_file():
        return
    with tempfile.TemporaryFile() as log:
        try:
            subprocess.run(
                [binary, "wineboot", "-u"],
                env={**env, "WINEDEBUG": "-all,err+all"},
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                timeout=180,
                check=True,
            )
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
            log.seek(max(0, log.tell() - 32768))
            detail = log.read().decode("utf-8", errors="replace").strip().splitlines()
            errors = [line for line in detail if ":err:" in line]
            reason = "\n".join(errors[-4:])[:1000] or str(exc)
            raise ReplayError(f"Не удалось подготовить профиль Wine. {reason}") from exc


def win(path: Path) -> str:
    return "Z:" + str(path).replace("/", "\\")


def invoke(pack: Pack, speech: Pack, settings: dict, params: dict) -> bytes:
    # Old engines use named shared memory and global user dictionaries.
    with _lock, tempfile.TemporaryDirectory() as work:
        root = Path(work)
        engine = folder(pack)
        if pack.initializers:
            engine = root / "engine"
            shutil.copytree(folder(pack), engine)
        env = wine_env()
        host = Path(os.environ.get("REPLAY_HOST", NATIVE / "Replay.exe"))
        if not host.is_file():
            raise ReplayError("Не найден Replay.exe. Собери x86-хост или укажи путь в REPLAY_HOST.")
        binary = wine_binary()
        prepare_prefix(binary, env)
        if pack.profile:
            env.update(LANG="ru_RU.UTF-8", LC_ALL="ru_RU.UTF-8")
            roaming = Path(env["WINEPREFIX"]) / "drive_c/users/wine/AppData/Roaming"
            shutil.copytree(engine / "profile", roaming / pack.profile, dirs_exist_ok=True)
        dest = root / "voice.wav"
        text = params.get("Text", [])
        fields = [
            win(engine),
            win(folder(speech) / "speech.dll"),
            pack.library,
            pack.class_id,
            params.get("Mode", ""),
            win(dest),
            str(params.get("Speed") or 0),
            str(params.get("Pitch") or 0),
            uuid.uuid4().hex,
        ]
        for key, values in settings.items():
            for name, value in values.items():
                value = value.replace("{folder}", win(engine)).replace(str(folder(pack)), win(engine))
                fields.extend((key, name, value))
        fields.extend(("", *pack.initializers, "", *text, ""))
        request = root / "request.bin"
        request.write_bytes(("\0".join(fields) + "\0").encode("utf-16le"))
        # Wine services may inherit stdout or stderr. Pipes would stay open
        # after an otherwise successful call, so use request-local files.
        with (root / "out").open("w+b") as output, (root / "err").open("w+b") as error:
            try:
                proc = subprocess.run(
                    [binary, host, win(request)],
                    stdin=subprocess.DEVNULL,
                    stdout=output,
                    stderr=error,
                    cwd=root,
                    env=env,
                    timeout=45 + 5 * len(text),
                )
            except subprocess.TimeoutExpired as exc:
                raise ReplayError(f"Движок {pack.id} не завершил синтез вовремя.") from exc
            if proc.returncode:
                error.seek(0)
                detail = error.read(8192).decode("utf-8", errors="replace").strip().splitlines()
                reason = detail[-1][:250] if detail else f"код {proc.returncode}"
                raise ReplayError(f"Ошибка SAPI 4 в {pack.id}. {reason}")
            if text:
                if not dest.is_file() or dest.is_symlink() or dest.stat().st_size > 128_000_000:
                    raise ReplayError("Движок не вернул допустимый WAV.")
                return dest.read_bytes()
            output.seek(0)
            return output.read(128_000)
