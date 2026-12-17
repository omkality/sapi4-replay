"""Validate and publish a complete desktop release built from one Git revision."""

import argparse
import json
import os
import subprocess
import zipfile
from pathlib import Path

from scripts.build_desktop import NAME, REFERENCE, sha, version_from_tag

PLATFORMS = {"windows-x64": "Windows x64", "linux-x64": "Linux x64", "macos-arm64": "macOS · Apple Silicon"}
BUNDLES = Path("dist/desktop")


def verify_bundles(directory: Path, tag: str, revision: str) -> list[Path]:
    version = version_from_tag(tag)
    files = []
    for platform in PLATFORMS:
        stem = f"{NAME}-{version}-{platform}"
        archive = directory / f"{stem}.zip"
        checksum = directory / f"{stem}.zip.sha256"
        manifest = directory / f"{stem}.release.json"
        files.extend((archive, checksum, manifest))
        digest = sha(archive)
        if checksum.read_text(encoding="ascii").split() != [digest, archive.name]:
            raise ValueError(f"Invalid checksum for {archive.name}")
        metadata = json.loads(manifest.read_text(encoding="utf-8"))
        expected = {
            "version": version,
            "revision": revision,
            "platform": platform,
            "file": archive.name,
            "bytes": archive.stat().st_size,
            "sha256": digest,
            "smoke": "gui+all",
            "modes_tested": 152,
            "reference_sha256": REFERENCE,
        }
        for key, value in expected.items():
            if metadata.get(key) != value:
                raise ValueError(f"Invalid {key} in {manifest.name}")
        with zipfile.ZipFile(archive) as package:
            if not package.namelist() or package.testzip():
                raise ValueError(f"Invalid ZIP for {platform}")
    if set(directory.iterdir()) != set(files):
        raise ValueError("Unexpected files in the release directory")
    return files


def notes(repository: str, tag: str) -> str:
    version = version_from_tag(tag)
    root = f"https://github.com/{repository}"
    downloads = "\n".join(
        f"- [{title}]({root}/releases/download/{tag}/{NAME}-{version}-{platform}.zip)"
        for platform, title in PLATFORMS.items()
    )
    return f"""### Скачать SAPI4 Replay {version}

{downloads}

Распакуй ZIP целиком и запусти SAPI4Replay. Нажми **Загрузить пакет** для выбранного голоса или **Загрузить все** для полного каталога. Синтез работает локально без Python, Docker и запущенного API.

На Windows нужен .NET Framework 4.x. На Linux нужны графическая среда и libarchive. На Linux и macOS приложение предложит загрузить Wine, если подходящей установки нет. На Apple Silicon нужна Rosetta 2. Сборки Windows и macOS не подписаны, нотарификация Apple не проводилась.

### Проверка сборок

На каждой платформе протестированы все 152 режима и сверена контрольная запись Бориса. Рядом с ZIP лежат контрольная сумма SHA-256 и отчёт о сборке.

[Инструкция]({root}/blob/{tag}/README.md) · [Каталог голосов]({root}/blob/{tag}/docs/voices.md) · [Архивы голосов]({root}/releases/tag/voices-v1.0.0)
"""


def publish(tag: str, files: list[Path]) -> None:
    version = version_from_tag(tag)
    if os.environ.get("GITHUB_EVENT_NAME") != "push" or os.environ.get("GITHUB_REF") != f"refs/tags/{tag}":
        raise RuntimeError("Publication requires a matching tag push")
    repo = os.environ["GITHUB_REPOSITORY"]
    commit = subprocess.check_output(["gh", "api", f"repos/{repo}/commits/{tag}", "--jq", ".sha"], text=True).strip()
    if commit != os.environ["GITHUB_SHA"]:
        raise RuntimeError("The tag moved after the build started")
    # gh creates a draft and only publishes it once every attachment has uploaded.
    flags = ["--prerelease", "--latest=false"] if "-" in version else ["--latest"]
    subprocess.run(
        [
            "gh",
            "release",
            "create",
            tag,
            "--repo",
            repo,
            "--verify-tag",
            "--title",
            f"SAPI4 Replay {version}",
            "--notes-file",
            "-",
            *flags,
            *files,
        ],
        input=notes(repo, tag),
        text=True,
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("version", "verify", "publish"))
    parser.add_argument("tag")
    args = parser.parse_args()
    version = version_from_tag(args.tag)
    if args.action == "version":
        print(f"tag={args.tag}")
        print(f"prerelease={str('-' in version).lower()}")
        return
    files = verify_bundles(BUNDLES, args.tag, os.environ["GITHUB_SHA"])
    if args.action == "verify":
        print(notes(os.environ["GITHUB_REPOSITORY"], args.tag))
    else:
        publish(args.tag, files)


if __name__ == "__main__":
    main()
