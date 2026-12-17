import hashlib
import struct

import pytest

from app import ReplayError, fetch
from app.voices import packages
from app.voices.catalog import Pack


def test_cabinet_rejects_modified_installer():
    cab = b"MSCF" + bytes(4) + struct.pack("<I", 36) + bytes(24)
    raw = b"MZ" + cab + b"trailer"
    pack = Pack("test", len(raw), hashlib.sha256(raw).hexdigest(), [], {})
    assert packages.cabinet(raw, pack) == cab
    with pytest.raises(ReplayError, match="SHA-256"):
        packages.cabinet(raw[:-1] + b"!", pack)


def test_corrupt_library_or_unlisted_file_is_rejected(voice_home):
    pack = Pack("test", 0, "", [], {"voice.dll": hashlib.sha256(b"ok").hexdigest()})
    base = packages.folder(pack)
    base.mkdir(parents=True)
    lib = base / "voice.dll"
    lib.write_bytes(b"bad")
    with pytest.raises(ReplayError, match="SHA-256"):
        packages.verify(pack)
    lib.write_bytes(b"ok")
    packages.verify(pack)
    (base / "extra.dll").touch()
    with pytest.raises(ReplayError, match="Посторонние"):
        packages.verify(pack)


def test_local_source_never_downloads(monkeypatch, voice_home):
    monkeypatch.setattr(packages, "_download", lambda p: pytest.fail("unexpected network access"))
    with pytest.raises(ReplayError, match="spchapi.exe"):
        fetch("boris", source=voice_home)
