"""PyInstaller entry point. Desktop builds never start Granian or the HTTP client."""

import argparse
import io
import os
import sys
import wave
from pathlib import Path

import certifi


def select_voice(window, key, example):
    # A withdrawn Aqua window can defer <<TreeviewSelect>> past update().
    # Run the same bound handler synchronously and check the resulting editor.
    window.tree.selection_set(key)
    window._changed_voice(None)
    window.root.update()
    if window.tree.selection() != (key,) or window.voice.id != key:
        raise RuntimeError(f"Expected {key}, tree={window.tree.selection()}, editor={window.voice.id}")
    if window.words() != example:
        raise RuntimeError(f"Example did not update for {key}: {window.words()!r}")


def check(output: Path, source: Path | None, ui_only: bool):
    import tkinter as tk

    from app import VOICES, __version__, fetch, synthesize
    from app.desktop.runtime import install_wine
    from app.desktop.window import App

    if __version__ != os.environ.get("REPLAY_EXPECTED_VERSION", __version__):
        raise RuntimeError(f"Unexpected desktop version {__version__}")
    root = tk.Tk()
    root.withdraw()
    window = App(root)
    try:
        root.update()
        if window.voice.id != "boris" or (window.speed.get(), window.pitch.get()) != ("128", "77"):
            raise RuntimeError("The initial Boris preset is missing")
        if len(VOICES) != 152 or set(window.tree.get_children()) != VOICES.keys():
            raise RuntimeError("Incomplete desktop catalog")
        for key in ("svetlana", "ibm-us-reed", "boris"):
            select_voice(window, key, VOICES[key].pack.example)
        if ui_only:
            output.write_text("ok", encoding="utf-8")
            return
        fetch("all", source=source)
        install_wine()
        window._refresh()
        for key in window.tree.get_children():
            try:
                select_voice(window, key, VOICES[key].pack.example)
                data = synthesize(
                    window.words(), voice=key, speed=int(window.speed.get()), pitch=int(window.pitch.get())
                )
                with wave.open(io.BytesIO(data)) as wav:
                    frames = wav.readframes(wav.getnframes())
                    if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or len(set(frames)) < 11:
                        raise RuntimeError("Expected audible 16-bit mono PCM")
                window.player.set_audio(data)
                if not window.player.peaks:
                    raise RuntimeError("Missing PCM preview")
                if key == "boris":
                    output.write_bytes(data)
            except Exception as exc:
                raise RuntimeError(f"Desktop verification failed for {key}") from exc
    finally:
        window.close()


def main():
    # PyInstaller does not automatically ship a system CA bundle.
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    if "--smoke-test" in sys.argv:
        import traceback

        parser = argparse.ArgumentParser()
        parser.add_argument("--smoke-test", type=Path, required=True)
        parser.add_argument("--from", type=Path, dest="source")
        parser.add_argument("--ui-only", action="store_true")
        args = parser.parse_args()
        try:
            check(args.smoke_test, args.source, args.ui_only)
        except Exception:
            args.smoke_test.with_suffix(".log").write_text(traceback.format_exc(), encoding="utf-8")
            raise SystemExit(1) from None
        return
    from app.desktop.window import main as launch

    launch()


if __name__ == "__main__":
    main()
