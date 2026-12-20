# T3: hazards that threaten the practice

The runtime flags hazards in a project area (flood, fire, landslide, wind, heat, drought) with the rules in its
`config/project_risk.toml`, the same for every practice. T3 says how much each hazard threatens the practice
itself: flooding can drown young agroforestry but is what a wetland needs. So the runtime can warn where a
hazard matters for the practice, say why, and stay quiet where it does not.

The hazard maps are read twice, for two questions:

| Question | Table | Feeds |
|---|---|---|
| Does the practice protect people from the hazard? (mangroves and cyclones) | T6, its hazard priorities | the opportunity space |
| Does the hazard damage the practice? (fire and plantations) | T3, here | project risk |

A place can be both: a good place for the practice and a risk to it. The runtime shows both, never one net number.
## How it is built

```sh
python3 runtime_inputs/build.py   # or only T3: python3 runtime_inputs/t3/threats.py
```

| File | Written by | What it is |
|---|---|---|
| `claims.csv` | `threats.py` | Every live asset-threat claim, sorted by practice and hazard, with its quote. The reading list. Dropped and held findings (latest review a flag, query, reopen or drop) are left out, so no judgement can rest on them |
| `ai-skill-output/threats.csv` | a person, or the `t3-threats` skill | One judgement per practice, family and hazard |
| `threats.csv` | `threats.py` | The judgements, checked. What the runtime reads |

The script only sorts and checks. It never judges a threat: that needs the quotes read, by a person or the skill.
Without `ai-skill-output/threats.csv` it still runs, and `threats.csv` is empty.

## Reading `claims.csv`

One row per claim.

- `nbs_id`, `family`: the practice and, where the paper is about one, the family.
- `hazard`: the hazard the claim is about, as the claim records it (`flood`, `wind_cyclone`, `wave_exposure`...),
  not yet in the runtime's names.
- `evidence_id`, `source_id`: the claim and the paper it is from. Claims from one paper are not independent.
- `variable`: what was measured or rated.
- `quote`: what the source says. Judge from this alone. The register's direction field is left out on purpose:
  it marks both "copes well" and "seedlings blown away" as positive.

Many claims are WOCAT ratings ("flash flood: copes moderately"): a land user's or compiler's rating of one case.
They count for less than measured damage, and several from one technology count as one.

## Judging the threats

First check [the four T3 warnings and their limits](../../.agents/skills/source-command-t3t6-synthesise/SKILL.md#rating-scope).
Include the key condition in `reason`. Flag any scope the row cannot represent for review.
The runtime cannot enforce conditions stated only in prose.

Do this the same way by hand or with the skill. Work one practice and one hazard at a time: filter `claims.csv` on
`nbs_id` and `hazard`, read every quote, then write one row in `ai-skill-output/threats.csv`. Keep the rows
already there.

Columns: `nbs_id,family,hazard,sensitivity,exposure,frequency,confidence,evidence_ids,reason`

- `family`: blank for the practice as a whole. Add a family row only where that family's claims clearly differ;
  the runtime uses a family row before the practice row.
- `hazard`: one of the runtime's hazard maps: `drought_hazard`, `flood_hazard`, `coastal_flood_hazard`,
  `fire_hazard`, `landslide_hazard`, `wind_cyclone_hazard`, `heat_stress_hazard`. A claim recorded under another
  name can support the nearest one (storm surge and wave exposure for `coastal_flood_hazard`, extreme rainfall for
  `flood_hazard` or `landslide_hazard`); say so in `reason`.
- `sensitivity`: how severe the damage is when the practice is hit by the hazard at the stated `exposure`. It
  grades severity, not how often it happens; that is `frequency`.
  - `not_graded`: left ungraded on purpose, so the family does not take the practice's grade; the flag still
    shows, without a grade. `confidence` and `evidence_ids` stay empty and `reason` says why;
  - `none`: no damage, or the practice needs it (flooding for a wetland);
  - `low`: minor damage that recovers without help;
  - `moderate`: real damage or losses that need repair or replanting;
  - `high` and `very_high`: severe damage, including possible failure or destruction.
  Do not infer severity from frequency. Flag an unresolved distinction between the two highest classes for review.
- `exposure`: the exposure and vulnerable stage the grade is for, as the evidence states it: the hazard's strength
  or duration and what is hit, such as "prolonged deep flooding of young plantings" or "category 4-5 cyclone on
  tall stands".
- `frequency`: observed failure frequency, in the evidence's own terms, such as "38% of log dams failed in one
  flood" or "1 of 4 WOCAT cases copes not well". `not reported` when the evidence gives no rate.
- `confidence`: `very_low` to `very_high`, from how much good evidence there is and how well it agrees.
  One source is `low` at most. Ratings count for less than measured damage.
- `evidence_ids`: the claims the judgement rests on, separated by `;`.
- `reason`: one or two sentences: what the key claims found, and why that sensitivity and confidence.

Leave a hazard out when its claims cannot support a judgement; the runtime then keeps its usual rule.
A practice protecting people from a hazard is not the practice withstanding it: judge only damage to the
practice. Protection is T6's.

Then run `python3 runtime_inputs/t3/threats.py`. It stops on an unknown sensitivity or confidence, an empty exposure or frequency,
a second row for the same practice, family and hazard, a row with no reason, or an evidence ID that is not an asset-threat claim
on that practice. A person reads every new or changed row before it is committed; for the skill's rows that is
the review.

## How the runtime uses it

Where a project-risk rule flags a cell, the runtime shows the practice's sensitivity and reason beside the flag.
What it does with the flag (warn, ignore, exclude) stays the rule's `action` in the run file: the method treats
this as a screen for feasibility, not a safety verdict.

These judgements are a quick provisional table, not the accepted T3/T6 synthesis in `workflows/synthesis`.
