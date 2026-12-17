"""Optional, app-local 64-bit Wine with WoW64 for desktop applications."""

import hashlib
import platform
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

from app.speech.wine import wine_binary
from app.voices.catalog import ReplayError
from app.voices.packages import HOME

WINE_RELEASE = "wine-11.0-amd64-wow64"
WINE_URL = f"https://github.com/Kron4ek/Wine-Builds/releases/download/11.0/{WINE_RELEASE}.tar.xz"
WINE_SHA256 = "39574efa1132c3ca0d5c77dd2eddbe4a49cca0d6cc2c290ff4924493a1c40314"
WINE_SIZE = 73144724
WINE_SOURCE = "Kron4ek"
WINE_BINARY = "bin/wine"

if sys.platform == "darwin":
    WINE_RELEASE = "Wine Stable.app"
    WINE_URL = "https://github.com/Gcenx/macOS_Wine_builds/releases/download/11.0_1/wine-stable-11.0_1-macos-x64.tar.xz"
    WINE_SHA256 = "b50dc50ec7f41d58b115a6b685d4d1315ba3c797bd3aa0f49213f2703cb82388"
    WINE_SIZE = 185303032
    WINE_SOURCE = "Gcenx"
    WINE_BINARY = "Contents/Resources/wine/bin/wine"


def needs_wine() -> bool:
    if sys.platform != "darwin" and (sys.platform != "linux" or platform.machine() != "x86_64"):
        return False
    try:
        wine_binary()
    except ReplayError:
        return True
    return False


def install_wine():
    """Unpack only a verified release into the application's own data directory."""
    if not needs_wine():
        return
    HOME.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        archive = Path(tmp) / "wine.tar.xz"
        digest = hashlib.sha256()
        with urllib.request.urlopen(WINE_URL, timeout=120) as response, archive.open("wb") as stream:
            while chunk := response.read(1024 * 1024):
                if stream.tell() + len(chunk) > WINE_SIZE:
                    raise ReplayError("Неверный размер архива Wine.")
                digest.update(chunk)
                stream.write(chunk)
        if archive.stat().st_size != WINE_SIZE or digest.hexdigest() != WINE_SHA256:
            raise ReplayError("Архив Wine не прошёл проверку SHA-256.")
        with tarfile.open(archive, "r:xz") as tar:
            tar.extractall(tmp, filter="data")
        runtime = Path(tmp) / WINE_RELEASE
        if not (runtime / WINE_BINARY).is_file():
            raise ReplayError("В архиве отсутствует Wine.")
        runtime.rename(HOME / "wine")
