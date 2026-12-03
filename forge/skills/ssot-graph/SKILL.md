---
name: ssot-graph
description: Stage 3 of ssot-forge. Breaks competencies into concept nodes with prerequisites, finds gaps, and computes the teaching order. Called by ssot-orchestrator.
---
# Stage: graph

Queue: one unit per domain, then one final unit named `merge`.
Reads (domain unit): `charter.md`, the domain's competencies, `ledger/D-xx.md`,
and `graph/titles.md`.
Writes: `graph/D-xx.md`, `graph/titles.md`; the merge unit writes
`graph/order.md`.

## Domain unit

1. For each competency ask: what must a person understand or be able to do
   immediately before this? Write each answer as a node.
2. Ask the same question of every new node. Stop only when the answer is
   everyday adult knowledge. Mark that prerequisite `BASELINE`.
3. Before creating a node, check `graph/titles.md`. Reuse an existing node
   instead of creating a duplicate. Add new nodes to titles.md.
4. Give every node a type:
   - concept: an idea to understand
   - procedure: ordered steps to carry out
   - calculation: a quantitative method
   - judgment: a choice that depends on circumstances
   - reference: facts to look up or memorise
   - physical: a bodily or hands-on technique
5. Attach the ledger claims the node needs. If a node has no claims, research
   it now and add claims to the ledger. A node with no claims may not exist.
6. Keep nodes small: one idea, one procedure, or one decision each.

## Node format

    ## N-<nnn> <title>
    type: <type>
    requires: N-xxx, N-yyy | BASELINE
    serves: K-xxx, K-yyy
    claims: C-..., C-...

## Merge unit

1. Read every `graph/D-xx.md` header block (id, requires). Do not read claims.
2. Gap check: every id in a `requires` line must exist. Create missing nodes
   and research their claims.
3. Cycle check: if A requires B and B requires A, split one of them so the
   shared part comes first.
4. Sort so that every node comes after everything it requires. Among nodes
   that are free to go next, prefer the one that continues the current topic.
5. Write `graph/order.md`: one node id and title per line, in teaching order.
