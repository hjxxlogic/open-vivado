#!/usr/bin/env python3
"""Offline tests for bridge extension commands."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "skills/open-vivado/scripts"))

from bridge_extensions import BridgeExtensions


TIMING_REPORT = """
WNS(ns) WHS(ns) WPWS(ns)
 -0.188 0.000 0.000
TNS(ns) THS(ns) TPWS(ns)
 -3.657 0.000 0.000
Failing Endpoints : 49
Total Endpoints : 79752
create_clock -period 10.000 -name userclk2

Path Group: userclk2
Path Type: Setup
Slack (VIOLATED) : -0.188 ns
Source: pcie_core/reg_a/C
Destination: pcie_core/reg_b/D
Logic Delay: 2.345ns
Route Delay: 7.421ns
"""

UTIL_REPORT = """
Slice LUTs | 500 | 0 | 0 | 20000 | 2.50
Slice Registers | 750 | 0 | 0 | 40000 | 1.88
Block RAM Tile | 5 | 0 | 0 | 50 | 10.00
DSPs | 2 | 0 | 0 | 90 | 2.22
Bonded IOB | 10 | 0 | 0 | 106 | 9.43
BUFG | 1 | 0 | 0 | 32 | 3.13
"""

POWER_REPORT = """
Total On-Chip Power (W) | 1.234
Dynamic (W) | 0.789
Device Static (W) | 0.445
Effective ΘJA (C/W) | 2.100
"""

DRC_REPORT = """
Ruledeck: default
0 Errors, 2 Warnings
"""

TIMING_REPORT_CLEAN = """
WNS(ns)  WHS(ns)  WPWS(ns)
-------  -------  --------
 0.112   0.000    0.000

TNS(ns)  THS(ns)  TPWS(ns)
-------  -------  --------
 0.000   0.000    0.000

Failing Endpoints : 0
Total Endpoints : 79752
"""


def main() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        constraint = root / "constraints.xdc"
        constraint.write_text("create_clock -name clk_100 -period 10.0 [get_ports clk]\n", encoding="utf-8")

        def send_server(command: str, cmd_args=None, timeout_ms=None, mode="safe"):
            if command == "get_design_state":
                return {"ok": True, "result": "implementation"}
            if command == "report_timing_summary":
                return {"ok": True, "result": TIMING_REPORT}
            if command == "report_timing_violations":
                return {"ok": True, "result": TIMING_REPORT}
            if command == "report_timing_by_clock":
                return {"ok": True, "result": TIMING_REPORT}
            if command == "report_utilization":
                return {"ok": True, "result": UTIL_REPORT}
            if command == "report_drc":
                return {"ok": True, "result": DRC_REPORT}
            if command == "report_power":
                return {"ok": True, "result": POWER_REPORT}
            if command == "list_constraint_files":
                return {"ok": True, "result": str(constraint)}
            if command in {"open_implementation_run", "open_synthesis_run"}:
                return {"ok": True, "result": "opened"}
            if command == "get_project_info":
                return {"ok": True, "result": f"Directory: {root}\n"}
            raise RuntimeError(f"Unexpected command: {command}")

        paths = {
            "config_dir": root,
            "config_file": root / "config.json",
            "runtime_file": root / "runtime.json",
            "log_file": root / "bridge.log",
        }
        handler = BridgeExtensions(paths, {}, {}, send_server)

        timing = handler.handle("get_timing_summary", {})["result"]
        assert timing["summary"]["wns"] == -0.188
        assert timing["summary"]["timing_met"] is False
        assert len(timing["violations"]) == 1

        violations = handler.handle("get_timing_violations", {"max_paths": 1})["result"]["violations"]
        assert len(violations) == 1
        assert violations[0]["path_group"] == "userclk2"

        util = handler.handle("report_utilization", {"filter": "high", "threshold": 1})["result"]
        assert "luts" in util

        added = handler.handle("add_timing_constraint", {"type": "input_delay", "clock": "clk_100", "delay": "2.5", "port": "din", "file": str(constraint)})["result"]
        assert "set_input_delay" in added["constraint"]

        coverage = handler.handle("check_constraint_coverage", {})["result"]
        assert coverage["create_clock"] == 1

        snapshot = handler.handle("generate_all_reports", {"label": "baseline"})["result"]
        assert snapshot["label"] == "baseline"
        second_snapshot = handler.handle("generate_all_reports", {"label": "current"})["result"]
        assert second_snapshot["label"] == "current"

        stats = handler.handle("get_build_stats", {})["result"]
        assert "synthesis_time_ms" in stats

        compact = handler.handle("report_timing_summary", {"summary_only": "true", "format": "json"})["result"]
        assert "summary" in compact
        assert "violations" not in compact

        report_file = root / "timing_full.rpt"
        with_file = handler.handle("report_timing_summary", {"format": "json", "report_file": str(report_file)})["result"]
        assert report_file.exists()
        assert "report_file" in with_file

        compare_two = handler.handle("compare_last_two_builds", {})["result"]
        assert compare_two["baseline"] == "baseline"
        assert compare_two["current"] == "current"

        trend = handler.handle("timing_trend", {"last_n": 2})["result"]
        assert trend["count"] == 2

        calls = {"violations": 0}
        def send_server_clean(command: str, cmd_args=None, timeout_ms=None, mode="safe"):
            if command == "report_timing_summary":
                return {"ok": True, "result": TIMING_REPORT_CLEAN}
            if command == "report_timing_violations":
                calls["violations"] += 1
                return {"ok": True, "result": TIMING_REPORT}
            if command == "get_design_state":
                return {"ok": True, "result": "implementation"}
            if command == "report_utilization":
                return {"ok": True, "result": UTIL_REPORT}
            if command == "report_drc":
                return {"ok": True, "result": DRC_REPORT}
            if command == "report_power":
                return {"ok": True, "result": POWER_REPORT}
            if command in {"open_implementation_run", "open_synthesis_run"}:
                return {"ok": True, "result": "opened"}
            raise RuntimeError(f"Unexpected command: {command}")

        clean_handler = BridgeExtensions(paths, {}, {}, send_server_clean)
        clean_timing = clean_handler.handle("get_timing_summary", {})["result"]
        assert clean_timing["summary"]["timing_met"] is True
        assert "violations" not in clean_timing
        assert calls["violations"] == 0

        print(json.dumps({
            "timing": timing,
            "violations": violations,
            "coverage": coverage,
            "snapshot": snapshot["label"],
            "trend_count": trend["count"],
        }, indent=2))


if __name__ == "__main__":
    main()
