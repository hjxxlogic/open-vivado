# Open Vivado Recipes

Use these recipes as starting points. Adapt names, paths, parts, and targets to the active design.

## 1) New Project from Scratch

1. `create_project(name, path, part)`
2. `create_source_file(filename, content)`
3. `create_constraint_file(filename, content)`
4. `set_top_module(module_name)`
5. `add_source_file` / `add_constraint_file` if files were created externally

## 2) Build and Program Device

1. `run_synthesis()`
2. `run_implementation()`
3. `generate_bitstream()`
4. `open_hardware_manager()`
5. `connect_hardware_server()`
6. `list_hardware_targets()` and choose target
7. `open_hardware_target(target)`
8. `list_hardware_devices()`
9. `program_device(device, bitstream)`

## 3) Timing Closure Loop

1. `run_synthesis()`
2. `report_timing_summary()`
3. use advanced timing tools to inspect failing paths and clock-domain crossings
4. adjust RTL/constraints/strategy
5. `run_implementation()`
6. `report_timing_summary()` and compare WNS/TNS trend

## 4) Block Design with Zynq

1. create block design
2. add and configure PS and required peripherals
3. connect interfaces and clocks/resets
4. run automation and address assignment
5. validate design
6. generate output products and wrapper

## 5) Simulation Flow

1. add DUT and testbench sources
2. compile with xsim mixed-language support
3. run simulation (sync or async)
4. probe key signals and inspect JSONL report output
5. iterate testbench or RTL as needed

## 6) Embedded Bring-Up (XSCT)

1. `export_hardware()` to `.xsa`
2. create platform/BSP/workspace
3. build application
4. connect target and download FPGA/software artifacts
5. run and debug processor side

## 7) Hardware Debug with ILA/VIO

1. mark debug signals
2. insert ILA/VIO debug cores
3. rebuild and program device
4. arm triggers and capture
5. read waveforms / probe values
6. iterate trigger conditions for root-cause isolation

## 8) Non-Project Checkpoint Flow

1. read RTL/VHDL/XDC into in-memory design
2. run synth/opt/place/phys-opt/route sequence
3. inspect timing and DRC
4. write checkpoint and/or bitstream
