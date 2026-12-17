import os
import struct

import pytest

from app import ReplayError, synthesize
from app.speech import synthesis, windows
from app.speech.windows import build_host


@pytest.mark.parametrize("text", ["", "\0\t\n ", "x" * (synthesis.MAX_TEXT + 1)])
def test_bad_text(text):
    with pytest.raises(ReplayError):
        synthesis.chunks(text)


def test_plain_text_and_chunking():
    assert synthesis.chunks("е\u0308ж\n\\Привет\\\0 мир") == ["ёж Привет мир"]
    parts = synthesis.chunks("abc " * 200)
    assert max(map(len, parts)) <= 220
    assert " ".join(parts) == ("abc " * 200).strip()


@pytest.mark.parametrize("options", [{"speed": 219}, {"pitch": 67}, {"voice": "svetlana", "pitch": 77}])
def test_limits_checked_before_engine(options):
    with pytest.raises(ReplayError, match="целым числом"):
        synthesize("Пример", **options)


@pytest.mark.skipif(os.name != "nt", reason="Windows only")
@pytest.mark.parametrize("russian", [False, True])
def test_builds_x86_host(monkeypatch, tmp_path, russian):
    monkeypatch.setattr(windows, "HOME", tmp_path)
    binary = build_host(russian=russian).read_bytes()
    assert (b">ru-RU</activeCodePage>" in binary) is russian
    offset = struct.unpack_from("<I", binary, 60)[0]
    assert binary[offset : offset + 6] == b"PE\0\0\x4c\x01"
