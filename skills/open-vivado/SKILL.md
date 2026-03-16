---
name: open-vivado
description: Use when the task requires end-to-end FPGA development in AMD Vivado through tool calls, including project setup, RTL/XDC authoring, synthesis, implementation, timing analysis, IP and Block Design integration, simulation, hardware programming, embedded XSCT flows, and hardware debug with ILA/VIO/JTAG-AXI.
---

# Open Vivado

Use this skill for Vivado-centric FPGA workflows that need structured, tool-driven execution across design, build, analysis, programming, simulation, embedded bring-up, and hardware debug.

Keep this file lightweight. Load reference files only when needed.

## Runtime Mode

This skill ships a local bridge prototype under `scripts/`:

- Python launcher/client: `scripts/bridge.py`
- Vivado Tcl server: `scripts/vivado_socket_server.tcl`
- Python client API: `scripts/vivado_client.py`
- Protocol: JSON line request/response over localhost socket

Default config directory:

- `~/.config/open-vivado/config.json`
- `~/.config/open-vivado/runtime.json`
- `~/.config/open-vivado/logs/bridge.log`

Platform behavior:

- Linux: system Python; Vivado from `XILINX_VIVADO` or `/opt` auto-discovery.
- Windows: Vivado from `XILINX_VIVADO`; Python uses Vivado-bundled Python (auto-detect or `--python-bin`).

## Workflow

1. Confirm Vivado context is available and reachable by the automation layer.
2. Choose flow:
- Project flow (`create_project`/`open_project`) for standard development.
- Non-project flow for checkpoint/in-memory operations.
3. Perform source/constraint edits and top-module setup.
4. Run synthesis/implementation/bitstream as needed.
5. Analyze timing/utilization/DRC and iterate.
6. Continue with simulation, block design, embedded flow, or hardware debug.

Bridge quick start:

1. `python3 scripts/bridge.py start`
2. `python3 scripts/bridge.py send --command ping`
3. `python3 scripts/bridge.py send --command get_version`
4. `python3 scripts/bridge.py stop`

Python API usage:

```python
from vivado_client import VivadoClient

client = VivadoClient()
client.create_project("my_proj", "/path/to/proj", "xc7a35tcpg236-1", force=True)
client.add_source_file("/path/to/design.v")
client.add_constraint_file("/path/to/constraints.xdc")
client.set_top_module("top_module")
client.launch_synthesis(jobs=4)
client.wait_synthesis()

# Get analyzed reports (filtered for AI consumption)
print(client.analyze_utilization())  # Key metrics only
print(client.analyze_timing())       # Timing + recommendations
print(client.get_build_summary())    # Complete analysis
```

## Report Analysis

The skill includes an intelligent report analyzer that filters verbose Vivado reports and extracts only key information for AI consumption:

**Features:**
- Resource utilization with bottleneck warnings
- Timing analysis with pass/fail status
- Critical path extraction (top 5)
- Clock domain summary
- Automated recommendations for violations

**Usage:**
```python
# Automatic analysis
summary = client.get_build_summary()

# Individual reports
util = client.analyze_utilization()
timing = client.analyze_timing()
```

See [references/report-analysis.md](references/report-analysis.md) for details.

## Safe Mode Commands

All commands below work in safe mode (no `--unsafe` flag needed):

**Project Management:**
- `create_project` - Create new project with name, path, part
- `open_project` - Open existing .xpr
- `close_project` - Close current project
- `get_project_info` - Query project metadata
- `add_source_file` - Add HDL source
- `add_constraint_file` - Add XDC constraints
- `set_top_module` - Set top module
- `list_source_files` - List project sources
- `list_constraint_files` - List project constraints

**Synthesis & Implementation:**
- `launch_synthesis` - Start synthesis run
- `wait_synthesis` - Wait for synthesis completion
- `get_synthesis_status` - Check synthesis status
- `open_synthesis_run` - Open synthesis results
- `launch_implementation` - Start implementation run
- `wait_implementation` - Wait for implementation completion
- `get_implementation_status` - Check implementation status
- `open_implementation_run` - Open implementation results

**Reports & Analysis:**
- `report_utilization` - LUT/FF/BRAM/DSP usage
- `report_timing_summary` - WNS/TNS/WHS/THS
- `report_drc` - Design rule checks

**Bitstream & Checkpoint:**
- `generate_bitstream` - Generate .bit file
- `write_checkpoint` - Write design checkpoint

## References

Load only what the task needs:

- [references/capabilities.md](references/capabilities.md): full capability map and tool categories.
- [references/recipes.md](references/recipes.md): common end-to-end execution recipes.
- [references/troubleshooting.md](references/troubleshooting.md): runtime issues, timing semantics, and error interpretation.

## Guardrails

- Prefer structured tool calls over ad hoc command execution.
- Most project-oriented tools require an open project.
- Parse tool outputs for explicit status/errors before proceeding.
- Timing closure targets: WNS >= 0 ns, TNS = 0 ns, THS = 0 ns.
- Treat outputs prefixed with `ERROR:` or `CRITICAL:` as hard failures until resolved.
