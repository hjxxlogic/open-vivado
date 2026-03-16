# Open Vivado Capabilities

This reference maps the available functional surface for Vivado workflows.

In addition to raw bridge commands, the CLI now includes local extension commands for parsed timing/power summaries, report snapshots, constraint helpers, checkpoint comparison, and build-history analysis.

## Bridge Runtime Capabilities

Skill-local bridge scripts provide process and protocol control:

- `scripts/bridge.py start`: launch Vivado with `-source scripts/vivado_socket_server.tcl`.
- `scripts/bridge.py send`: send JSONL request (safe mode with structured commands).
- `scripts/bridge.py status`: inspect runtime from `~/.config/open-vivado/runtime.json`.
- `scripts/bridge.py stop`: stop launched bridge process.

Protocol fields:

- Request: `id`, `mode`, `command`, `args`, `timeout_ms`
- Response: `id`, `ok`, `result`, `error`, `elapsed_ms`

Execution modes:

- `safe`: structured commands with JSON arguments (recommended).
- `unsafe`: allow raw Tcl only when started with `--unsafe` (not recommended).

## Python Client API

High-level Python interface (`scripts/vivado_client.py`):

```python
from vivado_client import VivadoClient

client = VivadoClient()
```

All methods use safe mode and return structured results.

## Core Project Management

**Safe mode commands (Python API):**

- `create_project(name, path, part, force=False)`: create project with name, path, part.
- `open_project(path)`: open existing `.xpr`.
- `close_project()`: close current project.
- `get_project_info()`: return project metadata and status.
- `add_source_file(file, fileset="sources_1")`: add HDL source files.
- `add_constraint_file(file)`: add XDC constraints.
- `set_top_module(top)`: set top-level module.
- `list_source_files()`: list current source set.
- `list_constraint_files()`: list current constraint set.

**CLI bridge commands:**

```bash
python3 scripts/bridge.py send --command create_project \
  --args '{"name":"proj","path":"/path","part":"xc7a35tcpg236-1"}'

python3 scripts/bridge.py send --command add_source_file \
  --args '{"file":"/path/to/file.v"}'
```

## Synthesis and Implementation

**Python API:**

- `launch_synthesis(jobs=4)`: launch synthesis run with job count.
- `wait_synthesis()`: blocking wait for synthesis completion.
- `get_synthesis_status()`: query synthesis run status.
- `open_synthesis_run()`: open synthesis results.
- `launch_implementation(jobs=4)`: launch implementation run.
- `wait_implementation()`: blocking wait for implementation completion.
- `get_implementation_status()`: query implementation run status.
- `open_implementation_run()`: open implementation results.

**CLI bridge:**

```bash
python3 scripts/bridge.py send --command launch_synthesis \
  --args '{"jobs":"4"}' --timeout-ms 120000

python3 scripts/bridge.py send --command wait_synthesis \
  --timeout-ms 300000
```

## Reports and Analysis

**Python API:**

- `report_utilization()`: LUT/FF/BRAM/DSP usage report.
- `report_timing_summary()`: WNS/TNS/WHS/THS summary.
- `report_drc()`: design rule checks.

**CLI bridge:**

```bash
python3 scripts/bridge.py send --command report_utilization \
  --timeout-ms 60000
```

All reports return full text output that can be parsed or displayed.

Additional extension commands:

- `get_timing_summary`: parsed timing JSON.
- `get_timing_summary`: compact output, summary only when timing meets; summary + violating paths when timing fails.
- `report_timing_summary --args '{"format":"json","summary_only":"true"}'`: summary-only parsed timing result.
- `report_timing_summary --args '{"format":"json","report_file":"/tmp/timing_full.rpt"}'`: save full raw report and return compact JSON.
- `get_timing_violations`: parsed violating paths.
- `report_timing_by_clock`: timing report scoped to a clock.
- `generate_all_reports`: aggregate timing/utilization/DRC/power snapshot.
- `report_power`: parsed power JSON.
- `compare_timing`, `compare_utilization`, `compare_power`: compare stored snapshots.
- `diagnose_timing_violation`: heuristic diagnosis for one violating path.

## Bitstream and Checkpoint

**Python API:**

- `generate_bitstream(jobs=4)`: generate `.bit` file.
- `write_checkpoint(file)`: write design checkpoint to `.dcp`.

**CLI bridge:**

```bash
python3 scripts/bridge.py send --command generate_bitstream \
  --args '{"jobs":"4"}' --timeout-ms 300000

python3 scripts/bridge.py send --command write_checkpoint \
  --args '{"file":"/path/to/checkpoint.dcp"}'
```

Additional extension commands:

- `read_checkpoint`: load a checkpoint into the current session.
- `list_checkpoints`: recursively list `.dcp` files under the current project.
- `compare_checkpoints`: compare checkpoint metadata and content hash.

## Constraints and Runtime Helpers

- `list_timing_constraints`: read timing constraints from XDC files.
- `add_timing_constraint`: append common timing constraints to an XDC file.
- `check_constraint_coverage`: coarse coverage counters for timing constraints.
- `suggest_constraints`: heuristic guidance for missing constraints.
- `set_power_opt`: store bridge-side power preference.
- `set_language`: store bridge-side language preference.
- `get_build_stats`: latest synthesis/implementation/bitstream durations.
- `analyze_build_trends`: moving-average build duration summary.
- `get_incremental_status`: latest tracked incremental build request.
- `compare_last_two_builds`: compare timing/utilization across the two newest snapshots.
- `timing_trend`: show snapshot-based WNS/TNS/failing-endpoint trend.

## Platform Support

**Linux:**
- Auto-discovers Vivado from `XILINX_VIVADO` environment variable
- Fallback search in `/opt/vivado`, `/opt/*/bin/vivado`, `/opt/*/*/bin/vivado`
- Validates executable permissions
- Uses system Python 3

**Windows:**
- Requires `XILINX_VIVADO` environment variable
- Uses Vivado-bundled Python (auto-detected or via `--python-bin`)
- Supports `.bat` launcher scripts

**WSL:**
- Detected as Linux
- Can access Windows Vivado installations via `/mnt/c/...` paths
- Requires proper path configuration

## Configuration

Default config location: `~/.config/open-vivado/`

**config.json:**
```json
{
  "host": "127.0.0.1",
  "port": null,
  "timeout_ms": 15000,
  "unsafe_enabled": false
}
```

**runtime.json** (auto-generated):
```json
{
  "pid": 12345,
  "host": "127.0.0.1",
  "port": 54321,
  "unsafe_enabled": false,
  "timeout_ms": 30000,
  "vivado_bin": "/opt/vivado/Vivado/2024.2/bin/vivado",
  "started_at": 1773629394,
  "ready": true
}
```

## Advanced Features (Future)

The following capabilities are documented but not yet implemented in safe mode:

- Constraints (false paths, multicycle, I/O delays, clock groups)
- Device Programming (hardware manager, JTAG operations)
- IP Configuration (Clocking Wizard, FIFO, Block Memory)
- Block Design (Zynq PS, AXI peripherals, automation)
- Simulation (xsim compile, run, probe)
- Linting and Code Quality
- Debug Core Insertion (ILA/VIO)
- Embedded Development (XSCT)
- Non-Project Flow

These features can be accessed via unsafe mode with raw Tcl commands until safe mode implementations are added.
