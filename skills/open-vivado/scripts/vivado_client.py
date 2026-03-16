#!/usr/bin/env python3
"""High-level Python API for open-vivado bridge commands."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from bridge_extensions import maybe_handle_local_command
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

        def send_server(server_command: str, cmd_args: Optional[Dict[str, Any]] = None, timeout_ms: Optional[int] = None, mode: str = "safe") -> Dict[str, Any]:
            req = build_request(
                command=server_command,
                args=json.dumps(cmd_args) if cmd_args else "",
                mode=mode,
                timeout_ms=timeout_ms or timeout,
            )
            return send_jsonl(host=host, port=port, payload=req, timeout_ms=timeout_ms or timeout)

        args_str = json.dumps(args) if args else ""
        local_response = maybe_handle_local_command(
            command=command,
            args_text=args_str,
            paths=self.paths,
            config=self.config,
            runtime=self.runtime,
            send_server=send_server,
        )
        if local_response is not None:
            if not local_response.get("ok"):
                raise RuntimeError(local_response.get("error", "Unknown error"))
            return local_response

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

    def wait_synthesis(self, poll_interval_ms: int = 5000, timeout_ms: int = 3600000) -> str:
        """Wait for synthesis to complete using non-blocking polling.

        Args:
            poll_interval_ms: How often to check run status (default 5 s).
            timeout_ms: Hard ceiling before raising (default 1 hour).
        """
        return self._send(
            "wait_synthesis",
            {"poll_interval_ms": str(poll_interval_ms), "timeout_ms": str(timeout_ms)},
            timeout_ms=timeout_ms + 10000,
        )["result"]

    def get_synthesis_status(self) -> str:
        """Get synthesis status without blocking."""
        return self._send("get_synthesis_status")["result"]

    def open_synthesis_run(self) -> str:
        """Open synthesis run."""
        return self._send("open_synthesis_run", timeout_ms=60000)["result"]

    def reset_run(self, run: str = "impl_1") -> str:
        """Reset a synthesis or implementation run to allow re-execution."""
        return self._send("reset_run", {"run": run})["result"]

    def launch_implementation(self, jobs: int = 4) -> str:
        """Launch implementation."""
        return self._send("launch_implementation", {"jobs": str(jobs)}, timeout_ms=120000)["result"]

    def wait_implementation(self, poll_interval_ms: int = 5000, timeout_ms: int = 3600000) -> str:
        """Wait for implementation to complete using non-blocking polling.

        Args:
            poll_interval_ms: How often to check run status (default 5 s).
            timeout_ms: Hard ceiling before raising (default 1 hour).
        """
        return self._send(
            "wait_implementation",
            {"poll_interval_ms": str(poll_interval_ms), "timeout_ms": str(timeout_ms)},
            timeout_ms=timeout_ms + 10000,
        )["result"]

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

    def report_timing_summary_compact(
        self,
        summary_only: bool = False,
        violations_only: bool = False,
        max_paths: int = 10,
        report_file: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get filtered/compact timing output."""
        args: Dict[str, Any] = {
            "format": "json",
            "max_paths": str(max_paths),
            "exclude_met_paths": "true",
        }
        if summary_only:
            args["summary_only"] = "true"
        if violations_only:
            args["violations_only"] = "true"
        if report_file:
            args["report_file"] = report_file
        return self._send("report_timing_summary", args, timeout_ms=60000)["result"]

    def report_drc(self) -> str:
        """Get DRC report."""
        return self._send("report_drc", timeout_ms=60000)["result"]

    def check_timing(self, structured: bool = False) -> Any:
        """Run check_timing and return results.

        Args:
            structured: If True, return parsed JSON dict instead of raw text.
        """
        args: Dict[str, Any] = {}
        if structured:
            args["format"] = "json"
        return self._send("check_timing", args, timeout_ms=30000)["result"]

    def report_methodology(self, structured: bool = False) -> Any:
        """Run report_methodology and return results.

        Args:
            structured: If True, return parsed JSON dict instead of raw text.
        """
        args: Dict[str, Any] = {}
        if structured:
            args["format"] = "json"
        return self._send("report_methodology", args, timeout_ms=60000)["result"]

    def get_last_timing_summary(self) -> Dict[str, Any]:
        """Return timing summary from the most recent stored snapshot (no Vivado call)."""
        return self._send("get_last_timing_summary")["result"]

    def generate_bitstream(self, jobs: int = 4) -> str:
        """Generate bitstream."""
        return self._send("generate_bitstream", {"jobs": str(jobs)}, timeout_ms=300000)["result"]

    def write_checkpoint(self, file: str) -> str:
        """Write checkpoint file."""
        return self._send("write_checkpoint", {"file": file})["result"]

    def read_checkpoint(self, file: str) -> str:
        """Load a checkpoint into the current session."""
        return self._send("read_checkpoint", {"file": file})["result"]

    def get_timing_summary(self) -> Dict[str, Any]:
        """Get parsed timing summary data."""
        return self._send("get_timing_summary")["result"]

    def get_timing_violations(
        self,
        max_paths: int = 10,
        clocks: Optional[str] = None,
        path_groups: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get parsed timing violations.

        Args:
            max_paths: Maximum number of violation paths to return.
            clocks: Comma-separated clock names to filter by (e.g. "userclk2,clk_125mhz").
            path_groups: Comma-separated path group names to filter by.
        """
        args: Dict[str, Any] = {"max_paths": max_paths}
        if clocks:
            args["clocks"] = clocks
        if path_groups:
            args["path_groups"] = path_groups
        return self._send("get_timing_violations", args, timeout_ms=60000)["result"]

    def report_power(self) -> Dict[str, Any]:
        """Get parsed power summary."""
        return self._send("report_power", timeout_ms=60000)["result"]

    def generate_all_reports(self, output_dir: Optional[str] = None, label: Optional[str] = None) -> Dict[str, Any]:
        """Generate a snapshot of key reports."""
        args: Dict[str, Any] = {}
        if output_dir:
            args["output_dir"] = output_dir
        if label:
            args["label"] = label
        return self._send("generate_all_reports", args, timeout_ms=300000)["result"]

    def compare_timing(self, baseline: Optional[str] = None, current: Optional[str] = None) -> Dict[str, Any]:
        """Compare timing snapshots."""
        args: Dict[str, Any] = {}
        if baseline:
            args["baseline"] = baseline
        if current:
            args["current"] = current
        return self._send("compare_timing", args)["result"]

    def compare_utilization(self, baseline: Optional[str] = None, current: Optional[str] = None) -> Dict[str, Any]:
        """Compare utilization snapshots."""
        args: Dict[str, Any] = {}
        if baseline:
            args["baseline"] = baseline
        if current:
            args["current"] = current
        return self._send("compare_utilization", args)["result"]

    def list_timing_constraints(self) -> Dict[str, Any]:
        """List timing constraints found in current XDC files."""
        return self._send("list_timing_constraints")["result"]

    def add_timing_constraint(self, **kwargs: Any) -> Dict[str, Any]:
        """Append a timing constraint to an XDC file."""
        return self._send("add_timing_constraint", kwargs)["result"]

    def check_constraint_coverage(self) -> Dict[str, Any]:
        """Check coarse timing constraint coverage."""
        return self._send("check_constraint_coverage")["result"]

    def suggest_constraints(self) -> Dict[str, Any]:
        """Suggest missing timing constraints."""
        return self._send("suggest_constraints")["result"]

    def list_checkpoints(self) -> Dict[str, Any]:
        """List checkpoints under the current project directory."""
        return self._send("list_checkpoints")["result"]

    def compare_checkpoints(self, baseline: str, current: str) -> Dict[str, Any]:
        """Compare two checkpoint files by metadata and content hash."""
        return self._send("compare_checkpoints", {"baseline": baseline, "current": current})["result"]

    def get_build_stats(self) -> Dict[str, Any]:
        """Get build timing stats from recorded history."""
        return self._send("get_build_stats")["result"]

    def compare_last_two_builds(self) -> Dict[str, Any]:
        """Compare timing/utilization deltas for the latest two snapshots."""
        return self._send("compare_last_two_builds")["result"]

    def timing_trend(self, last_n: int = 5) -> Dict[str, Any]:
        """Get snapshot-based timing trend rows."""
        return self._send("timing_trend", {"last_n": last_n})["result"]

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
            Reflects the current (post-implementation) design state.
        """
        util_report = self.report_utilization()
        timing_report = self.report_timing_summary()

        return "\n".join([
            "# Vivado Build Summary",
            "=" * 60,
            "",
            self.analyzer.analyze_implementation(util_report),
            self.analyzer.analyze_timing(timing_report),
            "=" * 60,
        ])

    def get_run_property(self, property: str, run: str = "impl_1") -> str:
        """Get a property value from a synthesis or implementation run."""
        return self._send("get_run_property", {"property": property, "run": run})["result"]

    def set_run_property(self, property: str, value: str, run: str = "impl_1") -> str:
        """Set a property on a synthesis or implementation run."""
        return self._send("set_run_property", {"property": property, "value": value, "run": run})["result"]

    def export_hardware(self, file: str, include_bitstream: bool = False) -> str:
        """Export hardware platform (.xsa) for use with Vitis/SDK."""
        args: Dict[str, Any] = {"file": file}
        if include_bitstream:
            args["bitstream"] = "true"
        return self._send("export_hardware", args)["result"]

    def list_ports(self, direction: str = "all") -> str:
        """List design ports, optionally filtered by direction (IN/OUT/INOUT/all)."""
        return self._send("list_ports", {"direction": direction})["result"]


if __name__ == "__main__":
    # Example usage
    client = VivadoClient()
    print("Vivado version:", client.get_version())
    print("Ping:", client.ping())
