import hashlib
import io
from http.client import IncompleteRead
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest

from app.voices import packages
from app.voices.catalog import PACKS, Pack, ReplayError

MIRROR = "https://github.com/omkality/sapi4-replay/releases/download/voices-v1.0.0"


@pytest.fixture
def pack():
    return Pack(
        "sample",
        4,
        hashlib.sha256(b"data").hexdigest(),
        ["https://first.example/test.zip", "https://second.example/alternate.zip"],
        {},
    )


@pytest.fixture
def download(monkeypatch, voice_home):
    opener = Mock()
    monkeypatch.setattr(packages.urllib.request, "urlopen", opener)
    return opener


def urls(opener):
    return [call.args[0] for call in opener.call_args_list]


def test_all_mirrors_use_the_exact_asset_names():
    assert len({p.filename.casefold() for p in PACKS.values()}) == 18
    for p in PACKS.values():
        assert p.filename == p.urls[0].rsplit("/", 1)[-1]
        assert p.mirror_url == f"{MIRROR}/{p.filename}"
    assert PACKS["viavoice66"].mirror_url.endswith("/IBM-ViaVoice_TTS-SAPI4.zip")


def test_first_valid_origin_wins(pack, download):
    download.side_effect = [io.BytesIO(b"data")]
    assert packages._download(pack) == b"data"
    assert urls(download) == pack.urls[:1]


def test_second_origin_precedes_github(pack, download):
    download.side_effect = [TimeoutError(), io.BytesIO(b"data")]
    assert packages._download(pack) == b"data"
    assert urls(download) == pack.urls


@pytest.mark.parametrize(
    "failure",
    [
        TimeoutError(),
        IncompleteRead(b"cut"),
        HTTPError("https://first.example", 503, "Down", {}, None),
        b"",
        b"fake",
        b"data!",
    ],
)
def test_mirror_after_unavailable_or_corrupt_origins(pack, download, failure, voice_home):
    first = io.BytesIO(failure) if isinstance(failure, bytes) else failure
    download.side_effect = [first, OSError("offline"), io.BytesIO(b"data")]
    assert packages._read_original(pack, None) == b"data"
    assert (voice_home / "downloads/test.zip").read_bytes() == b"data"
    assert packages._read_original(pack, None) == b"data"
    assert urls(download) == [*pack.urls, f"{MIRROR}/test.zip"]


def test_reject_mirror_payload_without_polluting_cache(pack, download, voice_home):
    download.side_effect = [TimeoutError(), OSError("down"), io.BytesIO(b"fake")]
    with pytest.raises(ReplayError) as error:
        packages._read_original(pack, None)
    assert f"{MIRROR}/test.zip" in str(error.value)
    assert "SHA-256" in str(error.value)
    assert not (voice_home / "downloads/test.zip").exists()


def test_explicit_import_never_uses_mirror(pack, download, voice_home):
    with pytest.raises(ReplayError, match="test.zip"):
        packages._read_original(pack, voice_home)
    download.assert_not_called()
