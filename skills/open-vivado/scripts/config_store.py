#!/usr/bin/env python3
"""Config and runtime persistence for open-vivado bridge."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict

DEFAULT_CONFIG_DIR = Path.home() / ".config" / "open-vivado"

DEFAULT_CONFIG: Dict[str, Any] = {
    "host": "127.0.0.1",
    "port": None,
    "timeout_ms": 15000,
    "unsafe_enabled": False,
}


def resolve_config_dir(config_dir: str | None = None) -> Path:
    if config_dir:
        return Path(config_dir).expanduser().resolve()
    return DEFAULT_CONFIG_DIR


def ensure_layout(config_dir: Path) -> Dict[str, Path]:
    logs_dir = config_dir / "logs"
    config_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    return {
        "config_dir": config_dir,
        "config_file": config_dir / "config.json",
        "runtime_file": config_dir / "runtime.json",
        "log_file": logs_dir / "bridge.log",
    }


def _read_json(path: Path, fallback: Dict[str, Any]) -> Dict[str, Any]:
    if not path.exists():
        return dict(fallback)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return dict(fallback)


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def load_config(paths: Dict[str, Path]) -> Dict[str, Any]:
    config = dict(DEFAULT_CONFIG)
    config.update(_read_json(paths["config_file"], {}))
    if not paths["config_file"].exists():
        _write_json(paths["config_file"], config)
    return config


def load_runtime(paths: Dict[str, Path]) -> Dict[str, Any]:
    return _read_json(paths["runtime_file"], {})


def save_runtime(paths: Dict[str, Path], runtime: Dict[str, Any]) -> None:
    _write_json(paths["runtime_file"], runtime)


def clear_runtime(paths: Dict[str, Path]) -> None:
    if paths["runtime_file"].exists():
        paths["runtime_file"].unlink()


def append_log(paths: Dict[str, Path], line: str) -> None:
    with paths["log_file"].open("a", encoding="utf-8") as fh:
        fh.write(line.rstrip() + os.linesep)
