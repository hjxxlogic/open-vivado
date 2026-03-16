# Open Vivado Recipes

Use these recipes as starting points. Adapt names, paths, parts, and targets to the active design.

## 0) Start/Stop Bridge Runtime

```bash
python3 scripts/bridge.py start
python3 scripts/bridge.py status
python3 scripts/bridge.py send --command ping
python3 scripts/bridge.py stop
```

## 1) New Project from Scratch (Python API)

```python
from vivado_client import VivadoClient

client = VivadoClient()
client.create_project("my_project", "/path/to/project", "xc7a35tcpg236-1", force=True)
client.add_source_file("/path/to/design.v")
client.add_constraint_file("/path/to/constraints.xdc")
client.set_top_module("top_module")
```

## 2) Build and Analyze (Python API)

```python
client.launch_synthesis(jobs=4)
client.wait_synthesis()
client.open_synthesis_run()

# Get reports
utilization = client.report_utilization()
timing = client.report_timing_summary()
drc = client.report_drc()

print(utilization)
print(timing)
```

## 3) Implementation and Bitstream (Python API)

```python
client.launch_implementation(jobs=4)
client.wait_implementation()
client.open_implementation_run()

# Generate bitstream
client.generate_bitstream(jobs=4)
```

## 4) Using CLI Bridge

```bash
# Create project
python3 scripts/bridge.py send --command create_project \
  --args '{"name":"test","path":"/tmp/test","part":"xc7a35tcpg236-1","force":"true"}'

# Add files
python3 scripts/bridge.py send --command add_source_file \
  --args '{"file":"/path/to/design.v"}'

python3 scripts/bridge.py send --command add_constraint_file \
  --args '{"file":"/path/to/constraints.xdc"}'

# Set top
python3 scripts/bridge.py send --command set_top_module \
  --args '{"top":"top_module"}'

# Launch synthesis
python3 scripts/bridge.py send --command launch_synthesis \
  --args '{"jobs":"4"}' --timeout-ms 120000

# Wait for completion
python3 scripts/bridge.py send --command wait_synthesis \
  --timeout-ms 300000

# Get reports
python3 scripts/bridge.py send --command report_utilization \
  --timeout-ms 60000
```

## 5) Timing Closure Loop

```python
client.launch_synthesis(jobs=4)
client.wait_synthesis()
client.open_synthesis_run()

timing = client.report_timing_summary()
# Analyze WNS/TNS from timing report

# If timing fails, adjust constraints or RTL
# Then re-run synthesis

client.launch_implementation(jobs=4)
client.wait_implementation()
client.open_implementation_run()

timing = client.report_timing_summary()
# Verify WNS >= 0, TNS = 0
```

## 6) Project Info and Status

```python
# Get project information
info = client.get_project_info()
print(info)

# List files
sources = client.list_source_files()
constraints = client.list_constraint_files()

# Check synthesis status
status = client.get_synthesis_status()
print(status)

# Check implementation status
status = client.get_implementation_status()
print(status)
```

## 7) Checkpoint Management

```python
# Write checkpoint after synthesis
client.open_synthesis_run()
client.write_checkpoint("/path/to/synth.dcp")

# Write checkpoint after implementation
client.open_implementation_run()
client.write_checkpoint("/path/to/impl.dcp")
```

## 8) Complete Flow Example

```python
from vivado_client import VivadoClient

def complete_fpga_flow():
    client = VivadoClient()

    # Setup
    client.create_project("led_blink", "/tmp/led_blink", "xc7a35tcpg236-1", force=True)
    client.add_source_file("/path/to/led_blink.v")
    client.add_constraint_file("/path/to/constraints.xdc")
    client.set_top_module("led_blink")

    # Synthesis
    print("Running synthesis...")
    client.launch_synthesis(jobs=4)
    result = client.wait_synthesis()
    print(result)

    client.open_synthesis_run()
    print(client.report_utilization())

    # Implementation
    print("Running implementation...")
    client.launch_implementation(jobs=4)
    result = client.wait_implementation()
    print(result)

    client.open_implementation_run()
    print(client.report_timing_summary())

    # Bitstream
    print("Generating bitstream...")
    client.generate_bitstream(jobs=4)

    print("Flow complete!")

if __name__ == "__main__":
    complete_fpga_flow()
```

## Notes

- All Python API commands use safe mode (no unsafe flag needed)
- Commands return structured results or raise exceptions on error
- Timeout values can be adjusted for large designs
- Use `force=True` when recreating existing projects
- Check synthesis/implementation status before opening runs
