import hashlib
import io
import json
import lzma
import zlib
from zipfile import ZipFile

import pytest

from app.voices import archives, catalog, packages
from app.voices.catalog import Pack, ReplayError


@pytest.fixture
def archive_factory(tmp_path, monkeypatch):
    monkeypatch.setattr(archives, "CATALOG", tmp_path)

    def build(kind, members, layout, files):
        stream = io.BytesIO()
        with ZipFile(stream, "w") as archive:
            for name, content in members.items():
                archive.writestr(name, content)
        data = stream.getvalue()
        hashes = {name: hashlib.sha256(blob).hexdigest() for name, blob in files.items()}
        pack = Pack("test", len(data), hashlib.sha256(data).hexdigest(), [], hashes, format=kind)
        (tmp_path / "layouts.json").write_text(json.dumps({pack.id: layout}), encoding="utf-8")
        return pack, data

    return build


def block(content):
    compressor = zlib.compressobj(wbits=-15)
    data = compressor.compress(content) + compressor.flush()
    return len(data).to_bytes(2, "little") + data


def test_installshield_multiple_blocks(voice_home, archive_factory):
    cab = b"head" + block(b"first") + block(b"second")
    pack, data = archive_factory(
        "installshield", {"data.cab": cab}, {"data.cab": {"voice.syn": [4, len(cab)]}}, {"voice.syn": b"firstsecond"}
    )
    packages._extract(pack, data, voice_home)
    assert (packages.folder(pack) / "voice.syn").read_bytes() == b"firstsecond"


def test_inno_and_outer_members_by_hash(voice_home, archive_factory):
    solid = lzma.compress(b"\xe8\x0a\0\0\0text", format=lzma.FORMAT_ALONE)
    installer = b"zlb\x1a" + solid[:5] + solid[13:]
    pack, data = archive_factory(
        "inno",
        {"installer.exe": installer, "../untrusted": b"resource"},
        {"setup": {"engine.dll": [0, 5], "notes.txt": [5, 9]}},
        {"engine.dll": b"\xe8\x05\0\0\0", "notes.txt": b"text", "data/en": b"resource"},
    )
    packages._extract(pack, data, voice_home)
    assert (packages.folder(pack) / "data/en").read_bytes() == b"resource"
    assert not (voice_home / "untrusted").exists()


def test_incorrect_slice_cannot_install(voice_home, archive_factory):
    cab = block(b"wrong")
    pack, data = archive_factory(
        "installshield", {"a": cab}, {"a": {"engine.dll": [0, len(cab)]}}, {"engine.dll": b"expected"}
    )
    with pytest.raises(ReplayError, match="SHA-256"):
        packages._extract(pack, data, voice_home)
    assert not packages.folder(pack).exists()


def test_filter_does_not_span_inno_blocks():
    split = bytes(65535) + b"\xe8\x10\0\0\0"
    assert archives.restore_addresses(split) == split


def test_layouts_match_pinned_pack_names():
    layouts = json.loads((catalog.CATALOG / "layouts.json").read_text(encoding="utf-8"))
    assert set(layouts) == {p.id for p in catalog.PACKS.values() if p.format != "cab"}
    for key, layout in layouts.items():
        pack = catalog.PACKS[key]
        names = {name for member in layout.values() for name in member}
        assert names <= pack.files.keys()
        if pack.format == "installshield":
            assert names == pack.files.keys()
        for member in layout.values():
            assert all(0 <= start <= end for start, end in member.values())
