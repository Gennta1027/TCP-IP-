#!/usr/bin/env python3
"""JSON + 換行符 (\\n) TCP 訊息收發"""

import json
import socket
from typing import Any, Dict


def send_json(sock: socket.socket, data: Dict[str, Any]) -> None:
    raw = (json.dumps(data, ensure_ascii=False) + "\n").encode("utf-8")
    sock.sendall(raw)


def recv_json(sock: socket.socket, buf: bytearray) -> Dict[str, Any]:
    while True:
        idx = buf.find(b"\n")
        if idx != -1:
            line = bytes(buf[:idx]).decode("utf-8").strip()
            del buf[: idx + 1]
            if line:
                return json.loads(line)
        chunk = sock.recv(4096)
        if not chunk:
            if not buf:
                raise EOFError("Disconnected")
            raise ConnectionResetError("Incomplete message")
        buf.extend(chunk)
