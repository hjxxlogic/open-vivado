# Open Vivado

A skill package for automating AMD Vivado FPGA workflows through structured tool calls.

## Overview

Open Vivado provides a local bridge between Python/CLI and Vivado Tcl, enabling automated FPGA development workflows including:

- Project setup and management
- RTL/XDC authoring and editing
- Synthesis and implementation
- Timing analysis and reporting
- Bitstream generation
- (Future) IP configuration, Block Design, simulation, hardware programming, and debug

## Architecture

```
Python Client API ←→ Bridge (JSON/TCP) ←→ Vivado Tcl Server
```

All execution is local to your machine with structured JSON communication.

## Quick Start

### Prerequisites

- Linux or Windows (WSL supported)
- AMD Vivado 2018.1+ installed
- Python 3.7+
- Set `XILINX_VIVADO` environment variable (or let auto-discovery find it)

### Installation

No installation needed. Clone and run:

```bash
git clone <repository>
cd open-vivado
```

### Basic Usage

**1. Start the bridge:**

```bash
python3 skills/open-vivado/scripts/bridge.py start
```

**2. Use Python API:**

```python
from skills.open-vivado.scripts.vivado_client import VivadoClient

client = VivadoClient()

# Create project
client.create_project("my_proj", "/path/to/proj", "xc7a35tcpg236-1", force=True)

# Add files
client.add_source_file("/path/to/design.v")
client.add_constraint_file("/path/to/constraints.xdc")
client.set_top_module("top_module")

# Run synthesis
client.launch_synthesis(jobs=4)
client.wait_synthesis()

# Get reports
print(client.report_utilization())
print(client.report_timing_summary())
```

**3. Or use CLI:**

```bash
python3 skills/open-vivado/scripts/bridge.py send --command ping
python3 skills/open-vivado/scripts/bridge.py send --command get_version
```

**4. Stop the bridge:**

```bash
python3 skills/open-vivado/scripts/bridge.py stop
```

## Project Structure

```
open-vivado/
├── skills/open-vivado/
│   ├── SKILL.md                    # Main skill documentation
│   ├── agents/
│   │   └── openai.yaml             # Skill metadata
│   ├── references/
│   │   ├── capabilities.md         # Full capability reference
│   │   ├── recipes.md              # Common workflow recipes
│   │   └── troubleshooting.md      # Troubleshooting guide
│   └── scripts/
│       ├── bridge.py               # Bridge controller CLI
│       ├── vivado_client.py        # Python client API
│       ├── vivado_socket_server.tcl # Vivado Tcl server
│       ├── platform_resolver.py    # Platform-specific path resolution
│       ├── config_store.py         # Configuration management
│       └── protocol.py             # JSON protocol helpers
├── test_api.py                     # API test example
├── temp/                           # Temporary test files
└── README.md                       # This file
```

## Available Commands

All commands work in safe mode (no `--unsafe` flag needed):

### Project Management
- `create_project` - Create new project
- `open_project` - Open existing project
- `close_project` - Close current project
- `get_project_info` - Get project information
- `add_source_file` - Add HDL source
- `add_constraint_file` - Add XDC constraints
- `set_top_module` - Set top module
- `list_source_files` - List sources
- `list_constraint_files` - List constraints

### Synthesis & Implementation
- `launch_synthesis` - Start synthesis
- `wait_synthesis` - Wait for synthesis
- `get_synthesis_status` - Check synthesis status
- `open_synthesis_run` - Open synthesis results
- `launch_implementation` - Start implementation
- `wait_implementation` - Wait for implementation
- `get_implementation_status` - Check implementation status
- `open_implementation_run` - Open implementation results

### Reports & Analysis
- `report_utilization` - Resource utilization
- `report_timing_summary` - Timing summary
- `report_drc` - Design rule checks

### Report Analysis (AI-Optimized)
- `analyze_utilization()` - Filtered utilization with warnings
- `analyze_timing()` - Timing analysis with recommendations
- `get_build_summary()` - Complete build analysis

### Bitstream & Checkpoint
- `generate_bitstream` - Generate bitstream
- `write_checkpoint` - Write checkpoint

## Report Analysis

The skill includes an intelligent report analyzer that extracts only key information from verbose Vivado reports:

```python
# Get AI-friendly analysis instead of raw reports
summary = client.get_build_summary()
```

**Features:**
- Filters low-value information
- Highlights critical metrics
- Automatic pass/fail detection
- Resource bottleneck warnings
- Timing violation recommendations
- Critical path extraction

See `skills/open-vivado/references/report-analysis.md` for details.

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

## Examples

See `test_api.py` for a complete example workflow.

See `skills/open-vivado/references/recipes.md` for more recipes.

## Platform Support

**Linux:**
- Auto-discovers Vivado from `XILINX_VIVADO` or `/opt/vivado`
- Uses system Python 3

**Windows:**
- Requires `XILINX_VIVADO` environment variable
- Uses Vivado-bundled Python

**WSL:**
- Detected as Linux
- Can access Windows Vivado via `/mnt/c/...` paths

## Troubleshooting

See `skills/open-vivado/references/troubleshooting.md` for detailed troubleshooting.

Common issues:
- **Bridge won't start**: Check `~/.config/open-vivado/logs/bridge.log`
- **Vivado not found**: Set `XILINX_VIVADO` or use `--vivado-bin`
- **Connection timeout**: Increase `--timeout-ms` for slow systems
- **Command failed**: Check project is open and files exist

## Development Status

**Implemented:**
- ✅ Bridge runtime and protocol
- ✅ Project management commands
- ✅ Synthesis and implementation
- ✅ Basic reporting
- ✅ Python client API
- ✅ Platform auto-detection
- ✅ Safe mode structured commands

**Planned:**
- ⏳ Advanced constraints
- ⏳ Device programming
- ⏳ IP configuration
- ⏳ Block Design automation
- ⏳ Simulation support
- ⏳ Hardware debug (ILA/VIO)
- ⏳ Embedded development (XSCT)

## License

See repository license file.

## Contributing

This is a skill package for Claude Code. Contributions should follow the guidelines in `AGENTS.md`.
