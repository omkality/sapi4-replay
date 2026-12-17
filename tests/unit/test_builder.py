import sys
from unittest.mock import Mock

import pytest

from scripts import build_desktop


@pytest.fixture
def isolated_server(tmp_path, monkeypatch):
    server = tmp_path / "voices/wine/bin/wineserver"
    server.parent.mkdir(parents=True)
    server.touch()
    monkeypatch.setattr(build_desktop, "OS", "linux")
    monkeypatch.setenv("WINEPREFIX", str(tmp_path / "user-prefix"))
    run = Mock()
    monkeypatch.setattr(build_desktop.subprocess, "run", run)
    return run, server


def test_smoke_cleanup_is_scoped_to_disposable_prefix(isolated_server, tmp_path):
    run, server = isolated_server
    prefix = tmp_path / "voices/prefix"
    prefix.mkdir()
    build_desktop.stop_test_wine(tmp_path)
    assert [call.args[0] for call in run.call_args_list] == [[server, "-k"], [server, "-w"]]
    for call in run.call_args_list:
        assert call.kwargs["env"]["WINEPREFIX"] == str(prefix.resolve())


def test_no_wine_cleanup_for_ui_only(isolated_server, tmp_path):
    run, _ = isolated_server
    build_desktop.stop_test_wine(tmp_path)
    run.assert_not_called()


def test_hidden_tree_selection_without_deferred_tk_event(monkeypatch):
    # This unit test exercises the handler in a headless Python environment.
    monkeypatch.setitem(sys.modules, "tkinter", None)
    from scripts.desktop_entry import select_voice

    window = Mock()
    window.voice.id = "boris"
    window.tree.selection.return_value = ("svetlana",)
    window.words.return_value = "Пример"
    window._changed_voice.side_effect = lambda _: setattr(window.voice, "id", window.tree.selection()[0])
    select_voice(window, "svetlana", "Пример")
    window.tree.selection_set.assert_called_once_with("svetlana")
    window.words.return_value = "Old text"
    with pytest.raises(RuntimeError, match="Example did not update"):
        select_voice(window, "svetlana", "Пример")
