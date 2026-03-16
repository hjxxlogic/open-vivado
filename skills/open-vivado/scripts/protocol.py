#!/usr/bin/env python3
"""JSONL protocol helpers for open-vivado bridge."""

from __future__ import annotations

import json
import socket
import time
import uuid
from typing import Any, Dict


class ProtocolError(RuntimeError):
    pass


def build_request(
    command: str,
    args: str = "",
    mode: str = "safe",
    timeout_ms: int = 15000,
) -> Dict[str, Any]:
    if mode not in {"safe", "unsafe"}:
        raise ProtocolError("mode must be safe or unsafe")
    if not command:
        raise ProtocolError("command is required")
    return {
        "id": uuid.uuid4().hex,
        "mode": mode,
        "command": command,
        "args": args,
        "timeout_ms": int(timeout_ms),
    }


def send_jsonl(
    host: str,
    port: int,
    payload: Dict[str, Any],
    timeout_ms: int = 15000,
) -> Dict[str, Any]:
    deadline = timeout_ms / 1000.0
    wire = json.dumps(payload, separators=(",", ":")) + "\n"
    started = time.monotonic()

    with socket.create_connection((host, port), timeout=deadline) as sock:
        sock.settimeout(deadline)
        sock.sendall(wire.encode("utf-8"))
        data = b""
        while b"\n" not in data:
            chunk = sock.recv(8192)
            if not chunk:
                break
            data += chunk

    elapsed_ms = int((time.monotonic() - started) * 1000)
    if not data:
        raise ProtocolError("No response from Vivado Tcl server")
    line = data.split(b"\n", 1)[0].decode("utf-8", errors="replace")
    try:
        response = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ProtocolError(f"Invalid JSON response: {line}") from exc
    response.setdefault("elapsed_ms", elapsed_ms)
    return response
