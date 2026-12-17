"""Windows x86 host build and per-request registry cleanup."""

import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

from app.voices.catalog import Pack, ReplayError
from app.voices.packages import HIDDEN, HOME, WINDOWS, folder

NATIVE = Path(__file__).resolve().parents[1] / "resources/native"
COMPILER = WINDOWS / "Microsoft.NET/Framework/v4.0.30319/csc.exe"


def build_host(*, russian: bool = False) -> Path:
    bundled = NATIVE / ("Replay.ru.exe" if russian else "Replay.exe")
    if bundled.is_file():
        return bundled
    if os.name != "nt" or not COMPILER.is_file():
        raise ReplayError("Нужна Windows с 32-разрядным компилятором .NET Framework 4.x (csc.exe).")
    sources = [NATIVE / "Host.cs", NATIVE / "Sapi4.cs"]
    manifest = NATIVE / "Chatterbox.manifest"
    inputs = [*sources, manifest] if russian else sources
    version = hashlib.sha256(b"".join(p.read_bytes() for p in inputs)).hexdigest()[:16]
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
            *([f"/win32manifest:{manifest}"] if russian else []),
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


def invoke(pack: Pack, speech: Pack, settings: dict, params: dict) -> bytes:
    # Chatterbox expects the system ANSI page to be CP1251. Select it only
    # for the disposable host, leaving the user's locale and other engines alone.
    host = build_host(russian=pack.id == "chatterbox")
    session = uuid.uuid4()
    request = {
        "Session": str(session),
        "Speech": str(folder(speech) / "speech.dll"),
        "Library": pack.library,
        "ClassId": pack.class_id,
        "Initializers": pack.initializers,
        **params,
    }
    with tempfile.TemporaryDirectory() as temp:
        engine = folder(pack)
        env = {**os.environ, "TEMP": temp, "TMP": temp}
        if pack.initializers:
            # IBM and the Russian engines write dictionaries during registration.
            # Work on disposable copies, including the per-user settings.
            engine = shutil.copytree(engine, Path(temp) / "engine")
            roaming = Path(temp) / "user"
            roaming.mkdir()
            env.update(APPDATA=str(roaming), LOCALAPPDATA=str(roaming))
            if pack.profile:
                shutil.copytree(engine / "profile", roaming / pack.profile)
            settings = {
                **settings,
                **{
                    rf"Software\Microsoft\Windows\CurrentVersion\Explorer\{key}": {
                        "AppData": str(roaming),
                        "Local AppData": str(roaming),
                    }
                    for key in ("Shell Folders", "User Shell Folders")
                },
            }
        request["Folder"] = str(engine)
        request["Keys"] = settings
        try:
            proc = subprocess.run(
                [host],
                cwd=temp,
                env=env,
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
