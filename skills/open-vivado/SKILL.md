---
name: open-vivado
description: Use when the task requires command-line control of AMD Vivado through the local bridge, including starting the bridge, sending structured Vivado commands, checking runtime state, and stopping the bridge.
---

# Open Vivado

Use this skill for command-line Vivado automation through the local bridge.

## CLI entrypoints

- `python3 skills/open-vivado/scripts/bridge.py start`
- `python3 skills/open-vivado/scripts/bridge.py status`
- `python3 skills/open-vivado/scripts/bridge.py send --command <name> [--args '<json>'] [--timeout-ms <ms>]`
- `python3 skills/open-vivado/scripts/bridge.py stop`

## Bridge CLI parameters

### `start`

Command:

```bash
python3 skills/open-vivado/scripts/bridge.py start [options]
```

Options:

- `--vivado-bin <path>`: explicit Vivado executable path.
- `--python-bin <path>`: Windows only; explicit Vivado-bundled Python path.
- `--port <int>`: override the socket port.
- `--timeout-ms <int>`: startup wait timeout in milliseconds.
- `--unsafe`: enable unsafe Tcl mode. Do not use unless raw Tcl execution is required.
- `--config-dir <path>`: override config directory. Default is `~/.config/open-vivado`.

### `status`

Command:

```bash
python3 skills/open-vivado/scripts/bridge.py status [--config-dir <path>]
```

Behavior:

- Reads runtime state from the config directory.
- Returns `running`, `stale`, or `stopped`.

### `send`

Command:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command <name> [options]
```

Options:

- `--command <name>`: required command name.
- `--args '<json>'`: JSON object string for command parameters.
- `--timeout-ms <int>`: request timeout in milliseconds.
- `--host <host>`: override runtime host.
- `--port <int>`: override runtime port.
- `--mode safe|unsafe`: defaults to `safe`. Use `unsafe` only when the bridge was started with `--unsafe`.
- `--config-dir <path>`: override config directory.

### `stop`

Command:

```bash
python3 skills/open-vivado/scripts/bridge.py stop [--config-dir <path>]
```

Behavior:

- Stops the tracked Vivado bridge process.
- Clears the saved runtime state.

### `unlock`

Command:

```bash
python3 skills/open-vivado/scripts/bridge.py unlock [--force]
```

Behavior:

- Clears stale startup lock files.
- Refuses to unlock active locks by default.
- `--force` only unlocks non-current active lock PIDs; it still refuses unlocking the current live runtime lock.

## Quick start

1. Start the bridge:
   ```bash
   python3 skills/open-vivado/scripts/bridge.py start
   ```
2. Verify connectivity:
   ```bash
   python3 skills/open-vivado/scripts/bridge.py send --command ping
   python3 skills/open-vivado/scripts/bridge.py send --command get_version
   ```
3. Run Vivado commands:
   ```bash
   python3 skills/open-vivado/scripts/bridge.py send --command create_project \
     --args '{"name":"proj","path":"/tmp/proj","part":"xc7a35tcpg236-1"}'

   python3 skills/open-vivado/scripts/bridge.py send --command add_source_file \
     --args '{"file":"/path/to/design.v"}'

   python3 skills/open-vivado/scripts/bridge.py send --command add_constraint_file \
     --args '{"file":"/path/to/constraints.xdc"}'

   python3 skills/open-vivado/scripts/bridge.py send --command set_top_module \
     --args '{"top":"top_module"}'
   ```
4. Run build steps:
   ```bash
   python3 skills/open-vivado/scripts/bridge.py send --command launch_synthesis \
     --args '{"jobs":"4"}' --timeout-ms 120000
   python3 skills/open-vivado/scripts/bridge.py send --command wait_synthesis --timeout-ms 300000
   python3 skills/open-vivado/scripts/bridge.py send --command launch_implementation \
     --args '{"jobs":"4"}' --timeout-ms 120000
   python3 skills/open-vivado/scripts/bridge.py send --command wait_implementation --timeout-ms 300000
   python3 skills/open-vivado/scripts/bridge.py send --command generate_bitstream \
     --args '{"jobs":"4"}' --timeout-ms 300000
   ```
5. Query reports or state as needed:
   ```bash
   python3 skills/open-vivado/scripts/bridge.py send --command report_utilization
   python3 skills/open-vivado/scripts/bridge.py send --command report_timing_summary
   python3 skills/open-vivado/scripts/bridge.py send --command report_drc
   python3 skills/open-vivado/scripts/bridge.py status
   ```
6. Stop the bridge when done:
   ```bash
   python3 skills/open-vivado/scripts/bridge.py stop
   ```

## Incremental build workflow

Use incremental compilation to speed up re-runs after small RTL changes:

1. Complete a full build and save a reference checkpoint:
   ```bash
   python3 skills/open-vivado/scripts/bridge.py send --command write_checkpoint \
     --args '{"file":"/path/to/reference.dcp"}'
   ```
2. Make RTL changes, then launch incremental synthesis:
   ```bash
   python3 skills/open-vivado/scripts/bridge.py send --command launch_synthesis \
     --args '{"jobs":"4","incremental":"true"}' --timeout-ms 120000
   python3 skills/open-vivado/scripts/bridge.py send --command wait_synthesis --timeout-ms 300000
   ```
3. Launch incremental implementation with the reference checkpoint:
   ```bash
   python3 skills/open-vivado/scripts/bridge.py send --command launch_implementation \
     --args '{"jobs":"4","incremental":"true","reference_checkpoint":"/path/to/reference.dcp"}' \
     --timeout-ms 120000
   python3 skills/open-vivado/scripts/bridge.py send --command wait_implementation --timeout-ms 300000
   ```
4. Compare results against the baseline:
   ```bash
   python3 skills/open-vivado/scripts/bridge.py send --command compare_last_two_builds
   ```

## Safe-mode command reference

All commands below are sent through:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command <name> --args '<json>'
```

If a command has no parameters, omit `--args`.

### Project commands

#### `create_project`

- Required JSON fields:
  - `name`: project name.
  - `path`: project directory path.
  - `part`: FPGA part name, for example `xc7a35tcpg236-1`.
- Optional JSON fields:
  - `force`: `"true"` to overwrite an existing project directory.
- Example:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command create_project \
  --args '{"name":"proj","path":"/tmp/proj","part":"xc7a35tcpg236-1","force":"true"}'
```

#### `open_project`

- Required JSON fields:
  - `path`: path to the `.xpr` project file.
- Example:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command open_project \
  --args '{"path":"/work/demo/demo.xpr"}'
```

#### `close_project`

- Parameters: none.
- Example:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command close_project
```

#### `get_project_info`

- Parameters: none.
- Returns project name, part, directory, and top module if available.

#### `add_source_file`

- Required JSON fields:
  - `file`: source file path.
- Optional JSON fields:
  - `fileset`: target fileset name. Default is `sources_1`.
- Supports HDL source types managed by Vivado, including Verilog, SystemVerilog, and VHDL.
- Example:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command add_source_file \
  --args '{"file":"/path/to/design.v","fileset":"sources_1"}'
```

#### `add_constraint_file`

- Required JSON fields:
  - `file`: XDC file path.
- Adds the file to `constrs_1`.
- Example:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command add_constraint_file \
  --args '{"file":"/path/to/constraints.xdc"}'
```

#### `set_top_module`

- Required JSON fields:
  - `top`: top-level module or entity name.
- Example:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command set_top_module \
  --args '{"top":"top_module"}'
```

#### `list_source_files`

- Parameters: none.
- Returns newline-separated source file paths.

#### `list_constraint_files`

- Parameters: none.
- Returns newline-separated constraint file paths from `constrs_1`.

### Build commands

#### `launch_synthesis`

- Optional JSON fields:
  - `jobs`: parallel job count. Default behavior uses Vivado's plain `launch_runs synth_1`.
- Example:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command launch_synthesis \
  --args '{"jobs":"4"}' --timeout-ms 120000
```

#### `wait_synthesis`

- Parameters: none.
- Waits for `synth_1` to finish.
- Returns run status and progress.

#### `get_synthesis_status`

- Parameters: none.
- Returns current `synth_1` status and progress without blocking.

#### `open_synthesis_run`

- Parameters: none.
- Opens `synth_1` results in Vivado.

#### `launch_implementation`

- Optional JSON fields:
  - `jobs`: parallel job count. Default behavior uses Vivado's plain `launch_runs impl_1`.
- Example:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command launch_implementation \
  --args '{"jobs":"4"}' --timeout-ms 120000
```

#### `wait_implementation`

- Parameters: none.
- Waits for `impl_1` to finish.
- Returns run status and progress.

#### `get_implementation_status`

- Parameters: none.
- Returns current `impl_1` status and progress without blocking.

#### `open_implementation_run`

- Parameters: none.
- Opens `impl_1` results in Vivado.

### Report commands

#### `report_utilization`

- Parameters: none.
- Returns the raw `report_utilization` text.
- Extended JSON args:
  - `filter`: set to `high` to keep only high-utilization resources.
  - `threshold`: utilization threshold percentage used with `filter=high`.

#### `report_timing_summary`

- Parameters: none.
- Returns the raw `report_timing_summary` text.
- Extended JSON args activate local parsing when any of the following are present:
  - `format`: set to `json` for parsed JSON output (summary + violations).
  - `raw`: set to `"true"` to force raw Vivado text even when `format=json` is set.
  - `summary_only`: set to `"true"` to return only the parsed timing summary dict, no violations.
  - `violations_only`: set to `"true"` to return only violating paths (delegates to `get_timing_violations`).
  - `max_paths`: max violation paths to include. Default is `10`.
  - `exclude_met_paths`: set to `"true"` (default) to hide met paths in parsed output.
  - `report_file`: path to save the full raw timing text alongside parsed output.

  | `format` | `raw` | `violations_only` | `summary_only` | Output |
  |----------|-------|-------------------|----------------|--------|
  | — | — | — | — | raw Vivado text |
  | `json` | — | — | — | `{summary, violations}` JSON |
  | `json` | `true` | — | — | raw Vivado text |
  | — | — | `true` | — | violations list only |
  | — | — | — | `true` | summary dict only |

#### `report_drc`

- Parameters: none.
- Returns the raw `report_drc` text.

#### `get_timing_summary`

- Parameters: none.
- Returns compact parsed timing data:
  - No violation: returns `summary` only.
  - Violation exists: returns `summary` plus `violations` paths.

#### `get_timing_violations`

- Optional JSON fields:
  - `max_paths`: maximum number of violating paths to return. Default is `10`.

#### `report_timing_by_clock`

- Required JSON fields:
  - `clock`: clock name to analyze.
- Optional JSON fields:
  - `max_paths`: maximum number of paths to return. Default is `10`.

#### `generate_all_reports`

- Optional JSON fields:
  - `output_dir`: directory to write `reports.json`.
  - `label`: snapshot label used by compare commands.
- Returns a structured snapshot including timing, utilization, DRC excerpt, clocks, and power when available.

#### `report_power`

- Parameters: none.
- Returns parsed power summary JSON.

### Artifact commands

#### `generate_bitstream`

- Optional JSON fields:
  - `jobs`: parallel job count for `launch_runs impl_1 -to_step write_bitstream`.
- Runs `launch_runs impl_1 -to_step write_bitstream`, which **re-runs the implementation run through the write_bitstream step**. If implementation already completed cleanly, Vivado will skip unchanged steps; otherwise it re-executes from the last incomplete step.
- Example:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command generate_bitstream \
  --args '{"jobs":"4"}' --timeout-ms 300000
```

#### `write_checkpoint`

- Required JSON fields:
  - `file`: output checkpoint path, usually ending with `.dcp`.
- Example:

```bash
python3 skills/open-vivado/scripts/bridge.py send --command write_checkpoint \
  --args '{"file":"/path/to/design.dcp"}'
```

#### `read_checkpoint`

- Required JSON fields:
  - `file`: checkpoint path to load.

### Constraint and comparison commands

#### `list_timing_constraints`

- Parameters: none.
- Reads current XDC files and returns `create_clock`, `set_false_path`, `set_input_delay`, and `set_output_delay` lines.

#### `add_timing_constraint`

- Required JSON fields:
  - `type`: one of `clock`, `false_path`, `input_delay`, `output_delay`.
- Additional fields by type:
  - `clock`: `name`, `period`, optional `port`, optional `file`.
  - `false_path`: `from`, `to`, optional `file`.
  - `input_delay`: `clock`, `delay`, `port`, optional `file`.
  - `output_delay`: `clock`, `delay`, `port`, optional `file`.
- If `file` is omitted, the first existing constraint file is used.

#### `check_constraint_coverage`

- Parameters: none.
- Returns coarse counts for `create_clock`, `set_false_path`, `set_input_delay`, and `set_output_delay`.

#### `suggest_constraints`

- Parameters: none.
- Returns heuristic constraint suggestions based on current XDC coverage.

#### `compare_timing`

- Optional JSON fields:
  - `baseline`: stored snapshot label.
  - `current`: stored snapshot label.
- Without labels, the current live design snapshot is used.

#### `compare_utilization`

- Optional JSON fields:
  - `baseline`: stored snapshot label.
  - `current`: stored snapshot label.

#### `compare_power`

- Optional JSON fields:
  - `baseline`: stored snapshot label.
  - `current`: stored snapshot label.

#### `get_clocks`

- Parameters: none.
- Returns one line per defined clock with tab-separated fields: `name`, `period`, `frequency_mhz`, `waveform`, `is_generated`.
- Requires an open project with synthesis or implementation results loaded.

### Runtime and diagnostics commands

#### `set_power_opt`

- Optional JSON fields:
  - `strategy`: bridge preference such as `low`, `default`, or `high`.
- Stores a bridge-side power optimization preference for later build orchestration.

#### `get_incremental_status`

- Parameters: none.
- Returns the last tracked incremental build request.

#### `list_checkpoints`

- Parameters: none.
- Recursively lists `.dcp` files under the current project directory.

#### `compare_checkpoints`

- Required JSON fields:
  - `baseline`: baseline checkpoint path.
  - `current`: current checkpoint path.
- Compares file size, timestamp, and content hash.

#### `set_language`

- Required JSON fields:
  - `lang`: language tag such as `zh_CN` or `en_US`.

#### `get_build_stats`

- Parameters: none.
- Returns the latest recorded synthesis, implementation, and bitstream durations from bridge history.

#### `analyze_build_trends`

- Optional JSON fields:
  - `commits`: number of recent history samples to average. Default is `10`.

#### `compare_last_two_builds`

- Parameters: none.
- Compares timing and utilization deltas between the last two stored report snapshots.

#### `timing_trend`

- Optional JSON fields:
  - `last_n`: number of recent snapshots to include. Default is `5`.
- Returns per-build timing/utilization trend rows.

#### `diagnose_timing_violation`

- Optional JSON fields:
  - `path_index`: zero-based index into the current violation list. Default is `0`.
- Returns severity-classified guidance (`critical` / `moderate` / `minor`) with path-specific suggestions using the actual source, destination, and path group from the violation.

## Notes

- Most commands require an open project.
- Use JSON strings for `--args`.
- Treat outputs prefixed with `ERROR:` or `CRITICAL:` as hard failures.
- Bridge startup now uses a lock file in `~/.config/open-vivado/bridge_start.lock.json` to prevent duplicate Vivado launches.
- Development-oriented documentation lives under `doc/`.
