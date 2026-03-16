#!/usr/bin/env python3
"""Local bridge command extensions for open-vivado."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from report_analyzer import VivadoReportAnalyzer
from report_analyzer import PowerSummary


def _state_file(paths: Dict[str, Path]) -> Path:
    return paths["config_dir"] / "extensions_state.json"


def _snapshots_file(paths: Dict[str, Path]) -> Path:
    return paths["config_dir"] / "snapshots.json"


def _history_file(paths: Dict[str, Path]) -> Path:
    return paths["config_dir"] / "history.json"


def _read_json(path: Path, fallback: Any) -> Any:
    if not path.exists():
        return fallback
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return fallback


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _parse_args(args_text: str) -> Dict[str, Any]:
    if not args_text.strip():
        return {}
    payload = json.loads(args_text)
    if not isinstance(payload, dict):
        raise ValueError("Command args must be a JSON object")
    return payload


def _now() -> int:
    return int(time.time())


def _fingerprint_file(path: str) -> Dict[str, Any]:
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"Checkpoint not found: {path}")
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    stat = target.stat()
    return {
        "path": str(target.resolve()),
        "size_bytes": stat.st_size,
        "mtime": int(stat.st_mtime),
        "sha256": digest,
    }


class BridgeExtensions:
    """Implements higher-level commands on top of the raw Tcl bridge."""

    LOCAL_COMMANDS = {
        "get_timing_summary",
        "get_timing_violations",
        "report_timing_by_clock",
        "generate_all_reports",
        "report_power",
        "set_power_opt",
        "compare_power",
        "get_incremental_status",
        "compare_timing",
        "compare_utilization",
        "list_timing_constraints",
        "add_timing_constraint",
        "check_constraint_coverage",
        "suggest_constraints",
        "list_checkpoints",
        "compare_checkpoints",
        "set_language",
        "get_build_stats",
        "analyze_build_trends",
        "compare_last_two_builds",
        "timing_trend",
        "diagnose_timing_violation",
        # ov4 additions
        "wait_synthesis",
        "wait_implementation",
        "get_last_timing_summary",
        "check_timing",
        "report_methodology",
    }

    def __init__(self, paths: Dict[str, Path], config: Dict[str, Any], runtime: Dict[str, Any], send_server):
        self.paths = paths
        self.config = config
        self.runtime = runtime
        self.send_server = send_server
        self.analyzer = VivadoReportAnalyzer()

    def _load_state(self) -> Dict[str, Any]:
        return _read_json(_state_file(self.paths), {})

    def _save_state(self, state: Dict[str, Any]) -> None:
        _write_json(_state_file(self.paths), state)

    def _load_snapshots(self) -> Dict[str, Any]:
        return _read_json(_snapshots_file(self.paths), {})

    def _save_snapshots(self, snapshots: Dict[str, Any]) -> None:
        _write_json(_snapshots_file(self.paths), snapshots)

    def _load_history(self) -> List[Dict[str, Any]]:
        return _read_json(_history_file(self.paths), [])

    def _save_history(self, history: List[Dict[str, Any]]) -> None:
        _write_json(_history_file(self.paths), history[-200:])

    def record_history(self, command: str, args: Dict[str, Any], response: Dict[str, Any]) -> None:
        history = self._load_history()
        entry = {
            "timestamp": _now(),
            "command": command,
            "args": args,
            "ok": bool(response.get("ok")),
            "elapsed_ms": response.get("elapsed_ms"),
        }
        if command in {"wait_synthesis", "wait_implementation", "generate_bitstream"}:
            entry["result"] = response.get("result")
        history.append(entry)
        self._save_history(history)
        if command == "wait_implementation" and entry["ok"]:
            try:
                auto_label = f"auto-{entry['timestamp']}"
                snapshot = self._collect_snapshot(label=auto_label)
                self._store_snapshot(auto_label, snapshot)
            except Exception:
                # Keep history write robust even if report snapshot generation fails.
                pass

    _MAX_SNAPSHOTS = 20

    def _store_snapshot(self, label: str, snapshot: Dict[str, Any]) -> None:
        snapshots = self._load_snapshots()
        snapshots[label] = snapshot
        if len(snapshots) > self._MAX_SNAPSHOTS:
            # Evict oldest entries by created_at timestamp
            sorted_labels = sorted(
                snapshots.keys(),
                key=lambda k: int(snapshots[k].get("created_at", 0)),
            )
            for old_label in sorted_labels[: len(snapshots) - self._MAX_SNAPSHOTS]:
                del snapshots[old_label]
        self._save_snapshots(snapshots)

    def _resolve_snapshot(self, label: str) -> Dict[str, Any]:
        snapshots = self._load_snapshots()
        if label not in snapshots:
            raise ValueError(f"Snapshot not found: {label}")
        return snapshots[label]

    def _ensure_design_open(self) -> str:
        """Ensure a design run is open.

        Returns:
            "" if already open,
            "opened_impl" if implementation run was opened automatically,
            "opened_synth" if synthesis run was opened automatically.

        Raises RuntimeError if no run could be opened.
        """
        state_resp = self.send_server("get_design_state")
        result = state_resp.get("result", {})
        if isinstance(result, str):
            if result in {"implementation", "synthesis", "checkpoint"}:
                return ""
        elif isinstance(result, dict) and result.get("design_state") in {"implementation", "synthesis", "checkpoint"}:
            return ""

        for candidate, tag in (("open_implementation_run", "opened_impl"), ("open_synthesis_run", "opened_synth")):
            resp = self.send_server(candidate, timeout_ms=60000)
            if resp.get("ok"):
                return tag
        raise RuntimeError("Failed to open a design run. Run open_implementation_run or open_synthesis_run manually first.")

    def _get_clock_periods(self) -> Dict[str, float]:
        """Return {clock_name: period_ns} for all clocks in the open design.

        Calls the Tcl get_clocks command and parses the tab-separated result.
        Returns an empty dict if no design is open or no clocks are defined.
        """
        resp = self.send_server("get_clocks")
        raw = resp.get("result", "")
        if not raw or raw.startswith("WARNING:"):
            return {}
        periods: Dict[str, float] = {}
        for line in raw.splitlines():
            if not line.strip():
                continue
            parts = line.split("\t")
            if not parts:
                continue
            name = parts[0].strip()
            for field in parts[1:]:
                if field.startswith("period="):
                    try:
                        periods[name] = float(field.split("=", 1)[1])
                    except ValueError:
                        pass
                    break
        return periods

    @staticmethod
    def _parse_check_timing(raw: str) -> Dict[str, Any]:
        """Parse check_timing -return_string output into a structured dict.

        Returns {"checks": {check_name: {"count": int, "description": str}},
                 "unconstrained_inputs": int, "unconstrained_outputs": int,
                 "no_clock": int}.
        """
        import re as _re
        checks: Dict[str, Any] = {}
        current_check: Optional[str] = None
        for line in raw.splitlines():
            m = _re.match(r"Checking '([^']+)'\.\.\.", line)
            if m:
                current_check = m.group(1)
                continue
            if current_check:
                cm = _re.search(r"There are (\d+) (.+)", line)
                if cm:
                    checks[current_check] = {
                        "count": int(cm.group(1)),
                        "description": cm.group(2).rstrip("."),
                    }
                    current_check = None
        return {
            "checks": checks,
            "no_clock": checks.get("no_clock", {}).get("count", 0),
            "unconstrained_inputs": checks.get("no_input_delay", {}).get("count", 0),
            "unconstrained_outputs": checks.get("no_output_delay", {}).get("count", 0),
            "has_issues": any(v["count"] > 0 for v in checks.values()),
        }

    @staticmethod
    def _parse_report_methodology(raw: str) -> Dict[str, Any]:
        """Parse report_methodology -return_string into structured violation list.

        Returns {"total": int, "by_rule": {rule_id: count}, "violations": [{rule, message}]}.
        """
        import re as _re
        from collections import Counter
        violations = []
        # Each violation starts with a rule ID like "TIMING-6" or "PDRC-190"
        for m in _re.finditer(r"^([A-Z]+-\d+)\s+\[([^\]]+)\]", raw, _re.MULTILINE):
            violations.append({"rule": m.group(1), "message": m.group(2)})
        rule_counts = dict(Counter(v["rule"] for v in violations))
        return {
            "total": len(violations),
            "by_rule": rule_counts,
            "violations": violations[:100],
        }

    def _fetch_raw_reports(self) -> Dict[str, str]:
        self._ensure_design_open()
        reports = {
            "timing_report": self.send_server("report_timing_summary", timeout_ms=60000)["result"],
            "utilization_report": self.send_server("report_utilization", timeout_ms=60000)["result"],
            "drc_report": self.send_server("report_drc", timeout_ms=60000)["result"],
        }
        power_resp = self.send_server("report_power", timeout_ms=60000)
        if power_resp.get("ok"):
            reports["power_report"] = power_resp["result"]
        return reports

    def _collect_snapshot(self, label: Optional[str] = None) -> Dict[str, Any]:
        reports = self._fetch_raw_reports()
        timing = self.analyzer.parse_timing_summary(reports["timing_report"])
        utilization = self.analyzer.parse_utilization(reports["utilization_report"])
        clocks = self.analyzer.parse_clocks(reports["timing_report"])
        payload: Dict[str, Any] = {
            "label": label or f"snapshot-{_now()}",
            "created_at": _now(),
            "timing": self.analyzer.timing_to_dict(timing),
            "utilization": self.analyzer.utilization_to_dict(utilization),
            "clocks": self.analyzer.clocks_to_dict(clocks),
            "drc_excerpt": reports["drc_report"].splitlines()[:20],
        }
        if "power_report" in reports:
            payload["power"] = self.analyzer.power_to_dict(self.analyzer.parse_power_summary(reports["power_report"]))
        return payload

    def _filter_high_utilization(self, threshold: float, util_dict: Dict[str, Dict[str, float]]) -> Dict[str, Dict[str, float]]:
        return {
            name: values
            for name, values in util_dict.items()
            if values.get("util_percent", 0.0) >= threshold
        }

    @staticmethod
    def _safe_number(value: Any) -> float:
        if value is None:
            return 0.0
        return float(value)

    def _load_constraint_lines(self) -> List[str]:
        resp = self.send_server("list_constraint_files")
        if not resp.get("ok"):
            raise RuntimeError(resp.get("error", "Failed to list constraint files"))

        lines: List[str] = []
        for file_path in str(resp.get("result", "")).splitlines():
            if not file_path.strip():
                continue
            path = Path(file_path.strip())
            if path.exists():
                lines.extend(path.read_text(encoding="utf-8").splitlines())
        return lines

    def _build_constraint_line(self, args: Dict[str, Any]) -> str:
        ctype = args.get("type")
        if ctype == "clock":
            name = args.get("name", "clk")
            period = args.get("period")
            port = args.get("port", name)
            if not period:
                raise ValueError("add_timing_constraint type=clock requires period")
            return f"create_clock -name {name} -period {period} [get_ports {port}]"
        if ctype == "false_path":
            return f"set_false_path -from [get_pins {args['from']}] -to [get_pins {args['to']}]"
        if ctype == "input_delay":
            return f"set_input_delay -clock {args['clock']} {args['delay']} [get_ports {args['port']}]"
        if ctype == "output_delay":
            return f"set_output_delay -clock {args['clock']} {args['delay']} [get_ports {args['port']}]"
        raise ValueError(f"Unsupported constraint type: {ctype}")

    def _pick_constraint_target(self, args: Dict[str, Any]) -> Path:
        if "file" in args:
            return Path(str(args["file"])).expanduser().resolve()
        resp = self.send_server("list_constraint_files")
        if resp.get("ok"):
            files = [line.strip() for line in str(resp.get("result", "")).splitlines() if line.strip()]
            if files:
                return Path(files[0]).expanduser().resolve()
        raise ValueError("No constraint file available; pass args.file")

    def _snapshot_for_compare(self, args: Dict[str, Any], key: str) -> Dict[str, Any]:
        label = args.get(key)
        if label:
            return self._resolve_snapshot(str(label))
        return self._collect_snapshot()

    def _recent_snapshots(self, count: int = 2) -> List[Dict[str, Any]]:
        snapshots = list(self._load_snapshots().values())
        snapshots.sort(key=lambda item: int(item.get("created_at", 0)))
        return snapshots[-count:]

    def _handle_filtered_report_utilization(self, args: Dict[str, Any]) -> Dict[str, Any]:
        raw = self.send_server("report_utilization", timeout_ms=60000)["result"]
        util = self.analyzer.utilization_to_dict(self.analyzer.parse_utilization(raw))
        threshold = float(args.get("threshold", 80))
        if args.get("filter") == "high":
            util = self._filter_high_utilization(threshold, util)
        return {"ok": True, "result": util}

    def _handle_filtered_timing_summary(self, args: Dict[str, Any]) -> Dict[str, Any]:
        if args.get("raw") == "true":
            raw = self.send_server("report_timing_summary", timeout_ms=60000)["result"]
            return {"ok": True, "result": raw}

        max_paths = int(args.get("max_paths", 10))
        exclude_met_paths = args.get("exclude_met_paths") == "true"
        summary_only = args.get("summary_only") == "true"
        report_file = str(args["report_file"]) if "report_file" in args else None
        if args.get("violations_only") == "true":
            return self.handle("get_timing_violations", {"max_paths": max_paths})
        return self._build_compact_timing_result(
            max_paths=max_paths,
            summary_only=summary_only,
            exclude_met_paths=exclude_met_paths,
            report_file=report_file,
        )

    def _build_compact_timing_result(
        self,
        max_paths: int = 10,
        summary_only: bool = False,
        exclude_met_paths: bool = True,
        report_file: Optional[str] = None,
    ) -> Dict[str, Any]:
        design_opened = self._ensure_design_open()
        raw = self.send_server("report_timing_summary", timeout_ms=60000)["result"]
        if report_file:
            out = Path(report_file).expanduser().resolve()
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(raw, encoding="utf-8")
        summary = self.analyzer.timing_to_dict(self.analyzer.parse_timing_summary(raw))
        result: Dict[str, Any] = {"summary": summary}
        if report_file:
            result["report_file"] = str(Path(report_file).expanduser().resolve())
        if design_opened:
            result["design_opened"] = design_opened
        if not summary_only and (not summary.get("timing_met", False) or not exclude_met_paths):
            violation_raw = self.send_server(
                "report_timing_violations",
                {"max_paths": str(max_paths)},
                timeout_ms=60000,
            )["result"]
            source_report = violation_raw if violation_raw else raw
            violations = self.analyzer.violations_to_dict(
                self.analyzer.parse_timing_violations(source_report, max_paths=max(max_paths * 20, 200))
            )
            if exclude_met_paths:
                violations = [item for item in violations if float(item.get("slack", 0.0)) < 0]
            violations = violations[:max_paths]
            if violations:
                result["violations"] = violations
        return {"ok": True, "result": result}

    def handle(self, command: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if command in {"launch_synthesis", "launch_implementation"} and args.get("incremental") == "true":
            state = self._load_state()
            state["incremental"] = {
                "command": command,
                "enabled": True,
                "reference_run": args.get("reference_run"),
                "reference_checkpoint": args.get("reference_checkpoint"),
                "updated_at": _now(),
            }
            self._save_state(state)
            passthrough_args = dict(args)
            if command == "launch_synthesis":
                passthrough_args.pop("incremental", None)
                passthrough_args.pop("reference_run", None)
            response = self.send_server(command, {k: str(v) for k, v in passthrough_args.items()}, timeout_ms=120000)
            response.setdefault("elapsed_ms", 0)
            return response

        if command == "report_utilization" and ("filter" in args or "threshold" in args):
            return self._handle_filtered_report_utilization(args)
        if command == "report_timing_summary" and (
            "violations_only" in args or "max_paths" in args or "raw" in args or "summary_only" in args or
            "exclude_met_paths" in args or "report_file" in args or args.get("format") in {"json", "smart"}
        ):
            return self._handle_filtered_timing_summary(args)

        if command not in self.LOCAL_COMMANDS:
            return {}

        if command == "get_timing_summary":
            return self._build_compact_timing_result(
                max_paths=int(args.get("max_paths", 10)),
                summary_only=False,
                exclude_met_paths=True,
            )

        if command == "get_timing_violations":
            max_paths = int(args.get("max_paths", 10))
            design_opened = self._ensure_design_open()
            # Forward optional clock/path_group filters to the server
            server_args: Dict[str, Any] = {"max_paths": str(max_paths)}
            if "clocks" in args:
                server_args["clocks"] = str(args["clocks"])
            if "path_groups" in args:
                server_args["path_groups"] = str(args["path_groups"])
            raw = self.send_server("report_timing_violations", server_args, timeout_ms=60000)["result"]
            if not raw:
                raw = self.send_server("report_timing_summary", timeout_ms=60000)["result"]
            violations = self.analyzer.violations_to_dict(
                self.analyzer.parse_timing_violations(raw, max_paths=max(max_paths * 20, 200))
            )
            violations = [item for item in violations if float(item.get("slack", 0.0)) < 0]
            violations = violations[:max_paths]
            payload: Dict[str, Any] = {"max_paths": max_paths, "violations": violations}
            if design_opened:
                payload["design_opened"] = design_opened
            return {"ok": True, "result": payload}

        if command == "report_timing_by_clock":
            clock = args.get("clock")
            if not clock:
                raise ValueError("report_timing_by_clock requires args.clock")
            max_paths = int(args.get("max_paths", 10))
            design_opened = self._ensure_design_open()
            raw = self.send_server("report_timing_by_clock", {"clock": str(clock), "max_paths": str(max_paths)}, timeout_ms=60000)["result"]
            if args.get("format") == "json":
                violations = self.analyzer.violations_to_dict(
                    self.analyzer.parse_timing_violations(raw, max_paths=max_paths)
                )
                violations = [v for v in violations if float(v.get("slack", 0.0)) < 0]
                timing = self.analyzer.timing_to_dict(self.analyzer.parse_timing_summary(raw))
                clocks_parsed = self.analyzer.clocks_to_dict(self.analyzer.parse_clocks(raw))
                payload: Dict[str, Any] = {
                    "clock": clock,
                    "summary": timing,
                    "violations": violations,
                    "clocks": clocks_parsed,
                }
                if design_opened:
                    payload["design_opened"] = design_opened
                return {"ok": True, "result": payload}
            result: Dict[str, Any] = {"clock": clock, "report": raw}
            if design_opened:
                result["design_opened"] = design_opened
            return {"ok": True, "result": result}

        if command == "generate_all_reports":
            label = str(args.get("label", f"snapshot-{_now()}"))
            snapshot = self._collect_snapshot(label=label)
            if "output_dir" in args:
                out_dir = Path(str(args["output_dir"])).expanduser().resolve()
                out_dir.mkdir(parents=True, exist_ok=True)
                (out_dir / "reports.json").write_text(json.dumps(snapshot, indent=2, sort_keys=True), encoding="utf-8")
            self._store_snapshot(label, snapshot)
            return {"ok": True, "result": snapshot}

        if command == "report_power":
            self._ensure_design_open()
            power_resp = self.send_server("report_power", timeout_ms=60000)
            if not power_resp.get("ok"):
                raise RuntimeError(f"report_power failed: {power_resp.get('error', 'unknown error')}")
            raw = power_resp["result"]
            return {"ok": True, "result": self.analyzer.power_to_dict(self.analyzer.parse_power_summary(raw))}

        if command == "set_power_opt":
            strategy = str(args.get("strategy", "default"))
            state = self._load_state()
            state["power_strategy"] = strategy
            state["updated_at"] = _now()
            self._save_state(state)
            return {"ok": True, "result": {"strategy": strategy, "applied": False, "note": "Stored as bridge preference for future build orchestration."}}

        if command == "compare_power":
            baseline = self._snapshot_for_compare(args, "baseline")
            current = self._snapshot_for_compare(args, "current")
            if "power" not in baseline or "power" not in current:
                raise ValueError("Power data missing from one or both snapshots")
            _ps_keys = {"total_on_chip", "dynamic", "static", "effective_thetaja"}
            baseline_power = PowerSummary(**{k: v for k, v in baseline["power"].items() if k in _ps_keys})
            current_power = PowerSummary(**{k: v for k, v in current["power"].items() if k in _ps_keys})
            return {"ok": True, "result": self.analyzer.compare_power_summaries(baseline_power, current_power)}

        if command == "get_incremental_status":
            state = self._load_state()
            return {"ok": True, "result": state.get("incremental", {})}

        if command == "compare_timing":
            baseline = self._snapshot_for_compare(args, "baseline")
            current = self._snapshot_for_compare(args, "current")
            baseline_timing = baseline["timing"]
            current_timing = current["timing"]
            return {"ok": True, "result": {
                "baseline": baseline.get("label"),
                "current": current.get("label"),
                "timing": {
                    "wns_delta": self._safe_number(current_timing.get("wns")) - self._safe_number(baseline_timing.get("wns")),
                    "tns_delta": self._safe_number(current_timing.get("tns")) - self._safe_number(baseline_timing.get("tns")),
                    "failing_endpoints_delta": current_timing.get("failing_endpoints", 0) - baseline_timing.get("failing_endpoints", 0),
                },
            }}

        if command == "compare_utilization":
            baseline = self._snapshot_for_compare(args, "baseline")
            current = self._snapshot_for_compare(args, "current")
            result: Dict[str, Dict[str, float]] = {}
            for key, base_values in baseline["utilization"].items():
                cur_values = current["utilization"].get(key, {})
                result[key] = {
                    "used_delta": cur_values.get("used", 0) - base_values.get("used", 0),
                    "util_percent_delta": cur_values.get("util_percent", 0.0) - base_values.get("util_percent", 0.0),
                }
            return {"ok": True, "result": {"baseline": baseline.get("label"), "current": current.get("label"), "utilization": result}}

        if command == "list_timing_constraints":
            lines = [
                line.strip() for line in self._load_constraint_lines()
                if line.strip() and not line.strip().startswith("#") and any(
                    line.strip().startswith(head) for head in ("create_clock", "set_false_path", "set_input_delay", "set_output_delay")
                )
            ]
            return {"ok": True, "result": {"count": len(lines), "constraints": lines}}

        if command == "add_timing_constraint":
            line = self._build_constraint_line(args)
            target = self._pick_constraint_target(args)
            with target.open("a", encoding="utf-8") as fh:
                fh.write("\n" + line + "\n")
            return {"ok": True, "result": {"file": str(target), "constraint": line}}

        if command == "check_constraint_coverage":
            lines = self._load_constraint_lines()
            coverage = {
                "create_clock": sum(1 for line in lines if line.strip().startswith("create_clock")),
                "set_false_path": sum(1 for line in lines if line.strip().startswith("set_false_path")),
                "set_input_delay": sum(1 for line in lines if line.strip().startswith("set_input_delay")),
                "set_output_delay": sum(1 for line in lines if line.strip().startswith("set_output_delay")),
            }
            coverage["has_primary_clock"] = coverage["create_clock"] > 0
            return {"ok": True, "result": coverage}

        if command == "suggest_constraints":
            coverage = self.handle("check_constraint_coverage", {}).get("result", {})
            suggestions: List[str] = []

            # Fetch live clock info to build concrete suggestions
            clock_periods = self._get_clock_periods()

            if not coverage.get("has_primary_clock"):
                # Try to get port names for a more concrete suggestion
                ports_resp = self.send_server("list_ports", {"direction": "IN"})
                port_names = [p.strip() for p in str(ports_resp.get("result", "")).splitlines() if p.strip()]
                clk_candidates = [p for p in port_names if any(kw in p.lower() for kw in ("clk", "clock", "ck"))]
                if clk_candidates:
                    example_port = clk_candidates[0]
                    suggestions.append(
                        f"Add a primary clock: create_clock -name clk -period 10.0 [get_ports {example_port}]"
                    )
                else:
                    suggestions.append(
                        "Add a primary clock: create_clock -name clk -period <ns> [get_ports <clk_port>]"
                    )
            else:
                # Check if any clocks lack coverage
                for clk_name, period in clock_periods.items():
                    if clk_name not in " ".join(coverage.get("constraints", [])):
                        # Suggest input/output delays for the clock
                        if coverage.get("set_input_delay", 0) == 0:
                            suggestions.append(
                                f"Add set_input_delay for clock {clk_name} (period={period} ns): "
                                f"set_input_delay -clock {clk_name} [expr {{{period}*0.45}}] [get_ports <input_ports>]"
                            )
                        if coverage.get("set_output_delay", 0) == 0:
                            suggestions.append(
                                f"Add set_output_delay for clock {clk_name} (period={period} ns): "
                                f"set_output_delay -clock {clk_name} [expr {{{period}*0.45}}] [get_ports <output_ports>]"
                            )
                        break

            if coverage.get("set_input_delay", 0) == 0 and not any("set_input_delay" in s for s in suggestions):
                suggestions.append("Add set_input_delay constraints for timing-critical input ports.")
            if coverage.get("set_output_delay", 0) == 0 and not any("set_output_delay" in s for s in suggestions):
                suggestions.append("Add set_output_delay constraints for external output interfaces.")
            if coverage.get("set_false_path", 0) == 0:
                suggestions.append(
                    "Review CDC/reset paths and add set_false_path where they are intentionally asynchronous."
                )
            return {"ok": True, "result": {"coverage": coverage, "clocks": clock_periods, "suggestions": suggestions}}

        if command == "list_checkpoints":
            info = self.send_server("get_project_info")
            project_dir = None
            for line in str(info.get("result", "")).splitlines():
                if line.startswith("Directory: "):
                    project_dir = line.split(": ", 1)[1]
                    break
            if not project_dir:
                return {"ok": False, "error": "Could not determine project directory. Open a project first."}
            search_root = Path(project_dir).expanduser().resolve()
            checkpoints = [str(path) for path in sorted(search_root.rglob("*.dcp"))]
            return {"ok": True, "result": {"count": len(checkpoints), "checkpoints": checkpoints}}

        if command == "compare_checkpoints":
            baseline = _fingerprint_file(str(args["baseline"]))
            current = _fingerprint_file(str(args["current"]))
            return {"ok": True, "result": {
                "baseline": baseline,
                "current": current,
                "size_delta_bytes": current["size_bytes"] - baseline["size_bytes"],
                "same_content": baseline["sha256"] == current["sha256"],
            }}

        if command == "set_language":
            language = str(args.get("lang", "en_US"))
            state = self._load_state()
            state["language"] = language
            state["updated_at"] = _now()
            self._save_state(state)
            return {"ok": True, "result": {"lang": language}}

        if command == "get_build_stats":
            history = self._load_history()
            latest = {
                "synthesis_time_ms": None,
                "implementation_time_ms": None,
                "bitstream_time_ms": None,
            }
            for entry in reversed(history):
                if latest["synthesis_time_ms"] is None and entry["command"] == "wait_synthesis":
                    latest["synthesis_time_ms"] = entry.get("elapsed_ms")
                if latest["implementation_time_ms"] is None and entry["command"] == "wait_implementation":
                    latest["implementation_time_ms"] = entry.get("elapsed_ms")
                if latest["bitstream_time_ms"] is None and entry["command"] == "generate_bitstream":
                    latest["bitstream_time_ms"] = entry.get("elapsed_ms")
            return {"ok": True, "result": latest}

        if command == "analyze_build_trends":
            history = [entry for entry in self._load_history() if entry["command"] in {"wait_synthesis", "wait_implementation", "generate_bitstream"}]
            commits = int(args.get("commits", 10))
            recent = history[-commits:]
            grouped: Dict[str, List[int]] = {"wait_synthesis": [], "wait_implementation": [], "generate_bitstream": []}
            for entry in recent:
                elapsed = entry.get("elapsed_ms")
                if isinstance(elapsed, int):
                    grouped[entry["command"]].append(elapsed)
            averages = {
                "synthesis_avg_ms": int(sum(grouped["wait_synthesis"]) / len(grouped["wait_synthesis"])) if grouped["wait_synthesis"] else None,
                "implementation_avg_ms": int(sum(grouped["wait_implementation"]) / len(grouped["wait_implementation"])) if grouped["wait_implementation"] else None,
                "bitstream_avg_ms": int(sum(grouped["generate_bitstream"]) / len(grouped["generate_bitstream"])) if grouped["generate_bitstream"] else None,
                "samples": len(recent),
            }
            return {"ok": True, "result": averages}

        if command == "compare_last_two_builds":
            snapshots = self._recent_snapshots(2)
            if len(snapshots) < 2:
                raise ValueError("Need at least two snapshots. Run generate_all_reports twice or complete two implementation runs.")
            baseline, current = snapshots[0], snapshots[1]
            return {"ok": True, "result": {
                "baseline": baseline.get("label"),
                "current": current.get("label"),
                "timing": {
                    "wns_delta": self._safe_number(current["timing"].get("wns")) - self._safe_number(baseline["timing"].get("wns")),
                    "tns_delta": self._safe_number(current["timing"].get("tns")) - self._safe_number(baseline["timing"].get("tns")),
                    "failing_endpoints_delta": current["timing"].get("failing_endpoints", 0) - baseline["timing"].get("failing_endpoints", 0),
                },
                "utilization": self.handle("compare_utilization", {"baseline": baseline.get("label"), "current": current.get("label")})["result"]["utilization"],
            }}

        if command == "timing_trend":
            last_n = int(args.get("last_n", 5))
            snapshots = self._recent_snapshots(last_n)
            trend = []
            for snap in snapshots:
                timing = snap.get("timing", {})
                util = snap.get("utilization", {})
                trend.append({
                    "label": snap.get("label"),
                    "created_at": snap.get("created_at"),
                    "wns": timing.get("wns"),
                    "tns": timing.get("tns"),
                    "failing_endpoints": timing.get("failing_endpoints"),
                    "lut_util_percent": util.get("luts", {}).get("util_percent"),
                })
            return {"ok": True, "result": {"count": len(trend), "trend": trend}}

        if command == "diagnose_timing_violation":
            max_paths = int(args.get("path_index", 0)) + 1
            violations = self.handle("get_timing_violations", {"max_paths": max_paths})["result"]["violations"]
            index = int(args.get("path_index", 0))
            if index >= len(violations):
                raise ValueError(f"Violation index {index} out of range")
            violation = violations[index]
            slack = float(violation["slack"])
            path_group = str(violation.get("path_group", ""))
            path_type = str(violation.get("path_type", ""))
            source = str(violation.get("source", ""))
            destination = str(violation.get("destination", ""))

            # Severity relative to the clock period of the failing path group.
            # Falls back to absolute thresholds if clock period is unavailable.
            clock_periods = self._get_clock_periods()
            period = clock_periods.get(path_group)
            if period and period > 0:
                relative_pct = abs(slack) / period * 100.0
                if relative_pct > 20.0:
                    severity = "critical"
                elif relative_pct > 8.0:
                    severity = "moderate"
                else:
                    severity = "minor"
                period_note = f" ({relative_pct:.1f}% of {period} ns period)"
            else:
                severity = "critical" if slack < -2.0 else "moderate" if slack < -0.5 else "minor"
                period_note = ""

            suggestions = []
            if severity == "critical":
                suggestions.append(
                    f"Critical violation ({slack:.3f} ns{period_note}): add pipeline registers to break this long combinational path."
                )
                suggestions.append("Use report_timing to locate the deepest combinational segment and insert registers there.")
            elif severity == "moderate":
                suggestions.append(
                    f"Moderate violation ({slack:.3f} ns{period_note}): try improving placement and reducing fanout on the failing path."
                )
                suggestions.append("Consider synthesis strategies such as 'AreaOptimized_high' or 'AlternateRoutability'.")
            else:
                suggestions.append(
                    f"Minor violation ({slack:.3f} ns{period_note}): review clock period or add a Pblock to tighten placement."
                )
            if "hold" in path_type.lower():
                suggestions.append("Hold violation detected: add delay buffers or check clock skew between source and destination.")
            if source:
                suggestions.append(f"Inspect source logic cone starting at: '{source}'.")
            if destination:
                suggestions.append(f"Inspect destination register: '{destination}'.")
            if path_group and path_group not in {"(none)", ""}:
                suggestions.append(f"Check for excessive fanout or unbalanced CDC paths within clock domain '{path_group}'.")
            improvement_range = "1.0-3.0" if severity == "critical" else "0.5-1.5" if severity == "moderate" else "0.1-0.5"
            result_payload: Dict[str, Any] = {
                "severity": severity,
                "issue": f"Timing violation on path group '{path_group}' ({path_type})",
                "path": violation,
                "suggestions": suggestions,
                "estimated_improvement": f"{improvement_range} ns depending on logic depth and routing.",
            }
            if period:
                result_payload["clock_period_ns"] = period
            return {"ok": True, "result": result_payload}

        # ── ov4: wait_synthesis / wait_implementation (polling) ──────────────────
        if command in {"wait_synthesis", "wait_implementation"}:
            poll_interval_ms = int(args.get("poll_interval_ms", 5000))
            timeout_ms = int(args.get("timeout_ms", 3600000))  # 1-hour safety ceiling
            status_cmd = (
                "get_synthesis_status" if command == "wait_synthesis"
                else "get_implementation_status"
            )
            start = time.time()
            deadline = start + timeout_ms / 1000.0
            last_status = ""
            while True:
                resp = self.send_server(status_cmd)
                if not resp.get("ok"):
                    return {"ok": False, "error": resp.get("error", "status check failed")}
                last_status = str(resp.get("result", ""))
                done = any(kw in last_status for kw in ("Complete", "Error", "Failed", "Aborted", "assert"))
                if done:
                    elapsed = int((time.time() - start) * 1000)
                    return {"ok": True, "result": last_status, "elapsed_ms": elapsed}
                remaining = deadline - time.time()
                if remaining <= 0:
                    return {
                        "ok": False,
                        "error": f"Timeout after {timeout_ms} ms. Last status: {last_status}",
                    }
                time.sleep(min(poll_interval_ms / 1000.0, remaining))

        # ── ov4: get_last_timing_summary (snapshot-based, no Vivado call) ────────
        if command == "get_last_timing_summary":
            snapshots = list(self._load_snapshots().values())
            if not snapshots:
                return {
                    "ok": False,
                    "error": "No snapshots available. Complete an implementation run or call generate_all_reports first.",
                }
            snapshots.sort(key=lambda s: int(s.get("created_at", 0)))
            last = snapshots[-1]
            return {
                "ok": True,
                "result": {
                    "label": last.get("label"),
                    "created_at": last.get("created_at"),
                    "timing": last.get("timing", {}),
                    "clocks": last.get("clocks", []),
                },
            }

        # ── ov4: check_timing ─────────────────────────────────────────────────────
        if command == "check_timing":
            design_opened = self._ensure_design_open()
            resp = self.send_server("check_timing", timeout_ms=30000)
            if not resp.get("ok"):
                return resp
            raw = str(resp.get("result", ""))
            if args.get("format") == "json":
                parsed = self._parse_check_timing(raw)
                if design_opened:
                    parsed["design_opened"] = design_opened
                return {"ok": True, "result": parsed}
            result: Dict[str, Any] = {"report": raw}
            if design_opened:
                result["design_opened"] = design_opened
            return {"ok": True, "result": result}

        # ── ov4: report_methodology ───────────────────────────────────────────────
        if command == "report_methodology":
            design_opened = self._ensure_design_open()
            resp = self.send_server("report_methodology", timeout_ms=60000)
            if not resp.get("ok"):
                return resp
            raw = str(resp.get("result", ""))
            if args.get("format") == "json":
                parsed = self._parse_report_methodology(raw)
                if design_opened:
                    parsed["design_opened"] = design_opened
                return {"ok": True, "result": parsed}
            result2: Dict[str, Any] = {"report": raw}
            if design_opened:
                result2["design_opened"] = design_opened
            return {"ok": True, "result": result2}

        raise ValueError(f"Unsupported local command: {command}")


def maybe_handle_local_command(
    command: str,
    args_text: str,
    paths: Dict[str, Path],
    config: Dict[str, Any],
    runtime: Dict[str, Any],
    send_server,
) -> Optional[Dict[str, Any]]:
    """Return a synthetic response for local extension commands."""
    try:
        args = _parse_args(args_text)
    except ValueError as exc:
        return {"ok": False, "error": str(exc), "result": None}

    handler = BridgeExtensions(paths, config, runtime, send_server)
    try:
        result = handler.handle(command, args)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc), "result": None}

    if not result:
        return None
    result.setdefault("elapsed_ms", 0)
    return result


def record_history(
    command: str,
    args_text: str,
    response: Dict[str, Any],
    paths: Dict[str, Path],
    config: Dict[str, Any],
    runtime: Dict[str, Any],
    send_server,
) -> None:
    """Persist lightweight build history."""
    try:
        args = _parse_args(args_text)
    except ValueError:
        args = {}
    handler = BridgeExtensions(paths, config, runtime, send_server)
    handler.record_history(command, args, response)
