---
name: t4-flatten
description: Turn T4 suitability claims that a script cannot parse (class tables, numbers or categories buried in wording) into plain rows, and correct claims where the register stores guidance as a hard limit, without losing what the paper says. Use when asked to flatten T4 claims, fill runtime_inputs/t4/ai-skill-output/rows.csv, check T4 hard limits, or extend T4 coverage.
---

# Flatten T4 claims

T4 is the suitability table: for each practice family and variable, what turns a map value into
a 0 to 1 score. Every eligible claim must end up as a row or in the skipped list with a reason.
Reviewed holds in `runtime_inputs/t4/scoring_exclusions.csv` already have source notes and stay out of shared scoring.
Nothing is left unread.

Run every command from the evidence repo root.

**Withheld variables.** Rows marked `withheld` in `runtime_inputs/runtime_inputs/t4/trace/t4.csv` were ruled out of scoring by a person (`kind` = `withhold` in `runtime_inputs/t4/expert_rules.csv`). `withheld` names the limits that are out (`all` for the whole variable). Still flatten their claims, so the evidence stays on record, but do not try to bring the score back or work around the withhold.

## 1. List the claims to do

```sh
python3 runtime_inputs/build.py && python3 skills/t4-flatten/check.py
```

The check prints one JSON line per claim nothing has accounted for, with its `relationship`,
`quote` and `justification_quote`. Work through them in batches of about 20.

## 2. Decide each claim

Read the quote first, then the relationship. Keep everything the paper states. A claim goes to
one file, except that a claim with both numbers and categories goes to both row files.

### Numbers: `runtime_inputs/t4/ai-skill-output/rows.csv`

Columns: `evidence_id,unit,basis,abs_min,opt_low,opt_high,abs_max,seen_min,seen_max,classes,reason`

**`basis` = `stated`** when the paper says what is suitable:

- `opt_low`, `opt_high`: the bounds of the best-rated class. If two classes tie for best and
  touch, span both.
- `abs_min`, `abs_max`: where the paper says unsuitable, excluded or zero begins. If the paper
  names no unsuitable class on a side, leave that side blank. See "Hard limit or guidance?" below.
- An open-ended class leaves its open side blank. "< 5" as the best class gives `opt_high` 5 only.
- `classes`: the whole class table, so the middle classes are not lost. One entry per class,
  as `range=label`: `<4=very high; 4-7=high; 7-9=medium; >9=low`. `runtime_inputs/t4/curves.py` draws a curve
  from it, so write it so the script can read it:
  - the range is a plain number or `low-high`, with `<` or `>` for an open end. Fix characters
    the PDF mangled (`\ 500` printed for `<500`) and say so in `reason`;
  - the label is the paper's own suitability word (`S1`, `high`, `not suitable`) or a number
    where higher is better. If the paper ranks 1 as best, use its class weight or its word;
  - leave `classes` blank when the claim is not a table of rated classes.

**`basis` = `observed`** when the paper only reports where the practice was seen working or
studied, such as "applied on 1–20% slopes" or a study site's rainfall. Put the range in
`seen_min` and `seen_max` and leave the four limit fields blank. This is weaker than a stated
limit, but it is real data. Keep it.

**Hard limit or guidance?** A hard limit scores the land 0, so it needs the paper to say the
practice fails there.

- Hard limit: "not feasible below", "cannot establish", "excluded", "must be at least", or a
  class the paper rates unsuitable.
- Guidance, which goes in `opt_low` and `opt_high`: "can be used in", "suitable for areas
  with", "useful between", "generally applied up to", "recommended", "should preferably".
- Also guidance, not a limit: a legal rule, a carbon-credit eligibility screen, or a cut-off
  the authors chose for their own map ("the minimum area we chose for this study").
- When a claim gives a best value and a wider range of use, the best value is the optimum and
  the wider range is a second row with `basis` = `observed`.
- A buffer or strip width is not a distance. A 30 m buffer is the land within 30 m of the
  water, so 30 is `opt_high` for distance to water, never `abs_min`.

Rules for both:

- A bound that is only the end of the study area's data range is not a limit. Leave it blank.
- Leave a field blank if the paper does not state it. Never estimate, average or extend.
- `unit`: as the paper states it. Correct a unit the paper plainly misprints (`mm/day` on yearly
  totals, `cm/kg` for `cmol/kg`) or a hidden scale (an index printed times 10000), and say so
  in `reason`. Never change the numbers. Reuse the spelling already in `runtime_inputs/t4/trace/thresholds.csv` for that
  variable when it is the same unit.
- `reason`: one sentence naming which class or phrase gave each number.

### Categories: `runtime_inputs/t4/ai-skill-output/categories.csv`

Columns: `evidence_id,category,status,reason`. One row per category.

- `status`: `included` (the paper allows or rates it suitable), `excluded` (the paper rules it
  out) or `observed` (the practice was seen there, with no judgement).
- `category`: copied from the claim text, word for word.

### Skipped: `runtime_inputs/t4/ai-skill-output/skipped.csv`

Columns: `evidence_id,reason`. Skip only when there is nothing to keep:

- the claim gives a direction but no number or category ("steeper is worse");
- a number would need converting to match the paper's own unit (say which conversion);
- the classes describe the input data, not suitability for the practice;
- the quote does not support the relationship;
- the claim only ranks or weights the variable.

When a claim could be read two ways, take the reading the quote supports and say so in `reason`.
When the quote supports neither, skip. A wrong row costs more than a missing one.

## 3. Correct the hard limits the script read

A row in `rows.csv` replaces what the script read for that claim. Use this to correct a claim
where the register stores guidance as a hard limit. List the script's hard limits with their
quotes:

```sh
python3 - <<'EOF'
import csv
csv.field_size_limit(10**9)
register = csv.DictReader(open("registers/schema/registers/EV_evidence_register.csv"))
quote = {r["evidence_id"]: " ".join(r["quote"].split()) for r in register}
for r in csv.DictReader(open("runtime_inputs/t4/trace/thresholds.csv")):
    if r["flattened_by"] == "script" and r["basis"] == "stated" and (r["abs_min"] or r["abs_max"]):
        print(r["evidence_id"], r["family"], r["variable"], r["unit"],
              r["abs_min"] or "_", r["abs_max"] or "_", "|", quote[r["evidence_id"]][-400:])
EOF
```

Judge each one with "Hard limit or guidance?" above. Leave a claim alone when the quote does
say the practice fails. Otherwise write its row or rows in `rows.csv`, with the same numbers
moved to the right fields, and a `reason` that quotes the phrase you judged.

A side that loses its hard limit can leave the curve flat. Run the `t4-general-limits` skill
afterwards to fill those sides.

## 4. Check

```sh
python3 skills/t4-flatten/check.py
```

It fails any row whose numbers or categories are not printed in the claim text, whose numbers
are out of order, or that lacks a reason. Fix every error. Do not edit the check to pass a row.
The pass is finished when it reports `0 to do, 0 errors`.

## 5. Rebuild

```sh
python3 runtime_inputs/build.py
```

Report the rows added, the claims skipped by reason, and any row in `runtime_inputs/runtime_inputs/t4/trace/t4.csv` or
`runtime_inputs/runtime_inputs/t4/trace/t4_categories.csv` with `conflict` set. A person reviews the three AI files before they
are committed.
