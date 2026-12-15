"""T3: how much each hazard threatens the practice itself, and whether the runtime's project-risk flag should warn.

Writes claims.csv (the asset-threat claims, sorted by practice and hazard, to read) and threats.csv (the
judgements in ai-skill-output/threats.csv, checked, with their action: what the runtime reads). See README.md.

Run from the evidence repo root: python3 runtime_inputs/t3/threats.py (runtime_inputs/build.py runs it)
"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# the hazards of the runtime's project-risk rules, without its "_hazard" ending
HAZARDS = ["drought", "flood", "coastal_flood", "fire", "landslide", "wind_cyclone", "heat_stress"]
SENSITIVITY = ["none", "low", "moderate", "high", "very_high"]
CONFIDENCE = ["very_low", "low", "medium", "high", "very_high"]
csv.field_size_limit(10**9)


def read(path):
    if not path.exists():
        return []
    with open(path, newline="") as file:
        return list(csv.DictReader(file))


def write(name, columns, rows):
    with open(HERE / name, "w", newline="") as file:
        writer = csv.DictWriter(file, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


claims = []
for r in read(ROOT / "registers/schema/registers/EV_evidence_register.csv"):
    if r["use_role"] != "asset_vulnerability" or r["review_state"] == "dropped":
        continue
    claims.append({"nbs_id": r["nbs_id"], "family": r["suitability_family_id"],
                   "hazard": json.loads(r["context"]).get("hazard_type") or "", "evidence_id": r["evidence_id"],
                   "source_id": r["source_id"], "variable": r["variable"], "quote": " ".join(r["quote"].split())})
claims.sort(key=lambda c: (c["nbs_id"], c["hazard"], c["family"], c["evidence_id"]))
write("claims.csv", list(claims[0]), claims)

# a judgement may cite any asset claim on its practice: a storm-surge claim can speak to flooding
cited = {(c["nbs_id"], c["evidence_id"]) for c in claims}
rows, seen, errors = [], set(), []
for r in read(HERE / "ai-skill-output/threats.csv"):
    cell = (r["nbs_id"], r["family"], r["hazard"])
    problems = [f"{i} is not an asset claim on this practice" for i in r["evidence_ids"].split(";")
                if (r["nbs_id"], i) not in cited]
    if cell in seen:
        problems.append("a second row for this cell")
    if r["hazard"] not in HAZARDS:
        problems.append(f"unknown hazard {r['hazard']}")
    if r["sensitivity"] not in SENSITIVITY:
        problems.append(f"unknown sensitivity {r['sensitivity']}")
    if r["confidence"] not in CONFIDENCE:
        problems.append(f"unknown confidence {r['confidence']}")
    if not r["reason"].strip():
        problems.append("no reason")
    errors += [f"{' '.join(cell)}: {problem}" for problem in problems]
    seen.add(cell)
    if not problems:
        sure = CONFIDENCE.index(r["confidence"]) >= CONFIDENCE.index("medium")
        rows.append({**r, "action": "ignore" if r["sensitivity"] == "none" and sure else "warn"})
if errors:
    sys.exit("ai-skill-output/threats.csv:\n" + "\n".join(errors))

rows.sort(key=lambda r: (r["nbs_id"], r["family"], r["hazard"]))
write("threats.csv", ["nbs_id", "family", "hazard", "sensitivity", "confidence", "action", "evidence_ids", "reason"],
      rows)
print(f"{len(claims)} asset-threat claims, {len(rows)} judgements")
