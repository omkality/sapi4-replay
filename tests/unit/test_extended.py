import hashlib
from pathlib import PurePosixPath
from uuid import UUID

import pytest

from app.voices import catalog, packages


@pytest.fixture(scope="module")
def all_packs():
    return catalog.load_packs(extended=True)


def test_container_manifest(all_packs):
    modes, identifiers = set(), set()
    for pack in all_packs.values():
        assert pack.format in {"cab", "installshield", "inno"}
        assert pack.urls and all(url.startswith("https://") for url in pack.urls)
        assert set(pack.initializers) <= pack.files.keys()
        if pack.profile:
            assert pack.profile.isalnum() and any(name.startswith("profile/") for name in pack.files)
        for name, digest in pack.files.items():
            path = PurePosixPath(name)
            assert not path.is_absolute() and ".." not in path.parts and "\\" not in name
            assert len(bytes.fromhex(digest)) == 32
        for key, mode in pack.voices.items():
            assert pack.library in pack.files
            assert key not in identifiers and UUID(mode["mode"]) not in modes
            identifiers.add(key)
            modes.add(UUID(mode["mode"]))
            assert catalog.localized(pack, mode).example
            for prop in ("speed", "pitch"):
                low, default, high = mode[prop]
                assert 0 <= low <= default <= high
    assert len(identifiers) == 152
    assert {"boris", "ibm-us-reed", "lh-michelle", "captain", "john"} <= identifiers


def test_nested_engine_data(voice_home):
    pack = catalog.Pack("test", 0, "", [], {"data/a.dic": hashlib.sha256(b"ok").hexdigest()})
    target = packages.folder(pack) / "data"
    target.mkdir(parents=True)
    (target / "a.dic").write_bytes(b"ok")
    packages.verify(pack)
    (target / "extra.dll").touch()
    with pytest.raises(catalog.ReplayError, match="Посторонние"):
        packages.verify(pack)
