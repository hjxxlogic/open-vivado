# Open Vivado Troubleshooting

## Common Runtime Issues

### Connection refused / cannot connect to Vivado

- Confirm Vivado is running via `python3 scripts/bridge.py status`.
- Check if bridge process is alive (PID in status output).
- Confirm port values match in `~/.config/open-vivado/runtime.json`.
- Check `~/.config/open-vivado/logs/bridge.log` for startup errors.
- Verify firewall allows localhost connections on the assigned port.

### Vivado binary not found

- Linux resolution order: `XILINX_VIVADO` → `/opt/vivado/bin/vivado` → `/opt/*/bin/vivado` → `/opt/*/*/bin/vivado`.
- Windows requires `XILINX_VIVADO` and expects Vivado under `<XILINX_VIVADO>/bin`.
- Override discovery with `--vivado-bin /path/to/vivado`.
- Verify the binary has execute permissions: `ls -l /path/to/vivado`.

### Vivado starts but socket not ready

- Check log for Tcl errors: `tail -50 ~/.config/open-vivado/logs/bridge.log`.
- Common causes:
  - Tcl syntax errors in `vivado_socket_server.tcl`
  - Port already in use by another process
  - Vivado exiting immediately after launch
- Increase timeout: `--timeout-ms 60000` for slow systems.

### Windows Python resolution failed

- Bridge expects Vivado-bundled Python on Windows.
- If auto-detect fails, pass `--python-bin <path-to-python.exe>`.
- Typical location: `%XILINX_VIVADO%\tps\win64\python-3.x\python.exe`.

### No open project

- Most tools require `open_project()` or `create_project()` first.
- Check project status: `client.get_project_info()`.
- Use non-project tools for checkpoint/in-memory flows when no project is intended.

### Synthesis or implementation errors

- Parse extracted error lines returned by the build tools.
- Check log files in project runs directory: `<project>/runs/synth_1/runme.log`.
- Use warnings and report tools to separate fatal errors from quality issues.
- Re-run after fixing root-cause files/constraints.
- Common errors:
  - Missing top module
  - Syntax errors in HDL
  - Constraint file errors
  - Part mismatch

### Hardware programming path issues

- Re-open Hardware Manager and reconnect `hw_server`.
- Re-enumerate targets/devices before programming.
- Verify bitstream path points to the latest generated artifact.

### Python API errors

**"Command failed: Missing required parameter"**
- Check that all required parameters are provided
- Verify JSON serialization is working correctly
- Example: `create_project(name, path, part)` requires all three

**"RuntimeError: No port available"**
- Bridge is not running
- Start bridge: `python3 scripts/bridge.py start`

**Connection timeout**
- Increase timeout for long-running operations
- Example: `client.wait_synthesis()` may need 5+ minutes for large designs

**JSON parsing errors**
- Ensure special characters in paths are properly escaped
- Use raw strings or forward slashes in paths

## Timing Metric Interpretation

- **WNS (Worst Negative Slack)**: negative means setup violation, target `>= 0 ns`.
- **TNS (Total Negative Slack)**: sum of setup violations, target `0 ns`.
- **WHS (Worst Hold Slack)**: hold margin indicator, usually validated post-route.
- **THS (Total Hold Slack)**: sum of hold violations, target `0 ns`.

Timing closure strategy:
1. Fix setup violations first (WNS/TNS)
2. Then address hold violations (WHS/THS)
3. Iterate constraints and implementation strategies
4. Consider pipelining or clock frequency reduction if needed

## Tool Result Semantics

- Successful responses include command output and/or report text.
- Failures are typically prefixed with `ERROR:` or `CRITICAL:`.
- Treat prefixed failures as blocking until corrected.
- Bridge responses also include protocol-level `ok/result/error/elapsed_ms`.

Python API:
- Returns result string on success
- Raises `RuntimeError` on failure with error message
- Check return values for status information

## Safe vs Unsafe Mode

- `safe` mode only allows structured commands with JSON arguments (recommended).
- `unsafe` mode is disabled by default; enable with bridge startup flag `--unsafe`.
- Use `unsafe` mode only for trusted local debugging or advanced Tcl operations.
- All documented commands work in safe mode.

## Debugging Guidance

- Re-check flow order when errors appear (project open, files added, top set, constraints present, then build).
- Use focused reports after each stage instead of waiting for full-flow failure.
- Prefer incremental diagnosis: fix one blocker, re-run, then proceed.
- Check log files for detailed error messages.
- Verify file paths are absolute and correct.
- Ensure sufficient disk space for build outputs.

## Performance Tips

- Use `jobs` parameter to parallelize synthesis/implementation (e.g., `jobs=4`).
- Close unused projects to free memory.
- Use checkpoints to save intermediate results.
- Monitor system resources during large builds.
- Consider incremental compilation for iterative changes.

## Platform-Specific Issues

**Linux/WSL:**
- Ensure Vivado has execute permissions
- Check `LD_LIBRARY_PATH` if Vivado fails to start
- WSL may require Windows Vivado installation via `/mnt/c/...` paths

**Windows:**
- Use forward slashes or escaped backslashes in paths
- Ensure Vivado batch file is accessible
- Check Windows Defender/antivirus isn't blocking socket connections

## Getting Help

- Check bridge log: `~/.config/open-vivado/logs/bridge.log`
- Check Vivado log: `<project>/vivado.log`
- Check run logs: `<project>/runs/synth_1/runme.log`
- Enable debug logging in Tcl server for detailed protocol traces
- Report issues with log excerpts and command sequences
