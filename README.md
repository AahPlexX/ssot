# ssot

Turns one input — a subject or a certification exam — into a complete study book written for a reader with no prior knowledge, with figures. After that first input, the only user message needed is `Continue`.

The plugin is in [`forge/`](forge/). That folder is the installable unit; the rest of the repository is the script that generates it.

## Layout

| Path | What it is |
|------|------------|
| `forge/` | the plugin: manifests, commands, `AGENTS.md`, stage skills, vendored drawing skill |
| `forge/.claude-plugin/` | `plugin.json` and `marketplace.json` |
| `forge/skills/` | `ssot-orchestrator`, one skill per stage (charter, competencies, ledger, graph, plan, draft, check, figures, audit), and `diagram-design` |
| `make-ssot-forge.sh` | generator for `forge/` — the source of the tree, committed verbatim |
| `forge/README.md` | what the run writes into `ssot-book/`, and settings |

## Install for Claude Code

The marketplace root is `forge/`, because that is the directory holding `.claude-plugin/marketplace.json`. Clone, then add that directory:

```bash
git clone https://github.com/AahPlexX/ssot.git
cd ssot
claude plugin marketplace add ./forge
claude plugin install ssot-forge@ssot-forge-marketplace
```

`claude plugin install` takes the entry name from `marketplace.json` followed by `@` and the marketplace name, as described in the [plugin marketplace docs](https://docs.claude.com/en/docs/claude-code/plugin-marketplaces).

Adding `AahPlexX/ssot` straight from GitHub does not work as the repository stands: Claude Code looks for `.claude-plugin/marketplace.json` at the repository root, and here it is one level down in `forge/`.

To try a change without installing, load the folder directly:

```bash
claude --plugin-dir forge/
```

## Install for any other agent

`forge/` is plain text plus small Python scripts. Copy it anywhere, then point the agent at `forge/AGENTS.md`, which names the one stage file to read next. The agent needs file read/write and web search; figures also need `python3`.

## Use

```
/ssot Cisco CCNA 200-301
```

then, for each further batch of work:

```
/continue
```

The agent never asks a question. Choices it makes on its own are appended to `ssot-book/decisions.md`. When `ssot-book/state.json` says `"stage": "done"`, join the sections:

```bash
cd ssot-book && cat $(grep -v '^#' manifest.md) > book.md
```

Keep `book.md` inside `ssot-book/`, because the text links to its figures by relative path.

`ssot-book/state.json` is editable between turns: `units_per_turn` (default 3), `max_audit_rounds` (default 3), `figures` (true or false).

## Figures

Figures are drawn by [diagram-design](https://github.com/cathrynlavery/diagram-design), vendored unmodified into `forge/skills/diagram-design/` under the MIT licence. `forge/skills/diagram-design/VENDORED.md` records the commit that was copied. The run writes a `.diagram-design` file containing `profile: default` in the working directory, so the drawing skill never stops to ask about styling. Set `"figures": false` in `state.json` to skip drawing entirely.

## Rebuild `forge/` from the script

```bash
bash make-ssot-forge.sh forge
```

The script writes the whole tree, including a fresh copy of `diagram-design`. It refuses to run if the target directory already exists.

| Variable | Effect |
|----------|--------|
| `NO_FIGURES=1` | skip vendoring `diagram-design`; the book will have no figures |
| `DD_REF=<branch or tag>` | version of `diagram-design` to vendor (default `main`) |
| `DD_REPO=<git url>` | alternate source for `diagram-design` |

Vendoring needs `git` and network access. The generated `plugin.json` and `marketplace.json` carry `CHANGE_ME` in the author and owner fields; the copies committed here have both set to `AahPlexX`.
