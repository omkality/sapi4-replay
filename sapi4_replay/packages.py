"""Fetch pinned Microsoft cabinets. Never launch their installers."""

import hashlib
import http.client
import os
import shutil
import struct
import subprocess
import tempfile
import urllib.request
from collections.abc import Callable
from pathlib import Path

from .catalog import PACKS, Pack, ReplayError, required

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HOME = (
    ROOT / ".local"
    if (ROOT / "pyproject.toml").exists()
    else Path(os.environ.get("LOCALAPPDATA", ".")) / "SAPI4 Replay"
)
HOME = Path(os.environ.get("SAPI4_REPLAY_HOME", DEFAULT_HOME)).resolve()
WINDOWS = Path(os.environ.get("SystemRoot", r"C:\Windows"))
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def folder(pack: Pack) -> Path:
    return HOME / "packs" / pack.id


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def present(pack: Pack) -> bool:
    return all((folder(pack) / name).is_file() for name in pack.files)


def verify(pack: Pack) -> None:
    base = folder(pack)
    if not present(pack):
        raise ReplayError(f"Нужен пакет {pack.id}. Выполни py -m sapi4_replay fetch {pack.id}")
    extra = {p.name.lower() for p in base.iterdir()} - pack.files.keys()
    if extra:
        raise ReplayError(f"Посторонние файлы в {base}. Перемести их из этой папки и повтори запуск.")
    for name, digest in pack.files.items():
        path = base / name
        if path.is_symlink() or sha(path) != digest:
            raise ReplayError(f"Не совпала SHA-256 для {path}. Повтори fetch {pack.id}.")


def cabinet(data: bytes, pack: Pack) -> bytes:
    if pack.hashes.get(hashlib.sha256(data).hexdigest()) != len(data):
        raise ReplayError(f"Не совпала SHA-256 установщика {pack.id}.")
    offset = data.find(b"MSCF\0\0\0\0")
    if offset >= 0 and offset + 36 <= len(data):
        size = struct.unpack_from("<I", data, offset + 8)[0]
        if 36 <= size <= len(data) - offset:
            return data[offset : offset + size]
    raise ReplayError(f"Повреждён CAB в {pack.id}.")


def _download(pack: Pack) -> bytes:
    errors = []
    for url in pack.urls:
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                data = response.read(pack.size + 1)
            if len(data) == pack.size and hashlib.sha256(data).hexdigest() == pack.sha256:
                return data
            errors.append(f"{url} (не совпал размер или SHA-256)")
        except (OSError, http.client.HTTPException) as exc:
            errors.append(f"{url} ({exc})")
    raise ReplayError(f"Не удалось скачать {pack.id}.\n" + "\n".join(errors))


def _read_original(pack: Pack, source: Path | None) -> bytes:
    cache = HOME / "downloads" / f"{pack.id}.exe"
    paths = [cache] if source is None else list(source.glob("*.exe"))
    for path in paths:
        if path.is_file() and path.stat().st_size in pack.hashes.values():
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() in pack.hashes:
                return data
    if source is not None:
        raise ReplayError(f"В {source} не найден исходный {pack.id}.exe с известной SHA-256.")
    data = _download(pack)
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache.parent, delete=False) as tmp:
        tmp.write(data)
    Path(tmp.name).replace(cache)
    return data


def _extract(pack: Pack, cab: bytes, temp: Path) -> None:
    (temp / "voice.cab").write_bytes(cab)
    unpacked = temp / "unpacked"
    unpacked.mkdir()
    proc = subprocess.run(
        [WINDOWS / "System32/expand.exe", "voice.cab", "-F:*", "unpacked"],
        cwd=temp,
        capture_output=True,
        creationflags=HIDDEN,
        timeout=45,
    )
    if proc.returncode:
        raise ReplayError(f"Windows expand.exe не смог распаковать {pack.id} (код {proc.returncode}).")
    stage = temp / "ready"
    stage.mkdir()
    for name, digest in pack.files.items():
        path = unpacked / name
        # The extra voices ship only data. Reuse the engine from signed msttsl.exe.
        if pack.requires and name == pack.library:
            path = folder(PACKS[pack.requires]) / name
        if not path.is_file() or sha(path) != digest:
            raise ReplayError(f"Не прошла проверка файла {name} из {pack.id}.")
        shutil.copyfile(path, stage / name)
    target = folder(pack)
    target.mkdir(parents=True, exist_ok=True)
    for item in stage.iterdir():
        item.replace(target / item.name)
    verify(pack)


def fetch(target: str, *, source: Path | None = None, progress: Callable[[str], None] | None = None) -> None:
    """With a source directory, read only local files, even if an archive is missing."""
    if os.name != "nt":
        raise ReplayError("Для распаковки пакетов нужна Windows.")
    HOME.mkdir(parents=True, exist_ok=True)
    for pack in required(target):
        if progress:
            progress(pack.id)
        try:
            verify(pack)
        except ReplayError:
            cab = cabinet(_read_original(pack, source), pack)
            with tempfile.TemporaryDirectory(dir=HOME) as temp:
                _extract(pack, cab, Path(temp))
