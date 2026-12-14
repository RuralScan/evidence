# Runtime inputs

What the runtime (RuralScan/runtime) reads from this repository, and how it is built. One folder per table;
T4, the suitability curves, is the first.

```sh
python3 runtime_inputs/build.py   # rebuild everything, from the evidence registers; no AI is called
```

| Path | What it is |
|---|---|
| `build.py` | Runs every step of every table, in order |
| `variables.csv` | The variables the runtime has data for, in the unit it reads them. Kept by hand, to match the runtime's `config/variables.toml` |
| `t4/` | The suitability curves and how they are built (`t4/README.md`) |
| `t4/curves/<practice>/<family>/<variable>.json` | What the runtime reads |

## A curve file

```json
{
  "practice": "agroforestry",
  "family": "planted_silvoarable",
  "variable": "slope",
  "unit": "degrees",
  "source": "Class tables in ahmad_2018 (read by AI), nath_2021 (read by AI), wotlolan_2021; abs_min from general knowledge (AI-written, not reviewed)",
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
- `source`: where the numbers come from, in one line, including which an AI read or wrote.

A hard limit with no curve is a flat score of 1 whose `valid_range` holds the limit. Whether a variable is
limiting or modulating is decided in the runtime (`config/roles.toml`), not here.

## What is left out

- **Variables the runtime has no data for.** The build lists them. Add the data to the runtime, then the
  variable to `variables.csv`, and its curves are written.
- **Category rules** (land cover, soil texture, host crops). Their classes are the papers' words, not classes
  in the runtime's data.
- **Families scored whole by an expert index.** The mangrove restoration index is the family's whole score.

## Changing a curve

Here: change the evidence or `t4/expert_rules.csv` and rebuild. In the runtime, the files can be edited by
hand like any other configuration; the `t4-adjust-curves` skill helps and records each change.
