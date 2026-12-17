"""Opt-in end-to-end checks. Never fetch any executables in CI."""

import hashlib
from concurrent.futures import ThreadPoolExecutor

import pytest

from app import VOICES, synthesize
from app.speech.synthesis import modes
from app.voices.catalog import PACKS

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("key", [p.id for p in PACKS.values() if p.voices])
def test_mode_ids(key):
    pack = PACKS[key]
    assert set(modes(pack)) == {v["mode"] for v in pack.voices.values()}


@pytest.mark.parametrize("key", VOICES)
def test_audible_pcm(key, assert_pcm):
    assert_pcm(synthesize(VOICES[key].pack.example, voice=key))


def test_boris_reference(boris_reference):
    params, expected = boris_reference
    assert hashlib.sha256(synthesize(**params)).hexdigest() == expected


def test_multichunk_parallel():
    def render(key):
        text = VOICES[key].pack.example + " "
        return len(synthesize(text * 9, voice=key)) > len(synthesize(text, voice=key)) * 7

    with ThreadPoolExecutor(3) as pool:
        assert all(pool.map(render, ["boris", "mary", "julia"]))
