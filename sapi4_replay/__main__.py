"""Command-line entry point for SAPI4 Replay."""

import argparse
import subprocess
import sys
from pathlib import Path

from .catalog import PACKS, VOICES, ReplayError
from .engine import build_host, modes, synthesize
from .packages import fetch, present


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        prog="python -m sapi4_replay", description="Старые голоса SAPI 4 для Docker и Windows"
    )
    commands = root.add_subparsers(dest="cmd")
    commands.add_parser("gui", help="открыть окно программы")
    voices = commands.add_parser("voices", help="показать каталог")
    voices.add_argument("--local", action="store_true", help="только загруженные пакеты")
    setup = commands.add_parser("fetch", help="подготовить пакеты")
    setup.add_argument("target", help="ID голоса, имя пакета или all")
    setup.add_argument("--from", type=Path, dest="source", metavar="DIR", help="искать EXE и ZIP только в этой папке")
    commands.add_parser("check", help="собрать x86 и сверить режимы загруженных движков с каталогом")
    render = commands.add_parser("say", help="озвучить текст, по умолчанию голосом Boris")
    text = render.add_mutually_exclusive_group()
    text.add_argument("text", nargs="?", help="фраза или стандартный ввод, если фраза пропущена")
    text.add_argument("-i", "--input", type=Path, help="текстовый файл UTF-8")
    render.add_argument("-v", "--voice", default="boris", help="ID из списка voices")
    render.add_argument("--speed", type=int, help="скорость SAPI")
    render.add_argument("--pitch", type=int, help="высота SAPI")
    render.add_argument("-o", "--output", type=Path, help="сохранить WAV вместо прослушивания")
    return root


def run(args: argparse.Namespace) -> None:
    if args.cmd in (None, "gui"):
        if sys.platform != "win32":
            raise ReplayError("В Docker открой веб-интерфейс в браузере.")
        from .gui import main

        main()
    elif args.cmd == "voices":
        for v in VOICES.values():
            ready = present(v.pack) and present(PACKS["spchapi"])
            if ready or not args.local:
                print(f"{'+' if ready else ' '} {v.id:18} {v.pack.locale}   {v.pack.engine:14} {v.name}")
    elif args.cmd == "fetch":
        fetch(args.target, source=args.source, progress=lambda key: print(key, flush=True))
        print("Готово.")
    elif args.cmd == "check":
        print(f"x86   {build_host().name if sys.platform == 'win32' else 'Wine'}")
        count = 0
        for pack in PACKS.values():
            if pack.voices and present(pack):
                actual = modes(pack)
                if set(actual) != {v["mode"] for v in pack.voices.values()}:
                    raise ReplayError(f"Набор режимов {pack.id} отличается от каталога.")
                print(f"{pack.id:12} {len(actual):2}  {pack.engine}  {pack.locale}")
                count += len(actual)
        print(f"Проверено режимов SAPI 4 по GUID  {count}/{len(VOICES)}")
    elif args.cmd == "say":
        if not args.output and sys.platform != "win32":
            raise ReplayError("В Docker укажи путь для WAV через -o или открой веб-интерфейс.")
        if args.output and args.output.suffix.lower() != ".wav":
            raise ReplayError("Для вывода укажи имя файла с расширением .wav.")
        text = args.text
        if args.input:
            text = args.input.read_text(encoding="utf-8-sig")
        elif text is None:
            text = sys.stdin.read() if sys.stdin.isatty() else sys.stdin.buffer.read().decode("utf-8-sig")
        audio = synthesize(text, voice=args.voice, speed=args.speed, pitch=args.pitch)
        if args.output:
            args.output.write_bytes(audio)
            print(args.output.resolve())
        else:
            import winsound

            winsound.PlaySound(audio, winsound.SND_MEMORY | winsound.SND_NODEFAULT)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and not stream.isatty() and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        run(parser().parse_args())
        return 0
    except (ReplayError, OSError, UnicodeError, subprocess.SubprocessError, RuntimeError) as exc:
        print(f"Replay · {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
