#!/usr/bin/env python3
"""CLI bridge between Python and Vivado Tcl socket server."""

from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict

from config_store import (
    append_log,
    clear_runtime,
    ensure_layout,
    load_config,
    load_runtime,
    resolve_config_dir,
    save_runtime,
)
from bridge_extensions import maybe_handle_local_command, record_history
from platform_resolver import ResolutionError, is_windows, resolve_vivado_bin, resolve_windows_python
from protocol import ProtocolError, build_request, send_jsonl


LOCK_FILE_NAME = "bridge_start.lock.json"


def _pick_free_port(host: str) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def _is_pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _wait_for_port(host: str, port: int, timeout_sec: float = 30.0) -> bool:
    end = time.monotonic() + timeout_sec
    while time.monotonic() < end:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.5)
    return False


def _load_context(args: argparse.Namespace) -> tuple[Dict[str, Path], Dict[str, Any], Dict[str, Any]]:
    config_dir = resolve_config_dir(args.config_dir)
    paths = ensure_layout(config_dir)
    config = load_config(paths)
    runtime = load_runtime(paths)
    return paths, config, runtime


def _lock_path(paths: Dict[str, Path]) -> Path:
    return paths["config_dir"] / LOCK_FILE_NAME


def _read_lock(paths: Dict[str, Path]) -> Dict[str, Any]:
    lock_path = _lock_path(paths)
    if not lock_path.exists():
        return {}
    try:
        return json.loads(lock_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _write_lock(paths: Dict[str, Path], payload: Dict[str, Any]) -> None:
    _lock_path(paths).write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _clear_lock(paths: Dict[str, Path]) -> None:
    lock_path = _lock_path(paths)
    if lock_path.exists():
        lock_path.unlink()


def cmd_start(args: argparse.Namespace) -> int:
    paths, config, runtime = _load_context(args)
    host = str(config.get("host", "127.0.0.1"))
    unsafe_enabled = bool(args.unsafe or config.get("unsafe_enabled", False))
    timeout_ms = int(args.timeout_ms or config.get("timeout_ms", 15000))

    lock = _read_lock(paths)
    if lock:
        lock_pid = int(lock.get("pid", 0))
        if lock_pid and _is_pid_alive(lock_pid):
            runtime_pid = int(runtime.get("pid", 0)) if runtime else 0
            if runtime_pid and runtime_pid == lock_pid and _is_pid_alive(runtime_pid):
                print(json.dumps({"ok": True, "status": "already-running", "runtime": runtime, "lock": lock}, indent=2))
                return 0
            print(json.dumps({
                "ok": False,
                "error": "Bridge start locked: an existing Vivado bridge process is still running. Use 'stop' or 'restart'.",
                "lock": lock,
            }, indent=2))
            return 4
        _clear_lock(paths)

    if runtime.get("pid") and _is_pid_alive(int(runtime["pid"])):
        if not lock:
            _write_lock(paths, {
                "pid": int(runtime["pid"]),
                "host": runtime.get("host"),
                "port": runtime.get("port"),
                "started_at": runtime.get("started_at"),
                "source": "runtime-sync",
            })
        print(json.dumps({"ok": True, "status": "already-running", "runtime": runtime}, indent=2))
        return 0

    try:
        vivado_bin = resolve_vivado_bin(args.vivado_bin)
        append_log(paths, f"Resolved Vivado binary: {vivado_bin}")
    except ResolutionError as exc:
        append_log(paths, f"ERROR: Failed to resolve Vivado binary: {exc}")
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        return 2

    # Verify Vivado binary is actually executable
    if not os.access(vivado_bin, os.X_OK) and not is_windows():
        error_msg = f"Vivado binary exists but is not executable: {vivado_bin}"
        append_log(paths, f"ERROR: {error_msg}")
        print(json.dumps({"ok": False, "error": error_msg}, indent=2))
        return 2

    if is_windows():
        try:
            win_python = resolve_windows_python(vivado_bin, args.python_bin)
        except ResolutionError as exc:
            append_log(paths, f"ERROR: Failed to resolve Windows Python: {exc}")
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
            return 2
        append_log(paths, f"Resolved Windows Vivado Python: {win_python}")

    port = int(args.port) if args.port else int(config["port"] or _pick_free_port(host))
    tcl_script = Path(__file__).resolve().parent / "vivado_socket_server.tcl"

    if not tcl_script.exists():
        error_msg = f"Tcl server script not found: {tcl_script}"
        append_log(paths, f"ERROR: {error_msg}")
        print(json.dumps({"ok": False, "error": error_msg}, indent=2))
        return 2

    env = os.environ.copy()
    env["OPEN_VIVADO_PORT"] = str(port)
    env["OPEN_VIVADO_HOST"] = host
    env["OPEN_VIVADO_UNSAFE"] = "1" if unsafe_enabled else "0"
    env["OPEN_VIVADO_LOG"] = str(paths["log_file"])

    command = [str(vivado_bin), "-mode", "tcl", "-source", str(tcl_script)]
    append_log(paths, "Launching Vivado: " + " ".join(command))
    append_log(paths, f"Environment: HOST={host}, PORT={port}, UNSAFE={unsafe_enabled}")

    with paths["log_file"].open("a", encoding="utf-8") as logf:
        if is_windows() and str(vivado_bin).lower().endswith(".bat"):
            proc = subprocess.Popen(  # noqa: S603
                " ".join(command),
                shell=True,
                env=env,
                stdout=logf,
                stderr=logf,
            )
        else:
            proc = subprocess.Popen(  # noqa: S603
                command,
                env=env,
                stdout=logf,
                stderr=logf,
            )

    append_log(paths, f"Vivado process started with PID: {proc.pid}")

    # Wait a moment to check if process immediately fails
    time.sleep(2)
    if not _is_pid_alive(proc.pid):
        error_msg = f"Vivado process (PID {proc.pid}) terminated immediately after launch. Check log for details."
        append_log(paths, f"ERROR: {error_msg}")
        print(json.dumps({"ok": False, "error": error_msg}, indent=2))
        return 2

    ready = _wait_for_port(host, port, timeout_sec=max(timeout_ms / 1000.0, 10.0))

    if not ready:
        append_log(paths, f"WARNING: Port {port} did not become ready within timeout")
        if _is_pid_alive(proc.pid):
            append_log(paths, f"Process is still alive (PID {proc.pid}), but socket not ready")
        else:
            append_log(paths, f"ERROR: Process died during startup (PID {proc.pid})")

    runtime_payload = {
        "pid": proc.pid,
        "host": host,
        "port": port,
        "unsafe_enabled": unsafe_enabled,
        "timeout_ms": timeout_ms,
        "vivado_bin": str(vivado_bin),
        "started_at": int(time.time()),
        "ready": ready,
    }
    save_runtime(paths, runtime_payload)
    _write_lock(paths, {
        "pid": proc.pid,
        "host": host,
        "port": port,
        "started_at": runtime_payload["started_at"],
        "vivado_bin": str(vivado_bin),
    })
    print(json.dumps({"ok": True, "runtime": runtime_payload}, indent=2))
    return 0 if ready else 3


def cmd_status(args: argparse.Namespace) -> int:
    paths, _config, runtime = _load_context(args)
    lock = _read_lock(paths)
    if not runtime:
        if lock:
            lock_pid = int(lock.get("pid", 0))
            lock["alive"] = _is_pid_alive(lock_pid) if lock_pid else False
        print(json.dumps({"ok": True, "status": "stopped", "lock": lock or None}, indent=2))
        return 0
    pid = int(runtime.get("pid", 0))
    runtime["alive"] = _is_pid_alive(pid) if pid else False
    if lock:
        lock_pid = int(lock.get("pid", 0))
        lock["alive"] = _is_pid_alive(lock_pid) if lock_pid else False
    print(json.dumps({
        "ok": True,
        "status": "running" if runtime["alive"] else "stale",
        "runtime": runtime,
        "lock": lock or None,
    }, indent=2))
    return 0


def cmd_send(args: argparse.Namespace) -> int:
    paths, config, runtime = _load_context(args)
    host = args.host or runtime.get("host") or config.get("host", "127.0.0.1")
    port = int(args.port or runtime.get("port") or config.get("port") or 0)
    if not port:
        print(json.dumps({"ok": False, "error": "No port available. Start bridge first or set --port."}, indent=2))
        return 2

    timeout_ms = int(args.timeout_ms or runtime.get("timeout_ms") or config.get("timeout_ms", 15000))

    def send_server(command: str, cmd_args: Dict[str, Any] | None = None, timeout_ms: int | None = None, mode: str = "safe") -> Dict[str, Any]:
        effective_timeout = int(timeout_ms or runtime.get("timeout_ms") or config.get("timeout_ms", 15000))
        payload = build_request(
            command=command,
            args=json.dumps(cmd_args) if cmd_args else "",
            mode=mode,
            timeout_ms=effective_timeout,
        )
        return send_jsonl(host=host, port=port, payload=payload, timeout_ms=effective_timeout)

    local_response = maybe_handle_local_command(
        command=args.command,
        args_text=args.args,
        paths=paths,
        config=config,
        runtime=runtime,
        send_server=send_server,
    )
    if local_response is not None:
        print(json.dumps(local_response, indent=2))
        if local_response.get("ok"):
            record_history(args.command, args.args, local_response, paths, config, runtime, send_server)
        return 0 if local_response.get("ok") else 5

    req = build_request(
        command=args.command,
        args=args.args,
        mode=args.mode,
        timeout_ms=timeout_ms,
    )
    try:
        resp = send_jsonl(host=host, port=port, payload=req, timeout_ms=timeout_ms)
    except (OSError, ProtocolError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        return 4
    print(json.dumps(resp, indent=2))
    if resp.get("ok"):
        record_history(args.command, args.args, resp, paths, config, runtime, send_server)
    return 0 if resp.get("ok") else 5


def cmd_stop(args: argparse.Namespace) -> int:
    paths, _config, runtime = _load_context(args)
    if not runtime:
        print(json.dumps({"ok": True, "status": "already-stopped"}, indent=2))
        return 0

    pid = int(runtime.get("pid", 0))
    if pid and _is_pid_alive(pid):
        try:
            os.kill(pid, signal.SIGTERM)
            time.sleep(1.0)
            if _is_pid_alive(pid):
                os.kill(pid, signal.SIGKILL)
        except OSError as exc:
            append_log(paths, f"Failed to stop pid {pid}: {exc}")
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
            return 2

    clear_runtime(paths)
    _clear_lock(paths)
    print(json.dumps({"ok": True, "status": "stopped"}, indent=2))
    return 0


def cmd_restart(args: argparse.Namespace) -> int:
    """Stop any running/stale bridge, clear locks, then start fresh.

    Accepts the same options as 'start' (--vivado-bin, --port, --timeout-ms, --unsafe).
    Exit codes mirror 'start': 0 = ready, 3 = started but socket not yet ready.
    """
    paths, _config, runtime = _load_context(args)

    # Terminate the running process if alive
    if runtime:
        pid = int(runtime.get("pid", 0))
        if pid and _is_pid_alive(pid):
            append_log(paths, f"restart: stopping PID {pid}")
            try:
                os.kill(pid, signal.SIGTERM)
                time.sleep(1.0)
                if _is_pid_alive(pid):
                    os.kill(pid, signal.SIGKILL)
            except OSError as exc:
                append_log(paths, f"restart: warning – could not stop PID {pid}: {exc}")

    clear_runtime(paths)
    _clear_lock(paths)
    append_log(paths, "restart: old state cleared, starting fresh")
    return cmd_start(args)


def cmd_unlock(args: argparse.Namespace) -> int:
    paths, _config, runtime = _load_context(args)
    lock = _read_lock(paths)
    if not lock:
        print(json.dumps({"ok": True, "status": "no-lock"}, indent=2))
        return 0

    lock_pid = int(lock.get("pid", 0))
    runtime_pid = int(runtime.get("pid", 0)) if runtime else 0

    if lock_pid and _is_pid_alive(lock_pid):
        # Never unlock if the lock points to a live process unless forced.
        if not args.force:
            print(json.dumps({
                "ok": False,
                "error": "Lock is active. Use stop first, or run unlock --force if you are certain.",
                "lock": lock,
            }, indent=2))
            return 2
        if runtime_pid == lock_pid:
            print(json.dumps({
                "ok": False,
                "error": "Refusing to force-unlock the active runtime lock for the current bridge process.",
                "lock": lock,
            }, indent=2))
            return 2

    _clear_lock(paths)
    print(json.dumps({"ok": True, "status": "unlocked", "cleared_lock": lock}, indent=2))
    return 0


def _add_start_options(p: argparse.ArgumentParser) -> None:
    """Attach Vivado start/restart options to a subparser."""
    p.add_argument("--vivado-bin", default=None, help="Explicit Vivado executable path")
    p.add_argument("--python-bin", default=None, help="Windows only: explicit Vivado Python path")
    p.add_argument("--port", type=int, default=None, help="Socket port override")
    p.add_argument("--timeout-ms", type=int, default=None, help="Startup wait timeout")
    p.add_argument("--unsafe", action="store_true", help="Enable unsafe eval mode")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="open-vivado bridge controller")
    parser.add_argument("--config-dir", default=None, help="Config dir, default ~/.config/open-vivado")
    sub = parser.add_subparsers(dest="subcmd", required=True)

    p_start = sub.add_parser("start", help="Launch Vivado with socket server init script")
    _add_start_options(p_start)
    p_start.set_defaults(func=cmd_start)

    p_restart = sub.add_parser(
        "restart",
        help="Stop any running/stale bridge and start a fresh one (same options as start)",
    )
    _add_start_options(p_restart)
    p_restart.set_defaults(func=cmd_restart)

    p_status = sub.add_parser("status", help="Show runtime status")
    p_status.set_defaults(func=cmd_status)

    p_send = sub.add_parser("send", help="Send a command to running Tcl bridge")
    p_send.add_argument("--host", default=None, help="Host override")
    p_send.add_argument("--port", type=int, default=None, help="Port override")
    p_send.add_argument("--mode", choices=["safe", "unsafe"], default="safe")
    p_send.add_argument("--command", required=True, help="Command name")
    p_send.add_argument("--args", default="", help="Command args string")
    p_send.add_argument("--timeout-ms", type=int, default=None)
    p_send.set_defaults(func=cmd_send)

    p_stop = sub.add_parser("stop", help="Stop Vivado bridge process")
    p_stop.set_defaults(func=cmd_stop)

    p_unlock = sub.add_parser("unlock", help="Clear stale bridge startup lock")
    p_unlock.add_argument("--force", action="store_true", help="Force unlock if lock PID is alive (except current runtime PID)")
    p_unlock.set_defaults(func=cmd_unlock)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
