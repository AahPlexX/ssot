---
name: ssot-draft
description: Stage 5 of ssot-forge. Writes one section of the book from its brief. Called by ssot-orchestrator.
---
# Stage: draft (one section)

Read only these:
- `charter.md`
- `briefs/<nnnn>.md`
- the ledger lines named in the brief
- `index.md`
- `examples.md`
- `notation.json`, if present, for the concepts used in this section
- the last paragraph of the previous section file

Write: `sections/<nnnn>.md`.

## How to write it

1. Write for the reader in the charter. They have read every earlier section
   and nothing else.
2. Use a term only if it is in `index.md` under Terms, or explain it at the
   point of first use in this section.
3. State facts only from the listed ledger claims. Keep their precision:
   the same numbers, conditions, and scope. Leave out sources.
4. Follow the form in the brief. Use headings, tables, or steps only where
   the content needs them.
5. Explain why, as well as what. A reader who knows only definitions cannot
   do the work.
6. Use the example case named in the brief. Keep every fact of the case as
   written in `examples.md`. If you add a new fact to a case, add it to
   `examples.md`.
7. Apply the nodes listed under `reuse` to the new material so the reader
   uses them again. Do not re-explain them.
8. Begin where the previous section left off. No recap of the last section,
   no preview of the next, no summary at the end.
9. Write the way a careful practitioner writes a handbook: direct, specific,
   one statement per idea. If a sentence could appear in a book on any
   subject, replace it with one that could only appear in this one.

Chapter openings: the first section of a chapter starts with a `#` heading
for the chapter, then the section. Other sections start with `##`.

For calculations, use `$...$` for inline formulas and `$$...$$` for display
formulas. Use basic notation (for example fractions, roots, subscripts and
superscripts), not custom macros, LaTeX environments, or raw LaTeX. Introduce
every symbol and unit in words. If `notation.json` defines a preferred name,
symbol, or unit for the concept, use it consistently without changing values
or silently converting units. If conversion is needed, show it and keep the
ledger's source precision.

## Figures

If the brief lists figures, for each one:

1. Write the passage named in `after` so that it states in words everything
   the figure will show: every element, every relation, every value. The
   section must be complete for a reader who cannot see the figure.
2. Directly after that passage, on its own line, put:

       ![<caption from the brief>](figures/<id>.svg)

3. Where the text points to the figure, say "the figure below". Do not
   number figures.
4. Use the same words for the elements as the brief lists. The figure will
   be drawn with those exact labels.

Do not draw the figure and do not add figures the brief does not list.

Do not update `index.md`. The check stage does that after the section passes.
