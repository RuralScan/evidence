"""One unit per variable: numbers a paper gives in another unit are converted to the variable's canonical unit
in the variable ontology (VONT), when the conversion is exact. Others keep the unit the paper used."""
import csv
import math
from pathlib import Path

VONT = Path(__file__).resolve().parent.parent / "registers/schema/registers/VONT_variable_ontology.csv"
CANONICAL = {r["canonical_variable_id"]: r["canonical_unit"] for r in csv.DictReader(open(VONT))}
CONVERT = {  # (unit stated, canonical unit): conversion
    ("percent", "degrees"): lambda v: math.degrees(math.atan(v / 100)),
    ("m", "cm"): lambda v: v * 100,
    ("mm", "cm"): lambda v: v / 10,
    ("m", "km"): lambda v: v / 1000,
    ("unitless", "dimensionless"): lambda v: v,
    ("index x 10000", "dimensionless"): lambda v: v / 10000,
}


def converter(variable, unit):
    """The canonical unit and the conversion to it, or None when the numbers stay as stated."""
    target = CANONICAL.get(variable)
    if (unit, target) not in CONVERT:
        return None
    return target, lambda v: float(f"{CONVERT[unit, target](v):.6g}")


def canonical(row, fields):
    """The row with its numbers in the canonical unit, and the unit the source used in `unit_stated`."""
    found = converter(row["variable"], row["unit"])
    if not found:
        return {**row, "unit_stated": row["unit"]}
    target, convert = found
    numbers = {f: convert(float(row[f])) for f in fields if row.get(f) not in (None, "", "none")}
    return {**row, **numbers, "unit": target, "unit_stated": row["unit"]}
