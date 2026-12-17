from pathlib import Path
from uuid import UUID

import pytest

from app import VOICES, ReplayError, synthesize
from app.speech.registry import settings
from app.voices.catalog import PACKS, get_voice, required


def test_catalog_is_consistent():
    assert len(VOICES) == 152
    assert {"lh-michelle", "ibm-us-reed", "captain", "dictor", "john"} <= VOICES.keys()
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


def test_legacy_english_dll_names_fit_short_registry_buffers():
    pack = PACKS["lhttsenu"]
    libraries = [v for entries in settings(pack).values() for v in entries.values() if v.lower().endswith(".dll")]
    assert libraries and all(name in pack.files and len(name) < 64 for name in libraries)
