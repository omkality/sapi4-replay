"""Network-isolated, single-engine Wine service. No public HTTP listener."""

import json
import socketserver
from threading import BoundedSemaphore

from app.speech.synthesis import synthesize
from app.voices.catalog import PACKS, VOICES, ReplayError
from app.voices.packages import verify
from app.worker.protocol import BUSY, FAILURE, HEADER, INVALID, MAX_REQUEST, OK, SOCKET

# The Wine adapter serializes native calls. Keep health probes responsive
# and cap the number of pending requests, even across Granian processes.
slots = BoundedSemaphore(4)


def dispatch(request: dict) -> tuple[int, bytes]:
    if request == {"op": "health"}:
        return OK, str(len(VOICES)).encode()
    if not isinstance(request, dict) or set(request) != {"voice", "text", "speed", "pitch"}:
        return INVALID, b"Invalid request"
    if not slots.acquire(blocking=False):
        return BUSY, b"Worker queue is full"
    try:
        return OK, synthesize(**request)
    except ReplayError as exc:
        return INVALID, str(exc).encode()
    except (OSError, ValueError, TypeError, AttributeError):
        return FAILURE, b"Native worker error"
    finally:
        slots.release()


class Handler(socketserver.StreamRequestHandler):
    timeout = 15

    def handle(self):
        try:
            raw = self.rfile.readline(MAX_REQUEST + 1)
            if not raw.endswith(b"\n") or len(raw) > MAX_REQUEST:
                return
            try:
                status, result = dispatch(json.loads(raw))
            except (ValueError, RecursionError):
                status, result = INVALID, b"Invalid JSON"
            self.wfile.write(HEADER.pack(status, len(result)))
            self.wfile.write(result)
        except (ConnectionError, TimeoutError):
            return


def main():
    SOCKET.unlink(missing_ok=True)
    for pack in PACKS.values():
        verify(pack)
    synthesize("Готово.", voice="boris")
    with socketserver.ThreadingUnixStreamServer(str(SOCKET), Handler) as server:
        print(f"SAPI4 worker · modes={len(VOICES)}")
        server.serve_forever()


if __name__ == "__main__":
    main()
