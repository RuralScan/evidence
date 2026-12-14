# T4

T4 is the suitability table. For each practice family and variable it says what turns a map value
into a 0 to 1 score: a curve, a hard limit, or a list of allowed classes.

## Rebuild

Run from the evidence repo root.

```sh
python3 weights/build.py   # source-quality weight per claim
python3 t4/build.py        # the T4 tables (add --no-ai to ignore the AI files)
python3 t4/curves.py       # generate the curve and gate files
python3 runtime_inputs/build.py   # the curves the runtime reads (runtime_inputs/README.md)
```

Run all four and commit the result whenever the registers or the AI files change. A check on
every pull request reruns them and fails if the committed files are out of date.

## What is here

| Path                | What it is                                                                              |
| ------------------- | --------------------------------------------------------------------------------------- |
| `t4.csv`            | The core table for number variables: limits, optimum, where it was seen working         |
| `t4_categories.csv` | The core table for class variables such as land cover                                   |
| `expert_rules.csv`  | Written by hand: limits a person set, withheld variables, approved overrides, host crop gates and legal exclusions. Has a `status`|
| `scoring_exclusions.csv` | Reviewed findings held out of shared scoring, with source links, locators, siting notes and restrictions |
| `curves/`           | Every curve and gate T4 gives: one folder per family with a JSON file per curve, and `gates.json` for classes and expert rules. The runtime reads the cleaned copy in `runtime_inputs/t4/` |
| `ai-skill-output/`  | Written by the AI skills. Kept, and read by a person before commit                      |
| `trace/`            | Rebuilt every run. One row per claim, to trace a T4 number back to its paper            |

Each variable has one unit: numbers a paper gives in another unit are converted to the variable's canonical
unit in the variable ontology, when the conversion is exact (`units.py`: percent slope to degrees, m to cm or
km, the aridity index x 10000). `unit_stated` in `trace/thresholds.csv` keeps the paper's own unit. A unit
with no exact conversion ("not stated", a rainy-season total) stays a row of its own.

Each row of `scoring_exclusions.csv` lists the space-separated finding IDs covered by one
source note. The build applies these holds before combining numeric evidence, categories
and within-paper weights, including inputs supplied by the AI skills. The evidence register
and descriptive paper counts retain these findings. A reviewed decision to release an
individual finding removes its ID from the scoring exclusions.

## Using the curve files

Combine the curves of a family in two steps:

1. **Rule land out.** A value outside a curve's `valid_range` makes the land unsuitable, whatever
   the other curves score. Curves with a hard limit have `limiting: true`. The class lists and
   expert rules in `gates.json` work the same way.
2. **Score what is left.** Read each curve's score at the map value and take the weighted average.

A hard limit with no optimum ("slope at most 30%") is a curve too: a flat score of 1, so only its
`valid_range` does anything. With one limit its `x` has a single point.

A curve with `built_from` = `override` comes from an approved override, not from the papers. It reads
like any other curve. See "Overrides" below.

A limit a person withheld is missing from its curve or gate, on purpose, and a variable withheld
whole has no curve or gate at all. See "Withheld variables" below.

In `valid_range`, a number is a hard limit. `"none"` means there is no limit on that side.
`null` means nobody stated one, so the score is held flat beyond the last point.

## Scripts or skills?

**Scripts build T4. Skills enhance it.**
- **Scripts** are plain Python. Run them any time. They give the same tables every run and need no
  AI. On their own they give a thinner T4, built only from claims a script can read.
- **Skills** are instructions an AI follows. Use them to enhance the data: they read the claims a
  script cannot, fill in missing hard limits, and review the result. Their output is saved in
  `ai-skill-output/`, so the next script run picks it up without calling an AI again.

|                             | Scripts only (`--no-ai`) | With the skills' output |
| --------------------------- | ------------------------ | ----------------------- |
| Rows in `t4.csv`            | 75                       | 208                     |
| Rows in `t4_categories.csv` | 106                      | 324                     |

## The skills

They live in `skills/`. In Claude Code, ask for one by name, such as "run the t4-flatten skill".

| Skill                   | What it adds                                                               | Run it when                  | Writes                                      |
| ----------------------- | -------------------------------------------------------------------------- | ---------------------------- | ------------------------------------------- |
| **`t4-flatten`**        | Claims with numbers or classes buried in wording or class tables           | the register has new claims  | `rows.csv`, `categories.csv`, `skipped.csv` |
| **`t4-general-limits`** | Hard limits no paper states, from general knowledge, each with a reason    | T4 has new blank hard limits | `general_limits.csv`                        |
| **`t4-expert`**         | A verdict per row: does this limit make sense, in general or for a region? | you want T4 sanity-checked   | `review.csv`                                |
| **`t4-adjust-curves`** | Changes to curve and gate files for a region or project, each approved by the user and recorded in the file | a user wants to adapt the curves to what they know | the runtime's curve files |

To enhance the data, run in this order:
1. `python3 t4/build.py`
2. the `t4-flatten` skill
3. the `t4-general-limits` skill
4. `python3 t4/build.py && python3 t4/curves.py && python3 runtime_inputs/build.py`
5. the `t4-expert` skill, to review the result

`t4-adjust-curves` is different from the other three. It is for whoever uses the curves, not for
building them. It works on the runtime's copy of the curves, because the build rewrites `t4/curves/` and `runtime_inputs/` on every run.

A person reads the files in `ai-skill-output/` before they are committed. Skills do not give
identical output on every run, so the saved files are the record.

`review.csv` only flags rows. Nothing reads it, so a review never changes a number.

## Changing a limit by hand

`t4.csv` and the curve files are rebuilt on every run, so editing them does nothing lasting. To change a
number, add a row to `expert_rules.csv` with `kind` = `adjust`, `input` = the variable, `unit` = its unit
in `t4.csv`, `status` = `approved`, who decided it and why in `basis`, and the new values in `limits`:
`abs_max=30 opt_high=15` (`none` for no limit). The value replaces what the papers and general limits gave;
`adjusted` names it, and the row keeps its evidence. The curve is then drawn from the row's limits, not
the papers' class tables.

## Withheld variables

Some pooled rows are not trustworthy: papers from different regions, designs or units averaged
into one number nobody stated. A person can withhold them. Add a row to `expert_rules.csv` with
`kind` = `withhold`, `input` = the variable, `status` = `approved`, and the decision and who made
it in `basis`.

`limits` says what is withheld: one or more of `abs_min opt_low opt_high abs_max`, separated by
spaces. Leave it blank to withhold the whole variable. A withhold covers the family and variable
across every unit, every paper, the AI files and the general limits. Then:

- `t4.csv` and `t4_categories.csv` keep the row and its numbers. `withheld` names the limits that
  are out of scoring, or says `all`.
- `build.py` leaves the withheld limits out of the merged row. `curves.py` draws its curve from the
  limits left, never from the papers' regional class tables: those need a basis for use across the
  whole family first. They stay in `trace/` and `t4.csv`.
- `curves.py` writes no curve or gate for a variable withheld whole.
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
- The two season variables are worked out from 12 monthly mean temperatures. `derived_from` in their
  curve files says how: days at or above the threshold, after interpolating the months to 365 days.
- The mangrove rule's score is the restoration ease index itself, so its curve runs straight from 0 to 1.
  It is the family's whole score: no other curve or gate is written for it. How it counts restorable area is
  not a score and is not in the curve.
- Each override curve names its `override` and its `approval`. A pooled curve for the same variable in
  that family is left out, since the override scores it.

The four overrides in use were agreed by Pete and Brayden on 2026-12-10.
