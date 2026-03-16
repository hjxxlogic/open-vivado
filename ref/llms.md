---
name: synthpilot
description: Use this skill when you need end-to-end FPGA development in AMD Vivado through natural-language tool calls, including project setup, RTL/XDC editing, synthesis, implementation, timing analysis, IP/Block Design integration, simulation, hardware programming, and hardware debug.
---

# SynthPilot Skill

## Overview

SynthPilot provides a large Vivado tool surface (500+ tool calls) for FPGA development workflows:
- Project creation and file management
- RTL/XDC authoring
- Synthesis, implementation, and bitstream generation
- Timing/DRC/utilization and advanced reports
- IP configuration and Block Design automation
- Simulation and linting
- Embedded XSCT workflows
- Hardware programming and runtime debug (ILA/VIO/JTAG-AXI)

## Architecture

```
AI Tool <-- stdio --> SynthPilot <-- TCP --> Vivado Tcl Server
```

All execution is local to your machine and returns structured tool results.

## Prerequisites

- Windows x64 (Windows 10/11)
- AMD Vivado 2018.1+
- Vivado is running with Tcl server enabled

## Workflow

1. Ensure Vivado is open and reachable by SynthPilot.
2. If using project flow: `create_project` or `open_project`.
3. Add/edit sources and constraints.
4. Run synthesis/implementation, then inspect timing and reports.
5. Generate/program bitstream, or continue into simulation/embedded/debug flows.

## Capability Map

### Core Project Management

- `create_project`: create a new Vivado project (`name`, `path`, `part`)
- `open_project`: open an existing `.xpr`
- `close_project`: close current project
- `get_project_info`: query project name, part, top, directory, status
- `add_source_file`: add Verilog/VHDL/SystemVerilog source
- `add_constraint_file`: add XDC file
- `set_top_module`: set top module
- `list_source_files`: list project source files
- `list_constraint_files`: list project constraint files
- `remove_file`: remove file from project

### Synthesis and Implementation

- `run_synthesis`: blocking synthesis run with extracted errors and slack summary
- `get_run_status`: check synth/impl run status
- `get_synthesis_report`: synthesis utilization summary
- `run_implementation`: blocking implementation run with extracted errors and slack summary
- `generate_bitstream`: generate `.bit`
- `export_hardware`: export `.xsa`

### Reports and Analysis

- `report_utilization`: LUT/FF/BRAM/DSP usage
- `report_timing_summary`: WNS/TNS/WHS/THS summary
- `report_drc`: design rule checks

Advanced report categories include:
- detailed timing and worst-path analysis
- critical path decomposition and clock-domain analysis
- datapath delay and filtered timing
- power, methodology, I/O, CDC, congestion, route status
- clock network/utilization and high-fanout analysis
- pulse-width and QoR suggestions

### Constraints

- `create_clock_constraint`: define primary clock
- `create_io_constraint`: pin + I/O standard assignment
- `get_all_clocks`: list clocks
- `get_clock_info`: clock period, waveform, source
- `save_constraints`: write constraints to XDC

Advanced constraints include:
- false paths and multicycle paths
- input/output delays
- generated clocks and clock groups
- max/min delay, clock uncertainty, data checks, bus skew

### File Operations

- `create_source_file`: create source file from template
- `create_constraint_file`: create XDC file
- `read_file`: read file content
- `read_file_lines`: read a line range
- `list_all_files`: list project files
- `append_to_file`: append content

Additional file tools include:
- testbench creation
- file update and delete
- find/replace

### Device Programming

- `open_hardware_manager`
- `connect_hardware_server`
- `list_hardware_targets`
- `open_hardware_target`
- `list_hardware_devices`
- `program_device`
- `disconnect_hardware`

### IP Configuration

IP-related capabilities include:
- Clocking Wizard (single/multi/advanced)
- FIFO Generator and AXI-Stream FIFO
- Block Memory and Distributed Memory
- generic IP catalog operations

### Block Design

Block Design capabilities include:
- create/manage BD
- add/connect/configure IPs
- ports and interfaces
- automation and address mapping
- output generation and wrapper creation

Available BD IP groups include:
- Zynq PS7
- ZynqMP MPSoC
- AXI peripherals (GPIO/UART/Timer/DMA/VDMA/IIC/SPI/BRAM/Interconnect/SmartConnect/converters)
- Utility IPs (Clocking Wizard/Concat/Slice/Vector Logic/Buffers/Constants/Proc Sys Reset)
- Debug IPs (ILA/System ILA/VIO)
- PCIe XDMA
- AXI VIP

### Simulation

Simulation capabilities include:
- xsim compile (mixed-language, auto `glbl.v`)
- simulation run and async run
- signal probing
- structured JSONL simulation reporting

### Linting and Code Quality

Linting/tooling capabilities include:
- syntax and methodology checks
- coding style and CDC checks
- async-reset and FSM checks
- latch detection
- compile-order validation
- waivers and severity configuration

### Debug Core Insertion and Runtime Hardware Debug

Debug insertion capabilities include:
- mark debug signals
- insert ILA/VIO cores
- create/manage debug probes
- implement debug cores

Runtime hardware debug capabilities include:
- JTAG-AXI register read/write and burst transfer
- ILA trigger/capture/waveform readback
- VIO probe input read and output drive

### Embedded Development (XSCT)

Embedded capabilities include:
- workspace, platform, BSP management
- application build and artifact handling
- FPGA download and processor debug
- breakpoints/step/backtrace/variables
- memory/register access and JTAG operations
- hardware info (HSI) queries
- serial/UART communication

### Non-Project Flow and Tcl Execution

- Non-project flow: in-memory/checkpoint workflow with read RTL/XDC, `synth_design`, `opt`, `place`, `phys_opt`, `route`, checkpoint/bitstream write
- Custom Tcl execution in project and BD contexts

## Standard Recipes

### New Project

1. `create_project`
2. `create_source_file`
3. `create_constraint_file`
4. `set_top_module`

### Build and Program

1. `run_synthesis`
2. `run_implementation`
3. `generate_bitstream`
4. hardware manager connect/open target
5. `program_device`

### Timing Closure Loop

1. `run_synthesis`
2. `report_timing_summary`
3. advanced timing analysis tools
4. `run_implementation`
5. `report_timing_summary`

### Zynq Block Design

1. create BD
2. add/configure PS and AXI peripherals
3. run automation/address assignment
4. validate and generate wrapper

### Simulation

1. add testbench
2. compile with xsim
3. run simulation
4. probe/analyze signal results

### Embedded Bring-up

1. `export_hardware`
2. create platform/BSP
3. build application
4. download bitstream + ELF
5. run/debug target

### ILA/VIO Debug

1. mark debug nets and insert cores
2. rebuild and program
3. set trigger/capture
4. read waveform/probe data

## Output and Error Semantics

- Tool responses are text-formatted command outputs.
- Errors typically start with `ERROR:` or `CRITICAL:`.
- Timing targets:
  - `WNS >= 0 ns`
  - `TNS = 0 ns`
  - `THS = 0 ns`

