#!/usr/bin/env python3
"""Vivado report analyzer - Extract key information from synthesis, implementation, and timing reports."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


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

        def extract_slack(pattern: str) -> Optional[float]:
            """Extract slack value from report."""
            match = re.search(pattern, report, re.MULTILINE)
            if match:
                value = match.group(1).strip()
                if value == 'N/A':
                    return None
                return float(value)
            return None

        # Extract WNS (Worst Negative Slack)
        wns = extract_slack(r'WNS\(ns\)\s*WHS\(ns\)\s*WPWS\(ns\)\s*\n\s*([-\d.]+|N/A)')

        # Extract TNS (Total Negative Slack)
        tns = extract_slack(r'TNS\(ns\)\s*THS\(ns\)\s*TPWS\(ns\)\s*\n\s*([-\d.]+|N/A)')

        # Extract WHS (Worst Hold Slack)
        whs = extract_slack(r'WNS\(ns\)\s*WHS\(ns\)\s*WPWS\(ns\)\s*\n\s*[-\d.]+\s+([-\d.]+|N/A)')

        # Extract THS (Total Hold Slack)
        ths = extract_slack(r'TNS\(ns\)\s*THS\(ns\)\s*TPWS\(ns\)\s*\n\s*[-\d.]+\s+([-\d.]+|N/A)')

        # Extract WPWS (Worst Pulse Width Slack)
        wpws = extract_slack(r'WNS\(ns\)\s*WHS\(ns\)\s*WPWS\(ns\)\s*\n\s*[-\d.]+\s+[-\d.]+\s+([-\d.]+|N/A)')

        # Extract failing endpoints
        failing_match = re.search(r'Failing Endpoints\s*:\s*(\d+)', report)
        failing_endpoints = int(failing_match.group(1)) if failing_match else 0

        # Extract total endpoints
        total_match = re.search(r'Total Endpoints\s*:\s*(\d+)', report)
        total_endpoints = int(total_match.group(1)) if total_match else 0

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
    def parse_clocks(report: str) -> List[ClockSummary]:
        """Parse clock definitions from timing report."""
        clocks = []

        # Pattern to match clock definitions
        clock_pattern = r'create_clock.*?-period\s+([\d.]+).*?-name\s+(\S+)'

        for match in re.finditer(clock_pattern, report):
            period = float(match.group(1))
            name = match.group(2)
            frequency = 1000.0 / period if period > 0 else 0.0

            clocks.append(ClockSummary(
                name=name,
                period=period,
                frequency=frequency,
                waveform="N/A"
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
