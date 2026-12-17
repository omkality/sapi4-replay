"""Fetch pinned archives and extract data without launching the installers."""

import hashlib
import http.client
import io
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from collections.abc import Callable
from pathlib import Path

from app.voices.catalog import PACKS, Pack, ReplayError, required

ROOT = Path(__file__).resolve().parents[2]
if (ROOT / "pyproject.toml").exists():
    DEFAULT_HOME = ROOT / ".local"
elif sys.platform == "darwin":
    DEFAULT_HOME = Path.home() / "Library/Application Support/SAPI4 Replay"
else:
    DEFAULT_HOME = (
        Path(os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
        / "SAPI4 Replay"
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
        raise ReplayError(f"Нужен пакет {pack.id}. Выполни py -m app fetch {pack.id}")
    extra = {
        p.relative_to(base).as_posix().lower() for p in base.rglob("*") if p.is_file() or p.is_symlink()
    } - pack.files.keys()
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
            with urllib.request.urlopen(url, timeout=90) as response:
                data = response.read(pack.size + 1)
            if len(data) == pack.size and hashlib.sha256(data).hexdigest() == pack.sha256:
                return data
            errors.append(f"{url} (не совпал размер или SHA-256)")
        except (OSError, http.client.HTTPException) as exc:
            errors.append(f"{url} ({exc})")
    raise ReplayError(f"Не удалось скачать {pack.id}.\n" + "\n".join(errors))


def _read_original(pack: Pack, source: Path | None) -> bytes:
    filename = pack.urls[0].rsplit("/", 1)[-1]
    cache = HOME / "downloads" / filename
    paths = [cache, Path("/imports") / filename] if source is None and os.name != "nt" else [cache]
    if source is not None:
        paths = list(source.glob("*.exe")) + list(source.glob("*.zip"))
    for path in paths:
        if path.is_file() and path.stat().st_size in pack.hashes.values():
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() in pack.hashes:
                return data
    if source is not None:
        raise ReplayError(f"В {source} не найден исходный {filename} с известной SHA-256.")
    data = _download(pack)
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache.parent, delete=False) as tmp:
        tmp.write(data)
    Path(tmp.name).replace(cache)
    return data


def _unpack_installshield(data: bytes, temp: Path, unpacked: Path, pack: Pack) -> None:
    # Each language has its own InstallShield header and split data cabinets.
    # Ignore all setup executables and only copy the pinned payload files.
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for item in archive.infolist():
            path = Path(item.filename.replace("\\", "/").lower())
            if path.name not in {"data1.hdr", "data1.cab", "data2.cab"}:
                continue
            if path.is_absolute() or ".." in path.parts:
                raise ReplayError("Некорректный путь в архиве.")
            out = temp / "input" / path
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(archive.read(item))
    for header in sorted((temp / "input").rglob("data1.hdr")):
        dest = header.parent / "extracted"
        subprocess.run(["unshield", "-d", dest, "x", header], capture_output=True, check=True, timeout=60)
        for path in dest.rglob("*"):
            key = path.name.lower()
            if key in pack.files and path.is_file() and sha(path) == pack.files[key]:
                shutil.copyfile(path, unpacked / key)


def _unpack_inno(data: bytes, temp: Path, unpacked: Path, pack: Pack) -> None:
    # These ZIPs have DOS-encoded filenames. Identify content by digest, never
    # use a path from the archive as a destination for an engine file.
    source = temp / "source"
    source.mkdir()
    installer = temp / "setup.exe"
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for index, item in enumerate(archive.infolist()):
            if item.is_dir():
                continue
            dest = installer if item.filename.lower().endswith(".exe") else source / str(index)
            dest.write_bytes(archive.read(item))
    subprocess.run(
        ["innoextract", "--silent", "--output-dir", source, installer], capture_output=True, check=True, timeout=60
    )
    by_hash = {sha(path): path for path in source.rglob("*") if path.is_file() and not path.is_symlink()}
    for name, digest in pack.files.items():
        if digest in by_hash:
            (unpacked / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(by_hash[digest], unpacked / name)


def _extract(pack: Pack, data: bytes, temp: Path) -> None:
    if pack.hashes.get(hashlib.sha256(data).hexdigest()) != len(data):
        raise ReplayError(f"Не совпала SHA-256 архива {pack.id}.")
    unpacked = temp / "unpacked"
    unpacked.mkdir()
    if pack.format == "installshield":
        _unpack_installshield(data, temp, unpacked, pack)
    elif pack.format == "inno":
        _unpack_inno(data, temp, unpacked, pack)
    elif os.name != "nt" and not shutil.which("cabextract"):
        # Desktop Linux and macOS can read LZX cabinets with libarchive.
        # Do not let file names from the cabinet choose destination paths.
        try:
            import libarchive
        except (ImportError, OSError) as exc:
            raise ReplayError("Для распаковки CAB нужен libarchive или cabextract.") from exc
        with libarchive.memory_reader(cabinet(data, pack), format_name="cab") as archive:
            for entry in archive:
                name = Path(entry.pathname).name.lower()
                if name in pack.files:
                    (unpacked / name).write_bytes(b"".join(entry.get_blocks()))
    else:
        (temp / "voice.cab").write_bytes(cabinet(data, pack))
        command = (
            [WINDOWS / "System32/expand.exe", "voice.cab", "-F:*", "unpacked"]
            if os.name == "nt"
            else ["cabextract", "-q", "-L", "-d", "unpacked", "voice.cab"]
        )
        proc = subprocess.run(command, cwd=temp, capture_output=True, creationflags=HIDDEN, timeout=45)
        if proc.returncode:
            raise ReplayError(f"Не удалось распаковать {pack.id} (код {proc.returncode}).")
    stage = temp / "ready"
    stage.mkdir()
    for name, digest in pack.files.items():
        path = unpacked / name
        # The extra voices ship only data. Reuse the engine from signed msttsl.exe.
        if pack.requires and name == pack.library:
            path = folder(PACKS[pack.requires]) / name
        if not path.is_file() or sha(path) != digest:
            raise ReplayError(f"Не прошла проверка файла {name} из {pack.id}.")
        (stage / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, stage / name)
    target = folder(pack)
    target.mkdir(parents=True, exist_ok=True)
    for name in pack.files:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        (stage / name).replace(target / name)
    verify(pack)


def fetch(target: str, *, source: Path | None = None, progress: Callable[[str], None] | None = None) -> None:
    """With a source directory, read only local files, even if an archive is missing."""
    HOME.mkdir(parents=True, exist_ok=True)
    for pack in required(target):
        if progress:
            progress(pack.id)
        try:
            verify(pack)
        except ReplayError:
            data = _read_original(pack, source)
            with tempfile.TemporaryDirectory(dir=HOME) as temp:
                _extract(pack, data, Path(temp))
