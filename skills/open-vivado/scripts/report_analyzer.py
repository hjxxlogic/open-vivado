#!/usr/bin/env python3
"""Vivado report analyzer - Extract key information from synthesis, implementation, and timing reports."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class UtilizationSummary:
    """Resource utilization summary."""
    luts: Tuple[int, int, float]  # (used, available, util%)
    ffs: Tuple[int, int, float]   # (used, available, util%)
    bram: Tuple[int, int, float]  # (used, available, util%)
    dsp: Tuple[int, int, float]   # (used, available, util%)
    io: Tuple[int, int, float]    # (used, available, util%)
    bufg: Tuple[int, int, float]  # (used, available, util%)


@dataclass
class TimingSummary:
    """Timing analysis summary."""
    wns: Optional[float]  # Worst Negative Slack (setup)
    tns: Optional[float]  # Total Negative Slack (setup)
    whs: Optional[float]  # Worst Hold Slack
    ths: Optional[float]  # Total Hold Slack
    wpws: Optional[float] # Worst Pulse Width Slack
    failing_endpoints: int
    total_endpoints: int


@dataclass
class CriticalPath:
    """Critical timing path information."""
    slack: float
    source: str
    destination: str
    logic_delay: float
    route_delay: float
    total_delay: float


@dataclass
class ClockSummary:
    """Clock domain summary."""
    name: str
    period: float
    frequency: float
    waveform: str


@dataclass
class PowerSummary:
    """Power summary."""
    total_on_chip: Optional[float]
    dynamic: Optional[float]
    static: Optional[float]
    effective_thetaja: Optional[float]


@dataclass
class TimingViolation:
    """Timing violation path summary."""
    slack: float
    path_group: str
    path_type: str
    source: str
    destination: str


class VivadoReportAnalyzer:
    """Analyze Vivado reports and extract key information."""

    @staticmethod
    def parse_utilization(report: str) -> UtilizationSummary:
        """Parse utilization report and extract key metrics."""

        def extract_resource(pattern: str, report: str) -> Tuple[int, int, float]:
            """Extract resource usage (used, available, util%)."""
            match = re.search(pattern, report, re.MULTILINE)
            if match:
                used = int(match.group(1).replace(',', ''))
                avail = int(match.group(2).replace(',', ''))
                util = float(match.group(3))
                return (used, avail, util)
            return (0, 0, 0.0)

        # Extract LUTs
        luts = extract_resource(
            r'Slice LUTs[*\s]*\|\s*(\d+(?:,\d+)?)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+(?:,\d+)?)\s*\|\s*([\d.]+)',
            report
        )

        # Extract FFs (Registers)
        ffs = extract_resource(
            r'Slice Registers\s*\|\s*(\d+(?:,\d+)?)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+(?:,\d+)?)\s*\|\s*([\d.]+)',
            report
        )

        # Extract BRAM
        bram = extract_resource(
            r'Block RAM Tile\s*\|\s*(\d+(?:,\d+)?)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+(?:,\d+)?)\s*\|\s*([\d.]+)',
            report
        )

        # Extract DSP
        dsp = extract_resource(
            r'DSPs\s*\|\s*(\d+(?:,\d+)?)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+(?:,\d+)?)\s*\|\s*([\d.]+)',
            report
        )

        # Extract I/O
        io = extract_resource(
            r'Bonded IOB\s*\|\s*(\d+(?:,\d+)?)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+(?:,\d+)?)\s*\|\s*([\d.]+)',
            report
        )

        # Extract BUFG
        bufg = extract_resource(
            r'BUFG\s*\|\s*(\d+(?:,\d+)?)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(\d+(?:,\d+)?)\s*\|\s*([\d.]+)',
            report
        )

        return UtilizationSummary(
            luts=luts,
            ffs=ffs,
            bram=bram,
            dsp=dsp,
            io=io,
            bufg=bufg
        )

    @staticmethod
    def parse_timing_summary(report: str) -> TimingSummary:
        """Parse timing summary report and extract key metrics."""

        def to_float(token: str) -> Optional[float]:
            token = token.strip()
            if token.upper() == "N/A":
                return None
            try:
                return float(token)
            except ValueError:
                return None

        def extract_triplet(header_pattern: str) -> Tuple[Optional[float], Optional[float], Optional[float]]:
            lines = report.splitlines()
            number_row = re.compile(r"^\s*(N/A|[-+]?\d+(?:\.\d+)?)\s+(N/A|[-+]?\d+(?:\.\d+)?)\s+(N/A|[-+]?\d+(?:\.\d+)?)\s*$")
            for idx, line in enumerate(lines):
                if not re.search(header_pattern, line):
                    continue
                for probe in range(idx + 1, min(idx + 8, len(lines))):
                    candidate = lines[probe].strip()
                    if not candidate:
                        continue
                    # Skip divider rows like "-------  -------  -------"
                    if re.fullmatch(r"[-\s]+", candidate):
                        continue
                    match = number_row.match(candidate)
                    if not match:
                        continue
                    return (to_float(match.group(1)), to_float(match.group(2)), to_float(match.group(3)))
            return (None, None, None)

        def extract_named_metric(names: List[str]) -> Optional[float]:
            for name in names:
                match = re.search(rf"{name}\s*[:=]\s*([-+]?\d+(?:\.\d+)?|N/A)", report, re.IGNORECASE)
                if match:
                    return to_float(match.group(1))
            return None

        wns, whs, wpws = extract_triplet(r"WNS\(ns\).*WHS\(ns\).*WPWS\(ns\)")
        tns, ths, _tpws = extract_triplet(r"TNS\(ns\).*THS\(ns\).*TPWS\(ns\)")

        if wns is None:
            wns = extract_named_metric([r"WNS\(ns\)", r"Worst Negative Slack"])
        if tns is None:
            tns = extract_named_metric([r"TNS\(ns\)", r"Total Negative Slack"])
        if whs is None:
            whs = extract_named_metric([r"WHS\(ns\)", r"Worst Hold Slack"])
        if ths is None:
            ths = extract_named_metric([r"THS\(ns\)", r"Total Hold Slack"])
        if wpws is None:
            wpws = extract_named_metric([r"WPWS\(ns\)", r"Worst Pulse Width Slack"])

        # Extract failing endpoints
        failing_match = re.search(r"Failing Endpoints\s*:\s*([\d,]+)", report)
        failing_endpoints = int(failing_match.group(1).replace(",", "")) if failing_match else 0

        # Extract total endpoints
        total_match = re.search(r"Total Endpoints\s*:\s*([\d,]+)", report)
        total_endpoints = int(total_match.group(1).replace(",", "")) if total_match else 0

        def parse_summary_rows(label: str) -> List[Tuple[int, Optional[float], Optional[float]]]:
            pattern = re.compile(
                rf"{label}\s*:\s*(?P<fe>\d+|NA)\s+Failing Endpoints,\s+Worst Slack\s+(?P<ws>[-+]?\d+(?:\.\d+)?|NA)\s*ns?,\s+Total Violation\s+(?P<tv>[-+]?\d+(?:\.\d+)?|NA)\s*ns?",
                re.IGNORECASE,
            )
            rows: List[Tuple[int, Optional[float], Optional[float]]] = []
            for match in pattern.finditer(report):
                fe_raw = match.group("fe").upper()
                ws_raw = match.group("ws").upper()
                tv_raw = match.group("tv").upper()
                fe = int(fe_raw) if fe_raw != "NA" else 0
                ws = None if ws_raw == "NA" else float(match.group("ws"))
                tv = None if tv_raw == "NA" else float(match.group("tv"))
                rows.append((fe, ws, tv))
            return rows

        setup_rows = parse_summary_rows("Setup")
        hold_rows = parse_summary_rows("Hold")
        pulse_rows = parse_summary_rows("PW")

        if wns is None and setup_rows:
            setup_slacks = [row[1] for row in setup_rows if row[1] is not None]
            if setup_slacks:
                wns = min(setup_slacks)
        if tns is None and setup_rows:
            setup_tns = [row[2] for row in setup_rows if row[2] is not None]
            if setup_tns:
                tns = min(setup_tns)
        if whs is None and hold_rows:
            hold_slacks = [row[1] for row in hold_rows if row[1] is not None]
            if hold_slacks:
                whs = min(hold_slacks)
        if ths is None and hold_rows:
            hold_tns = [row[2] for row in hold_rows if row[2] is not None]
            if hold_tns:
                ths = min(hold_tns)
        if wpws is None and pulse_rows:
            pulse_slacks = [row[1] for row in pulse_rows if row[1] is not None]
            if pulse_slacks:
                wpws = min(pulse_slacks)
        if failing_endpoints == 0 and setup_rows:
            failing_endpoints = max(row[0] for row in setup_rows)

        return TimingSummary(
            wns=wns,
            tns=tns,
            whs=whs,
            ths=ths,
            wpws=wpws,
            failing_endpoints=failing_endpoints,
            total_endpoints=total_endpoints
        )

    @staticmethod
    def parse_power_summary(report: str) -> PowerSummary:
        """Parse power report and extract top-level metrics."""

        def extract_float(pattern: str) -> Optional[float]:
            match = re.search(pattern, report, re.MULTILINE)
            if not match:
                return None
            return float(match.group(1))

        total_on_chip = extract_float(r"Total On-Chip Power \(W\)\s*\|\s*([\d.]+)")
        dynamic = extract_float(r"Dynamic \(W\)\s*\|\s*([\d.]+)")
        static = extract_float(r"Device Static \(W\)\s*\|\s*([\d.]+)")
        effective_thetaja = extract_float(r"Effective \u0398JA \(C/W\)\s*\|\s*([\d.]+)")

        return PowerSummary(
            total_on_chip=total_on_chip,
            dynamic=dynamic,
            static=static,
            effective_thetaja=effective_thetaja,
        )

    @staticmethod
    def parse_critical_paths(report: str, max_paths: int = 5) -> List[CriticalPath]:
        """Parse critical timing paths from detailed timing report."""
        paths = []

        # Pattern to match timing path sections
        path_pattern = r'Slack \(.*?\)\s*:\s*([-\d.]+)ns.*?Source:\s*([^\n]+).*?Destination:\s*([^\n]+)'

        for match in re.finditer(path_pattern, report, re.DOTALL):
            slack = float(match.group(1))
            source = match.group(2).strip()
            destination = match.group(3).strip()

            # Extract delay information from the path section
            path_section = match.group(0)
            logic_match = re.search(r'Logic Delay:\s*([\d.]+)ns', path_section)
            route_match = re.search(r'Route Delay:\s*([\d.]+)ns', path_section)

            logic_delay = float(logic_match.group(1)) if logic_match else 0.0
            route_delay = float(route_match.group(1)) if route_match else 0.0
            total_delay = logic_delay + route_delay

            paths.append(CriticalPath(
                slack=slack,
                source=source,
                destination=destination,
                logic_delay=logic_delay,
                route_delay=route_delay,
                total_delay=total_delay
            ))

            if len(paths) >= max_paths:
                break

        return paths

    @staticmethod
    def parse_timing_violations(report: str, max_paths: int = 10) -> List[TimingViolation]:
        """Parse violation-oriented timing reports."""
        violations: List[TimingViolation] = []
        block_pattern = re.compile(
            r"Path Group:\s*(?P<group>[^\n]+).*?"
            r"Path Type:\s*(?P<ptype>[^\n]+).*?"
            r"Slack\s*\((?P<state>[^)]*)\)\s*:\s*(?P<slack>[-+]?\d+(?:\.\d+)?)\s*ns.*?"
            r"Source:\s*(?P<source>[^\n]+).*?"
            r"Destination:\s*(?P<dest>[^\n]+)",
            re.DOTALL,
        )
        for match in block_pattern.finditer(report):
            slack = float(match.group("slack"))
            state = match.group("state").upper()
            if "VIOLATED" not in state and slack >= 0:
                continue
            violations.append(TimingViolation(
                slack=slack,
                path_group=match.group("group").strip(),
                path_type=match.group("ptype").strip(),
                source=match.group("source").strip(),
                destination=match.group("dest").strip(),
            ))
            if len(violations) >= max_paths:
                return violations
        if violations:
            return violations

        # Fallback for condensed reports that do not repeat full headers per path.
        for section in re.split(r"\n(?=Slack\s*\()", report):
            slack_match = re.search(r"Slack\s*\(([^)]*)\)\s*:\s*([-\d.]+)\s*ns", section)
            if not slack_match:
                continue
            state = slack_match.group(1).upper()
            slack_value = float(slack_match.group(2))
            if "VIOLATED" not in state and slack_value >= 0:
                continue
            group_match = re.search(r"Path Group:\s*([^\n]+)", section)
            type_match = re.search(r"Path Type:\s*([^\n]+)", section)
            source_match = re.search(r"Source:\s*([^\n]+)", section)
            dest_match = re.search(r"Destination:\s*([^\n]+)", section)
            violations.append(TimingViolation(
                slack=slack_value,
                path_group=(group_match.group(1).strip() if group_match else "unknown"),
                path_type=(type_match.group(1).strip() if type_match else "unknown"),
                source=(source_match.group(1).strip() if source_match else "unknown"),
                destination=(dest_match.group(1).strip() if dest_match else "unknown"),
            ))
            if len(violations) >= max_paths:
                break

        return violations

    @staticmethod
    def parse_clocks(report: str) -> List[ClockSummary]:
        """Parse clock summary table from report_timing_summary output."""
        clocks = []

        cs_match = re.search(r'Clock Summary', report, re.IGNORECASE)
        if not cs_match:
            return clocks

        tail = report[cs_match.start():]
        lines = tail.splitlines()

        header_idx: Optional[int] = None
        for i, line in enumerate(lines):
            if re.search(r'\bPeriod\b', line, re.IGNORECASE):
                header_idx = i
                break
        if header_idx is None:
            return clocks

        for line in lines[header_idx + 1:]:
            stripped = line.strip()
            if not stripped:
                break
            if re.fullmatch(r'[-\s|]+', stripped):
                continue
            if re.search(r'\bPeriod\b|\bWaveform\b|\bFrequency\b', stripped, re.IGNORECASE):
                continue

            parts = stripped.split()
            if not parts:
                continue
            name = parts[0]

            waveform_match = re.search(r'\{([^}]*)\}', stripped)
            waveform = waveform_match.group(0) if waveform_match else "N/A"

            rest = re.sub(r'\{[^}]*\}', '', stripped[len(name):])
            float_matches = re.findall(r'(?<!\d)([\d]+\.[\d]+)(?!\d)', rest)
            if not float_matches:
                continue
            period = float(float_matches[0])
            if period <= 0:
                continue
            frequency = round(1000.0 / period, 3)

            clocks.append(ClockSummary(
                name=name,
                period=period,
                frequency=frequency,
                waveform=waveform,
            ))

        return clocks

    @staticmethod
    def format_utilization(util: UtilizationSummary) -> str:
        """Format utilization summary for AI consumption."""
        lines = [
            "=== Resource Utilization ===",
            f"LUTs:  {util.luts[0]:6d} / {util.luts[1]:6d} ({util.luts[2]:5.2f}%)",
            f"FFs:   {util.ffs[0]:6d} / {util.ffs[1]:6d} ({util.ffs[2]:5.2f}%)",
            f"BRAM:  {util.bram[0]:6d} / {util.bram[1]:6d} ({util.bram[2]:5.2f}%)",
            f"DSP:   {util.dsp[0]:6d} / {util.dsp[1]:6d} ({util.dsp[2]:5.2f}%)",
            f"I/O:   {util.io[0]:6d} / {util.io[1]:6d} ({util.io[2]:5.2f}%)",
            f"BUFG:  {util.bufg[0]:6d} / {util.bufg[1]:6d} ({util.bufg[2]:5.2f}%)",
        ]
        return "\n".join(lines)

    @staticmethod
    def format_timing(timing: TimingSummary) -> str:
        """Format timing summary for AI consumption."""

        def fmt_slack(value: Optional[float]) -> str:
            return f"{value:7.3f}" if value is not None else "    N/A"

        status = "✓ PASS" if (timing.wns is None or timing.wns >= 0) and timing.failing_endpoints == 0 else "✗ FAIL"

        lines = [
            "=== Timing Summary ===",
            f"Status: {status}",
            f"WNS:  {fmt_slack(timing.wns)} ns  (Worst Negative Slack - Setup)",
            f"TNS:  {fmt_slack(timing.tns)} ns  (Total Negative Slack - Setup)",
            f"WHS:  {fmt_slack(timing.whs)} ns  (Worst Hold Slack)",
            f"THS:  {fmt_slack(timing.ths)} ns  (Total Hold Slack)",
            f"WPWS: {fmt_slack(timing.wpws)} ns  (Worst Pulse Width Slack)",
            f"Failing Endpoints: {timing.failing_endpoints} / {timing.total_endpoints}",
        ]

        if timing.wns is not None and timing.wns < 0:
            lines.append(f"\n⚠ Setup timing violation: {abs(timing.wns):.3f} ns")
        if timing.whs is not None and timing.whs < 0:
            lines.append(f"⚠ Hold timing violation: {abs(timing.whs):.3f} ns")

        return "\n".join(lines)

    @staticmethod
    def format_critical_paths(paths: List[CriticalPath]) -> str:
        """Format critical paths for AI consumption."""
        if not paths:
            return "=== Critical Paths ===\nNo critical paths found."

        lines = ["=== Critical Paths (Top 5) ==="]
        for i, path in enumerate(paths, 1):
            lines.append(f"\nPath {i}:")
            lines.append(f"  Slack:       {path.slack:7.3f} ns")
            lines.append(f"  Source:      {path.source}")
            lines.append(f"  Destination: {path.destination}")
            lines.append(f"  Logic Delay: {path.logic_delay:7.3f} ns")
            lines.append(f"  Route Delay: {path.route_delay:7.3f} ns")
            lines.append(f"  Total Delay: {path.total_delay:7.3f} ns")

        return "\n".join(lines)

    @staticmethod
    def format_clocks(clocks: List[ClockSummary]) -> str:
        """Format clock summary for AI consumption."""
        if not clocks:
            return "=== Clock Domains ===\nNo clocks found."

        lines = ["=== Clock Domains ==="]
        for clock in clocks:
            lines.append(f"{clock.name}:")
            lines.append(f"  Period:    {clock.period:7.3f} ns")
            lines.append(f"  Frequency: {clock.frequency:7.2f} MHz")

        return "\n".join(lines)

    @staticmethod
    def format_power(power: PowerSummary) -> str:
        """Format power summary for AI consumption."""
        def fmt(value: Optional[float]) -> str:
            return f"{value:.3f}" if value is not None else "N/A"

        return "\n".join([
            "=== Power Summary ===",
            f"Total On-Chip Power: {fmt(power.total_on_chip)} W",
            f"Dynamic Power:       {fmt(power.dynamic)} W",
            f"Device Static Power: {fmt(power.static)} W",
            f"Effective ThetaJA:   {fmt(power.effective_thetaja)} C/W",
        ])

    @staticmethod
    def utilization_to_dict(util: UtilizationSummary) -> Dict[str, Dict[str, float]]:
        """Convert utilization summary to a JSON-friendly dict."""
        return {
            "luts": {"used": util.luts[0], "available": util.luts[1], "util_percent": util.luts[2]},
            "ffs": {"used": util.ffs[0], "available": util.ffs[1], "util_percent": util.ffs[2]},
            "bram": {"used": util.bram[0], "available": util.bram[1], "util_percent": util.bram[2]},
            "dsp": {"used": util.dsp[0], "available": util.dsp[1], "util_percent": util.dsp[2]},
            "io": {"used": util.io[0], "available": util.io[1], "util_percent": util.io[2]},
            "bufg": {"used": util.bufg[0], "available": util.bufg[1], "util_percent": util.bufg[2]},
        }

    @staticmethod
    def timing_to_dict(timing: TimingSummary) -> Dict[str, Any]:
        """Convert timing summary to a JSON-friendly dict."""
        payload = asdict(timing)
        payload["timing_met"] = (timing.wns is None or timing.wns >= 0) and timing.failing_endpoints == 0
        return payload

    @staticmethod
    def clocks_to_dict(clocks: List[ClockSummary]) -> List[Dict[str, Any]]:
        """Convert clock summaries to a JSON-friendly list."""
        return [asdict(clock) for clock in clocks]

    @staticmethod
    def power_to_dict(power: PowerSummary) -> Dict[str, Any]:
        """Convert power summary to a JSON-friendly dict."""
        return asdict(power)

    @staticmethod
    def violations_to_dict(violations: List[TimingViolation]) -> List[Dict[str, Any]]:
        """Convert timing violations to a JSON-friendly list."""
        return [asdict(violation) for violation in violations]

    @staticmethod
    def compare_timing_summaries(baseline: TimingSummary, current: TimingSummary) -> Dict[str, Optional[float]]:
        """Compare two timing summaries."""
        def delta(cur: Optional[float], base: Optional[float]) -> Optional[float]:
            if cur is None or base is None:
                return None
            return cur - base

        return {
            "wns_delta": delta(current.wns, baseline.wns),
            "tns_delta": delta(current.tns, baseline.tns),
            "whs_delta": delta(current.whs, baseline.whs),
            "ths_delta": delta(current.ths, baseline.ths),
            "wpws_delta": delta(current.wpws, baseline.wpws),
            "failing_endpoints_delta": current.failing_endpoints - baseline.failing_endpoints,
        }

    @staticmethod
    def compare_power_summaries(baseline: PowerSummary, current: PowerSummary) -> Dict[str, Optional[float]]:
        """Compare two power summaries."""
        def delta(cur: Optional[float], base: Optional[float]) -> Optional[float]:
            if cur is None or base is None:
                return None
            return cur - base

        return {
            "total_on_chip_delta": delta(current.total_on_chip, baseline.total_on_chip),
            "dynamic_delta": delta(current.dynamic, baseline.dynamic),
            "static_delta": delta(current.static, baseline.static),
            "effective_thetaja_delta": delta(current.effective_thetaja, baseline.effective_thetaja),
        }

    @staticmethod
    def compare_utilization_summaries(baseline: UtilizationSummary, current: UtilizationSummary) -> Dict[str, Dict[str, float]]:
        """Compare two utilization summaries."""
        def build_delta(cur: Tuple[int, int, float], base: Tuple[int, int, float]) -> Dict[str, float]:
            return {
                "used_delta": cur[0] - base[0],
                "available_delta": cur[1] - base[1],
                "util_percent_delta": cur[2] - base[2],
            }

        return {
            "luts": build_delta(current.luts, baseline.luts),
            "ffs": build_delta(current.ffs, baseline.ffs),
            "bram": build_delta(current.bram, baseline.bram),
            "dsp": build_delta(current.dsp, baseline.dsp),
            "io": build_delta(current.io, baseline.io),
            "bufg": build_delta(current.bufg, baseline.bufg),
        }

    @classmethod
    def analyze_synthesis(cls, report: str) -> str:
        """Analyze synthesis report and return key information."""
        util = cls.parse_utilization(report)

        output = [
            "# Synthesis Analysis",
            "",
            cls.format_utilization(util),
            "",
        ]

        # Check for resource bottlenecks
        warnings = []
        if util.luts[2] > 80:
            warnings.append(f"⚠ LUT utilization high: {util.luts[2]:.1f}%")
        if util.ffs[2] > 80:
            warnings.append(f"⚠ FF utilization high: {util.ffs[2]:.1f}%")
        if util.bram[2] > 80:
            warnings.append(f"⚠ BRAM utilization high: {util.bram[2]:.1f}%")
        if util.dsp[2] > 80:
            warnings.append(f"⚠ DSP utilization high: {util.dsp[2]:.1f}%")

        if warnings:
            output.append("=== Resource Warnings ===")
            output.extend(warnings)
            output.append("")

        return "\n".join(output)

    @classmethod
    def analyze_implementation(cls, report: str) -> str:
        """Analyze implementation report and return key information."""
        util = cls.parse_utilization(report)

        output = [
            "# Implementation Analysis",
            "",
            cls.format_utilization(util),
            "",
        ]

        return "\n".join(output)

    @classmethod
    def analyze_timing(cls, report: str) -> str:
        """Analyze timing report and return key information."""
        timing = cls.parse_timing_summary(report)
        paths = cls.parse_critical_paths(report, max_paths=5)
        clocks = cls.parse_clocks(report)

        output = [
            "# Timing Analysis",
            "",
            cls.format_timing(timing),
            "",
            cls.format_clocks(clocks),
            "",
            cls.format_critical_paths(paths),
            "",
        ]

        # Provide recommendations
        if timing.wns is not None and timing.wns < 0:
            output.append("=== Recommendations ===")
            output.append("Setup timing violations detected. Consider:")
            output.append("- Review critical paths and optimize logic")
            output.append("- Add pipeline stages to break long paths")
            output.append("- Adjust clock constraints if too aggressive")
            output.append("- Use timing-driven placement and routing")
            output.append("")

        if timing.whs is not None and timing.whs < 0:
            output.append("=== Hold Violations ===")
            output.append("Hold timing violations detected. Consider:")
            output.append("- Add delay cells or buffers")
            output.append("- Review clock domain crossings")
            output.append("- Check for combinational loops")
            output.append("")

        return "\n".join(output)

    @classmethod
    def analyze_power(cls, report: str) -> str:
        """Analyze power report and return key information."""
        power = cls.parse_power_summary(report)
        return "\n".join([
            "# Power Analysis",
            "",
            cls.format_power(power),
            "",
        ])

    @classmethod
    def analyze_all(cls, synth_report: str, impl_report: str, timing_report: str) -> str:
        """Analyze all reports and return comprehensive summary."""
        output = [
            "# Vivado Build Analysis",
            "=" * 60,
            "",
            cls.analyze_synthesis(synth_report),
            cls.analyze_implementation(impl_report),
            cls.analyze_timing(timing_report),
            "=" * 60,
        ]

        return "\n".join(output)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python report_analyzer.py <report_file>")
        print("   or: python report_analyzer.py synth <synth_report>")
        print("   or: python report_analyzer.py impl <impl_report>")
        print("   or: python report_analyzer.py timing <timing_report>")
        sys.exit(1)

    analyzer = VivadoReportAnalyzer()

    if sys.argv[1] == "synth":
        with open(sys.argv[2], 'r') as f:
            report = f.read()
        print(analyzer.analyze_synthesis(report))
    elif sys.argv[1] == "impl":
        with open(sys.argv[2], 'r') as f:
            report = f.read()
        print(analyzer.analyze_implementation(report))
    elif sys.argv[1] == "timing":
        with open(sys.argv[2], 'r') as f:
            report = f.read()
        print(analyzer.analyze_timing(report))
    else:
        with open(sys.argv[1], 'r') as f:
            report = f.read()
        # Auto-detect report type
        if "Utilization" in report:
            print(analyzer.analyze_synthesis(report))
        elif "Timing Summary" in report:
            print(analyzer.analyze_timing(report))
        else:
            print("Unknown report type")
