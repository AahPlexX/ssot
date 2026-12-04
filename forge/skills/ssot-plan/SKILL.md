---
name: ssot-plan
description: Stage 4 of ssot-forge. Groups ordered nodes into chapters and writes a brief for every section, including any figures. Called by ssot-orchestrator.
---
# Stage: plan

First unit: read `graph/order.md` and `charter.md`. Cut the order into
chapters at natural topic boundaries without reordering nodes. Write
`briefs/chapters.md` (chapter number, title, node ids). Create two to five
running cases in `examples.md`: realistic situations from the subject with
fixed names, numbers, and circumstances that can carry many sections. Then
queue one unit per chapter.

Chapter unit: read that chapter's nodes and write one brief per section.
A section usually covers one node; join two or three small nodes that are
always used together.

Section files are numbered in tens: 0010, 0020, 0030. This leaves room to
insert sections later. Briefs use the same number.

## Brief format: briefs/<nnnn>.md

    # <nnnn> <section title>
    chapter: <n>
    nodes: N-...
    reader can afterwards: <one or two concrete abilities>
    may assume: <node ids taught earlier that this section builds on>
    claims: C-..., C-...
    form: <see below>
    reuse: <earlier node ids to apply again here, in a new situation>
    example case: <case name from examples.md, or "new: <facts>">
    size: short|medium|long
    figures: none

## Choosing the form

- concept: explanation that starts from something the reader already has,
  then a case that shows it working, then where it stops applying.
- procedure: when it is used, the steps in order with the reason for each,
  one full run on a case, what goes wrong and how to tell.
- calculation: what the quantity means, the method, a fully worked case with
  units, a check on whether the answer is sensible.
- judgment: the options, what each depends on, two or three contrasting cases
  that come out differently, and why.
- reference: a table or list, with a short note on how it is used in practice.
- physical: what the technique achieves, the sequence, what correct and
  incorrect feel or look like, safety, and a plain statement that reading
  does not replace practice.

Size follows how many competencies the nodes serve and the domain weight.

## Deciding on figures

Skip this part if `state.json` has `"figures": false`.

The default is `figures: none`. There is no target number per section or per
chapter. Give a section a figure only when one of these is true:

- several things relate to each other and the pattern of relations is the
  point (structure, hierarchy, containment, overlap)
- a process branches, loops, or passes between parties
- parts have a physical or spatial arrangement the reader must picture
- quantities are compared, or change over time, and the shape of the data
  is the point
- events or phases have an order and spacing that matter

Do not plan a figure for: a list, a single idea, a straight sequence of
steps that numbered text already shows, content a table shows better, or
decoration. Ask: would a careful reader understand this faster from a
drawing than from a well-written paragraph? If not, no figure.

If the content needs a kind of picture listed as "not drawable" in the
charter, plan no figure, make sure the brief's size allows a full description
in words, and add a "figure not available" line to `open_issues.md`.

To choose the type, read the visual-type table in
`../diagram-design/SKILL.md` (the diagram-design skill). Pick the type whose
"if you're showing" line matches the content. If none matches well, plan no
figure. Do not bend content to fit a type.
Then read the chosen type's linked reference file in
`../diagram-design/references/` and follow its size guidance and the type's
row in `../diagram-design/references/layout-budget.md`.

At most two figures per section. Replace `figures: none` with:

    figures:
      - id: <nnnn>-a
        shows: <one sentence: the relation, arrangement, or comparison>
        type: <type name from the diagram-design table>
        elements: <every label that will appear; follow the chosen type's size guidance>
        relations: <which element connects to, contains, or precedes which>
        values: <numbers to plot, each with its claim id or examples.md case; or none>
        focus: <the one or two elements the reader should look at first>
        after: <the idea in the section that the figure follows>
        caption: <one plain sentence saying what to see>

Every element, relation, and value must come from the section's claims or
from `examples.md`. A figure that uses a running case uses its exact facts.

After the last chapter, set the draft queue to all brief numbers in order.
