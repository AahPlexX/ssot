---
name: ssot-ledger
description: Stage 2 of ssot-forge. Researches one competency domain and records sourced, dated claims in the ledger. Called by ssot-orchestrator.
---
# Stage: ledger

Queue: one unit per domain in `competencies.md`.
Reads: `charter.md`, the one domain's block in `competencies.md`.
Writes: `ledger/D-xx.md`, appends to `open_issues.md`.

## Steps for one domain

1. For each competency, research what a person must know to do it: facts,
   definitions, rules, procedures with their steps, formulas, thresholds,
   typical values, common errors, and the reasons behind each.
2. Prefer primary sources: the standard, the regulation, the vendor or
   issuing body, the original text. Use secondary sources to find practice
   detail and to cross-check. Rank them in this order: official or primary
   evidence, independent expert secondary evidence, then other material for
   leads only. For claims where an error could cause harm or loss, require at
   least one authoritative primary source in addition to the independent
   corroboration below. Otherwise mark the claim `unverified`.
3. Record one claim per line. Write the claim in full so it can be used
   without opening the source.
4. Mark a claim `volatile` if it depends on a law, version, price, limit, or
   anything else that is revised. Volatile claims and claims where an error
   could cause harm or loss need two independent sources.
5. When sources disagree, find out why (version, region, error), record the
   resolved claim, and note the scope it holds for. If it cannot be resolved,
   mark it `unverified` and add it to `open_issues.md`.
6. Record depth. A claim that only defines a word is not enough for a
   competency. Each competency needs the how and the why.
7. Where a competency depends on data a reader would normally see plotted
   (a trend, a distribution, a comparison of quantities), record the actual
   values as claims. Figures may use only recorded values.

## Line format

    C-<domain>-<nnn> | <claim> | src: <title or url> | date: <source date> | applies: <version/region/all> | vol: stable|volatile | n: <number of sources> | status: ok|resolved|unverified

`unverified` claims may not be used by the writer or in a figure.
