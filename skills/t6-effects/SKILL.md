---
name: t6-effects
description: Judge from the effect evidence what a practice does to each priority of the opportunity space (drought, erosion, poverty, biodiversity, and the hazards it protects people from such as fire and cyclones), as one effect and confidence per practice, family and priority, which become the runtime's starting weights. Use when asked to fill or update T6, T6 effects or T6 weights for a practice.
---

# T6 effects

Read `runtime_inputs/t6/README.md` first. Its sections "Reading claims.csv" and "Judging the effects" are the
rules; a person following them by hand does the same job. Run every command from the evidence repo root.

Read [Rating scope](../../.agents/skills/source-command-t3t6-synthesise/SKILL.md#rating-scope)
before judging a matching T6 row. Apply the inclusion checks, respect holds and state
the qualification in `reason`. Report any scope the row cannot represent. Use only
the provisional workflow below for this task.

1. Run `python3 runtime_inputs/t6/weights.py` so `runtime_inputs/t6/claims.csv` is current.
2. For the practice asked for, take one priority at a time. Read every quote of its claims in `claims.csv`,
   then write its row in `runtime_inputs/t6/ai-skill-output/effects.csv` as the README says. Keep other rows.
3. Run the script again and fix every error it prints. Never edit the script to pass a row.
4. Report one line per judgement (priority, effect, confidence, weight, the key evidence) and each priority
   left out with why. Say the rows are not reviewed: a person reads them before they are committed.
