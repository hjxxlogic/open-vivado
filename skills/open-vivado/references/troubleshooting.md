# Open Vivado Troubleshooting

## Common Runtime Issues

### Connection refused / cannot connect to Vivado

- Confirm Vivado is running.
- Confirm Tcl server side is active and reachable.
- Confirm port values match on both sides.

### No open project

- Most tools require `open_project()` or `create_project()` first.
- Use non-project tools for checkpoint/in-memory flows when no project is intended.

### Synthesis or implementation errors

- Parse extracted error lines returned by the build tools.
- Use warnings and report tools to separate fatal errors from quality issues.
- Re-run after fixing root-cause files/constraints.

### Hardware programming path issues

- Re-open Hardware Manager and reconnect `hw_server`.
- Re-enumerate targets/devices before programming.
- Verify bitstream path points to the latest generated artifact.

## Timing Metric Interpretation

- WNS (Worst Negative Slack): negative means setup violation, target `>= 0 ns`.
- TNS (Total Negative Slack): sum of setup violations, target `0 ns`.
- WHS (Worst Hold Slack): hold margin indicator, usually validated post-route.
- THS (Total Hold Slack): sum of hold violations, target `0 ns`.

## Tool Result Semantics

- Successful responses include command output and/or report text.
- Failures are typically prefixed with `ERROR:` or `CRITICAL:`.
- Treat prefixed failures as blocking until corrected.

## Debugging Guidance

- Re-check flow order when errors appear (project open, files added, top set, constraints present, then build).
- Use focused reports after each stage instead of waiting for full-flow failure.
- Prefer incremental diagnosis: fix one blocker, re-run, then proceed.
