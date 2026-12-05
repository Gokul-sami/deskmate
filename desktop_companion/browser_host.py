"""Chrome/Firefox native messaging stdio transport."""
from __future__ import annotations

import json
import socket
import struct
import sys

from .config import browser_token


def read_native():
    header = sys.stdin.buffer.read(4)
    if not header:
        return None
    size = struct.unpack("<I",header)[0]
    if size > 1_000_000:
        raise ValueError("Native message too large")
    return json.loads(sys.stdin.buffer.read(size))


def write_native(message: dict) -> None:
    payload = json.dumps(message).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I",len(payload))+payload)
    sys.stdout.buffer.flush()


def run_browser_host() -> int:
    while True:
        message = read_native()
        if message is None:
            return 0
        try:
            message["token"] = browser_token()
            with socket.create_connection(("127.0.0.1",47654),timeout=3) as connection:
                connection.sendall((json.dumps(message)+"\n").encode("utf-8"))
                data = b""
                while not data.endswith(b"\n") and len(data) < 1_000_000:
                    chunk = connection.recv(65536)
                    if not chunk:
                        break
                    data += chunk
            response = json.loads(data) if data else {"type":"error","message":"No agent response"}
        except Exception as exc:
            response = {"type":"disconnected","message":str(exc)}
        write_native(response)


if __name__ == "__main__":
    raise SystemExit(run_browser_host())
