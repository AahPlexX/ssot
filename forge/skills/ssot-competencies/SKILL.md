---
name: ssot-competencies
description: Stage 1 of ssot-forge. Researches what a working expert in the subject does and writes it as a competency list. Called by ssot-orchestrator.
---
# Stage: competencies

Reads: `charter.md`. Uses web search.
Writes: `competencies.md`, appends to `decisions.md`.

"Expert" means a person who can do the work unsupervised. Define it by what
that person does, never by a list of topics.

## Steps

1. Search for: the exam blueprint (if any), the field's body of knowledge or
   standards, job task analyses, job postings for senior roles, practitioner
   handbooks, and accounts of common mistakes made by beginners.
2. Write competencies as actions with an object and a condition. Good:
   "Choose between method A and method B for a given situation and justify
   the choice." Bad: "Understand methods."
3. Cover four kinds: tasks carried out, decisions made, faults or problems
   diagnosed, and things explained to others. Include the unwritten practice
   that official outlines leave out.
4. Certification input: every blueprint objective must map to at least one
   competency. The blueprint is the minimum. Add what real work needs beyond it.
5. Group competencies into 4 to 12 domains. Give each an id.

## competencies.md layout

    # Competencies
    ## D-01 <domain name>     weight: <exam % or high/medium/low>
    - K-001 <competency>      kind: task|decision|diagnosis|explanation
    - K-002 ...

Finish by listing, at the bottom, any blueprint objective or practitioner task
you found but could not place, with the reason.
