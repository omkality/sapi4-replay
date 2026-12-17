import subprocess
from unittest.mock import Mock

import pytest

from app.speech import wine
from app.voices.catalog import ReplayError


def test_legacy_audio_does_not_initialize_vulkan_on_intel_mac(monkeypatch):
    monkeypatch.setattr(wine.sys, "platform", "darwin")
    monkeypatch.setattr("platform.machine", lambda: "x86_64")
    monkeypatch.delenv("WINEDLLOVERRIDES", raising=False)
    assert "winevulkan" in wine.wine_env()["WINEDLLOVERRIDES"]
    monkeypatch.setenv("WINEDLLOVERRIDES", "user-config")
    assert wine.wine_env()["WINEDLLOVERRIDES"] == "user-config"


@pytest.fixture
def wine_boot(monkeypatch, tmp_path):
    process = Mock(return_value=subprocess.CompletedProcess([], 0))
    monkeypatch.setattr(wine.subprocess, "run", process)
    env = {"WINEPREFIX": str(tmp_path / "prefix")}
    return process, env


def test_cold_start_gets_separate_time_budget(wine_boot):
    process, env = wine_boot
    wine.prepare_prefix("wine", env)
    process.assert_called_once()
    assert process.call_args.args[0] == ["wine", "wineboot", "-u"]
    assert process.call_args.kwargs["timeout"] > 50


def test_existing_prefix_never_reinitialized(wine_boot, tmp_path):
    process, env = wine_boot
    kernel = tmp_path / "prefix/drive_c/windows/system32/kernel32.dll"
    kernel.parent.mkdir(parents=True)
    kernel.touch()
    wine.prepare_prefix("wine", env)
    process.assert_not_called()


def test_boot_timeout_is_distinct_from_synthesis(wine_boot):
    process, env = wine_boot
    process.side_effect = subprocess.TimeoutExpired("wineboot", 180)
    with pytest.raises(ReplayError, match="Wine"):
        wine.prepare_prefix("wine", env)
