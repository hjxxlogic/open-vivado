#!/usr/bin/env python3
"""Platform-specific path resolution for Vivado bridge."""

from __future__ import annotations

import os
import platform
import re
import sys
from pathlib import Path
from typing import Iterable


class ResolutionError(RuntimeError):
    pass


def is_windows() -> bool:
    return platform.system().lower().startswith("win")


def is_wsl() -> bool:
    """Return True when running inside Windows Subsystem for Linux."""
    if is_windows():
        return False
    try:
        uname = Path("/proc/version").read_text(encoding="utf-8", errors="ignore").lower()
        return "microsoft" in uname or "wsl" in uname
    except OSError:
        return False


def _is_wsl_windows_path(path: Path) -> bool:
    """Return True if *path* is a Windows drive mounted under WSL (e.g. /mnt/c/...)."""
    parts = path.parts
    # Matches /mnt/<single-letter>/...
    return len(parts) >= 3 and parts[0] == "/" and parts[1] == "mnt" and len(parts[2]) == 1 and parts[2].isalpha()


def _is_windows_drive_path(path_str: str) -> bool:
    """Return True if the string looks like a Windows absolute path (C:\\... or C:/...)."""
    return bool(re.match(r"^[A-Za-z]:[/\\]", path_str))


def _path_os_mismatch(path: Path) -> str | None:
    """Return a human-readable mismatch reason if *path* belongs to a different OS, else None.

    Checks performed:
    - Linux/WSL process receiving a WSL-mounted Windows path (/mnt/<drive>/...)
    - Linux/WSL process receiving a Windows drive-letter path (C:\\...)
    - Windows process receiving a Unix-rooted path (/opt/...) that cannot exist on Windows
    """
    if not is_windows():
        # Running on Linux or WSL
        if _is_wsl_windows_path(path):
            return (
                f"Path '{path}' is a Windows drive mount (/mnt/<drive>/...). "
                "It points to a Windows executable that cannot run on Linux. "
                "Set XILINX_VIVADO to a native Linux path or use --vivado-bin."
            )
        if _is_windows_drive_path(str(path)):
            return (
                f"Path '{path}' uses a Windows drive letter but the current OS is Linux. "
                "Set XILINX_VIVADO to a native Linux path or use --vivado-bin."
            )
    else:
        # Running on Windows
        raw = str(path)
        if raw.startswith("/") and not raw.startswith("//"):
            return (
                f"Path '{path}' looks like a Unix path but the current OS is Windows. "
                "Set XILINX_VIVADO to a Windows path (e.g. C:\\Xilinx\\Vivado\\2024.2)."
            )
    return None


def _warn(msg: str) -> None:
    print(f"WARNING: {msg}", file=sys.stderr, flush=True)


def _version_key(path: Path) -> tuple:
    numbers = re.findall(r"\d+", str(path))
    if not numbers:
        return (0,)
    return tuple(int(n) for n in numbers)


def _existing(candidates: Iterable[Path]) -> list[Path]:
    return [p for p in candidates if p.exists() and p.is_file()]


def _is_executable(path: Path) -> bool:
    """Check if a file is executable on the current OS."""
    if is_windows():
        return path.suffix.lower() in [".bat", ".exe", ""]
    else:
        return os.access(path, os.X_OK)


def resolve_vivado_bin(override: str | None = None) -> Path:
    if override:
        path = Path(override).expanduser().resolve()
        mismatch = _path_os_mismatch(path)
        if mismatch:
            _warn(mismatch)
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
        mismatch = _path_os_mismatch(root)
        if mismatch:
            raise ResolutionError(f"XILINX_VIVADO OS mismatch: {mismatch}")
        candidates = _existing([root / "bin" / "vivado.bat", root / "bin" / "vivado"])
        if not candidates:
            raise ResolutionError(
                f"Could not find Vivado binary under XILINX_VIVADO={root}."
            )
        vivado_path = candidates[0].resolve()
        if not _is_executable(vivado_path):
            raise ResolutionError(f"Vivado binary is not executable: {vivado_path}")
        return vivado_path

    # Linux / WSL
    if env_root:
        root = Path(env_root).expanduser()
        mismatch = _path_os_mismatch(root)
        if mismatch:
            _warn(
                f"Ignoring XILINX_VIVADO due to OS mismatch: {mismatch} "
                "Falling back to filesystem scan."
            )
        else:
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
            "Could not find Vivado. Set XILINX_VIVADO to a native Linux path or pass --vivado-bin."
        )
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
