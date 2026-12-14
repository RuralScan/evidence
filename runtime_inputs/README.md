# Runtime inputs

What the runtime (RuralScan/runtime) reads from this repository, and nothing else. Everything here is
written by `build.py`; do not edit it in this repository, the next build replaces it.

```sh
python3 weights/build.py && python3 t4/build.py && python3 t4/curves.py   # T4, as before
python3 runtime_inputs/build.py                                           # then this
```

A check on every pull request reruns these and fails if the committed files are out of date.

## What is here

| Path | What it is |
|---|---|
| `variables.csv` | The variables the runtime has data for, in the unit it reads them. Kept by hand, to match the runtime's `config/variables.toml` |
| `t4/<practice>/<family>/<variable>.json` | One suitability curve, from `t4/curves/` |
| `build.py` | Writes the files above |

More tables will get their own folder next to `t4/`.

## A curve file

```json
{
  "practice": "agroforestry",
  "family": "planted_silvoarable",
  "variable": "slope",
  "unit": "degrees",
  "source": "Class tables in ahmad_2018, nath_2021, wotlolan_2021; abs_min from general knowledge (AI-written, not reviewed)",
  "shape": "linear",
  "x": [2.5, 2.86241, 5.71059, 7.5, 8.53077, 12.5, 17.5, 20.0],
  "score": [1.0, 0.989, 0.776, 0.641, 0.564, 0.439, 0.281, 0.0],
  "valid_range": ["none", 20.0],
  "weight": null
}
```

- `x`, `score`: the curve. Straight lines between the points, and the end score held beyond them. Scores run
  from 0 (the practice does not work) to 1 (best).
- `valid_range`: the hard limits. Past a number the land is unsuitable, whatever the other curves score.
  `"none"` means no limit on that side; `null` means nobody stated one.
- `weight`: how much the variable counts among the variables a project can manage; `null` when no paper gives
  one.
- `unit`: the unit of the runtime's data, so values are scored as they are read.
- `source`: where the numbers come from, in one line. The papers, how the curve was drawn and the uncertainty
  band stay in `t4/` (`t4/t4.csv`, `t4/trace/`, `t4/curves/`).

A hard limit with no curve is a flat score of 1 whose `valid_range` holds the limit. Whether a variable is
limiting or modulating is decided in the runtime (`config/roles.toml`), not here.

## What is left out, and why

- **Variables the runtime has no data for.** `build.py` lists them on every run. Add the data to the runtime,
  then the variable to `variables.csv`, and its curves are written.
- **Class gates** (`t4/curves/*/*/gates.json`). Their classes are the papers' words ("open forest", "scrub"),
  not the classes of a dataset.
- **Families scored whole by an expert index.** The mangrove restoration index is the family's whole score, so
  `t4/curves.py` writes no other curve for it.

## Changing a curve

Here: change the evidence or `t4/expert_rules.csv` (see `t4/README.md`) and rebuild. In the runtime, the files
can be edited by hand like any other configuration; the `t4-adjust-curves` skill helps do that and records each
change.
