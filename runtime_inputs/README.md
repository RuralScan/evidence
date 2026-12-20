# Runtime inputs

What the runtime (RuralScan/runtime) reads from this repository, and how it is built. One folder per table:
T4 (the suitability curves), T3 (the hazards that threaten each practice, for project risk) and T6 (what each
practice does for a place, including the hazards it protects people from: the starting weights of the hotspots).

```sh
python3 runtime_inputs/build.py   # rebuild everything, from the evidence registers; no AI is called
```

| Path | What it is |
|---|---|
| `build.py` | Runs every step of every table, in order |
| `t4/` | The suitability curves and how they are built (`t4/README.md`) |
| `t4/curves/<practice>/<family>/<variable>.json` | What the runtime reads |
| `t4/curves/<practice>/<family>/land_cover.json` | A curve over the 11 ESA WorldCover classes (`shape` = `classes`): 1 where the papers include the class, else 0. The class scheme is fixed like a unit; the runtime reads its land-cover data in it |
| `t4/curves/<practice>/<family>/soil_drainage.json` | The same over the 7 FAO drainage classes (1 excessively to 7 very poorly drained) |
| `t4/curves/<practice>/<family>/unassessed.md` | Local guidance for explicitly excluded findings in families with no shared curve. The runtime skips these families. |
| `t3/` | The hazards that threaten each practice and how they are judged (`t3/README.md`) |
| `t3/threats.csv` | What the runtime reads: per practice, family and hazard, the sensitivity, confidence and reason |
| `t6/` | The starting weights of the hotspots and how they are judged (`t6/README.md`) |
| `t6/weights.csv` | What the runtime reads: per practice, family and priority (hazards included), the effect, confidence, weight and reason |

## Reading provisional warnings and benefits

T3 uses a family row before a practice row. When both sensitivity and confidence
are `ungraded`, keep the warning visible. Forest fire is ungraded by default
because the table cannot distinguish growth stages. High sensitivity with low
confidence applies only during establishment. Mature stands remain ungraded.

An omitted family row inherits the practice warning and any grade it carries.
Explicit ungraded family rows prevent active forest planting from inheriting
general drought and heat grades. A sensitivity of `none` remains a separate judgement.
Flood damage to tropical peatland works and seedlings shares one warning.

In T6, medium confidence retains a starting weight of 3 for a strong benefit.
Check land history and mineral soils for forest carbon, and former habitat and
recoverable tidal flow for mangrove carbon. The water-harvesting erosion weight
applies only to suitable, maintained terraces and bunds that store water for use.
Only the terracing family receives that starting weight. Assess mixed families
and other structures separately. Family lookup cannot check site conditions or
maintenance. Carry those checks into local follow-up.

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
- `unit`: the curve's unit. The runtime converts its data to it, and stops if it has no exact conversion.
- `source`: where the numbers come from, in one line, including which an AI read or wrote.
- `derived_from`: only on a variable the runtime calculates from another, such as the warm-season mean and
  day count from the 12 monthly mean temperatures: the input, the threshold and the month lengths.

A hard limit with no curve is a flat score of 1 whose `valid_range` holds the limit. Whether a variable is
limiting or modulating is decided in the runtime (`config/roles.toml`), not here. The runtime leaves out a
curve whose variable it has no data or role for, with a warning.

## What is left out

- **Category rules other than land cover and drainage** (soil texture, aspect). To ship one, add it to
  `CLASS_SCHEMES` in `t4/curves.py` with its class codes (soil texture: the 12 USDA classes), and its terms to
  `t4/category_classes.csv`.
- **Families scored whole by an expert index.** The mangrove restoration index is the family's whole score, used
  as published. Three AI-written mangrove limits (mean annual temperature below 13 °C, slope above 30 %, soil pH
  below 3.5) wait for a follow-up review; they are general knowledge of lower reliability and are not applied.

## Host and legal rules

A host crop, grazing, farmland context, field boundaries or a verified legal exclusion is a yes/no layer: 1
where the condition holds, 0 where it does not. Each is a flat curve whose `valid_range` rules out the failing
value, `[1, "none"]` when the condition must hold and `["none", 0]` for a legal exclusion. The `source` says
how to make the layer. Until the runtime has the layer, the family's suitable area is overstated.

## Changing a curve

Here: change the evidence or `t4/expert_rules.csv` and rebuild. In the runtime, the files can be edited by
hand like any other configuration; the `t4-adjust-curves` skill helps and records each change.
