"""Linux container adapter. No Windows Python installation or .NET runtime."""

import os
import shutil
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path

from .catalog import Pack, ReplayError
from .packages import folder

_lock = threading.Lock()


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
        env = os.environ.copy()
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
                    ["/usr/lib/wine/wine", "/app/host.exe", win(request)],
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
