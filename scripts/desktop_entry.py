"""PyInstaller entry point. Desktop builds never start Granian or the HTTP client."""

import argparse
import os
import sys
import tkinter as tk
from pathlib import Path

import certifi

# PyInstaller does not automatically ship a system CA bundle.
os.environ.setdefault("SSL_CERT_FILE", certifi.where())
os.environ.pop("REPLAY_EXTENDED", None)


def check(output: Path, source: Path | None, ui_only: bool):
    from app import fetch, synthesize
    from app.desktop.runtime import install_wine
    from app.desktop.window import App

    root = tk.Tk()
    root.withdraw()
    window = App(root)
    try:
        root.update()
        if window.voice.id != "boris" or (window.speed.get(), window.pitch.get()) != ("128", "77"):
            raise RuntimeError("The initial Boris preset is missing")
        if ui_only:
            output.write_text("ok", encoding="utf-8")
            return
        fetch("boris", source=source)
        install_wine()
        data = synthesize(
            window.words(), voice=window.voice.id, speed=int(window.speed.get()), pitch=int(window.pitch.get())
        )
        window.player.set_audio(data)
        root.update()
        if not window.player.peaks:
            raise RuntimeError("Missing PCM preview")
        output.write_bytes(data)
    finally:
        window.close()


def main():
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
