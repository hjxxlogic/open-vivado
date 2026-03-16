---
name: open-vivado
description: Use when the task requires end-to-end FPGA development in AMD Vivado through tool calls, including project setup, RTL/XDC authoring, synthesis, implementation, timing analysis, IP and Block Design integration, simulation, hardware programming, embedded XSCT flows, and hardware debug with ILA/VIO/JTAG-AXI.
---

# Open Vivado

Use this skill for Vivado-centric FPGA workflows that need structured, tool-driven execution across design, build, analysis, programming, simulation, embedded bring-up, and hardware debug.

Keep this file lightweight. Load reference files only when needed.

## Workflow

1. Confirm Vivado context is available and reachable by the automation layer.
2. Choose flow:
- Project flow (`create_project`/`open_project`) for standard development.
- Non-project flow for checkpoint/in-memory operations.
3. Perform source/constraint edits and top-module setup.
4. Run synthesis/implementation/bitstream as needed.
5. Analyze timing/utilization/DRC and iterate.
6. Continue with simulation, block design, embedded flow, or hardware debug.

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
