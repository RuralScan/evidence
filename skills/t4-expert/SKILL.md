---
name: t4-expert
description: Review the T4 suitability table the way a domain expert would. Part A judges whether each row's limits make sense, in general or for a named region, and writes a verdict per row. Part B proposes what is missing (foundational constraints, approved rules that could transfer to another family) and small adjustments to existing curves, including common-sense and heuristic knowledge the evidence register lacks; an independent critic then tries to refute each proposal. Use when asked to sanity-check, validate or review T4, check T4 for a region, check T4 for missing constraints or transferable rules, or propose curve adjustments.
---

# Expert review of T4

T4 is the suitability table: for each practice family and variable, what turns a map value into
a 0 to 1 score. It is built by script from many papers, so some rows are wrong: mixed units,
limits in the wrong order, a value that no agronomist or ecologist would accept.

The skill has two parts. Run the one the user asks for.

- **Part A, review each row** (sections 1 to 4): says whether each row makes sense. It flags. It never
  changes a value. Writes `review.csv`.
- **Part B, proposals** (section 5): proposes what is missing and small adjustments, from the evidence and
  from common sense; an independent critic tests each one. A person decides; approved proposals become rows
  of `expert_rules.csv`. Writes `proposals.csv`.

Neither part edits `expert_rules.csv`, the curves or the trace tables, and neither marks anything approved.

Run every command from the evidence repo root.

**Withheld variables.** Rows marked `withheld` in `runtime_inputs/t4/trace/t4.csv` were ruled out of scoring by a person (`kind` = `withhold` in `runtime_inputs/t4/expert_rules.csv`). `withheld` names the limits that are out of scoring (`all` for the whole variable). Do not review those limits as if they score. Mention them only if you think a withhold should be lifted, and say why.

## 1. Build and read

```sh
python3 runtime_inputs/build.py
```

Read `runtime_inputs/t4/trace/t4.csv`. One row is one practice family, variable and unit:

- `abs_min`, `abs_max`: hard limits. Outside them the practice does not work. `none` means no
  limit on that side. Blank means nobody said.
- `opt_low`, `opt_high`: the best range.
- `seen_min`, `seen_max`: where documented cases were seen working. Not a limit.
- `general`: which hard limits came from general knowledge, not from a paper.
- `conflict`: problems the build already found.

If the user names a region, review for that region. If not, review in general and leave
`region` blank.

## 2. Judge each row

Ask of every row:

- **Is it the right kind of number?** Does the size fit the variable and unit? An aridity index
  in the thousands, a slope of 475 or a distance in feet is a sign of a mixed unit or scale.
- **Is the order logical?** `abs_min` ≤ `opt_low` ≤ `opt_high` ≤ `abs_max`.
- **Does it fit the practice family?** Think about how this family works. Terracing wants
  slope, spate irrigation wants almost none, mangroves need tidal flooding.
- **Does it agree with its neighbours?** Compare the same variable across the families of one
  practice, and the same cell in two units (5 percent slope is not 5 degrees).
- **Does it agree with where it was seen working?** A seen range far outside the limits means
  one of them is wrong.
- **For a region:** would the limit wrongly rule out, or wrongly allow, land where the practice
  is known to work or fail there?

Three checks matter most, because a hard limit rules land out everywhere, whatever the other curves say.
It needs more certainty than an optimum.

- **Unsupported hard limit** (`issue` = `unsupported_hard_limit`). A hard limit that `general` says came from
  general knowledge, not a paper, or one that rests on a single paper's study area. Is it a physical limit
  that holds wherever the practice could be tried, or a rough estimate? Try to name a place where the
  practice works beyond it. If you can, it is not a global limit. Example: a mean annual temperature floor
  of -10 C for forest, when larch forest grows on continuous permafrost where the station averages -10.6 C
  (Wieczorek et al. 2017, Silva Fennica 51(3), 1666). AI-written limits are welcome where they fill a real
  gap; flag the ones that are guesses dressed as vetoes.
- **Overlap** (`issue` = `overlap`). Does another row, or an approved rule in the same family, measure the
  same thing? A proxy next to the real measure counts twice: mean annual temperature or an elevation
  ceiling next to a seasonal warmth rule, rainfall next to aridity. Say which to keep; usually the more
  direct measure.
- **Biome or region only** (`issue` = `biome_specific`). Is the limit true only in some biomes or regions,
  such as a frost limit that only tropical species have, or a rainfall floor written for humid forest? Name
  where it holds. It should not be a hard limit everywhere.

To find out why a row looks wrong, look up its `evidence_ids` in `runtime_inputs/t4/trace/thresholds.csv`, and the
claim's `quote` in `registers/schema/registers/EV_evidence_register.csv`. Say which it is:
the paper really says this, the claim was extracted wrongly, sources measure different things,
or a general limit is off.

## 3. Write `runtime_inputs/t4/ai-skill-output/review.csv`

Columns: `nbs_id,family,variable,unit,region,verdict,issue,reason,suggestion`

One row for every row of `runtime_inputs/t4/trace/t4.csv`, copying the first four columns exactly.

- `verdict`:
  - `ok`: a domain expert would accept it.
  - `suspect`: possible, but unusual enough that a person should look.
  - `wrong`: cannot be right as written.
- `issue`: `unsupported_hard_limit`, `overlap` or `biome_specific` when one of the three checks above
  applies (the main one, if several); blank otherwise.
- `reason`: one or two sentences. Required for `suspect` and `wrong`. For `ok`, a few words on
  why are enough.
- `suggestion`: what a person should do, such as "check ev_x: paper gives degrees, row says
  percent" or "widen general abs_max". Name evidence ids where you can. Blank for `ok`.

Rules:

- Do not edit `runtime_inputs/t4/trace/t4.csv`, the AI files, `runtime_inputs/t4/ai-skill-output/general_limits.csv` or the register.
- Judge the row as written. Do not guess the "real" value and call the row ok.
- A row with few sources is not wrong for that reason. Judge the numbers.
- When you are unsure, use `suspect` and say what you would need to know.
- A regional review replaces only the rows for that region. Keep rows for other regions and
  the general rows.

## 4. Check and report

```sh
python3 - <<'EOF'
import csv
key = lambda r: (r["nbs_id"], r["family"], r["variable"], r["unit"])
t4 = {key(r) for r in csv.DictReader(open("runtime_inputs/t4/trace/t4.csv"))}
rows = list(csv.DictReader(open("runtime_inputs/t4/ai-skill-output/review.csv")))
bad = [r for r in rows if r["verdict"] not in ("ok", "suspect", "wrong") or (r["verdict"] != "ok" and not r["reason"])
       or r.get("issue", "") not in ("", "unsupported_hard_limit", "overlap", "biome_specific")]
print(len(t4 - {key(r) for r in rows}), "rows not reviewed,", len({key(r) for r in rows} - t4), "unknown rows,", len(bad), "bad rows")
EOF
```

All three counts must be 0. Then report the count of each verdict, every `wrong` row with its
reason, the rows with each `issue`, and any pattern that repeats across rows, since one upstream fix may
clear many (one general limit is often copied to every family of a practice).

## 5. Part B: proposals, then a critic

Absence of evidence for a constraint does not make it unimportant. Papers measure what interested their
authors and leave out what every practitioner knows, so a practice with few papers can look better than it
is. Part B fills that in. **Common-sense and heuristic knowledge is a valid basis here**: trees need some
warm season, water harvesting needs runoff to harvest, a riparian buffer needs a watercourse. Such a
proposal does not need a paper. It needs its mechanism stated and its basis labelled, so a reviewer knows
what it rests on.

Part B proposes three kinds of change:

| `kind` | What it says | `target` |
|---|---|---|
| `gap` | A foundational constraint is missing and no approved rule fits. It changes nothing; it tells a person where a limit, evidence or a new rule is needed | the variable, as its id in `registers/schema/registers/VONT_variable_ontology.csv`, or a short snake_case name |
| `transfer` | An approved rule from another family fits this one, such as a planted-tree climate rule for another practice that plants trees | the rule's id, as `input` of an approved `override` row in `runtime_inputs/t4/expert_rules.csv` |
| `adjust` | A small change to an existing row's limits, from the evidence or from expert, practical or regional knowledge | the variable of an existing row in `runtime_inputs/t4/trace/t4.csv` |

Start with the practice the user names; if none, ask. Pete suggested agroforestry and tree establishment as
the first test.

### Step 1: propose

Look at each family of the practice as a whole, in `runtime_inputs/t4/trace/t4.csv` and its curves in
`runtime_inputs/t4/curves/`:

- **Foundational constraints.** What can the practice not work without, whatever the papers happened to
  measure? Climate for anything that plants trees; what natural regeneration needs (seed sources, little
  competing vegetation); runoff generation for water harvesting; hydrological connectivity for wetlands and
  riparian buffers. A missing one is a `gap`, or a `transfer` when an approved rule fits.
- **Transfers.** The approved rules are the `override` rows with `status` = `approved` in
  `runtime_inputs/t4/expert_rules.csv`. Each rule's file in `suitability/overrides/candidates/<id>.json` says
  what it scores and which family and pathways it was written for (`scope`). A rule transfers when the
  mechanism is the same: say why the new family's trees, water or soils behave like the original's, and
  where they do not. List in `replaces` the variables whose existing curves measure the same thing, such as
  rainfall and mean temperature next to a climate rule, so nothing is counted twice.
- **Adjustments.** A limit no practitioner would accept, an optimum in the wrong place, a side with no limit
  where one obviously exists. Write `limits` in the form `expert_rules.csv` uses, in the row's `unit`:
  `abs_max=30 opt_high=15`, or `=none` for no limit. Going beyond the seen range (`seen_min`, `seen_max`) is
  fine when the mechanism says so; say why.
- **Climate baseline (forest restoration).** The preferred common historical baseline for rainfall, aridity,
  annual temperature and the monthly temperatures behind the growing season is 1991–2020 (Pete Steward,
  2026-12-17). Flag in `rationale` any such input on another period: see "Climate baseline" in
  `runtime_inputs/t4/README.md`. Do not propose a dataset switch or new thresholds: none is approved.

Write `runtime_inputs/t4/ai-skill-output/proposals.csv` with the columns
`nbs_id,family,kind,target,unit,limits,replaces,basis,rationale,critic,critic_reason`, leaving the
last two blank. `nbs_id`, `family` and `unit` are as in `t4.csv` (`agroforestry__linear_boundary`).

- `basis`: `general knowledge` (common sense, heuristics, how the practice works), `regional knowledge`
  (name the region and what you know of it), or `paper` (a link and a word-for-word quote from a page you
  opened). Never write a citation, number or quote from memory: knowledge without a source is labelled
  `general knowledge`, not dressed up as a paper.
- `rationale`: one or two sentences a person can check: the mechanism, and why it applies here.

Rules:

- **Scientific holds stay protected.** Never propose to change a withheld limit (`withheld` in `t4.csv`), a
  finding in `runtime_inputs/t4/scoring_exclusions.csv`, or an approved override. If a hold looks wrong, say
  so in Part A's `review.csv` instead.
- **Only approved rules transfer.** A pending candidate or a curve built from papers is not a rule.
- Propose nothing you would not defend to a practitioner of this practice.
- **Eligibility needs data, not guesses.** Name the layers a family needs to decide where it can go at all
  (land cover, site history, degradation). A place without that data stays unknown, never eligible or
  ineligible: AI can propose the rule but cannot supply the missing observation. For a rule, give in
  `rationale` the evidence id and page that support the mechanism, where one exists, and say separately
  when a cutoff is AI-inferred.

### Step 2: the critic

Start one sub-agent (the Agent tool) as the critic. Give it this section, the paths it may read and the
path of `proposals.csv`, and nothing of your own reasoning beyond what the file says. Without sub-agents,
do the critique yourself in a fresh pass and say so in the report.

The critic tries to refute each proposal and fills in `critic` and `critic_reason`:

- `keep`: the reasoning holds.
- `revise`: the idea holds but something must change; `critic_reason` says what (a different limit, another
  variable to replace).
- `reject`: the reasoning does not hold.

The critic judges the reasoning, not the paperwork:

- **Mechanism.** Is it right, and does it really apply to this family? Is the "obvious" thing actually true
  for this practice, or only for a related one?
- **Fit of a transfer.** Do the original rule's assumptions (planted or regenerating trees, rainfed or
  irrigated, the pathways in its `scope`) hold here?
- **Double-counting.** Does another curve already measure the same thing? Is `replaces` complete?
- **Size of an adjustment.** Is the change proportionate, and coherent with the row's other limits?
- **Holds and approved rules.** Untouched?
- **Basis.** Is it labelled honestly? Does a `paper` basis give a link and quote?

A proposal is not wrong for lacking a paper or for going beyond the seen range: common sense is the point of
this step. Reject it only when the reasoning fails.

### Step 3: check

```sh
python3 skills/t4-expert/check.py
```

It must print `0 bad rows`. It checks each row has its kind, target, basis, rationale and the critic's
verdict; that a transfer names an approved rule; and that an adjustment matches a row of `t4.csv`, touches no
withheld limit, and leaves the row's limits in order.

### Report, and what a person does next

Report each proposal with the critic's verdict, grouped by family, `keep` and `revise` first. Then say what a
person does with one they approve, in `runtime_inputs/t4/expert_rules.csv`, with their own name, date and
reason in `basis` and `status` = `approved`:

- `transfer`: one `override` row for the family with `input` = the rule id, and one `withhold` row (blank
  `limits`) per variable in `replaces`;
- `adjust`: one `adjust` row with the `limits` and `unit`;
- `gap`: nothing to add yet; it needs a limit, evidence or a new rule.

Then `python3 runtime_inputs/build.py`. Review proposals in batches; never write these rows yourself.
