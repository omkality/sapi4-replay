import pytest

from app.voices import packages


@pytest.fixture
def voice_home(monkeypatch, tmp_path):
    """Use a fresh voice directory, never a developer's real archive cache."""
    monkeypatch.setattr(packages, "HOME", tmp_path)
    return tmp_path
