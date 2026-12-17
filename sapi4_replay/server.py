"""Local-only HTTP interface to the same SAPI 4 synthesis API."""

import json
import socket
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .catalog import PACKS, VOICES, ReplayError
from .engine import synthesize
from .packages import verify

_MAX_REQUEST = 128 * 1024
_SLOTS = threading.BoundedSemaphore(4)


def voices() -> list[dict]:
    return [
        {
            "id": v.id,
            "name": v.name,
            "engine": v.pack.engine,
            "locale": v.pack.locale,
            "language": v.pack.language,
            "example": v.pack.example,
            "speed": v.speed,
            "pitch": v.pitch,
        }
        for v in VOICES.values()
    ]


def render(payload: dict) -> bytes:
    if not isinstance(payload, dict) or set(payload) - {"text", "voice", "pitch", "speed"}:
        raise ReplayError("Ожидается объект JSON с полями text, voice, speed и pitch.")
    if not isinstance(payload.get("text"), str) or not isinstance(payload.get("voice", "boris"), str):
        raise ReplayError("Текст и идентификатор голоса должны быть строками.")
    return synthesize(**payload)


class Handler(BaseHTTPRequestHandler):
    server_version = "SAPI4Replay"
    sys_version = ""
    timeout = 15

    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            # Editing a phrase or changing voices cancels the previous request.
            return

    def _send(self, payload, status=HTTPStatus.OK, mime="application/json"):
        if mime == "application/json":
            payload = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; media-src blob:; img-src data:; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self._send(Path(__file__).with_name("studio.html").read_bytes(), mime="text/html; charset=utf-8")
        elif path == "/healthz":
            self._send({"status": "ok", "modes": len(VOICES)})
        elif path == "/api/voices":
            self._send(voices())
        else:
            self._send({"error": "Нет такого пути."}, 404)

    def do_POST(self):
        if self.path != "/api/synthesize":
            return self._send({"error": "Нет такого пути."}, 404)
        if self.headers.get_content_type() != "application/json":
            return self._send({"error": "Требуется application/json."}, 415)
        if self.headers.get("Origin") and self.headers["Origin"] != "http://" + self.headers.get("Host", ""):
            return self._send({"error": "Запрос с другого сайта отклонён."}, 403)
        size = self.headers.get("Content-Length", "")
        if not size.isascii() or not size.isdecimal() or len(size) > 8 or not 0 < int(size) <= _MAX_REQUEST:
            return self._send({"error": "Недопустимый размер запроса."}, 413)
        if not _SLOTS.acquire(blocking=False):
            return self._send({"error": "Очередь занята. Повтори запрос через несколько секунд."}, 429)
        try:
            audio = render(json.loads(self.rfile.read(int(size))))
        except (ValueError, RecursionError):
            return self._send({"error": "Не удалось прочитать JSON."}, 400)
        except ReplayError as exc:
            return self._send({"error": str(exc)}, 422)
        except OSError:
            return self._send({"error": "Ошибка работы с файлами синтезатора."}, 500)
        finally:
            _SLOTS.release()
        self._send(audio, mime="audio/wav")

    def log_message(self, fmt, *args):
        # Keep user text, paths and query strings out of Docker logs.
        pass


class LocalServer(ThreadingHTTPServer):
    def __init__(self, path, handler):
        self.address_family = socket.AF_UNIX
        super().__init__(path, handler)

    def server_bind(self):
        # HTTPServer.server_bind assumes an IP address and a port.
        self.socket.bind(self.server_address)
        self.server_name, self.server_port = "localhost", 8080


def main():
    for pack in PACKS.values():
        verify(pack)
    # Do not advertise a ready service until Wine can produce an actual WAV.
    synthesize("Готово.", voice="boris")
    endpoint = Path("/ipc/replay.sock")
    endpoint.unlink(missing_ok=True)
    with LocalServer(str(endpoint), Handler) as server:
        print(f"SAPI4 Replay · modes={len(VOICES)} · {endpoint}")
        server.serve_forever()


if __name__ == "__main__":
    main()
