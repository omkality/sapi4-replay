import hashlib
import os
import struct
from pathlib import Path
from uuid import UUID

import pytest

from sapi4_replay import VOICES, ReplayError, engine, fetch, packages, synthesize
from sapi4_replay.catalog import PACKS, Pack, get_voice, required
from sapi4_replay.engines import settings


def test_catalog_is_consistent():
    assert sum(len(p.voices) for p in PACKS.values()) == len({UUID(v.mode) for v in VOICES.values()}) == len(VOICES)
    for p in PACKS.values():
        assert all(url.startswith("https://") and url.endswith((".exe", ".zip")) for url in p.urls)
        assert all(
            not Path(path).is_absolute() and ".." not in Path(path).parts and path == path.lower() for path in p.files
        )
        assert all(len(bytes.fromhex(h)) == 32 for h in [*p.hashes, *p.files.values()])
        if p.voices:
            assert UUID(p.class_id)
            assert p.library in p.files
            assert p.example
        if p.lh:
            keys = settings(p)
            for item in p.voices.values():
                info = keys["CLSID\\{" + item["mode"].upper() + "}\\MiscInfo"]
                assert info["Name"].lower() in p.files
    for v in VOICES.values():
        for limits in (v.speed, v.pitch):
            assert 0 <= limits.low <= limits.default <= limits.high


def test_selection_and_dependencies():
    assert get_voice("BORIS").mode == "06377f81-d48e-11d1-b17b-0020afed142e"
    assert get_voice("peter-uk").mode != get_voice("peter-us").mode
    assert [p.id for p in required("boris")] == ["spchapi", "lhttsrur"]
    assert [p.id for p in required("freddy")] == ["spchapi", "msttsl", "msttsv"]
    assert PACKS["msttsv"].files["msttssyn.dll"] == PACKS["msttsl"].files["msttssyn.dll"]
    with pytest.raises(ReplayError):
        synthesize("не подменять", voice="unknown")


def test_separate_russian_dictionary():
    keys = settings(PACKS["lhttsrur"])
    assert keys[r"SOFTWARE\L&H\G2P\RUR_N\V3.00"]["Name"] == "RURG2P60.dll"
    assert keys[r"SOFTWARE\L&H\TTS\V6.0\Voice\RUS_R"]["Boris"].lower() == "{" + VOICES["boris"].mode + "}"


@pytest.mark.parametrize("text", ["", "\0\t\n ", "x" * (engine.MAX_TEXT + 1)])
def test_bad_text(text):
    with pytest.raises(ReplayError):
        engine.chunks(text)


def test_plain_text_and_chunking():
    assert engine.chunks("е\u0308ж\n\\Привет\\\0 мир") == ["ёж Привет мир"]
    parts = engine.chunks("abc " * 200)
    assert max(map(len, parts)) <= 220
    assert " ".join(parts) == ("abc " * 200).strip()


@pytest.mark.parametrize("options", [{"speed": 219}, {"pitch": 67}, {"voice": "svetlana", "pitch": 77}])
def test_limits_checked_before_engine(options):
    with pytest.raises(ReplayError, match="целым числом"):
        synthesize("Пример", **options)


def test_cabinet_rejects_modified_installer():
    cab = b"MSCF" + bytes(4) + struct.pack("<I", 36) + bytes(24)
    raw = b"MZ" + cab + b"trailer"
    pack = Pack("test", len(raw), hashlib.sha256(raw).hexdigest(), [], {})
    assert packages.cabinet(raw, pack) == cab
    with pytest.raises(ReplayError, match="SHA-256"):
        packages.cabinet(raw[:-1] + b"!", pack)


def test_corrupt_library_or_unlisted_file_is_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr(packages, "HOME", tmp_path)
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


@pytest.mark.skipif(os.name != "nt", reason="Windows only")
def test_local_source_never_downloads(monkeypatch, tmp_path):
    monkeypatch.setattr(packages, "HOME", tmp_path)
    monkeypatch.setattr(packages, "_download", lambda p: pytest.fail("unexpected network access"))
    with pytest.raises(ReplayError, match="spchapi.exe"):
        fetch("boris", source=tmp_path)


@pytest.mark.skipif(os.name != "nt", reason="Windows only")
def test_builds_x86_host(monkeypatch, tmp_path):
    monkeypatch.setattr(engine, "HOME", tmp_path)
    binary = engine.build_host().read_bytes()
    offset = struct.unpack_from("<I", binary, 60)[0]
    assert binary[offset : offset + 6] == b"PE\0\0\x4c\x01"
