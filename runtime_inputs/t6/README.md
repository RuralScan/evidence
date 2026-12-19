# T6: starting weights for the hotspots

The runtime ranks the opportunity space by how severe each priority is in a place: drought, erosion, poverty,
biodiversity and the rest. T6 says how much the practice helps with each priority, so a place ranks high where
a problem is severe and the practice helps with it. The user can still change the weights in the run file.

The priorities are T5's, plus the hazards a practice can protect people from, named like the runtime's hazard
maps: `drought_hazard`, `flood_hazard`, `heat_stress_hazard` (already in T5), `fire_hazard`,
`wind_cyclone_hazard`, `coastal_flood_hazard` and `waterlogging_hazard`. So cyclones in a place and mangroves
that protect against them make it a good place for mangroves. What a hazard does to the practice itself (fire
burning a plantation) is T3's, and feeds project risk.

## How it is built

```sh
python3 runtime_inputs/build.py   # or only T6: python3 runtime_inputs/t6/weights.py
```

| File | Written by | What it is |
|---|---|---|
| `claims.csv` | `weights.py` | Every live effect claim, sorted by practice and priority, with its quote. The reading list. Dropped and held findings (latest review a flag, query, reopen or drop) are left out, so no judgement can rest on them |
| `ai-skill-output/effects.csv` | a person, or the `t6-effects` skill | One judgement per practice, family and priority |
| `weights.csv` | `weights.py` | The judgements, checked, with their weight. What the runtime reads |

The script only sorts and checks. It never judges an effect: that needs the quotes read, by a person or the
skill. Without `effects.csv` it still runs, and `weights.csv` is empty.

## Reading `claims.csv`

One row per claim and priority. A claim that speaks to two priorities has two rows.

- `nbs_id`, `family`: the practice and, where the paper is about one, the family.
- `priority`: the priority the claim speaks to, as the register's crosswalk routes it. The crosswalk sends
  claims on livelihoods under a hazard (yield in a drought year, cyclone losses) to T3's "livelihood mitigation";
  they are listed here under the hazard. A yield, income or food claim counts only for the hazard the claim names.
  `coastal_flood_hazard` has no claims of its own: judge it from the `flood_hazard` claims about the coast.
- `evidence_id`, `source_id`: the claim and the paper it is from. Claims from one paper are not independent.
- `variable`: what the paper measured.
- `helps`: `positive` when the practice helps with the priority, `negative` when it makes it worse, `none` when
  the paper found no effect, `mixed`. The script turns the paper's direction round where the outcome is a harm:
  less erosion is `positive`.
- `framing`: `loss` when the paper measured what happens when the vegetation or practice is lost ("if the
  mangroves were lost, 28% more people would flood"). `helps` is then the direction of the loss, so it usually
  reads the wrong way round for the practice: a loss that worsens flooding supports the practice. It is left as
  the paper measured it, as the method asks; decide from the quote whether and how it supports the practice,
  and count it as indirect. `presence` is the usual case. Blank means the claim was extracted before the field
  existed, so read the quote for it too.
- `proximity`: how close the measure is to the priority: `direct`, `component` (one part of it) or `proxy`
  (a stand-in, such as yield for food insecurity).
- `quote`: what the paper says. Judge from this, not from `helps` alone: a claim can be routed to a priority it
  barely speaks to.

## Judging the effects

First check [the eight T6 benefits and their limits](../../.agents/skills/source-command-t3t6-synthesise/SKILL.md#rating-scope).
Include the key condition in `reason`. Flag any scope the row cannot represent for review.
The runtime cannot enforce conditions stated only in prose.

Do this the same way by hand or with the skill. Work one practice and one priority at a time: filter
`claims.csv` on `nbs_id` and `priority`, read every quote, then write one row in `ai-skill-output/effects.csv`.
Keep the rows already there for other practices and priorities.

Columns: `nbs_id,family,priority,effect,confidence,evidence_ids,reason`

- `family`: blank for the practice as a whole. Add a family row only where that family's claims clearly differ
  from the practice's; the runtime uses a family row before the practice row.
- `effect`: one of
  - `strong_positive`, `moderate_positive`, `slight_positive`: how much the practice helps. Size comes from
    what the quotes report (a 10-fold drop in soil loss is strong), not from how many papers there are;
  - `no_relationship`: the papers show no effect. This needs evidence of no effect, not missing evidence;
  - `slight_negative`, `moderate_negative`, `strong_negative`: the practice makes the priority worse. Keep
    harm, even when the practice helps with everything else;
  - `conflicting_evidence`: material findings point both ways. Never average them into `no_relationship`.
- `confidence`: `very_low`, `low`, `medium`, `high` or `very_high`. How much good evidence there is and how
  well it agrees. One paper is `low` at most. `component` and `proxy` claims count for less than `direct`
  ones, and several claims from one paper count as one.
- `evidence_ids`: the claims the judgement rests on, separated by `;`.
- `reason`: one or two sentences: what the key claims found, and why that size and confidence.

For a hazard, judge the protection under the hazard, not the practice's effect in normal years: higher
yields every year are `production_gap`, not drought protection. A practice that makes things worse under the
hazard (trees competing with crops for water in a drought) is negative.

Leave a priority out when its claims cannot support a judgement. It then has no weight, which is honest.
Never choose an effect to get a weight.

Then run `python3 runtime_inputs/t6/weights.py`. It stops on an unknown effect or confidence, a second row for
the same practice, family and priority, a row with no reason, or an evidence ID that is not a claim on that
practice and priority (for `coastal_flood_hazard`, on `flood_hazard`). A person reads every new or changed row of `effects.csv` before it is committed; for
the skill's rows that is the review.

## The weight

| Effect | Weight at `medium` confidence or better | Below `medium` |
|---|---|---|
| strong benefit | 3 | 0 |
| moderate benefit | 2 | 0 |
| slight benefit | 1 | 0 |
| no effect, harm, conflicting | 0 | 0 |

The steps 3, 2, 1 are a convention: the method treats the effect scale as an order, not as measurements.
These judgements are a quick provisional table. They are not the accepted T3/T6 synthesis in
`workflows/synthesis` and do not replace it.
