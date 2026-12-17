import json
import zipfile
from unittest.mock import Mock

import pytest

from scripts import release_desktop as release
from scripts.build_desktop import REFERENCE, sha, version_from_tag

TAG = "desktop-v1.2.3"
REVISION = "ab" * 20


@pytest.fixture
def bundles(tmp_path):
    for platform in ("windows-x64", "linux-x64", "macos-arm64"):
        name = f"SAPI4Replay-1.2.3-{platform}"
        archive = tmp_path / f"{name}.zip"
        with zipfile.ZipFile(archive, "w") as package:
            package.writestr("SAPI4Replay", platform)
        digest = sha(archive)
        (tmp_path / f"{name}.zip.sha256").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
        manifest = {
            "version": "1.2.3",
            "revision": REVISION,
            "platform": platform,
            "file": archive.name,
            "bytes": archive.stat().st_size,
            "sha256": digest,
            "smoke": "gui+all",
            "modes_tested": 152,
            "reference_sha256": REFERENCE,
        }
        (tmp_path / f"{name}.release.json").write_text(json.dumps(manifest), encoding="utf-8")
    return tmp_path


@pytest.fixture
def github(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "omkality/sapi4-replay")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_REF", f"refs/tags/{TAG}")
    monkeypatch.setenv("GITHUB_SHA", REVISION)
    cli = Mock()
    cli.check_output.return_value = REVISION + "\n"
    monkeypatch.setattr(release, "subprocess", cli)
    return cli


@pytest.mark.parametrize(
    "tag", ["voices-v1.0.0", "desktop-v", "desktop-v1.2", "desktop-v01.2.3", TAG + "/x", TAG + "\nprod=true"]
)
def test_invalid_tag_cannot_be_a_version(tag):
    with pytest.raises(ValueError):
        version_from_tag(tag)


def test_release_assets_match_the_tag_and_commit(bundles, github):
    files = release.verify_bundles(bundles, TAG, REVISION)
    assert len(files) == 9
    release.publish(TAG, files)
    args = github.run.call_args.args[0]
    assert args[:4] == ["gh", "release", "create", TAG]
    assert "--verify-tag" in args and "--latest" in args and "--prerelease" not in args
    assert args[-9:] == files
    notes = github.run.call_args.kwargs["input"]
    for archive in bundles.glob("*.zip"):
        assert f"releases/download/{TAG}/{archive.name}" in notes


@pytest.mark.parametrize(
    ("key", "invalid"),
    [
        ("revision", "old"),
        ("platform", "windows-x64"),
        ("version", "1.2.2"),
        ("smoke", "gui"),
        ("modes_tested", 151),
        ("reference_sha256", None),
    ],
)
def test_incomplete_or_unrelated_build_fails(bundles, key, invalid):
    manifest = next(bundles.glob("*linux*.release.json"))
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data[key] = invalid
    manifest.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match=key):
        release.verify_bundles(bundles, TAG, REVISION)


def test_missing_or_corrupt_assets_fail(bundles):
    archive = next(bundles.glob("*arm64.zip"))
    archive.write_bytes(b"broken")
    with pytest.raises(ValueError, match="checksum"):
        release.verify_bundles(bundles, TAG, REVISION)
    archive.unlink()
    with pytest.raises(FileNotFoundError):
        release.verify_bundles(bundles, TAG, REVISION)


def test_unexpected_files_are_not_published(bundles):
    (bundles / "extra.zip").touch()
    with pytest.raises(ValueError, match="Unexpected files"):
        release.verify_bundles(bundles, TAG, REVISION)


def test_prerelease_keeps_current_latest(monkeypatch, github):
    tag = TAG + "-rc.1"
    monkeypatch.setenv("GITHUB_REF", f"refs/tags/{tag}")
    assert version_from_tag(tag) == "1.2.3-rc.1"
    release.publish(tag, [])
    args = github.run.call_args.args[0]
    assert "--prerelease" in args and "--latest=false" in args


@pytest.mark.parametrize(("event", "ref"), [("workflow_dispatch", f"refs/tags/{TAG}"), ("push", "refs/heads/dev")])
def test_preview_and_branch_push_never_publish(monkeypatch, github, event, ref):
    monkeypatch.setenv("GITHUB_EVENT_NAME", event)
    monkeypatch.setenv("GITHUB_REF", ref)
    with pytest.raises(RuntimeError, match="matching tag"):
        release.publish(TAG, [])
    github.run.assert_not_called()


def test_moved_tag_does_not_publish(github):
    github.check_output.return_value = "updated"
    with pytest.raises(RuntimeError, match="moved"):
        release.publish(TAG, [])
    github.run.assert_not_called()
