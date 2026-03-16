# Open Vivado Capabilities

This reference maps the available functional surface for Vivado workflows.

## Core Project Management

- `create_project`: create project with `name`, `path`, `part`.
- `open_project`: open existing `.xpr`.
- `close_project`: close current project.
- `get_project_info`: return project metadata and status.
- `add_source_file`: add HDL source files.
- `add_constraint_file`: add XDC constraints.
- `set_top_module`: set top-level module.
- `list_source_files`: list current source set.
- `list_constraint_files`: list current constraint set.
- `remove_file`: remove file from project.

## Synthesis and Implementation

- `run_synthesis`: blocking synthesis with extracted errors/slack summary.
- `get_run_status`: run-state query for synthesis/implementation.
- `get_synthesis_report`: synthesis utilization summary.
- `run_implementation`: blocking implementation with extracted errors/slack summary.
- `generate_bitstream`: generate `.bit`.
- `export_hardware`: export `.xsa`.

## Reports and Analysis

Basic reports:
- `report_utilization`: LUT/FF/BRAM/DSP usage.
- `report_timing_summary`: WNS/TNS/WHS/THS.
- `report_drc`: design rule checks.

Advanced analysis categories:
- detailed timing and worst-path analysis
- critical-path decomposition
- clock-domain and datapath delay analysis
- filtered timing exploration
- power/methodology/I-O/CDC/congestion/route status reports
- clock network and utilization reports
- high-fanout, pulse-width, and QoR guidance

## Constraints

Basic:
- `create_clock_constraint`: define primary clocks.
- `create_io_constraint`: pin assignment and I/O standard.
- `get_all_clocks`: list clocks.
- `get_clock_info`: clock attributes and source.
- `save_constraints`: write XDC.

Advanced categories:
- false-path and multicycle constraints
- input/output delay constraints
- generated clocks and clock groups
- max/min delays and uncertainty
- data checks and bus skew constraints

## File Operations

Basic:
- `create_source_file`
- `create_constraint_file`
- `read_file`
- `read_file_lines`
- `list_all_files`
- `append_to_file`

Additional file tooling:
- testbench creation
- file update/delete
- find and replace

## Device Programming

- `open_hardware_manager`
- `connect_hardware_server`
- `list_hardware_targets`
- `open_hardware_target`
- `list_hardware_devices`
- `program_device`
- `disconnect_hardware`

## IP Configuration

Supported capability families include:
- Clocking Wizard (single/multi/advanced)
- FIFO Generator and AXI-Stream FIFO
- Block Memory and Distributed Memory
- generic IP catalog operations

## Block Design

Block design capabilities include:
- create/manage block designs
- add/connect/configure IP blocks
- manage ports and interfaces
- run automation and address mapping
- generate outputs and wrappers

IP families include:
- Zynq PS7
- ZynqMP MPSoC
- AXI peripherals (GPIO/UART/Timer/DMA/VDMA/IIC/SPI/BRAM/Interconnect/SmartConnect/converters)
- utility IPs (Clocking Wizard/Concat/Slice/Vector Logic/Buffers/Constants/Proc Sys Reset)
- debug IPs (ILA/System ILA/VIO)
- PCIe XDMA
- AXI VIP

## Simulation

- xsim compile for mixed-language designs
- simulation run and async run modes
- signal probing support
- structured JSONL simulation reporting

## Linting and Code Quality

Coverage includes:
- syntax and methodology checks
- coding-style checks
- CDC checks
- async reset and FSM checks
- latch detection
- compile-order validation
- waivers and severity tuning

## Debug Core Insertion and Runtime Debug

Insertion:
- mark debug nets
- insert ILA/VIO cores
- configure debug probes
- implement debug cores

Runtime debug:
- JTAG-AXI register access and burst transfer
- ILA trigger/capture/waveform readback
- VIO input read and output drive

## Embedded Development (XSCT)

Capabilities include:
- workspace/platform/BSP management
- application build flow
- FPGA and software download
- processor debugging (breakpoint/step/backtrace/variables)
- memory/register/JTAG operations
- hardware info queries
- serial/UART communication

## Non-Project Flow and Tcl Execution

- Non-project checkpoint/in-memory flow with read RTL/XDC, synth/opt/place/phys-opt/route, and bitstream/checkpoint write.
- Custom Tcl execution in project and block-design contexts.
