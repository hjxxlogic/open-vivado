#!/usr/bin/env python3
"""High-level Python API for open-vivado bridge commands."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from config_store import ensure_layout, load_config, load_runtime, resolve_config_dir
from protocol import ProtocolError, build_request, send_jsonl
from report_analyzer import VivadoReportAnalyzer


class VivadoClient:
    """High-level client for Vivado bridge commands."""

    def __init__(self, config_dir: Optional[str] = None):
        self.config_dir = resolve_config_dir(config_dir)
        self.paths = ensure_layout(self.config_dir)
        self.config = load_config(self.paths)
        self.runtime = load_runtime(self.paths)
        self.analyzer = VivadoReportAnalyzer()

    def _send(self, command: str, args: Optional[Dict[str, Any]] = None, timeout_ms: Optional[int] = None) -> Dict[str, Any]:
        """Send a safe mode command with JSON arguments."""
        host = self.runtime.get("host") or self.config.get("host", "127.0.0.1")
        port = int(self.runtime.get("port") or self.config.get("port") or 0)
        if not port:
            raise RuntimeError("No port available. Start bridge first.")

        timeout = timeout_ms or self.runtime.get("timeout_ms") or self.config.get("timeout_ms", 15000)

        # Convert args dict to JSON string
        args_str = json.dumps(args) if args else ""

        req = build_request(command=command, args=args_str, mode="safe", timeout_ms=timeout)
        resp = send_jsonl(host=host, port=port, payload=req, timeout_ms=timeout)

        if not resp.get("ok"):
            raise RuntimeError(f"Command failed: {resp.get('error', 'Unknown error')}")

        return resp

    def ping(self) -> str:
        """Test connection to Vivado."""
        return self._send("ping")["result"]

    def get_version(self) -> str:
        """Get Vivado version."""
        return self._send("get_version")["result"]

    def create_project(self, name: str, path: str, part: str, force: bool = False) -> str:
        """Create a new Vivado project."""
        args = {"name": name, "path": path, "part": part}
        if force:
            args["force"] = "true"
        return self._send("create_project", args)["result"]

    def open_project(self, path: str) -> str:
        """Open an existing Vivado project."""
        return self._send("open_project", {"path": path})["result"]

    def close_project(self) -> str:
        """Close the current project."""
        return self._send("close_project")["result"]

    def get_project_info(self) -> str:
        """Get information about the current project."""
        return self._send("get_project_info")["result"]

    def add_source_file(self, file: str, fileset: str = "sources_1") -> str:
        """Add a source file to the project."""
        return self._send("add_source_file", {"file": file, "fileset": fileset})["result"]

    def add_constraint_file(self, file: str) -> str:
        """Add a constraint file to the project."""
        return self._send("add_constraint_file", {"file": file})["result"]

    def set_top_module(self, top: str) -> str:
        """Set the top module."""
        return self._send("set_top_module", {"top": top})["result"]

    def list_source_files(self) -> str:
        """List all source files in the project."""
        return self._send("list_source_files")["result"]

    def list_constraint_files(self) -> str:
        """List all constraint files in the project."""
        return self._send("list_constraint_files")["result"]

    def launch_synthesis(self, jobs: int = 4) -> str:
        """Launch synthesis."""
        return self._send("launch_synthesis", {"jobs": str(jobs)}, timeout_ms=120000)["result"]

    def wait_synthesis(self) -> str:
        """Wait for synthesis to complete."""
        return self._send("wait_synthesis", timeout_ms=300000)["result"]

    def get_synthesis_status(self) -> str:
        """Get synthesis status."""
        return self._send("get_synthesis_status")["result"]

    def open_synthesis_run(self) -> str:
        """Open synthesis run."""
        return self._send("open_synthesis_run", timeout_ms=60000)["result"]

    def launch_implementation(self, jobs: int = 4) -> str:
        """Launch implementation."""
        return self._send("launch_implementation", {"jobs": str(jobs)}, timeout_ms=120000)["result"]

    def wait_implementation(self) -> str:
        """Wait for implementation to complete."""
        return self._send("wait_implementation", timeout_ms=300000)["result"]

    def get_implementation_status(self) -> str:
        """Get implementation status."""
        return self._send("get_implementation_status")["result"]

    def open_implementation_run(self) -> str:
        """Open implementation run."""
        return self._send("open_implementation_run", timeout_ms=60000)["result"]

    def report_utilization(self) -> str:
        """Get utilization report."""
        return self._send("report_utilization", timeout_ms=60000)["result"]

    def report_timing_summary(self) -> str:
        """Get timing summary report."""
        return self._send("report_timing_summary", timeout_ms=60000)["result"]

    def report_drc(self) -> str:
        """Get DRC report."""
        return self._send("report_drc", timeout_ms=60000)["result"]

    def generate_bitstream(self, jobs: int = 4) -> str:
        """Generate bitstream."""
        return self._send("generate_bitstream", {"jobs": str(jobs)}, timeout_ms=300000)["result"]

    def write_checkpoint(self, file: str) -> str:
        """Write checkpoint file."""
        return self._send("write_checkpoint", {"file": file})["result"]

    # Report analysis methods

    def analyze_utilization(self, raw_report: Optional[str] = None) -> str:
        """Analyze utilization report and return key information.

        Args:
            raw_report: Raw report text. If None, fetches from Vivado.

        Returns:
            Analyzed report with key metrics only.
        """
        if raw_report is None:
            raw_report = self.report_utilization()
        return self.analyzer.analyze_synthesis(raw_report)

    def analyze_timing(self, raw_report: Optional[str] = None) -> str:
        """Analyze timing report and return key information.

        Args:
            raw_report: Raw report text. If None, fetches from Vivado.

        Returns:
            Analyzed report with key metrics, critical paths, and recommendations.
        """
        if raw_report is None:
            raw_report = self.report_timing_summary()
        return self.analyzer.analyze_timing(raw_report)

    def get_build_summary(self) -> str:
        """Get comprehensive build summary with all key metrics.

        Returns:
            Complete analysis including utilization, timing, and recommendations.
        """
        util_report = self.report_utilization()
        timing_report = self.report_timing_summary()

        return self.analyzer.analyze_all(
            synth_report=util_report,
            impl_report=util_report,
            timing_report=timing_report
        )


if __name__ == "__main__":
    # Example usage
    client = VivadoClient()
    print("Vivado version:", client.get_version())
    print("Ping:", client.ping())
