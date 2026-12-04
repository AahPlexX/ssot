---
name: ssot-check
description: Stage 6 of ssot-forge. Runs five independent checks on one drafted section, fixes or rewrites it, hands off to ssot-figures, and updates the index. Called by ssot-orchestrator.
---
# Stage: check (one section)

Run the five passes in order. Each pass reads only what it lists. Run each in
a separate call if the environment allows. Record results in
`checks/<nnnn>.md` as pass/fail with the exact failing text.

Image lines (`![...](figures/...)`) are not prose. Passes 1, 2, 3, and 5
skip them and never delete or reword them.

## 1. Cold reader
Reads: the section, `index.md` Terms.
You know only everyday things and the terms in the index. Go through the
section sentence by sentence. Fail on: a term used before it is explained; a
step that skips reasoning the reader could not supply; a reference to
something "covered earlier" that is not in the index. Read as if the figures
were missing: fail any passage that only makes sense with the picture.

## 2. Claims
Reads: the section, the ledger lines in its brief.
List every factual statement in the section. Fail on: a statement with no
matching claim; a statement stronger, weaker, or vaguer than its claim; a
missing condition or scope; use of an `unverified` claim. Also fail if a
claim listed in the brief is absent and the section's stated ability depends
on it.

## 3. Contradiction
Reads: the section, `index.md` Commitments, `examples.md`.
Also read `notation.json` if present. Check each relevant concept's name,
symbol, and unit against its preferred values. Do not flag the same symbol
when it denotes a different concept and the distinction is explicitly taught.
Fail if a unit change or conversion is unexplained.
Fail on any statement that conflicts with an earlier commitment, and any
example fact that differs from `examples.md`.
Also fail if the section teaches the same idea already recorded in an earlier
commitment, even when rephrased. Do not fail a brief reuse of the idea in a
genuinely new application. Cite the earlier section number in the check.

## 4. Genre and depth
Reads: the section, its brief, the Book rules in `charter.md`.
Fail on: anything addressed to a class or student; tasks, projects, or
exercises without full answers; a recap or preview; a form that does not
match the brief; a figure line the brief does not list, or a listed figure
with no line; a numbered figure reference. Then ask: after this section
alone plus earlier ones, could the reader do what the brief says under
"reader can afterwards"? If the section only defines or describes, fail it.

## 5. Style edit
Reads: the section and optional `ssot-book/style-bans.txt` (one literal phrase
per line; ignore blanks and lines starting with `#`). This pass edits directly.
Remove custom phrases when doing so preserves facts and required terms; record
any unavoidable exception. Also remove or rewrite:
- lists of three used for rhythm where the content has two items or four
- "not X but Y", "no X, no Y", and similar denial-then-claim sentences
- openers that announce ("It is important to note", "Let's look at")
- closing sentences that restate the paragraph
- questions the text asks and then answers itself
- words chosen for effect: delve, crucial, robust, leverage, seamless,
  landscape, realm, navigate, foster, pivotal, comprehensive, and the like
- bold text used for emphasis, and dashes used where a full stop works
- metaphors that carry no information
- hedges stacked on a statement the ledger supports plainly
Do not change any fact, number, or term while editing.

## Outcome

All pass:
1. If the brief lists figures and `state.json` has `"figures": true`, run
   ssot-figures for this section.
2. Append to `index.md`:
   - under Terms, one line per new term: `term | <nnnn> | meaning in ten words`
   - under Commitments, one line per key statement: `<nnnn> | statement`
3. If `state.json` contains `unit_transaction`, write `checks/<nnnn>.passed`
   containing only that exact token after the checks, figures, and index
   updates are saved. Never write a receipt for a failing or deferred section.
4. Advance the cursor.

Any fail: rewrite the section with ssot-draft, giving it the failing text and
reasons, and check again. Count the attempt in `retries`.

After two failed rewrites, pick the fallback that fits and log it:
- cold reader fails: a node is missing. Add the node and its claims, write a
  brief with a number between the neighbours (for example 0125), and put it
  in the queue before this section.
- claims fail: remove the unsupported statement. If the section's ability
  depends on it, research it, add it to the ledger, and retry once more.
  If it still cannot be supported, cut it and add a line to `open_issues.md`.
- depth fails: split the section into two briefs and queue both.
Then continue. Never wait for the user.
