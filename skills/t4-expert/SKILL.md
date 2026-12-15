---
name: t4-expert
description: Review the T4 suitability table the way a domain expert would. Part A judges whether each row's limits make sense, in general or for a named region, and writes a verdict per row. Part B, run by a panel of sub-agents, proposes what is missing (foundational constraints, approved rules that could transfer to another family) and small adjustments to existing curves from expert or regional knowledge. Use when asked to sanity-check, validate or review T4, check T4 for a region, check T4 for missing constraints or transferable rules, or propose curve adjustments.
---

# Expert review of T4

T4 is the suitability table: for each practice family and variable, what turns a map value into
a 0 to 1 score. It is built by script from many papers, so some rows are wrong: mixed units,
limits in the wrong order, a value that no agronomist or ecologist would accept.

The skill has two parts. Run the one the user asks for.

- **Part A, review each row** (sections 1 to 4): says whether each row makes sense. It flags. It never
  changes a value. Writes `review.csv`.
- **Part B, proposals** (section 5): a panel proposes what is missing and small adjustments. A person
  decides; approved proposals become rows of `expert_rules.csv`. Writes `proposals.csv`.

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

To find out why a row looks wrong, look up its `evidence_ids` in `runtime_inputs/t4/trace/thresholds.csv`, and the
claim's `quote` in `registers/schema/registers/EV_evidence_register.csv`. Say which it is:
the paper really says this, the claim was extracted wrongly, sources measure different things,
or a general limit is off.

## 3. Write `runtime_inputs/t4/ai-skill-output/review.csv`

Columns: `nbs_id,family,variable,unit,region,verdict,reason,suggestion`

One row for every row of `runtime_inputs/t4/trace/t4.csv`, copying the first four columns exactly.

- `verdict`:
  - `ok`: a domain expert would accept it.
  - `suspect`: possible, but unusual enough that a person should look.
  - `wrong`: cannot be right as written.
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
bad = [r for r in rows if r["verdict"] not in ("ok", "suspect", "wrong") or (r["verdict"] != "ok" and not r["reason"])]
print(len(t4 - {key(r) for r in rows}), "rows not reviewed,", len({key(r) for r in rows} - t4), "unknown rows,", len(bad), "bad rows")
EOF
```

All three counts must be 0. Then report the count of each verdict, every `wrong` row with its
reason, and any pattern that repeats across rows, since one upstream fix may clear many.

## 5. Part B: proposals from a panel

Absence of evidence for a constraint does not make it unimportant. A practice with few papers can look
better than it is because fewer of its limits were ever measured. Part B looks at each practice family as a
whole and proposes three kinds of change:

| `kind` | What it says | `target` |
|---|---|---|
| `gap` | A foundational constraint is missing and no approved rule fits. It changes nothing; it tells a person where evidence or a new rule is needed | the variable, as its id in `registers/schema/registers/VONT_variable_ontology.csv`, or a short snake_case name |
| `transfer` | An approved rule from another family fits this one, such as a planted-tree climate rule for another practice that plants trees | the rule's id, as `input` of an approved `override` row in `runtime_inputs/t4/expert_rules.csv` |
| `adjust` | A small change to an existing row's limits, from expert knowledge or knowledge of a region | the variable of an existing row in `runtime_inputs/t4/trace/t4.csv` |

Start with the practice the user names; if none, ask. Pete suggested agroforestry and tree establishment as
the first test.

### What to look for

- **Foundational constraints.** For each family, what can the practice not work without, whatever the papers
  happen to measure: climate for anything that plants trees, the conditions natural regeneration needs (seed
  sources, competing vegetation), runoff generation for water harvesting, hydrological connectivity for
  wetlands and riparian buffers. A missing one is a `gap`, or a `transfer` when an approved rule fits.
- **Transfers.** The approved rules are the `override` rows with `status` = `approved` in
  `runtime_inputs/t4/expert_rules.csv`; each rule's file in `suitability/overrides/candidates/<id>.json` says
  what it scores and which family and pathways it was written for (`scope`). A rule transfers only when the
  mechanism is the same: say why the new family's trees, water or soils behave like the original's, and
  where they do not. List in `replaces` the variables whose existing curves measure the same thing, such as
  rainfall and mean temperature curves next to a climate rule, so they are not counted twice.
- **Adjustments.** Only small, well-founded changes: a limit no agronomist would accept, an optimum that sits
  outside where the practice was seen working, a limit that is wrong for a named region. Write `limits` in
  the form `expert_rules.csv` uses, in the row's `unit`: `abs_max=30 opt_high=15`, `none` for no limit. Keep
  within the seen range (`seen_min`, `seen_max`) unless you say why not. With a region, set `region`; the
  change then belongs in that region's copy of the curves (the `t4-adjust-curves` skill), not in the shared
  T4.

### Rules

- **Scientific holds stay protected.** Never propose to change a withheld limit (`withheld` in `t4.csv`), a
  finding in `runtime_inputs/t4/scoring_exclusions.csv`, or an approved override. If you think a hold should be
  lifted, say so in Part A's `review.csv`; `panel.py` refuses such proposals.
- **Only approved rules transfer.** A pending candidate or a curve built from papers is not a rule.
- **Say what each proposal rests on**, in `basis`: `general knowledge`, `regional knowledge` (name the region
  and what you know of it), or `paper` (a link and a word-for-word quote from a page you opened). Never write a
  citation, number or quote from memory.
- **`rationale`**: one or two sentences a person can check: the mechanism, and why it applies here.

### Run the panel

Use a panel of independent experts so that one reasoning error does not become the answer. If you can start
sub-agents (the Agent tool), start five in parallel, one per lens:

1. agronomist and soil scientist;
2. forester and tree physiologist;
3. hydrologist;
4. climate scientist;
5. field practitioner or extension officer (for the named region, if there is one).

Give every member the same brief: the practice (and region), all of this section, the paths it may read,
its lens, and the file it must write: `<folder>/<lens>.csv`, where `<folder>` is a new empty folder outside
the repo (the scratchpad). Columns: `nbs_id,family,kind,target,unit,limits,replaces,region,basis,rationale`,
with `nbs_id` and `family` as in `t4.csv` (`agroforestry__linear_boundary`). Tell each member to work alone,
not to read other members' files, and to propose nothing it would not defend.

Without sub-agents, write one file yourself as a panel of one and say so in the report.

Then combine:

```sh
python3 skills/t4-expert/panel.py <folder>
```

It writes `runtime_inputs/t4/ai-skill-output/proposals.csv`. A transfer or adjustment is kept when more than
half the panel makes it; each limit is the median of the members who set it, with the range in `spread`; a
curve to replace is kept when more than half of the supporters name it. A gap is kept whenever any member
flags it. `support` says how many members agreed. It prints the minority proposals and the refused ones.

### Report, and what a person does next

Report every kept proposal with its support, the minority proposals worth a look, and the refused ones. Then
say what a person does with an approved proposal, in `runtime_inputs/t4/expert_rules.csv`, with their own
name, date and reason in `basis` and `status` = `approved`:

- `transfer`: one `override` row for the family with `input` = the rule id, and one `withhold` row (blank
  `limits`) per variable in `replaces`;
- `adjust` without a region: one `adjust` row with the `limits` and `unit`;
- `gap`: nothing to add; it needs evidence or a new rule.

Then `python3 runtime_inputs/build.py`. Review proposals in batches; never write these rows yourself.
