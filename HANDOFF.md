# SSOT Forge implementation handoff

The exact requested backlog is in `todo.md`. It is a historical quotation: track completion here, not by changing that file. Clone `AahPlexX/ssot`, check out and fetch `main`, then read this file, the latest commits, and the affected skills before editing. No private conversation or credentials are required for a handoff.

## Baseline

- Baseline `5d770df`: plugin 0.2.2 has an in-session Claude Code continuation hook, not a headless runner. It activates by default on the namespaced start command, guards against repeated or unchanged saved state, and has a 100-continuation limit.
- Checkpoint `165e635` contains the reference appendix; `acc4b4d` adds notation and SVG accessibility instructions and local validation. Plugin 0.2.6 makes those instructions available via a regular update. Root `ssot.py` requires a Git checkout; Claude's marketplace installs only `forge/`.
- `forge/` is the installed plugin. `make-ssot-forge.sh` regenerates its authored files and the root marketplace. Keep those paired; rebuild into a temporary directory with `AUTHOR_NAME=AahPlexX NO_FIGURES=1` and compare all authored outputs. Keep vendored files and their modes untouched.
- Publish small, independently verified commits to `main` without PRs. Include changes to this handoff in the same commit as each milestone. Uncommitted work is not durable; if a milestone is interrupted, restart from the latest committed state noted here.

## User constraints

- No hardcoded topic examples. For item 12, use synthetic state for local tests and a caller-supplied subject for any explicitly requested live test. Do not generate a sample book by default.
- Status, lint, export, and diagnostics are local code, not model prompts. Headless generation and second-model checks must be opt-in and disclose they invoke models; no claim of a token/spend cap. Any checkpoint commits are opt-in and should not touch unrelated files or push user-generated content.
- Prioritize 2, 25, 27, and 29, then finish the full backlog. Do not label a feature complete if only instructions or scaffolding are present or its claimed behavior was not tested.

## Progress and restart point

| Items | State | Next action |
|---|---|---|
| 2 | Implemented; live validation pending | Version 0.2.3 makes the interactive hook opt-in. Root CLI `run` resumes an existing book with explicit consent and bounds. Fake runner tests cover successful completion, already-done no-op, stall, and permission denial. Live slash-command dispatch, Windows, and end-to-end book generation are not verified. |
| 5, 6, 8, 13 | Implemented and tested locally | `build` creates `book.md` and a linked contents list; `build --chapters` also uses chapter numbers from briefs to create chapter files. `estimate` reports planned sections/figures and estimates initial draft batches only; to see it before drafting starts, pause after planning. |
| 1, 16, 25, 33 | Partial | `status` reports counts including Markdown list entries in open issues (not unique unresolved incidents); `build` rewrites direct section links, not prose or arbitrary fragments; `lint` checks numbered paths and common inline links, but not all Markdown syntax or fragments; optional `style-bans.txt` is read by lint and the style pass, while the default bans still live in the skill. |
| 27, 29 | Implemented; live validation pending | Root CLI `quality` reads structured audit counts, unverified claims and dropped figures; audit skill emits metrics. `sources` inventories Markdown, text and PDFs; orchestration instructs local-first research. Tests use synthetic files; no live source ingestion verified. |
| 30 | Partial | `init --offline` adds supplied-source-only instructions and a restricted headless invocation; flag construction tested with a fake runner. Interactive mode is instruction-only, and no live offline dispatch or system network isolation was verified. |
| 7, 10 | Implemented for opt-in headless runs; live validation pending | `ssot.py run --recover-units` snapshots generated files before each one-unit call; `recover --confirm-rollback` restores the original state and generated files. `--section-checkpoints` commits passed snapshots to a separate local bare repository. Tests exercise interruption, receipt validation, isolated Git commits and interrupted cleanup. Interactive recovery is not implemented. |
| 11 | Partial | Headless batches journal start/end, retry counters, and recovery outcomes. Interactive logging and per-fallback attribution remain. |
| 4, 9 | Partial | Root `init` creates separate `ssot-book/<slug>/` workspaces with compatible inner book directories and accepts settings. Charter honors saved preferences by instruction. Inline slash options and fully integrated shelf selection are not implemented. |
| 3 | Partial; headless implementation tested with synthetic CLI events | Plugin 0.2.8 accepts a temporary limit from `run --adaptive-batches`. The runner grows or shrinks unprotected batches using prior main-thread context pressure, starts each stage conservatively, and leaves protected runs at one unit. Interactive sizing is unchanged. Live headless dispatch and telemetry remain unverified. |
| 12 | Partial | `doctor` finds local executables without launching a model. Add a topic-free fixture export and an opt-in live test only with a caller-supplied subject. |
| 14, 15 | Implemented and tested locally | Glossary uses saved Terms; index links literal term matches and defining sections. Semantic matching is not attempted. |
| 22, 24 | Partial | Full assembly copies approved charter sections and extracts complete pipe tables and display formulas from flagged reference sections, preserving links to the originals. Thresholds in unstructured prose and metadata completeness remain unverified. |
| 23, 32 | Partial | Objective map embedding and supplied-snapshot diff are tested using synthetic data. Audit instructions record the map. A refresh command that acquires the newer official blueprint is not built. |
| 17, 21 | Implemented in local export | `ssot.py export` writes PDF or EPUB with staged local figures; SVG figures are rasterized to PNG for export. Real conversion tests cover all three formats across the suite; check rendering and installation on Windows separately. There is no standalone PNG export command. |
| 18 | Implemented and tested locally | `export --format html` writes a self-contained reader from `templates/reader.html`: section rail with search, scroll-spy and progress bar, remembered light/dark theme, print styles, embedded figures and local MathML. Local tests cover the shell, escaping, stripped contents list and heading anchors; layout was reviewed in light and dark at 1440x900. No live browser, mobile-device or assistive-technology run was performed. |
| 19, 20 | Implemented; live validation pending | Draft skill documents formula delimiters and introductory notation; export tests exercise math. Figure skill requires accessible title/description; local `figure-a11y` checks SVG structure, but no live rendered book or assistive-technology checks were run. |
| 28, 35 | Instructions added; live validation pending | Ledger requires ranked sourcing and a primary source for high-stakes claims; the contradiction pass checks duplicate teaching against earlier commitments. No live evaluations run. |
| 36 | Instructions added; live validation pending | `init --mock-exam` requests a certification-only original exam and separate answer key. A live full-length generation, blueprint weight checks, and a bounded per-domain queue are not verified. |
| 31 | Partial | Tested `refresh-plan` finds volatile ledger claims and their consumers without model calls. Still needs explicitly authorized evidence refresh and selective rewrite with rollback. |
| 34 | Implemented; live validation pending | `notation.json` supports preferred names, symbols and units. Local lint flags explicit aliases. Draft and check skills apply preferred notation in context; no live evaluations run. |
| 26 | Not started | Add explicit second-model provider controls. |

Local checks: `python3 -B -m unittest discover -s tests -v` exercises the root CLI on topic-neutral fixtures and compares the rebuilt plugin and root marketplace against the committed files. It does not call a model. Root CLI changes do not need to be mirrored into the plugin generator unless a plugin integration is added.

At 0.2.7: recovery implementation is in `ssot_recovery.py` and the CLI; Claude's transaction and receipt instructions are paired with the generator. The pending backup lives under `ssot-book/.ssot-recovery/pending/`. A published checkpoint ref is the commit point; recovery finalizes rather than undoing an already published local ref. Tests use real local Git against synthetic book state; no live model, Windows, or full book run was tested. The PDF test verifies structure, not visual layout. The reader export is covered by `tests/test_reader.py`; its grid layout keeps `main` in the second column because the rail is fixed, and the sample screenshots were captured at 1440x900 in both themes.

Next: continue the remaining workflow, audit and teaching items in the table. Validate adaptive dispatch and recovery receipts with a real headless run only with a caller-supplied subject and explicit consent; never substitute estimates for missing data.
