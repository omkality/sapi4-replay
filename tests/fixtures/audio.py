import io
import wave

import pytest


@pytest.fixture(scope="session")
def boris_reference():
    return (
        dict(text="Тестирование. Выберите дверь. Сделайте выбор сейчас.", speed=128, pitch=77),
        "04ae72daf2cf5ba1d8d70583d42a95cd5d1986f7e7d9ab7993e63275ee16ff0e",
    )


@pytest.fixture(scope="session")
def assert_pcm():
    def validate(data):
        with wave.open(io.BytesIO(data)) as wav:
            assert wav.getsampwidth() == 2 and wav.getnchannels() == 1
            assert wav.getframerate() in {8000, 11025, 22050}
            assert wav.getnframes() > wav.getframerate() / 2
            frames = wav.readframes(wav.getnframes())
            assert len(frames) == wav.getnframes() * 2
            assert len(set(frames)) > 10

    return validate
