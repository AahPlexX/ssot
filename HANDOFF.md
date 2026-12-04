# SSOT Forge implementation handoff

The exact requested backlog is in `todo.md`. It is a historical quotation: track completion here, not by changing that file. Clone `AahPlexX/ssot`, check out and fetch `main`, then read this file, the latest commits, and the affected skills before editing. No private conversation or credentials are required for a handoff.

## Baseline

- Baseline `5d770df`: plugin 0.2.2 has an in-session Claude Code continuation hook, not a headless runner. It activates by default on the namespaced start command, guards against repeated or unchanged saved state, and has a 100-continuation limit.
- `forge/` is the installed plugin. `make-ssot-forge.sh` regenerates its authored files and the root marketplace. Keep those paired; rebuild into a temporary directory with `AUTHOR_NAME=AahPlexX NO_FIGURES=1` and compare all authored outputs. Keep vendored files and their modes untouched.
- Publish small, independently verified commits to `main` without PRs. Include changes to this handoff in the same commit as each milestone. Uncommitted work is not durable; if a milestone is interrupted, restart from the latest committed state noted here.

## User constraints

- No hardcoded topic examples. For item 12, use synthetic state for local tests and a caller-supplied subject for any explicitly requested live test. Do not generate a sample book by default.
- Status, lint, export, and diagnostics are local code, not model prompts. Headless generation and second-model checks must be opt-in and disclose they invoke models; no claim of a token/spend cap. Any checkpoint commits are opt-in and should not touch unrelated files or push user-generated content.
- Prioritize 2, 25, 27, and 29, then finish the full backlog. Do not label a feature complete if only instructions or scaffolding are present or its claimed behavior was not tested.

## Progress and restart point

| Items | State | Next action |
|---|---|---|
| 2 | Partial (existing in-session hook only) | Make it opt-in; add explicit headless runner with bounded calls, interruption/progress checks, and tests against a fake runner. |
| 1, 5, 6, 13, 25 | Not started | Build a model-free, read-only status/lint CLI and safe manifest assembly; test invalid paths and malformed input. |
| 27, 29, 30 | Not started | Expose audited coverage and scenario counts without inventing missing metrics; define how local sources are inventoried and how offline runs prevent web search. |
| 3, 4, 7–12 | Not started | Define the state schema, isolated book paths and compatibility with existing books, unit journal, configuration, logging, and checks. |
| 14–24 | Not started | Define structured metadata and references before building the reader and converters. |
| 26, 28, 31–36 | Not started | Add explicit provider and refresh controls, sourcing rules and teaching audit extensions. |

Next: implement and commit the first local CLI slice. Read the existing `manifest.md`, plan, and audit contracts before deciding what to parse; never substitute estimates for missing data. Run unit tests without model calls. Record any live tests separately with their exact scope and result.
