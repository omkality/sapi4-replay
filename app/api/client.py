"""Async adapter to the private SAPI worker."""

import asyncio
from contextlib import closing
from pathlib import Path
from typing import Protocol, runtime_checkable

from app.speech.synthesis import synthesize
from app.voices.catalog import ReplayError, required
from app.voices.packages import present
from app.worker.protocol import BUSY, HEADER, INVALID, MAX_REPLY, OK, SOCKET, encode_request


class WorkerUnavailable(Exception):
    pass


class QueueFull(Exception):
    pass


@runtime_checkable
class Worker(Protocol):
    async def ready(self, modes: int) -> bool: ...

    async def request(self, data: dict) -> bytes: ...


class LocalWorker:
    """Granian started directly on a workstation uses the same native host as the CLI."""

    async def ready(self, modes: int) -> bool:
        return all(present(pack) for pack in required("boris"))

    async def request(self, data: dict) -> bytes:
        return await asyncio.to_thread(synthesize, **data)


class SocketWorker:
    def __init__(self, path: Path = SOCKET):
        self.path = path

    async def request(self, data: dict, timeout: float = 360) -> bytes:
        if not hasattr(asyncio, "open_unix_connection"):
            raise WorkerUnavailable
        try:
            async with asyncio.timeout(timeout):
                reader, writer = await asyncio.open_unix_connection(str(self.path))
                with closing(writer):
                    writer.write(encode_request(data))
                    await writer.drain()
                    status, size = HEADER.unpack(await reader.readexactly(HEADER.size))
                    if not 0 < size <= MAX_REPLY:
                        raise WorkerUnavailable
                    payload = await reader.readexactly(size)
        except (OSError, asyncio.IncompleteReadError) as exc:
            raise WorkerUnavailable from exc
        if status == BUSY:
            raise QueueFull
        if status == INVALID:
            raise ReplayError(payload.decode(errors="replace"))
        if status != OK:
            raise WorkerUnavailable
        return payload

    async def ready(self, modes: int) -> bool:
        return await self.request({"op": "health"}, timeout=3) == str(modes).encode()
