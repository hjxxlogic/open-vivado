# Repository Guidelines

## Project Structure & Module Organization

This repository is a skill package, not an application codebase. Keep edits focused on skill artifacts:

- `skills/open-vivado/SKILL.md`: primary skill entrypoint (frontmatter + workflow guidance).
- `skills/open-vivado/references/`: detailed capability and workflow docs.
- `skills/open-vivado/agents/openai.yaml`: UI/runtime metadata for skill discovery and invocation.
- `llms.md`: source/background document; do not treat as the active skill spec once content is migrated.

When adding new content, prefer progressive disclosure: keep `SKILL.md` concise and move detailed material into `references/`.

## Build, Test, and Development Commands

There is no compile/build pipeline in this repository. Use validation and content checks:

- `python3 /home/hj/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/open-vivado`
  - Validates `SKILL.md` frontmatter and required fields.
- `rg -n "license|activate|pricing|plan" skills/open-vivado`
  - Confirms restricted commercial terms are not reintroduced.
- `find skills/open-vivado -maxdepth 6 -type f | sort`
  - Quick inventory of expected skill files.

## Coding Style & Naming Conventions

- Use Markdown with short sections and actionable language.
- Use sentence-case prose; keep tool names and commands in backticks.
- Skill names must be hyphen-case and lowercase (example: `open-vivado`).
- Keep YAML strings quoted in `agents/openai.yaml`.
- Prefer ASCII unless existing files require Unicode.

## Testing Guidelines

Testing here means documentation integrity and skill validity:

- Run `quick_validate.py` after any `SKILL.md` edit.
- Verify links and file references are correct after moving/renaming docs.
- Check that examples match available tool names and workflow order.

## Commit & Pull Request Guidelines

Git history is not available in this workspace snapshot, so use a consistent standard:

- Commit format: Conventional Commits (e.g., `docs: update open-vivado troubleshooting`).
- Keep PRs scoped to one logical change (structure, wording, or capability expansion).
- PR description should include: purpose, changed files, validation commands run, and notable assumptions.
- Include before/after snippets for major wording or structure changes.

## Agent-Specific Instructions

- Preserve functional capability coverage.
- Exclude licensing/activation/pricing instructions unless explicitly requested.
- Do not add unrelated auxiliary docs; keep the skill package minimal and maintainable.
