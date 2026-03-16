# Vivado Report Analysis

Automatically analyze Vivado synthesis, implementation, and timing reports, filtering low-value information to provide only key metrics.

## Features

### 1. Resource Utilization Analysis
- Extract LUT, FF, BRAM, DSP, I/O, BUFG usage
- Calculate utilization percentages
- Automatically flag resource bottlenecks (>80% utilization)

### 2. Timing Analysis
- Extract key timing metrics: WNS, TNS, WHS, THS, WPWS
- Display failing endpoint counts
- Automatic pass/fail determination (✓ PASS / ✗ FAIL)
- Extract top 5 critical paths
- Show logic and routing delays

### 3. Clock Domain Analysis
- Extract clock definitions
- Calculate clock frequencies
- Display clock periods

### 4. Intelligent Recommendations
- Optimization suggestions for setup violations
- Fix recommendations for hold violations
- Warnings for resource bottlenecks

## Usage

### Method 1: Python API (Recommended)

```python
from vivado_client import VivadoClient

client = VivadoClient()

# Create project and run synthesis
client.create_project("my_proj", "/path/to/proj", "xc7a35tcpg236-1")
client.add_source_file("/path/to/design.v")
client.add_constraint_file("/path/to/constraints.xdc")
client.set_top_module("top_module")

client.launch_synthesis(jobs=4)
client.wait_synthesis()
client.open_synthesis_run()

# Analyze resource utilization
print(client.analyze_utilization())

# Analyze timing
print(client.analyze_timing())

# Get complete build summary
print(client.get_build_summary())
```

### Method 2: Command Line Tool

```bash
# Analyze synthesis report
python3 scripts/report_analyzer.py synth synthesis_report.rpt

# Analyze timing report
python3 scripts/report_analyzer.py timing timing_summary.rpt

# Auto-detect report type
python3 scripts/report_analyzer.py report.rpt
```

### Method 3: Direct Analyzer Class

```python
from report_analyzer import VivadoReportAnalyzer

analyzer = VivadoReportAnalyzer()

# Read report file
with open('utilization.rpt', 'r') as f:
    report = f.read()

# Analyze and print
print(analyzer.analyze_synthesis(report))
```

## Output Examples

### Resource Utilization Analysis

```
=== Resource Utilization ===
LUTs:      22 /  20800 ( 0.11%)
FFs:       27 /  41600 ( 0.06%)
BRAM:       0 /     50 ( 0.00%)
DSP:        0 /     90 ( 0.00%)
I/O:        3 /    106 ( 2.83%)
BUFG:       1 /     32 ( 3.13%)
```

### Timing Analysis

```
=== Timing Summary ===
Status: ✓ PASS
WNS:      0.234 ns  (Worst Negative Slack - Setup)
TNS:      0.000 ns  (Total Negative Slack - Setup)
WHS:      0.156 ns  (Worst Hold Slack)
THS:      0.000 ns  (Total Hold Slack)
WPWS:     3.000 ns  (Worst Pulse Width Slack)
Failing Endpoints: 0 / 1250

=== Clock Domains ===
clk:
  Period:     10.000 ns
  Frequency:  100.00 MHz

=== Critical Paths (Top 5) ===

Path 1:
  Slack:         0.234 ns
  Source:      counter_reg[4]/C
  Destination: counter_reg[24]/D
  Logic Delay:   2.345 ns
  Route Delay:   7.421 ns
  Total Delay:   9.766 ns
```

### Timing Violation Example

```
=== Timing Summary ===
Status: ✗ FAIL
WNS:     -0.523 ns  (Worst Negative Slack - Setup)
TNS:     -2.145 ns  (Total Negative Slack - Setup)
WHS:      0.156 ns  (Worst Hold Slack)
THS:      0.000 ns  (Total Hold Slack)
WPWS:     3.000 ns  (Worst Pulse Width Slack)
Failing Endpoints: 15 / 1250

⚠ Setup timing violation: 0.523 ns

=== Recommendations ===
Setup timing violations detected. Consider:
- Review critical paths and optimize logic
- Add pipeline stages to break long paths
- Adjust clock constraints if too aggressive
- Use timing-driven placement and routing
```

## API Reference

### VivadoReportAnalyzer Class

#### Static Methods

- `parse_utilization(report: str) -> UtilizationSummary`
  - Parse resource utilization report

- `parse_timing_summary(report: str) -> TimingSummary`
  - Parse timing summary report

- `parse_critical_paths(report: str, max_paths: int = 5) -> List[CriticalPath]`
  - Parse critical timing paths

- `parse_clocks(report: str) -> List[ClockSummary]`
  - Parse clock definitions

- `analyze_synthesis(report: str) -> str`
  - Analyze synthesis report, return formatted key information

- `analyze_implementation(report: str) -> str`
  - Analyze implementation report, return formatted key information

- `analyze_timing(report: str) -> str`
  - Analyze timing report, return formatted information and recommendations

- `analyze_all(synth_report: str, impl_report: str, timing_report: str) -> str`
  - Comprehensive analysis of all reports

### VivadoClient New Methods

- `analyze_utilization(raw_report: Optional[str] = None) -> str`
  - Analyze resource utilization (auto-fetch or use provided report)

- `analyze_timing(raw_report: Optional[str] = None) -> str`
  - Analyze timing (auto-fetch or use provided report)

- `get_build_summary() -> str`
  - Get complete build summary

## Data Structures

### UtilizationSummary
```python
@dataclass
class UtilizationSummary:
    luts: Tuple[int, int, float]  # (used, available, util%)
    ffs: Tuple[int, int, float]
    bram: Tuple[int, int, float]
    dsp: Tuple[int, int, float]
    io: Tuple[int, int, float]
    bufg: Tuple[int, int, float]
```

### TimingSummary
```python
@dataclass
class TimingSummary:
    wns: Optional[float]   # Worst Negative Slack
    tns: Optional[float]   # Total Negative Slack
    whs: Optional[float]   # Worst Hold Slack
    ths: Optional[float]   # Total Hold Slack
    wpws: Optional[float]  # Worst Pulse Width Slack
    failing_endpoints: int
    total_endpoints: int
```

### CriticalPath
```python
@dataclass
class CriticalPath:
    slack: float
    source: str
    destination: str
    logic_delay: float
    route_delay: float
    total_delay: float
```

### ClockSummary
```python
@dataclass
class ClockSummary:
    name: str
    period: float
    frequency: float
    waveform: str
```

## Advantages

1. **Information Filtering**: Automatically filters verbose reports, keeping only key metrics
2. **Intelligent Analysis**: Auto-detects timing pass/fail, flags resource bottlenecks
3. **Actionable Recommendations**: Provides specific optimization suggestions for issues
4. **Easy Integration**: Available as Python API or command-line tool
5. **AI-Friendly**: Concise output format suitable for AI understanding and processing

## Notes

- Report parsing is based on regular expressions and may need adjustment for different Vivado versions
- Currently supports Vivado 2018.1+ report formats
- For very large designs, recommend analyzing only critical paths (default top 5)
- Clock information is extracted from constraint files, requires proper XDC constraints

## Extensions

The analyzer can be easily extended to support:
- Power analysis
- DRC violation analysis
- Methodology checks
- CDC analysis
- Congestion analysis
- Routing status analysis
