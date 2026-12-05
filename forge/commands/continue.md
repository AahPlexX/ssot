---
description: Advance the study book in ./ssot-book by the next units of work.
---
Follow the ssot-orchestrator skill. Read ssot-book/state.json and do the next
units of work. Do not ask the user any questions.

Optional invocation arguments: `$ARGUMENTS`

If the arguments are exactly `--batch-units` followed by an integer from 1
through 6, use that integer as this invocation's temporary unit limit. Stop
at a stage boundary; queue setup counts as one unit. Do not save the limit
to `state.json`; a recovery transaction still takes precedence. Ignore any
other arguments and use the normal limit.
