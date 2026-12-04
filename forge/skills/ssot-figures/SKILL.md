---
name: ssot-figures
description: Part of ssot-forge. Draws and checks the figures planned for one book section, using the diagram-design skill. Called by ssot-check after a section passes its text checks.
---
# Stage: figures (one section)

Runs after the section has passed its five text checks.

## When to skip

- `state.json` has `"figures": false`, or the brief says `figures: none`.
- The diagram-design skill cannot be found, either at `../diagram-design/`
  beside this skill's folder or installed in the environment. In that case
  remove the section's image lines, write one line to `open_issues.md`
  ("figures unavailable: diagram-design not found"), set `"figures": false`
  in `state.json`, and continue.

## Reads

- the figure entries in `briefs/<nnnn>.md`
- `sections/<nnnn>.md`
- the ledger lines and `examples.md` cases the figure entries name
- the diagram-design `SKILL.md`, and only the one type reference it points
  to for the chosen type

## Draw

For each figure entry:

1. Styling is already decided. The working directory has a `.diagram-design`
   file selecting the default profile. Do not run onboarding. Do not ask the
   user anything. If the skill's first-run step calls for a question, the
   answer is "keep default".
2. Follow the diagram-design skill for the type named in the entry. Use the
   static, light, minimal variant with no header, cards, or footer.
3. Use exactly the entry's elements as labels, spelled as written. Draw
   exactly its relations. Plot exactly its values. Add nothing else: no
   extra nodes, no annotations with new facts, no invented data points.
4. Put the accent on the `focus` elements only.
5. Stay within the skill's own size limit. If the entry cannot be drawn
   within it, draw the core relation and leave the rest to the text.
6. Write `ssot-book/figures/<id>.html`.
7. Export the SVG, from the diagram-design skill folder:

       python3 scripts/export_svg.py <path>/ssot-book/figures/<id>.html <path>/ssot-book/figures/<id>.svg --system-fonts

   If python3 is not available, produce the same file by following the
   manual algorithm in the skill's `references/export.md`.
8. Verify the exported SVG includes a top-level `<title>` and `<desc>` with
   unique IDs, and a root `role="img"` with `aria-labelledby` referencing both.
   Use a short title and describe the actual relationships, direction, and
   essential values in reading order. Derive the description from the brief
   and section, not from new facts. Keep the Markdown caption as the image's
   alternative text for formats that use PNG.

## Check

Run in a separate call if the environment allows. Read the `.svg` text, the
figure entry, and the section. Fail on:

- a label that is not in the entry's `elements`, or one that is missing
- a connection, containment, or order that differs from `relations`
- a number that differs from `values`, or an axis with no unit where the
  values have one
- anything in the figure the section text does not also state
- more than two accented elements
- an SVG with no `viewBox`, or text elements positioned outside it
- a missing title or description, unresolved accessibility IDs, or an SVG
  description that omits a relationship or value essential to understanding
- a caption that does not say what the reader should see

If the environment can render and view images, look at the figure and also
fail on overlapping labels, clipped text, or lines crossing through labels.

## Outcome

Pass: leave the image line in the section as it is.

Fail: redraw once with the failing points listed, and check again.

Second fail: delete `figures/<id>.html` and `figures/<id>.svg`, remove the
image line from the section, change "the figure below" wording in the
section to plain statement, and add a line to `open_issues.md`
("figure dropped: <id>, <reason>"). The section is still complete because
its text never depended on the figure. Continue.
