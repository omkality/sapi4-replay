"""Catalog and HTTP tests. The opt-in suite uses a running Compose service."""

import hashlib
import io
import json
import os
import urllib.request
import wave
from pathlib import PurePosixPath
from uuid import UUID

import pytest

from sapi4_replay import ReplayError, catalog, packages, server


def test_container_manifest(monkeypatch):
    monkeypatch.setenv("REPLAY_WINE", "1")
    packs = catalog._load()
    modes, identifiers = set(), set()
    for pack in packs.values():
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


def test_nested_engine_data(monkeypatch, tmp_path):
    monkeypatch.setattr(packages, "HOME", tmp_path)
    pack = catalog.Pack("test", 0, "", [], {"data/a.dic": hashlib.sha256(b"ok").hexdigest()})
    target = packages.folder(pack) / "data"
    target.mkdir(parents=True)
    (target / "a.dic").write_bytes(b"ok")
    packages.verify(pack)
    (target / "extra.dll").touch()
    with pytest.raises(ReplayError, match="Посторонние"):
        packages.verify(pack)


@pytest.mark.parametrize(
    "payload",
    [[], None, {}, {"text": 1}, {"text": "a", "voice": []}, {"text": "a", "path": "x"}, {"text": "a", "speed": True}],
)
def test_invalid_api_requests(payload):
    with pytest.raises(ReplayError):
        server.render(payload)


def test_api_defaults_and_examples(monkeypatch):
    monkeypatch.setattr(server, "synthesize", lambda **kwargs: kwargs)
    assert server.render({"text": "Привет"}) == {"text": "Привет"}
    assert {v["id"] for v in server.voices()} == catalog.VOICES.keys()


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("REPLAY_HTTP_TEST") != "1", reason="requires running Docker Compose service")
def test_http_all_modes():
    service = "http://127.0.0.1:" + os.getenv("REPLAY_PORT", "8764")
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def speak(**params):
        request = urllib.request.Request(
            service + "/api/synthesize", json.dumps(params).encode(), {"Content-Type": "application/json"}
        )
        with client.open(request, timeout=60) as response:
            assert response.headers.get_content_type() == "audio/wav"
            return response.read()

    with client.open(service + "/api/voices", timeout=10) as response:
        voices = json.load(response)
    assert len(voices) == len({v["id"] for v in voices}) == 152
    for v in voices:
        data = speak(voice=v["id"], text=v["example"], speed=v["speed"][1], pitch=v["pitch"][1])
        with wave.open(io.BytesIO(data)) as wav:
            assert wav.getsampwidth() == 2 and wav.getnchannels() == 1, v["id"]
            frames = wav.readframes(wav.getnframes())
            assert wav.getnframes() > wav.getframerate() / 2 and len(set(frames)) > 10, v["id"]
            assert len(frames) == wav.getnframes() * 2
    data = speak(text="Тестирование. Выберите дверь. Сделайте выбор сейчас.", speed=128, pitch=77)
    assert hashlib.sha256(data).hexdigest() == "04ae72daf2cf5ba1d8d70583d42a95cd5d1986f7e7d9ab7993e63275ee16ff0e"
