"""Read the three pinned ZIP payloads on every OS, without running setup.

layouts.json stores [start, end) slices from the exact archives in extra.json.
For ViaVoice these are compressed cabinet offsets. For Inno Setup they refer
to the expanded solid stream. Each output file is independently SHA-256 pinned.
"""

import hashlib
import io
import json
import lzma
import zipfile
import zlib
from pathlib import Path

from app.voices.catalog import CATALOG, Pack, ReplayError


def inflate_blocks(data: bytes) -> bytes:
    """InstallShield 6 stores a sequence of length-prefixed raw DEFLATE blocks."""
    result = bytearray()
    position = 0
    while position < len(data):
        size = int.from_bytes(data[position : position + 2], "little")
        position += 2
        if not size or position + size > len(data):
            raise ReplayError("Повреждён блок InstallShield.")
        result.extend(zlib.decompress(data[position : position + size], -15))
        position += size
    return bytes(result)


def restore_addresses(data: bytes) -> bytes:
    """Undo Inno 5.2.3's reversible x86 compression filter, one file at a time."""
    raw = bytearray(data)
    for start in range(0, len(raw), 65536):
        end = min(start + 65536, len(raw))
        pos = start
        while pos + 5 <= end:
            if raw[pos] not in (0xE8, 0xE9):
                pos += 1
                continue
            pos += 5
            if raw[pos - 1] in (0, 0xFF):
                address = int.from_bytes(raw[pos - 4 : pos - 1], "little")
                raw[pos - 4 : pos - 1] = ((address - pos) & 0xFFFFFF).to_bytes(3, "little")
    return bytes(raw)


def inno_stream(installer: bytes) -> bytes:
    # Both pinned Inno 5.2.3 installers use one solid LZMA1 block. An .lzma
    # header includes eight size bytes that the Inno stream omits.
    pos = installer.index(b"zlb\x1a") + 4
    header = installer[pos : pos + 5] + b"\xff" * 8
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE, memlimit=32 << 20)
    stream = decoder.decompress(header + installer[pos + 5 :], max_length=8 << 20)
    if not decoder.eof:
        raise ReplayError("Повреждён поток Inno Setup.")
    return stream


def unpack_zip(pack: Pack, data: bytes, dest: Path) -> None:
    """The caller verifies the complete ZIP first. Never trust ZIP paths on disk."""
    layout = json.loads((CATALOG / "layouts.json").read_text(encoding="utf-8"))[pack.id]

    def write(name: str, content: bytes):
        if hashlib.sha256(content).hexdigest() != pack.files[name]:
            raise ReplayError(f"Не совпала SHA-256 для {pack.id}/{name}.")
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if pack.format == "installshield":
            for member, entries in layout.items():
                cabinet = archive.read(member)
                for name, (start, end) in entries.items():
                    write(name, inflate_blocks(cabinet[start:end]))
            return

        # The eSpeak resources for Captain are separate ZIP members with
        # DOS-encoded paths. Match them by hash rather than guessing a code page.
        extras = {digest: name for name, digest in pack.files.items() if name not in layout["setup"]}
        for member in archive.infolist():
            if member.is_dir():
                continue
            content = archive.read(member)
            if member.filename.lower().endswith(".exe"):
                stream = inno_stream(content)
                for name, (start, end) in layout["setup"].items():
                    payload = stream[start:end]
                    write(name, restore_addresses(payload) if name.endswith(".dll") else payload)
            elif name := extras.get(hashlib.sha256(content).hexdigest()):
                write(name, content)
