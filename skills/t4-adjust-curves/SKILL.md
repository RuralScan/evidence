---
name: t4-adjust-curves
description: Adjust the runtime's T4 curve files for a user's region, needs or local knowledge. The user says what they know or want, the skill proposes changes (from the user's knowledge, research it finds, or general knowledge), the user approves each one, and every change is recorded in the file. Use when asked to adapt, tune, localise or modify suitability curves for a region or project.
---

# Adjust T4 curves

The curve files are global. They come from papers across many countries. A user who knows a
region can make them better for that region. This skill helps them do that, one approved
change at a time, with every change written down.

**Withheld variables.** Rows marked `withheld` in `runtime_inputs/runtime_inputs/t4/trace/t4.csv` were ruled out of scoring by a person (`kind` = `withhold` in `runtime_inputs/t4/expert_rules.csv`). `withheld` names the limits that are out (`all` for the whole variable). Those limits are missing from the curve on purpose, and a variable withheld whole has no curve file; why is recorded in `runtime_inputs/t4/expert_rules.csv`. Do not put a withheld limit back unless the user asks for it knowingly; record that in the file like any other change.

## 1. Set up

Ask the user, if they have not said:

- **Which folder** holds the curve files: the copy the user's runtime reads, made from
  `runtime_inputs/t4/curves/`. Do not edit `runtime_inputs/` in the evidence repo: the
  build rewrites them and the changes would be lost. If that is the folder given, say so and ask
  for a copy.
- **Which practice and family**, and **which region**.
- **What they know or want**: field data, local experience, a paper, or a plain statement such
  as "nobody terraces above 1,200 mm here".

## 2. Read the files

A curve file is `<practice>/<family>/<variable>.json` (see `runtime_inputs/README.md`):

- `x` and `score`: the curve. Straight lines between points, flat beyond the first and last.
  Scores run from 0 (does not work) to 1 (best).
- `valid_range`: the hard limits. Land past a number is ruled out, whatever the other curves
  score. `"none"` means there is no limit on that side. `null` means nobody stated one, so the
  score is held flat there.
- `weight`: how much the variable counts among the ones a project can manage.
- `unit`: the curve's unit. The runtime converts its data to it. Keep it.
- `source`: where the numbers came from. A source starting with "Expert rule" is a rule a person
  approved. Tune it only if the user asks knowingly.

A hard limit with no optimum is a flat curve (score 1) whose `valid_range` holds the limit.
Class gates are not in these files.

Show the user the current curve in plain words before proposing anything: where it starts,
where it peaks, where it ends.

## 3. Propose changes

A change is one of: move a point, add or remove a point, change a hard limit.
Each proposal names its basis. There are four, and they are not equally strong:

| Basis | What it is | What it needs |
|---|---|---|
| `local data` | The user's own measurements or records | What was measured, where, and how many sites |
| `paper` | A study from or near the region | A link and a word-for-word quote, from a page you opened |
| `user knowledge` | The user's experience | Their statement, in their words |
| `general knowledge` | What you know from training | Say plainly that it is your own knowledge, not a source |

Rules:

- You may search for regional research. Only cite a page you actually opened. Never write a
  citation, number or quote from memory.
- You may suggest a change from general knowledge, such as "this optimum looks high for a
  semi-arid region". Label it as such. Do not dress it up as evidence.
- Prefer a small change the basis supports over a redrawn curve.
- If the user's knowledge contradicts the papers, say so, show both, and let them decide.
- Keep the unit. If the user's numbers are in another unit, convert and show the sum.

## 4. Get approval, then write

Show each proposed change as before and after, with its basis. Write nothing until the user
says yes to that change.

When writing a file:

- Keep `x` rising, with `score` the same length, all scores between 0 and 1.
- Keep the curve and `valid_range` in step: the score is 0 at a hard limit the curve reaches.
- The first time a file is changed, copy its untouched `x`, `score` and `valid_range` into an
  `original` key, so the change can be undone.
- Add one entry per change to an `adjustments` list:

```json
"adjustments": [
  {
    "date": "2026-11-25",
    "region": "Tigray, Ethiopia",
    "change": "abs_max raised from 750 to 1400 mm",
    "basis": "paper",
    "source": "https://… — \"bench terraces are widespread where rainfall exceeds 1,000 mm\"",
    "approved_by": "the user's name"
  }
]
```

## 5. Check and report

```sh
python3 - <folder> <<'EOF'
import json, sys
from pathlib import Path
bad = []
for f in Path(sys.argv[1]).glob("*/*/*.json"):
    d = json.loads(f.read_text())
    if "x" not in d:
        continue
    n = len(d["x"])
    ok = d["x"] == sorted(set(d["x"])) and len(d["score"]) == n
    ok = ok and all(0 <= s <= 1 for s in d["score"])
    ok = ok and all(a.get("basis") and a.get("change") and a.get("approved_by") for a in d.get("adjustments", []))
    if not ok:
        bad.append(str(f))
print(len(bad), "bad files", *bad, sep="\n")
EOF
```

It must print `0 bad files`. Then list every change made, with its basis, and every proposal
the user turned down. If a change rests on a paper or on local data, tell the user it is worth
sending to the evidence register, so the global curves can learn from it too.
