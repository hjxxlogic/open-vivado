#!/usr/bin/env python3
"""Platform-specific path resolution for Vivado bridge."""

from __future__ import annotations

import os
import platform
import re
from pathlib import Path
from typing import Iterable


class ResolutionError(RuntimeError):
    pass


def is_windows() -> bool:
    return platform.system().lower().startswith("win")


def _version_key(path: Path) -> tuple:
    numbers = re.findall(r"\d+", str(path))
    if not numbers:
        return (0,)
    return tuple(int(n) for n in numbers)


def _existing(candidates: Iterable[Path]) -> list[Path]:
    return [p for p in candidates if p.exists() and p.is_file()]


def _is_executable(path: Path) -> bool:
    """Check if a file is executable."""
    if is_windows():
        # On Windows, check for .bat or .exe extension
        return path.suffix.lower() in [".bat", ".exe", ""]
    else:
        # On Linux, check execute permission
        return os.access(path, os.X_OK)


def resolve_vivado_bin(override: str | None = None) -> Path:
    if override:
        path = Path(override).expanduser().resolve()
        if not path.exists():
            raise ResolutionError(f"Vivado binary not found: {path}")
        if not _is_executable(path):
            raise ResolutionError(f"Vivado binary is not executable: {path}")
        return path

    env_root = os.getenv("XILINX_VIVADO")
    if is_windows():
        if not env_root:
            raise ResolutionError("Windows requires XILINX_VIVADO to locate Vivado.")
        root = Path(env_root).expanduser()
        candidates = _existing([root / "bin" / "vivado.bat", root / "bin" / "vivado"])
        if not candidates:
            raise ResolutionError(
                f"Could not find Vivado binary under XILINX_VIVADO={root}."
            )
        vivado_path = candidates[0].resolve()
        if not _is_executable(vivado_path):
            raise ResolutionError(f"Vivado binary is not executable: {vivado_path}")
        return vivado_path

    if env_root:
        root = Path(env_root).expanduser()
        env_bin = root / "bin" / "vivado"
        if not env_bin.exists():
            raise ResolutionError(
                f"XILINX_VIVADO is set but {env_bin} was not found."
            )
        if not _is_executable(env_bin):
            raise ResolutionError(
                f"XILINX_VIVADO points to non-executable file: {env_bin}"
            )
        return env_bin.resolve()

    # Linux fallback: scan /opt with multiple patterns.
    candidates = _existing(
        list(Path("/opt").glob("vivado/bin/vivado"))  # /opt/vivado/bin/vivado
        + list(Path("/opt").glob("*/bin/vivado"))     # /opt/*/bin/vivado
        + list(Path("/opt").glob("*/*/bin/vivado"))   # /opt/*/*/bin/vivado
        + list(Path("/opt").glob("*/*/*/bin/vivado")) # /opt/*/*/*/bin/vivado
    )
    if not candidates:
        raise ResolutionError(
            "Could not find Vivado. Set XILINX_VIVADO or pass --vivado-bin."
        )
    # Filter for executable files
    executable_candidates = [c for c in candidates if _is_executable(c)]
    if not executable_candidates:
        raise ResolutionError(
            f"Found Vivado binaries but none are executable: {candidates}"
        )
    return sorted(executable_candidates, key=_version_key, reverse=True)[0].resolve()


def resolve_windows_python(
    vivado_bin: Path,
    override: str | None = None,
) -> Path | None:
    if not is_windows():
        return None

    if override:
        path = Path(override).expanduser().resolve()
        if not path.exists():
            raise ResolutionError(f"Windows python not found: {path}")
        return path

    root = vivado_bin.parent.parent
    candidates = _existing(
        list(root.glob("tps/win64/python-*/python.exe"))
        + list(root.glob("python-*/python.exe"))
    )
    if candidates:
        return sorted(candidates, key=_version_key, reverse=True)[0].resolve()
    raise ResolutionError(
        "Could not auto-detect Vivado Python. Pass --python-bin explicitly."
    )
