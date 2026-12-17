"""Create and smoke-test a native GUI ZIP on the current operating system."""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "SAPI4Replay"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
REFERENCE = "04ae72daf2cf5ba1d8d70583d42a95cd5d1986f7e7d9ab7993e63275ee16ff0e"
OS = {"win32": "windows", "linux": "linux", "darwin": "macos"}[sys.platform]
ARCH = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}[platform.machine().lower()]


def version_from_tag(tag: str) -> str:
    number = r"(?:0|[1-9][0-9]*)"
    if not re.fullmatch(rf"desktop-v{number}\.{number}\.{number}(?:-[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*)?", tag):
        raise ValueError(f"Expected desktop-vX.Y.Z or desktop-vX.Y.Z-rc.1, got {tag!r}")
    return tag.removeprefix("desktop-v")


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build_host(work):
    host = work / "Replay.exe"
    native = ROOT / "app/resources/native"
    if OS == "windows":
        csc = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework/v4.0.30319/csc.exe"
        for binary in (host, work / "Replay.ru.exe"):
            manifest = native / "Chatterbox.manifest"
            run(
                csc,
                "/nologo",
                "/codepage:65001",
                "/optimize+",
                "/platform:x86",
                "/target:exe",
                "/r:System.Windows.Forms.dll",
                "/r:System.Web.Extensions.dll",
                f"/out:{binary}",
                *([f"/win32manifest:{manifest}"] if binary != host else []),
                native / "Host.cs",
                native / "Sapi4.cs",
            )
    elif compiler := shutil.which("i686-w64-mingw32-g++-posix") or shutil.which("i686-w64-mingw32-g++"):
        run(
            compiler,
            "-std=c++17",
            "-Os",
            "-static",
            "-s",
            "-municode",
            "-o",
            host,
            native / "WineHost.cpp",
            "-lole32",
            "-luuid",
            "-ladvapi32",
        )
    else:
        run(
            "docker",
            "build",
            "--target",
            "host",
            "--output",
            f"type=local,dest={work}",
            "-f",
            "docker/worker.Dockerfile",
            ".",
            cwd=ROOT,
        )
    if not host.is_file():
        raise RuntimeError("Missing x86 helper")
    return host


def freeze(work, wine_host, desktop_version):
    host = build_host(work) if wine_host is None else wine_host.resolve()
    binary = host.read_bytes()
    offset = int.from_bytes(binary[60:64], "little")
    if host.name != "Replay.exe" or binary[offset : offset + 6] != b"PE\0\0\x4c\x01":
        raise ValueError("Expected the x86 Replay.exe built from this checkout")
    version_file = work / "desktop-version.txt"
    version_file.write_text(desktop_version, encoding="ascii")
    # Keep optional API and development tools out of the frozen application.
    run(
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--noupx",
        "--name",
        NAME,
        "--specpath",
        work,
        "--workpath",
        work / "build",
        "--distpath",
        work / "dist",
        "--paths",
        ROOT,
        "--exclude-module",
        "app.api",
        "--exclude-module",
        "app.worker",
        "--exclude-module",
        "litestar",
        "--exclude-module",
        "granian",
        "--add-data",
        f"{version_file}:app",
        "--add-data",
        f"{ROOT / 'app/resources/catalog'}:app/resources/catalog",
        "--add-data",
        f"{host}:app/resources/native",
        *(["--add-data", f"{work / 'Replay.ru.exe'}:app/resources/native"] if OS == "windows" else []),
        "--copy-metadata",
        "certifi",
        ROOT / "scripts/desktop_entry.py",
        cwd=ROOT,
    )
    return work / "dist" / (NAME + ".app" if OS == "macos" else NAME)


def archive(app, path):
    if OS == "macos":
        run("ditto", "-c", "-k", "--keepParent", app, path)
    else:
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as target:
            for file in sorted(app.rglob("*")):
                if file.is_file():
                    target.write(file, file.relative_to(app.parent).as_posix())
    with zipfile.ZipFile(path) as result:
        if result.testzip():
            raise RuntimeError("Corrupt release archive")


def stop_test_wine(work):
    """Close the disposable prefix before its directory or virtual display disappears."""
    data = work / "voices"
    prefix = data / "prefix"
    if OS == "windows" or not prefix.is_dir():
        return
    servers = [
        data / "wine/bin/wineserver",
        data / "wine/Contents/Resources/wine/bin/wineserver",
        Path("/Applications/Wine Stable.app/Contents/Resources/wine/bin/wineserver"),
    ]
    server = next((p for p in servers if p.is_file()), None) or shutil.which("wineserver")
    if server:
        # Never inherit WINEPREFIX from the environment running the build.
        env = {**os.environ, "WINEPREFIX": str(prefix.resolve())}
        subprocess.run([server, "-k"], env=env, timeout=15, check=False)
        subprocess.run([server, "-w"], env=env, timeout=15, check=False)


def smoke(path, work, source, ui_only, desktop_version):
    unpacked = work / "check"
    unpacked.mkdir()
    if OS == "macos":
        run("ditto", "-x", "-k", path, unpacked)
        program = unpacked / (NAME + ".app") / "Contents/MacOS" / NAME
    elif OS == "windows":
        with zipfile.ZipFile(path) as package:
            package.extractall(unpacked)
        program = unpacked / NAME / (NAME + ".exe")
    else:
        run("unzip", "-q", path, "-d", unpacked)
        program = unpacked / NAME / NAME
    env = {k: v for k, v in os.environ.items() if not k.startswith(("REPLAY_", "PYTHON", "SAPI4_"))}
    env["SAPI4_REPLAY_HOME"] = str(work / "voices")
    env["REPLAY_EXPECTED_VERSION"] = desktop_version
    output = work / "reference.wav"
    command = [program, "--smoke-test", output]
    if source:
        command.extend(["--from", source])
    if ui_only:
        command.append("--ui-only")
    try:
        run(*command, env=env, cwd=unpacked, timeout=1080)
    except subprocess.CalledProcessError:
        if output.with_suffix(".log").exists():
            print(output.with_suffix(".log").read_text(encoding="utf-8"), file=sys.stderr)
        raise
    finally:
        stop_test_wine(work)
    if ui_only:
        if output.read_bytes() != b"ok":
            raise RuntimeError("GUI smoke test failed")
    elif sha(output) != REFERENCE:
        raise RuntimeError(f"Boris did not match the reference WAV: {sha(output)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/desktop")
    parser.add_argument("--wine-host", type=Path, help="Reuse Replay.exe from the Docker host stage of this revision")
    parser.add_argument("--from", type=Path, dest="source", help="Directory with all 18 original EXE and ZIP archives")
    parser.add_argument(
        "--ui-only", action="store_true", help="Only test Tk. Such artifacts must not be published as verified."
    )
    args = parser.parse_args()
    if OS == "windows" and args.wine_host is not None:
        parser.error("Windows uses the native .NET host.")
    if OS == "linux" and ARCH != "x64":
        parser.error("Linux desktop builds currently require x86-64.")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    suffix = "-ui-only" if args.ui_only else ""
    tag = os.environ.get("REPLAY_DESKTOP_TAG")
    desktop_version = version_from_tag(tag) if tag else VERSION
    stem = f"{NAME}-{desktop_version}-{OS}-{ARCH}{suffix}"
    with tempfile.TemporaryDirectory(prefix="replay-build-") as directory:
        work = Path(directory)
        package = work / f"{stem}.zip"
        archive(freeze(work, args.wine_host, desktop_version), package)
        smoke(package, work, args.source.resolve() if args.source else None, args.ui_only, desktop_version)
        digest = sha(package)
        meta = dict(
            version=desktop_version,
            revision=commit,
            platform=f"{OS}-{ARCH}",
            file=package.name,
            bytes=package.stat().st_size,
            sha256=digest,
            python=platform.python_version(),
            pyinstaller=version("pyinstaller"),
            smoke="gui" if args.ui_only else "gui+all",
            modes_tested=0 if args.ui_only else 152,
            reference_sha256=None if args.ui_only else REFERENCE,
        )
        shutil.copyfile(package, out / package.name)
        (out / f"{stem}.zip.sha256").write_text(f"{digest}  {package.name}\n", encoding="ascii", newline="\n")
        (out / f"{stem}.release.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(meta))


if __name__ == "__main__":
    main()
