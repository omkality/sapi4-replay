"""Manifest of the original installers and SAPI 4 mode IDs."""

import json
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import NamedTuple, NotRequired, TypedDict

CATALOG = Path(__file__).resolve().parents[1] / "resources/catalog"
VOICE_MIRROR = "https://github.com/omkality/sapi4-replay/releases/download/voices-v1.0.0"


class ReplayError(Exception):
    """A problem the user can fix without a traceback."""


class Limits(NamedTuple):
    low: int
    default: int
    high: int


class Mode(TypedDict):
    name: str
    mode: str
    gender: NotRequired[str]
    speed: list[int]
    pitch: list[int]
    locale: NotRequired[str]
    example: NotRequired[str]


@dataclass(frozen=True)
class Pack:
    id: str
    size: int
    sha256: str
    urls: list[str]
    files: dict[str, str]
    alternate: dict[str, int] = field(default_factory=dict)
    requires: str = ""
    engine: str = ""
    language: str = ""
    locale: str = ""
    example: str = ""
    library: str = ""
    class_id: str = ""
    lh: dict[str, str] = field(default_factory=dict)
    voices: dict[str, Mode] = field(default_factory=dict)
    format: str = "cab"
    languages: dict[str, list[str]] = field(default_factory=dict)
    initializers: list[str] = field(default_factory=list)
    profile: str = ""
    registry: dict[str, dict[str, str]] = field(default_factory=dict)

    @property
    def hashes(self) -> dict[str, int]:
        return {self.sha256: self.size, **self.alternate}

    @property
    def filename(self) -> str:
        return self.urls[0].rsplit("/", 1)[-1]

    @property
    def mirror_url(self) -> str:
        return f"{VOICE_MIRROR}/{self.filename}"


@dataclass(frozen=True)
class Voice:
    id: str
    name: str
    mode: str
    pack: Pack
    speed: Limits
    pitch: Limits


def load_packs() -> dict[str, Pack]:
    data = json.loads((CATALOG / "catalog.json").read_text(encoding="utf-8"))
    data.update(json.loads((CATALOG / "extra.json").read_text(encoding="utf-8")))
    return {key: Pack(key, **item) for key, item in data.items()}


def localized(pack: Pack, item: Mode) -> Pack:
    if locale := item.get("locale"):
        language, example = pack.languages[locale]
        return replace(pack, locale=locale, language=language, example=item.get("example", example))
    return pack


PACKS = load_packs()
VOICES = {
    key: Voice(key, item["name"], item["mode"], localized(pack, item), Limits(*item["speed"]), Limits(*item["pitch"]))
    for pack in PACKS.values()
    for key, item in pack.voices.items()
}


def get_voice(name: str) -> Voice:
    try:
        return VOICES[name.lower()]
    except KeyError:
        raise ReplayError(f"Голос «{name}» не найден. Список идентификаторов доступен по команде voices.") from None


def required(target: str) -> list[Pack]:
    """Resolve a mode, package or the full collection in dependency order."""
    target = target.lower()
    if target == "all":
        return list(PACKS.values())
    pack = PACKS.get(target) or get_voice(target).pack
    keys = dict.fromkeys(["spchapi", pack.requires, pack.id])
    return [PACKS[key] for key in keys if key]
