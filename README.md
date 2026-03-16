# Open Vivado

A skill package for automating AMD Vivado FPGA workflows through a local command bridge.

## Overview

Open Vivado provides a local bridge between CLI/Python and Vivado Tcl, enabling automated FPGA development workflows including:

- Project setup and management
- RTL/XDC authoring and editing
- Synthesis and implementation
- Timing analysis and reporting
- Bitstream generation
- Report post-processing

## Architecture

```text
CLI / Python client <-> Bridge (JSON/TCP) <-> Vivado Tcl server
```

All execution is local to your machine with structured JSON communication.

## Quick Start

### Prerequisites

- Linux or Windows (WSL supported)
- AMD Vivado 2018.1+
- Python 3.7+
- `XILINX_VIVADO` set, or allow auto-discovery on supported Linux layouts

### Basic Usage

1. Start the bridge:

```bash
python3 skills/open-vivado/scripts/bridge.py start
```

2. Verify the runtime:

```bash
python3 skills/open-vivado/scripts/bridge.py status
python3 skills/open-vivado/scripts/bridge.py send --command ping
python3 skills/open-vivado/scripts/bridge.py send --command get_version
```

3. Send Vivado commands:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command create_project \
  --args '{"name":"my_proj","path":"/path/to/proj","part":"xc7a35tcpg236-1"}'
```

4. Stop the bridge:

```bash
python3 skills/open-vivado/scripts/bridge.py stop
```

## Project Structure

```text
open-vivado/
├── doc/
│   ├── cli-reference.md
│   ├── development-recipes.md
│   ├── report-analysis.md
│   └── troubleshooting.md
├── skills/open-vivado/
│   ├── SKILL.md
│   ├── agents/
│   │   └── openai.yaml
│   └── scripts/
│       ├── bridge.py
│       ├── vivado_client.py
│       ├── vivado_socket_server.tcl
│       ├── platform_resolver.py
│       ├── config_store.py
│       ├── protocol.py
│       └── report_analyzer.py
├── temp/
├── test_api.py
└── test_analyzer.py
```

## Documentation

- Skill-facing CLI usage: `skills/open-vivado/SKILL.md`
- Development command reference: `doc/cli-reference.md`
- Workflow and API examples: `doc/development-recipes.md`
- Report analyzer details: `doc/report-analysis.md`
- Troubleshooting: `doc/troubleshooting.md`

## Recent additions

- Parsed timing summary and violation commands
- JSON-filtered utilization and timing report output
- Power report summary support
- Report snapshot generation and comparison commands
- Constraint inspection and append helpers
- Checkpoint listing and comparison helpers
- Build history statistics and simple trend analysis
