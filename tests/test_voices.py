"""Opt-in end-to-end checks. Never fetch any executables in CI."""

import hashlib
import io
import os
import wave
from concurrent.futures import ThreadPoolExecutor

import pytest

from sapi4_replay import VOICES, synthesize
from sapi4_replay.catalog import PACKS
from sapi4_replay.engine import modes

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.getenv("REPLAY_INTEGRATION") != "1", reason="requires local voice packages"),
]


@pytest.mark.parametrize("key", [p.id for p in PACKS.values() if p.voices])
def test_mode_ids(key):
    pack = PACKS[key]
    assert set(modes(pack)) == {v["mode"] for v in pack.voices.values()}


@pytest.mark.parametrize("key", VOICES)
def test_audible_pcm(key):
    voice = VOICES[key]
    data = synthesize(voice.pack.example, voice=key)
    with wave.open(io.BytesIO(data)) as wav:
        assert wav.getsampwidth() == 2 and wav.getnchannels() == 1
        assert wav.getframerate() in {8000, 11025, 22050}
        assert wav.getnframes() > wav.getframerate()
        frames = wav.readframes(wav.getnframes())
        assert len(frames) == wav.getnframes() * 2
        assert len(set(frames)) > 20


def test_boris_reference():
    data = synthesize("Тестирование. Выберите дверь. Сделайте выбор сейчас.", voice="boris", speed=128, pitch=77)
    assert hashlib.sha256(data).hexdigest() == "04ae72daf2cf5ba1d8d70583d42a95cd5d1986f7e7d9ab7993e63275ee16ff0e"


def test_multichunk_parallel():
    def render(key):
        text = VOICES[key].pack.example + " "
        return len(synthesize(text * 9, voice=key)) > len(synthesize(text, voice=key)) * 7

    with ThreadPoolExecutor(3) as pool:
        assert all(pool.map(render, ["boris", "mary", "julia"]))
