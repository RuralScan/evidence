"""Check runtime_inputs/t4/ai-skill-output/proposals.csv, written by Part B of the t4-expert skill.

Run from the evidence repo root: python3 skills/t4-expert/check.py
"""
import csv
from pathlib import Path

T4 = Path(__file__).resolve().parents[2] / "runtime_inputs" / "t4"
SIDES = ("abs_min", "opt_low", "opt_high", "abs_max")

t4 = {(r["nbs_id"], r["family"], r["variable"], r["unit"]): r for r in csv.DictReader(open(T4 / "trace/t4.csv"))}
registry = T4.parents[1] / "registers/schema/registers/FAM_family_registry.csv"
families = ({(r["nbs_id"], r["suitability_family_id"]) for r in csv.DictReader(open(registry))}
            | {(r["nbs_id"], r["family"]) for r in t4.values()})
rules = {r["input"] for r in csv.DictReader(open(T4 / "expert_rules.csv"))
         if r["kind"] == "override" and r["status"] == "approved"}
bad = []
for line, p in enumerate(csv.DictReader(open(T4 / "ai-skill-output/proposals.csv")), start=2):
    why = []
    if p["kind"] not in ("gap", "transfer", "adjust") or not (p["target"] and p["basis"] and p["rationale"]):
        why.append("needs kind gap, transfer or adjust, a target, a basis and a rationale")
    if p["critic"] not in ("keep", "revise", "reject") or (p["critic"] != "keep" and not p["critic_reason"]):
        why.append("needs the critic's verdict, and its reason unless keep")
    if (p["nbs_id"], p["family"]) not in families:
        why.append("no such family for this practice (family registry or trace/t4.csv)")
    if p["kind"] == "transfer" and p["target"] not in rules:
        why.append("not an approved rule in expert_rules.csv")
    if p["kind"] == "adjust":
        row = t4.get((p["nbs_id"], p["family"], p["target"], p["unit"]))
        sides = dict(part.split("=", 1) for part in p["limits"].split() if "=" in part)
        if not row or not sides or set(sides) - set(SIDES):
            why.append("needs a row of trace/t4.csv (family, variable, unit) and limits such as abs_max=30")
        else:
            if row["withheld"] == "all" or set(sides) & set(row["withheld"].split()):
                why.append(f"touches a scientific hold ({row['withheld']})")
            merged = {side: sides.get(side, row[side]) for side in SIDES}
            values = [float(merged[side]) for side in SIDES if merged[side] not in ("", "none")]
            if values != sorted(values):
                why.append(f"limits out of order once applied: {merged}")
    if why:
        bad.append(f"line {line}: {p['family']} {p['kind']} {p['target']}: {'; '.join(why)}")
if bad:
    raise SystemExit("\n".join([f"{len(bad)} bad rows", *bad]))
print("0 bad rows")
