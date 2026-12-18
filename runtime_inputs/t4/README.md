# T4: suitability curves

T4 says, for each practice family and variable, how a map value becomes a 0 to 1 suitability score. This
folder builds it from the evidence registers and writes the curves the runtime reads.

## Build

Run from the evidence repo root:

```sh
python3 runtime_inputs/build.py
```

It runs two plain scripts, in order. Each can also be run on its own:

| Step | Reads | Writes |
|---|---|---|
| `tables.py` | the source and evidence registers, `scoring_exclusions.csv`, `expert_rules.csv`, `ai-skill-output/` | `trace/evidence_weights.csv`: how credible each claim is; `trace/t4.csv` and `trace/t4_categories.csv`: the claims combined into one row per family and variable; the rest of `trace/`, to trace a row back to its claims |
| `curves.py` | `trace/`, `expert_rules.csv`, Pete's rules in `suitability/overrides/candidates/` | `curves/`: what the runtime reads |

No step calls an AI. Commit the result whenever the registers, the decisions or the AI files change. A check
on every pull request reruns the build and fails if the committed files are out of date.

## What is here

| Path | What it is | Who writes it |
|---|---|---|
| `curves/<practice>/<family>/<variable>.json` | One curve, with a one-line `source` (see `../README.md`) | `curves.py` |
| `category_classes.csv` | Which classes of a category's scheme each paper term means (land cover: WorldCover classes; drainage: FAO classes 1-7; blank = no class). `checked` says who checked each row and against what | drafted by AI (Claude), checked by a person |
| `curves/<practice>/<family>/land_cover.json`, `soil_drainage.json` | A curve over the scheme's classes: 1 where the papers include the class (`trace/t4_categories.csv` mapped by `category_classes.csv`), else 0 | `curves.py` |
| `curves/<practice>/<family>/unassessed.md` | A family whose evidence is all excluded from scoring (`scoring_exclusions.csv`): no curve, score, ranking or map; the excluded findings' local guidance | `curves.py` |
| `expert_rules.csv` | People's decisions: limits set by hand, withheld variables, approved overrides, host crop and legal rules. Has a `status` | a person, through a pull request |
| `scoring_exclusions.csv` | Reviewed findings held out of scoring, with source links, locators and notes | a person |
| `ai-skill-output/` | What the skills wrote, read by a person before commit | the skills |
| `trace/` | `t4.csv`, `t4_categories.csv`, one row per claim, and the claim weights. Rebuilt every run | `tables.py` |

## How a curve is made

1. **Claims to numbers.** Each claim in the evidence register becomes numbers: a hard limit, an optimum, a
   range where the practice was seen, or a class table. A script reads the simple ones; the `t4-flatten`
   skill reads the rest. Held-out findings are dropped, and each variable gets one unit (`units.py`).
2. **One row per family and variable** (`trace/t4.csv`). Claims are combined, each counting by its
   credibility. The `t4-general-limits` skill fills hard limits no paper states. `expert_rules.csv` withholds
   or sets limits.
3. **A curve per row.** From the papers' class tables when they have them, else score 0 at a hard limit and 1
   across the optimum. A hard limit with no optimum is a flat score of 1 that only rules land out. Overrides
   replace the pooled curve (see below).
4. **The file.** Only what the runtime reads, plus a one-line `source`. Units stay as in T4; the runtime
   converts its data to them.

`source` in each curve file says which papers it rests on, which of them an AI read ("read by AI"), and which
limits an AI wrote from general knowledge ("AI-written, not reviewed").

Category rules (allowed land cover, soil texture...) are kept in `trace/t4_categories.csv`. They are not
written for the runtime: their classes are the papers' words, not classes in the runtime's data. The host crop
and legal rules in `expert_rules.csv` are written as flat curves on yes/no layers (`../README.md`).

## Scripts and skills

**Scripts build T4. Skills enhance it.** The scripts give the same result every run and need no AI. On
their own they give a thinner T4, built only from claims a script can read. The skills are instructions an AI
follows. They live in `skills/`; in Claude Code, ask for one by name, such as "run the t4-flatten skill".
Their output is saved in `ai-skill-output/`, and a person reads it before it is committed, so the next build
uses it without calling an AI.

| Skill | What it adds | Run it when | Writes |
|---|---|---|---|
| **`t4-flatten`** | Claims with numbers or classes buried in wording or class tables | the register has new claims | `rows.csv`, `categories.csv`, `skipped.csv` |
| **`t4-general-limits`** | Hard limits no paper states, from general knowledge, each with a reason | T4 has new blank hard limits | `general_limits.csv` |
| **`t4-expert`** | Part A: a verdict per row, does this limit make sense? Part B: proposes missing constraints, approved rules that could transfer to another family, and small adjustments, including common-sense knowledge the papers lack; an independent critic tests each one | you want T4 sanity-checked, or checked for what is missing | `review.csv`; `proposals.csv` |
| **`t4-adjust-curves`** | Changes to the runtime's curve files for a region or project, each approved by the user and recorded in the file | a user wants to adapt the curves to what they know | the runtime's copy of the curves |

To enhance the data: build, run `t4-flatten`, then `t4-general-limits`, build again, then `t4-expert` to
review. `review.csv` only flags rows and `proposals.csv` only proposes; nothing reads them, so neither changes a
number until a person writes an approved row into `expert_rules.csv`.

## Changing a limit by hand

`trace/` and `curves/` are rebuilt on every run, so editing them does nothing lasting. To change a
number, add a row to `expert_rules.csv` with `kind` = `adjust`, `input` = the variable, `unit` = its unit
in `trace/t4.csv`, `status` = `approved`, who decided it and why in `basis`, and the new values in `limits`:
`abs_max=30 opt_high=15` (`none` for no limit). The value replaces what the papers and general limits gave;
`adjusted` names it, and the row keeps its evidence. The curve is then drawn from the row's limits, not
the papers' class tables.

## Climate baseline

For forest restoration the preferred common historical baseline for rainfall, aridity, annual temperature
and the monthly temperatures behind the growing season is 1991–2020 (Pete Steward, 2026-12-17). No dataset
switch or recalibration is approved, and #184 stays inactive until it is validated. The runtime's inputs
(`config/variables.toml` in the runtime repo) are all on an older period:

| Input | Runtime dataset | Period |
|---|---|---|
| `annual_precipitation` | WorldClim 2.1, BIO12 | 1970–2000 |
| `mean_annual_temperature` | WorldClim 2.1, BIO1 | 1970–2000 |
| `aridity_index` | Global Aridity Index v3.1 (from WorldClim 2.1) | 1970–2000 |
| `temperature_only_thermal_season_mean`, `temperature_only_thermal_day_count` | CHELSA 2.1 monthly means | 1981–2010 |

Still to agree with the runtime: whether the aridity definition and the existing thresholds hold on
1991–2020, and which sites would change class if the inputs moved.

## Withheld variables

Some pooled rows are not trustworthy: papers from different regions, designs or units averaged
into one number nobody stated. A person can withhold them. Add a row to `expert_rules.csv` with
`kind` = `withhold`, `input` = the variable, `status` = `approved`, and the decision and who made
it in `basis`.

`limits` says what is withheld: one or more of `abs_min opt_low opt_high abs_max`, separated by
spaces. Leave it blank to withhold the whole variable. A withhold covers the family and variable
across every unit, every paper, the AI files and the general limits. Then:

- `trace/t4.csv` and `trace/t4_categories.csv` keep the row and its numbers. `withheld` names the limits that
  are out of scoring, or says `all`.
- `tables.py` leaves the withheld limits out of the merged row. `curves.py` draws its curve from the
  limits left, never from the papers' regional class tables: those need a basis for use across the
  whole family first. They stay in `trace/`.
- `curves.py` writes no curve for a variable withheld whole.
- `curves.py` stops with an error if a variable withheld whole still scores, or a withheld hard
  limit still cuts, and warns about a withhold that matches no T4 row (a typo, or a row that is
  not built yet).

`expert_rules.csv` is the one record of what people decided: withholds, overrides, and host and
legal gates. To change a decision, change its row there, through a pull request.

To bring a variable back, change the row's `status` or delete it, with the reason in the commit.
The way to replace a withheld pooled curve is a deliberate expert rule, which a person writes and
approves (see `suitability/overrides/`).

## Overrides

An override is a whole rule, written and checked by a person, that scores a family its own way:
the agroforestry climate scores and the mangrove restoration score. The rules themselves live in
`suitability/overrides/` (Pete's files, with their own checks). To use one, add a row to
`expert_rules.csv` with `kind` = `override`, `input` = the override's id, `status` = `approved`,
and who agreed to it in `basis`, one row per family it covers.

`curves.py` turns the rule into ordinary curve files in that family's folder, so the runtime reads one
kind of file:

- An agroforestry climate rule scores the lowest of three S-shaped curves, which is what limiting curves
  do. Each becomes a curve file: `aridity_index`, `temperature_only_thermal_season_mean` and
  `temperature_only_thermal_day_count`. The S-curves are drawn with 81 points, within 0.001 of Pete's
  formula. Its screens become hard limits in `valid_range`.
- The two season variables are worked out from 12 monthly mean temperatures: days at or above the
  threshold, after interpolating the months to 365 days. The runtime makes them from its monthly data.
- The mangrove rule's score is the restoration ease index itself, so its curve runs straight from 0 to 1.
  It is the family's whole score: no other curve is written for it. How it counts restorable area is
  not a score and is not in the curve.
- An override curve's `source` names the rule and who agreed to it. A pooled curve for the same variable
  in that family is left out, since the override scores it.

The four overrides in use were agreed by Pete and Brayden on 2026-12-10.
