# ssot-forge: instructions for any agent

This repository is a set of plain-text procedures for writing a complete study
book. It needs file read/write and web search. Figures also need python3.

When the user gives a subject or a certification exam name, or says "Continue"
while `ssot-book/state.json` exists in the working directory:

1. Read `skills/ssot-orchestrator/SKILL.md` in this repository and follow it.
2. The orchestrator names one stage file to read. Read only that one.
3. Never ask the user a question. Record choices in `ssot-book/decisions.md`.

Stage files:

| Stage        | File                                  |
|--------------|---------------------------------------|
| charter      | skills/ssot-charter/SKILL.md          |
| competencies | skills/ssot-competencies/SKILL.md     |
| ledger       | skills/ssot-ledger/SKILL.md           |
| graph        | skills/ssot-graph/SKILL.md            |
| plan         | skills/ssot-plan/SKILL.md             |
| draft        | skills/ssot-draft/SKILL.md            |
| check        | skills/ssot-check/SKILL.md            |
| figures      | skills/ssot-figures/SKILL.md          |
| audit        | skills/ssot-audit/SKILL.md            |

`skills/diagram-design/` is a third-party drawing skill (MIT, see its LICENSE).
Only ssot-figures calls it. Do not run its onboarding or ask its style
question.
