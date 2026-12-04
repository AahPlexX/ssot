---
name: ssot-audit
description: Stage 7 of ssot-forge. Verifies coverage, tests the book against practitioner scenarios without reading it whole, rechecks volatile claims, verifies figure links, and writes the manifest. Called by ssot-orchestrator.
---
# Stage: audit

Queue, in order: `coverage`, `order`, `scenarios`, `currency`, `manifest`.
Never load the full book. Work from `competencies.md`, `briefs/`, `index.md`,
and single sections.

## coverage
Build `audit/coverage.md`: one row per competency, listing the sections whose
briefs serve it through their nodes. A competency with no passed section is a
hole. For certification input, also list every blueprint objective and its
sections.

## order
Read `index.md` Terms and the `may assume` line of each brief. Every assumed
node must be taught in a lower-numbered section. Record violations.

## scenarios
For each domain write realistic situations a practitioner meets, three to six
per domain depending on weight, mixing routine and awkward ones. Certification
input: also write questions in the exam's style for each objective.
For each one: use `index.md` to pick the sections that should answer it, read
only those, and answer using only what they say. Do not open the figures;
the text must be enough. Record in `audit/scenarios.md` whether the book was
sufficient and what was missing. Process a few scenarios per unit.

## currency
For every ledger claim marked `volatile`, search again and confirm it still
holds for the version in the charter. Where it changed, update the ledger and
queue the sections that use it for rewriting. A rewritten section has its
figures redrawn.

## Repair loop
If coverage, order, scenarios, or currency found problems and `audit_round`
is below `max_audit_rounds`: create the missing nodes, claims, and briefs
(use in-between numbers), queue those sections plus any rewrites, increase
`audit_round`, and set `stage` to `draft`. The run returns here afterwards.
If the limit is reached, write the remaining problems to `open_issues.md`
and go on to manifest.

## manifest
1. If the charter lists limits of a book, make sure the first section states
   them to the reader in plain words.
2. Figure links: search the section files for lines starting with `![`.
   Every linked file must exist in `figures/`. Remove any line whose file is
   missing and log it. Do not read the sections in full for this.
3. Write `manifest.md`: one section file path per line, relative to
   `ssot-book/`, in numeric order. No other lines except `#` comments.
4. Write the final summary at the top of `open_issues.md`: number of
   sections, number of figures, figures dropped or not available, unresolved
   items, exam version and lookup date.
5. Write `audit/metrics.json` using the final audit records only:

       {"coverage":{"covered":<integer>,"total":<integer>},
        "scenarios":{"passed":<integer>,"total":<integer>}}

   Count unique competencies and unique evaluated scenarios. Count a scenario
   as passed only if the scenario report says the book was sufficient. Omit
   a metric if its counts cannot be established; never estimate it.
6. Certification only: write `audit/objective-map.json` from the verified
   blueprint and coverage audit. Use a top-level `version` string and an
   `objectives` object keyed by official objective IDs. Each objective has
   `title`, `sections` (an array of four-digit strings in the final manifest),
   and `domain` and `weight` only if officially published at that granularity.
   Record uncovered objectives with an empty array. If the blueprint cannot
   be verified, log that instead of drafting a guessed map.
7. Certification only, if the saved setting `mock_exam` is true: write
   `mock-exam.md` and a separate `mock-exam-answers.md`. Match the officially
   documented question count and blueprint domain weights; round allocations
   by largest remainder so the counts add up. Write original questions only,
   never confidential or recalled exam items. Give the answer, reasoning,
   objective ID, and supporting ledger claims for each question. If count,
   weights, or evidence are not verified, record the limitation and do not
   label the practice set as a full-length mock exam.
8. Set `stage` to `done`.
