# ssot-forge

Turns one input (a subject or a certification exam) into a complete study book
written for a reader with no prior knowledge. Claude Code can continue
automatically; manual Continue is also available.

## Use

- Claude Code: install as a plugin, then run `/ssot-forge:ssot <subject or exam>`.
  To opt in, launch `SSOT_AUTO_CONTINUE=1 claude` with Bash and Python 3.8+ on
  PATH. The Stop hook makes additional model calls while saved workflow
  state advances and stops at `done`. Permission prompts still apply. It pauses
  on stalled progress or after 100 automatic continuations in one run.
- Press Esc in Claude Code to interrupt. Automation is off by default.
  To resume a paused book one batch at a
  time, use `/ssot-forge:continue` (or just type Continue).
- Any other agent with file access and web search: point it at `AGENTS.md`.

All work is written to `./ssot-book/` in the directory where the agent runs.
When `state.json` shows `"stage": "done"`, concatenate the files listed in
`ssot-book/manifest.md` in order. Example:

    cd ssot-book && cat $(grep -v '^#' manifest.md) > book.md

Keep `book.md` inside `ssot-book/` (or move the `figures/` folder with it),
because the book links to its figures by relative path.

## Files the run creates

    state.json        stage, unit queue, retry counts
    charter.md        reader, scope, book rules
    decisions.md      choices the agent made without asking
    competencies.md   what an expert can do
    ledger/           sourced claims
    graph/            concept nodes, prerequisites, teaching order
    briefs/           one brief per section
    index.md          terms taught and statements committed to
    examples.md       fixed facts for running examples
    sections/         the book, one file per section
    figures/          one .html and one .svg per figure
    open_issues.md    anything that could not be verified
    manifest.md       final file order

The run also creates `.diagram-design` in the working directory, containing
`profile: default`, so the drawing skill never stops to ask about styling.

## Figures

Figures are drawn by diagram-design (https://github.com/cathrynlavery/diagram-design),
copied into `skills/diagram-design/` when this plugin was built. It is MIT
licensed; its LICENSE file is kept beside it. `VENDORED.md` in that folder
records the commit that was copied.

## Settings

Edit `ssot-book/state.json` between turns if wanted:
`units_per_turn` (default 3), `max_audit_rounds` (default 3), and
`figures` (true or false).
