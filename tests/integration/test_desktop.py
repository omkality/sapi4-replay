"""Exercise the native GUI without playing audio or calling an HTTP service."""

import os
import sys
import time

import pytest

from app import VOICES
from app.voices import catalog, packages

pytestmark = pytest.mark.integration


@pytest.fixture
def desktop(voice_home):
    if sys.platform == "linux" and not os.getenv("DISPLAY"):
        pytest.skip("run with xvfb-run for the desktop test")
    import tkinter as tk

    from app.desktop.window import App

    root = tk.Tk()
    root.withdraw()
    ui = App(root)
    try:
        root.update()
        yield ui
    finally:
        ui.close()


def test_search_locales_and_variants(desktop):
    assert set(desktop.tree.get_children()) == VOICES.keys()
    desktop.search.set("ViaVoice")
    assert len(desktop.tree.get_children()) == 79
    desktop.search.set("Капитан")
    assert len(desktop.tree.get_children()) == 8
    desktop.tree.selection_set("captain-ua")
    desktop.root.update()
    assert desktop.words() == VOICES["captain-ua"].pack.example
    assert desktop.pitch.get() == "0"
    desktop.search.set("Alex")
    assert {"alex", "lh-alex"} <= set(desktop.tree.get_children())
    assert desktop.tree.item("alex", "values") != desktop.tree.item("lh-alex", "values")


def test_install_all_from_gui(desktop, monkeypatch):
    from app.desktop import window

    calls = []

    def install(target, *, progress):
        calls.append(target)
        for pack in catalog.required(target):
            progress(pack.id)
            for name in pack.files:
                path = packages.folder(pack) / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.touch()

    monkeypatch.setattr(window, "fetch", install)
    monkeypatch.setattr(window.messagebox, "askokcancel", lambda *a, **kw: True)
    monkeypatch.setattr(window.messagebox, "showerror", lambda *a, **kw: pytest.fail(str(a)))
    desktop.get_all.invoke()
    until = time.monotonic() + 8
    while desktop.busy and time.monotonic() < until:
        desktop.root.update()
        time.sleep(0.01)
    assert calls == ["all"]
    assert not desktop.busy
    assert desktop.ready == catalog.PACKS.keys()
    assert "152 / 152" in desktop.local.cget("text")
    assert str(desktop.get_all.cget("state")) == "disabled"
