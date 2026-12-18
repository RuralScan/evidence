---
name: t3-threats
description: Judge from the asset-threat evidence how much each hazard (flood, fire, landslide, wind, heat, drought) threatens a practice itself, as one sensitivity and confidence per practice, family and hazard, which explain the runtime's project-risk flags. Use when asked to fill or update T3, T3 threats or asset sensitivity for a practice. Whether a practice protects people from a hazard is T6 (t6-effects).
---

# T3 threats

Read `runtime_inputs/t3/README.md` first. Its sections "Reading claims.csv" and "Judging the threats" are the
rules; a person following them by hand does the same job. Run every command from the evidence repo root.

Read [Rating scope](../../.agents/skills/source-command-t3t6-synthesise/SKILL.md#rating-scope)
before judging a matching T3 row. Apply the inclusion checks, respect holds and state
the qualification in `reason`. Report any scope the row cannot represent. Use only
the provisional workflow below for this task.

1. Run `python3 runtime_inputs/t3/threats.py` so `runtime_inputs/t3/claims.csv` is current.
2. For the practice asked for, take one hazard at a time. Read every quote of its claims in `claims.csv`, then
   write its row in `runtime_inputs/t3/ai-skill-output/threats.csv` as the README says. Keep other rows.
3. Run the script again and fix every error it prints. Never edit the script to pass a row.
4. Report one line per judgement (hazard, sensitivity at its exposure, frequency, confidence, the key
   evidence) and each hazard left out with why. Say the rows are not reviewed: a person reads them before they
   are committed.
