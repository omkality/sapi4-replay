"""Length-prefixed local RPC. One JSON request and one binary response per socket."""

import json
import struct
from pathlib import Path

SOCKET = Path("/ipc/replay.sock")
MAX_REQUEST = 128 * 1024
MAX_REPLY = 128_000_000
HEADER = struct.Struct("!BI")
OK, INVALID, BUSY, FAILURE = range(4)


def encode_request(request: dict) -> bytes:
    return json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
