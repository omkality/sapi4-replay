"""Public JSON and PCM endpoints."""

from dataclasses import dataclass

import msgspec
from litestar import Request, Response, get, post
from litestar.di import NamedDependency
from litestar.exceptions import HTTPException
from litestar.params import JSONBody
from litestar.response import Redirect

from app.api.client import Worker, WorkerUnavailable
from app.voices.catalog import VOICES


class Synthesis(msgspec.Struct, forbid_unknown_fields=True):
    text: str
    voice: str = "boris"
    speed: int | None = None
    pitch: int | None = None


@dataclass(frozen=True)
class VoiceInfo:
    id: str
    name: str
    engine: str
    locale: str
    language: str
    example: str
    speed: tuple[int, int, int]
    pitch: tuple[int, int, int]


@get("/", include_in_schema=False)
async def index() -> Redirect:
    return Redirect(path="/docs")


@get("/healthz")
async def health(worker: NamedDependency[Worker]) -> dict[str, str | int]:
    """Check that the synthesizer is ready and both catalogs agree."""
    count = len(VOICES)
    if not await worker.ready(count):
        raise WorkerUnavailable
    return {"status": "ok", "modes": count}


@get("/api/voices")
async def voices() -> list[VoiceInfo]:
    """List SAPI modes. Speed and pitch use minimum, default, maximum."""
    return [
        VoiceInfo(v.id, v.name, v.pack.engine, v.pack.locale, v.pack.language, v.pack.example, v.speed, v.pitch)
        for v in VOICES.values()
    ]


@post("/api/synthesize", status_code=200, media_type="audio/wav")
async def render(request: Request, data: JSONBody[Synthesis], worker: NamedDependency[Worker]) -> Response[bytes]:
    """Render plain text as a mono PCM WAV with the selected SAPI 4 mode."""
    if request.content_type[0] != "application/json":
        raise HTTPException(status_code=415, detail="Expected application/json")
    origin = request.headers.get("origin")
    if origin and origin != f"{request.url.scheme}://{request.headers.get('host')}":
        raise HTTPException(status_code=403, detail="Cross-origin request rejected")
    audio = await worker.request(msgspec.structs.asdict(data))
    return Response(content=audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})


def route_handlers():
    return [index, health, voices, render]
