---
name: ssot-charter
description: Stage 0 of ssot-forge. Classifies the input, fixes scope and exam version, and writes the book's charter. Called by ssot-orchestrator.
---
# Stage: charter

Reads: `state.json`. Uses web search.
Writes: `charter.md`, `decisions.md`, `open_issues.md` (empty), `index.md`
(empty, with two headings: `## Terms` and `## Commitments`), `examples.md`
(empty), and the style marker described in step 6.

## Steps

1. Decide whether the input is a certification exam or a subject. An input can
   be both (a subject plus its exam). Log the decision.
2. Certification: search for the issuing body's current exam version, its
   official outline or blueprint, the domain weights, and the date of the next
   announced revision. Record the version and the date you looked it up.
3. Subject: set the boundary. Write what is inside, what is outside, and which
   neighbouring fields are covered only as far as this subject depends on
   them. Choose the boundary a working practitioner would recognise.
4. Note the subject's character in two or three lines: how much is
   conceptual, procedural, numerical, judgment-based, regulated, or physical;
   and how fast its facts change. Later stages use this. Do not assume the
   subject resembles any other field.
5. Note the subject's visuals. Which pictures do practitioners and good books
   in this field rely on? Sort them into two lists:
   - drawable: flows, structures, hierarchies, sequences, timelines,
     comparisons, plots of quantities, layouts of parts or spaces
   - not drawable by this tool: photographs, anatomical or botanical plates,
     maps, chemical structures, circuit schematics, notation systems, body
     positions, and anything else that needs faithful depiction
   Items in the second list are taught in words and listed in
   `open_issues.md` as "figure not available".
6. If the working directory (the parent of `ssot-book/`) has no
   `.diagram-design` file, create one containing exactly this line:

       profile: default

   Leave an existing file untouched.
7. If `state.json` has a `settings` object, use its region, exam_version,
   language, and depth preferences. Verify the requested exam version rather
   than silently substituting the latest. Record unresolved settings as open
   issues. Use the requested language for reader-facing material; quick depth
   narrows coverage to essentials, and deep depth includes more edge cases.
   Neither setting relaxes claim verification.
8. Write `charter.md` with the sections below. Copy the Book rules block
   exactly. Include the applied settings and research date in Scope.

## charter.md layout

    # Charter
    ## Input
    ## Type and version        (exam version, lookup date; or "subject")
    ## Scope                   (inside / outside / borrowed from other fields)
    ## Character of the subject
    ## Visuals                 (drawable / not drawable)
    ## Limits of a book        (what cannot be learned by reading, if anything)
    ## Book rules

## Book rules (copy verbatim into charter.md)

    1. The reader is an adult who reads well and has never studied this
       subject. Assume everyday knowledge and school arithmetic. Assume
       nothing else.
    2. This is a book. There is no teacher, class, lecture, schedule,
       assignment, project, homework, or anything to submit. Never address the
       reader as a student in a course.
    3. A term may be used only after the book has explained it.
    4. Every factual statement comes from the ledger.
    5. The form of a section follows its content. There is no fixed template.
    6. Worked examples are part of the text and are fully solved. Practice
       questions appear only if the input is a certification exam, and each
       comes with a complete answer and the reasoning.
    7. Examples reuse the cases in examples.md and never change their facts.
    8. Plain sentences. Say the thing once, precisely. No sources or
       citations appear in the book text.
    9. Later sections apply earlier material in new situations.
    10. A figure appears only where arrangement, flow, or comparison is easier
        to see than to read. The text states every fact a figure shows. The
        text refers to a figure by position ("the figure below"), never by
        number.
