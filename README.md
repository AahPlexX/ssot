# ssot

Turns one input — a subject or a certification exam — into a study book for a reader with no prior knowledge, with figures. In Claude Code, it can continue automatically after the initial command.

The plugin is in [`forge/`](forge/). That folder is the installable unit; the rest of the repository is the script that generates it.

## Layout

| Path | What it is |
|------|------------|
| `.claude-plugin/marketplace.json` | marketplace at the repository root; lists the plugin at `./forge` |
| `forge/` | the plugin: manifests, commands, `AGENTS.md`, stage skills, vendored drawing skill |
| `forge/.claude-plugin/` | `plugin.json` and the plugin-local `marketplace.json` |
| `forge/skills/` | `ssot-orchestrator`, one skill per stage (charter, competencies, ledger, graph, plan, draft, check, figures, audit), and `diagram-design` |
| `make-ssot-forge.sh` | generator for `forge/` and the root marketplace — the source of both, committed verbatim |
| `forge/README.md` | what the run writes into `ssot-book/`, and settings |

## Install for Claude Code

In Bash, add the marketplace and install the plugin in one command:

```bash
claude plugin install ssot-forge --marketplace AahPlexX/ssot
```

The marketplace lives in `.claude-plugin/marketplace.json` at the repository root and lists the plugin with `"source": "./forge"`. `claude plugin install` takes the entry name from that file, followed by `@` and the marketplace name, as described in the [plugin marketplace docs](https://docs.claude.com/en/docs/claude-code/plugin-marketplaces).

To work from a clone instead, add the plugin folder as the marketplace:

```bash
git clone https://github.com/AahPlexX/ssot.git
cd ssot
claude plugin marketplace add ./forge
claude plugin install ssot-forge@ssot-forge-marketplace
```

That route reads `forge/.claude-plugin/marketplace.json`, whose `source` is `"./"`, and yields the same install id. Use one route or the other — Claude Code will not hold two marketplaces with the same name.

To try a change without installing:

```bash
claude --plugin-dir forge/
```

## Install for any other agent

`forge/` is plain text plus small Python scripts. Copy it anywhere, then point the agent at `forge/AGENTS.md`, which names the one stage file to read next. The agent needs file read/write and web search; figures also need `python3`.

## Use

```
/ssot-forge:ssot <your subject or exam>
```

Run this inside Claude Code from the folder where you want the book saved, replacing the placeholder with your own input. Manual mode is the default. With Bash and Python 3.8+ on PATH, launch `SSOT_AUTO_CONTINUE=1 claude` to opt in to the Stop hook and its additional model calls. The hook stops at `done`, when saved progress stalls, or after 100 automatic continuations. Normal permissions still apply. The limit is not a token budget.

Press Esc to interrupt. To resume manually, run the following once per batch:

```
/ssot-forge:continue
```

The agent never asks a question. Choices it makes on its own are appended to `ssot-book/decisions.md`.

Place relevant PDFs, Markdown, or text in `ssot-book/sources/` before starting a run. The workflow reads relevant supplied sources before researching a stage and prefers them when they are authoritative and applicable. Use `python3 ssot.py sources` to inventory these files locally; this does not upload them or invoke Claude. The workflow is not offline merely because local sources exist.

Use `init --offline` to request supplied-source-only research. The headless runner restricts Claude's tools to local files and disables inherited MCP configuration in this mode; it still needs a Claude connection and is not a system-level network sandbox. Interactive use relies on the workflow instructions, not a tool restriction.

### Keep multiple books in one parent folder

Run the local `ssot.py init` command with `--subject` and your own quoted input. You may also supply `--slug`, `--region`, `--exam-version`, `--language`, `--depth`, and `--figures`; see `python3 ssot.py --help`. It creates a separate `ssot-book/<slug>/` workspace, prints its path, and does not start Claude. Slug collisions get a numeric suffix. Open Claude Code in that workspace and use `/ssot-forge:continue` to start the saved charter. Each workspace has its own inner `ssot-book/` so the existing plugin layout still works. Git Bash users can run the root CLI by its absolute checkout path from any workspace.

### Opt in to headless continuation

Start the book interactively first. Then, from the trusted workspace that contains `ssot-book/`, run `python3 /path/to/ssot/ssot.py run --allow-model-calls --max-batches 5` using the path to your checkout. This invokes Claude in the foreground, uses model quota, and does not bypass permissions. It stops on a reported failure, permission denial, timeout, repeated checkpoint, completion, or the requested batch limit. Do not run it concurrently with an interactive run on the same book.

Headless batches record their start and outcome in `ssot-book/run-log.jsonl`. `status` shows the latest record. If a batch failed or was interrupted, review state and partial files before resuming with `--acknowledge-review`. This detects batch interruptions; it does not roll back individual writes.

With plugin **0.2.8 or newer**, add `--adaptive-batches` to `run` alongside `--allow-model-calls`. Each run and stage starts at one unit. The runner uses the prior batch’s largest observed main-conversation request (including cache tokens and output) relative to its reported context window. Within a stage, it can add one unit after a full batch at 50% or less, or halve the request at 75% or more, up to six units and no more than the work remaining. Missing measurements fall back to one unit. The log records the requested units and observed percentage. This is a heuristic for separate calls, not a live context reading or a token or spending cap. It does not change the saved batch size or interactive continuation, and cannot be combined with recovery or section checkpoints.

### Protect individual units and keep local checkpoints

Update the plugin to **0.2.7 or newer** and pull the latest checkout before using these flags. Run the CLI from the book workspace, as above.

- Add `--recover-units` to `run` to snapshot managed book files before each headless unit. This sets one unit per Claude call temporarily, so a protected run may make more model calls than a regular batched run. On interruption or failure, stop any active runner, then run `ssot.py recover --confirm-rollback` via Python and restart the headless run to retry at the restored cursor. `status` shows whether a unit is pending. Recovery overwrites unfinished generated state and output; it leaves supplied sources, custom settings files, and unrelated workspace files alone.
- Add `--section-checkpoints` to `run` to enable recovery and make a local Git commit for each section the workflow reports as passed. Commits capture the managed book snapshot, not just the section text. They live in `ssot-book/.ssot-recovery/checkpoints.git`, do not touch the project index, and are never pushed by this tool. The snapshot can contain private book content. Use `git --git-dir=ssot-book/.ssot-recovery/checkpoints.git log checkpoints` to inspect history; use `git show` with the same `--git-dir` to recover individual versions separately.

Recovery is for the local headless runner, not the interactive Stop hook. Use one writer only, and do not edit the book or run Claude interactively in the same workspace during a protected unit. Backups cover workflow-generated Markdown, state and artifacts under `ledger`, `graph`, `briefs`, `sections`, `checks`, `figures` and `audit`, not external tool effects or exports such as `book.pdf`.

### Inspect and assemble a book without Claude

From a checkout of this repository, run these in Bash at the `$` prompt. If the book is in another folder, append `--book` followed by the quoted path to its `ssot-book` directory. The commands use only local files and Python 3.8+; on Windows you can replace `python3` with `py -3`.

```bash
python3 ssot.py status
python3 ssot.py quality
python3 ssot.py lint
python3 ssot.py build
```

`status` distinguishes draft files from sections in the final manifest. Use `lint` and `build` when the manifest exists. `lint` checks numbered manifest paths and supported inline Markdown links; it does not crawl external URLs or check factual accuracy. To flag custom phrases, put one literal phrase per line in `ssot-book/style-bans.txt`. `build` writes `ssot-book/book.md` with a linked contents list, keeping figure links relative to the book folder. It leaves an existing `book.md` untouched if a check fails.

`quality` reports saved audit coverage and scenario results, unverified ledger claims, and figures logged as dropped. Older books may not have recorded all metrics. Missing measurements are not treated as zero.

After `build`, run `python3 ssot.py export --format html` (or `epub` or `pdf`). Export uses Pandoc locally, converts SVG figures to embedded PNG with `rsvg-convert`, and supports a restricted subset of `$…$` and `$$…$$` math. PDF additionally needs XeLaTeX and DejaVu Serif. HTML is a standalone reading file with a built-in reader: a fixed contents rail (off-canvas drawer below 60rem) with client-side search, scroll-spy active section, reading-progress bar, remembered light/dark theme, print styles, and embedded figures. It needs no network access and no extra assets. Export rejects remote images and is intended for book files you trust.

Run `python3 ssot.py figure-a11y` to check SVG title, description and accessibility references without a model. It checks structure, not whether the description communicates the diagram accurately.

`python3 ssot.py build --chapters` also creates chapter files using the chapter number in each saved brief. `python3 ssot.py estimate` reads completed briefs and projects initial drafting batches at the configured batch size; it excludes repair and audit work. `python3 ssot.py doctor` inventories local executables only; it does not test sign-in, web search, or figure rendering.

The full book includes available scope and version details from the charter, a glossary from the saved Terms list, a literal-match term index, and an appendix with links, pipe tables, and display formulas from sections tagged `reference`. Unstructured threshold statements remain in their source sections. Missing metadata is omitted rather than guessed.

Certification builds include an objective map when the audit records one. Use `ssot.py blueprint-diff --current` with the path to a newer, verified JSON snapshot to compare IDs, titles, domains and weights locally. It does not fetch the latest blueprint. `init --mock-exam` requests an original mock exam and separate answers for certification runs; that generation uses model quota and requires verified exam details.

`python3 ssot.py refresh-plan` lists volatile claims and the numbered sections that cite them in their briefs. It is a local review aid: it does not recheck sources or rewrite the book.

Optionally add `notation.json` to the book directory. Key it by concept ID. Each concept requires a `name` and can add `symbol` and `unit`; each field is an object with a `preferred` string and an optional `avoid` array. `lint` flags explicitly listed alternatives outside fenced code. It does not infer whether an unlisted synonym, symbol, or unit is used for the same concept.

`ssot-book/state.json` is editable between turns: `units_per_turn` (default 3), `max_audit_rounds` (default 3), `figures` (true or false).

## Figures

Figures are drawn by [diagram-design](https://github.com/cathrynlavery/diagram-design), vendored unmodified into `forge/skills/diagram-design/` under the MIT licence. `forge/skills/diagram-design/VENDORED.md` records the commit that was copied. The run writes a `.diagram-design` file containing `profile: default` in the working directory, so the drawing skill never stops to ask about styling. Set `"figures": false` in `state.json` to skip drawing entirely.

## Rebuild `forge/` from the script

```bash
AUTHOR_NAME=AahPlexX bash make-ssot-forge.sh forge
```

Run the command above from the repository root. The script writes the plugin tree, including a fresh copy of `diagram-design`, and refuses to run if the target directory already exists. Without a target argument, it builds `ssot-forge/` in the current directory.

Only a build of this repository's `forge/` regenerates the repository-root `.claude-plugin/marketplace.json`, with `"source": "./forge"`. A different target builds a standalone plugin with its own local manifest and leaves the repository marketplace untouched. It does not generate a marketplace beside the alternate target.

| Variable | Effect |
|----------|--------|
| `AUTHOR_NAME=<name>` | author and owner written into all three manifests (default `CHANGE_ME`) |
| `NO_FIGURES=1` | skip vendoring `diagram-design`; the book will have no figures |
| `DD_REF=<branch or tag>` | version of `diagram-design` to vendor (default `main`) |
| `DD_REPO=<git url>` | alternate source for `diagram-design` |

Vendoring needs `git` and network access. The committed tree was generated with `AUTHOR_NAME=AahPlexX`, which is why the manifests name AahPlexX rather than `CHANGE_ME`; rebuilding `forge/` with that variable reproduces them byte for byte.
