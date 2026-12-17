"""Relay localhost HTTP to the network-isolated worker through a Unix socket."""

import asyncio
import socket
import sys
from contextlib import closing
from http.client import HTTPResponse

ENDPOINT = "/ipc/replay.sock"


def check():
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(3)
        conn.connect(ENDPOINT)
        conn.sendall(b"GET /healthz HTTP/1.0\r\n\r\n")
        with HTTPResponse(conn) as response:
            response.begin()
            if response.status != 200 or not response.read():
                raise SystemExit(1)


async def copy(source, target):
    while data := await source.read(65536):
        target.write(data)
        await target.drain()
    target.write_eof()


async def connection(reader, writer):
    with closing(writer):
        try:
            async with asyncio.timeout(360):
                response, request = await asyncio.open_unix_connection(ENDPOINT)
                with closing(request):
                    upstream = asyncio.create_task(copy(reader, request))
                    try:
                        await copy(response, writer)
                    finally:
                        upstream.cancel()
                        await asyncio.gather(upstream, return_exceptions=True)
        except (OSError, TimeoutError):
            return


async def serve():
    async with await asyncio.start_server(connection, "0.0.0.0", 8080) as server:
        await server.serve_forever()


if __name__ == "__main__":
    if "--check" in sys.argv:
        check()
    else:
        asyncio.run(serve())
