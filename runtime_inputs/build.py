"""Write what the runtime reads, and nothing else.

runtime_inputs/t4/<practice>/<family>/<variable>.json   one curve, from t4/curves/

A curve is kept only when the runtime has data for its variable (runtime_inputs/variables.csv). Its numbers are
converted to the unit of that data, so the runtime scores the values as it reads them. Each file holds the fields
the runtime uses plus a one-line `source`. The rest (papers, uncertainty bands, how a curve was built) stays in
t4/. Class gates are not written: their classes are the papers' words, not classes in the runtime's data.

Run from the evidence repo root, after t4/build.py and t4/curves.py: python3 runtime_inputs/build.py
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "runtime_inputs"
CURVES = ROOT / "t4" / "curves"
OUT = HERE / "t4"

UNITS = {r["variable"]: r["unit"] for r in csv.DictReader((HERE / "variables.csv").read_text().splitlines())}
CONVERT = {  # (unit in T4, unit of the runtime's data): conversion
    ("mm", "mm/year"): lambda v: v,          # T4's rainfall is a yearly total
    ("pH", "pH units"): lambda v: v,
    ("percent", "g/kg"): lambda v: v * 10,
}
FIELDS = ("practice", "family", "variable", "unit", "source", "shape", "x", "score", "valid_range", "weight")


def t4_rows():
    """The T4 row behind each curve: {(practice, family, variable): row}."""
    return {(r["nbs_id"], r["family"].split("__")[-1], r["variable"]): r for r in csv.DictReader((ROOT / "t4/t4.csv").read_text().splitlines())}


def source(curve, row):
    """Where the numbers come from, in one line."""
    if curve.get("built_from") == "override":
        return f"Expert rule {curve['override']}. {curve['approval']}"
    papers = ", ".join(curve["papers"])
    general = row["general"].replace(" ", " and ") if row else ""
    if not papers:
        return "Hard limits from general knowledge (AI-written, not reviewed)"
    text = f"{'Class tables' if curve['built_from'] == 'class tables' else 'Limits'} in {papers}"
    return text + (f"; {general} from general knowledge (AI-written, not reviewed)" if general else "")


def runtime_curve(curve, row):
    """The curve in the runtime's unit, with only the fields the runtime reads. None if the unit cannot be converted."""
    unit = UNITS[curve["variable"]]
    convert = (lambda v: v) if curve["unit"] == unit else CONVERT.get((curve["unit"], unit))
    if not convert:
        return None
    number = lambda v: v if v in (None, "none") else float(f"{convert(v):.6g}")
    curve = {**curve, "unit": unit, "source": source(curve, row), "x": [number(v) for v in curve["x"]],
             "valid_range": [number(v) for v in curve["valid_range"]]}
    return {k: curve[k] for k in FIELDS}


def write(path, data):
    """One field per line, so a person can read and edit the file; a list stays on its line."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in data.items()]
    path.write_text("{\n" + ",\n".join(lines) + "\n}\n")


def main():
    for old in OUT.glob("*/*/*.json"):  # so a curve that is no longer built does not stay behind
        old.unlink()
    rows = t4_rows()
    written, no_data, no_unit = 0, set(), []
    for path in sorted(CURVES.glob("*/*/*.json")):
        if path.name == "gates.json":
            continue
        curve = json.loads(path.read_text())
        if curve["variable"] not in UNITS:
            no_data.add(curve["variable"])
            continue
        out = runtime_curve(curve, rows.get((curve["practice"], curve["family"], curve["variable"])))
        if not out:
            no_unit.append(f"{path.relative_to(CURVES)} ({curve['unit']} to {UNITS[curve['variable']]})")
            continue
        write(OUT / curve["practice"] / curve["family"] / path.name, out)
        written += 1
    for folder in sorted(OUT.glob("*/*"), reverse=True):  # families left with no curve
        if not any(folder.iterdir()):
            folder.rmdir()
    print(f"{written} curves written to {OUT.relative_to(ROOT)}")
    print("not written, the runtime has no data for:", ", ".join(sorted(no_data)) or "-")
    if no_unit:
        raise SystemExit("no conversion to the runtime's unit, add one to CONVERT: " + "; ".join(no_unit))


if __name__ == "__main__":
    main()
