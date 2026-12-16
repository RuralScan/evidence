"""T6: what each practice does to each priority of the opportunity space, as starting weights for the hotspots.

The priorities include the hazards a practice protects people from (mangroves and cyclones). What a hazard does to
the practice itself is T3's.

Writes claims.csv (the effect claims, sorted by practice and priority, to read) and weights.csv (the judgements
in ai-skill-output/effects.csv, checked, with their weight: what the runtime reads). See README.md.

Run from the evidence repo root: python3 runtime_inputs/t6/weights.py (runtime_inputs/build.py runs it)
"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REGISTERS = ROOT / "registers/schema/registers"
WEIGHT = {"strong_positive": 3, "moderate_positive": 2, "slight_positive": 1, "no_relationship": 0,
          "slight_negative": 0, "moderate_negative": 0, "strong_negative": 0, "conflicting_evidence": 0}
CONFIDENCE = ["very_low", "low", "medium", "high", "very_high"]
# the hazards a practice can protect people from, named like the runtime's hazard maps. T5 lists the first three
HAZARDS = ["drought_hazard", "flood_hazard", "heat_stress_hazard", "fire_hazard", "wind_cyclone_hazard",
           "coastal_flood_hazard", "waterlogging_hazard"]
# coastal flooding has no claims of its own: its judgements cite flood claims about the coast
NEAREST = {"coastal_flood_hazard": "flood_hazard"}
TURNED = {"positive": "negative", "negative": "positive"}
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


priorities = {r["variable_id"] for r in read(ROOT / "engine/schema/T5_opportunity_space.csv")
              if r["mcda_role"] == "priority"} | set(HAZARDS)
routes, hazards_of = {}, {}
for r in read(REGISTERS / "XW_target_crosswalk.csv"):
    # the crosswalk sends claims on livelihoods under a hazard to T3 (its "livelihood mitigation"), keyed "drought"
    if r["target_table"] == "T3":
        hazards_of.setdefault(r["ev_variable"], []).append(r["target_key"])
        r = {**r, "target_key": r["target_key"] + "_hazard"}
    if r["target_key"] in priorities:
        routes.setdefault(r["ev_variable"], []).append(r)

# a finding is held while its latest review is a flag, query, reopen or drop; held findings support no judgement
latest = {r["evidence_id"]: r["decision"] for r in read(ROOT / "registers/pipeline/metrics/review_log.csv")}
held = {i for i, decision in latest.items() if decision in ("flag", "query", "reopen", "drop")}

claims, listed = [], set()
for r in read(REGISTERS / "EV_evidence_register.csv"):
    if r["use_role"] != "nbs_effect" or r["review_state"] == "dropped" or r["evidence_id"] in held:
        continue
    context = json.loads(r["context"] or "{}")
    stated = context.get("hazard_type")
    relationship = json.loads(r["relationship"])
    direction = relationship.get("direction") or ""
    for route in sorted(routes.get(r["variable"], []), key=lambda route: route["target_table"] != "T6"):
        hazard = route["target_key"].removesuffix("_hazard")
        # a livelihood route sends a yield or income claim to every hazard, so it counts only for the one it names
        if route["target_table"] == "T3" and stated != hazard and (stated or len(hazards_of[r["variable"]]) > 1):
            continue
        # an envelope misfit (Pete's ruling 1, 2026-10-19) is the practice used where it should not be: a hazard
        # warning only, never evidence of how much it helps
        if context.get("envelope_misfit") and not route["target_key"].endswith("_hazard"):
            continue
        if (r["evidence_id"], route["target_key"]) in listed:  # routed to the priority by both tables
            continue
        listed.add((r["evidence_id"], route["target_key"]))
        # the crosswalk turns a claim round where the outcome is a harm (erosion), so positive = the practice helps
        claims.append({"nbs_id": r["nbs_id"], "family": r["suitability_family_id"], "priority": route["target_key"],
                       "evidence_id": r["evidence_id"], "source_id": r["source_id"], "variable": r["variable"],
                       "helps": TURNED.get(direction, direction) if route["polarity"] == "inverted" else direction,
                       "proximity": route["proximity"], "framing": relationship.get("framing") or "",
                       "quote": " ".join(r["quote"].split())})
claims.sort(key=lambda c: (c["nbs_id"], c["priority"], c["family"], c["evidence_id"]))
write("claims.csv", list(claims[0]), claims)

cited = {(c["nbs_id"], c["priority"], c["evidence_id"]) for c in claims}
rows, seen, errors = [], set(), []
for r in read(HERE / "ai-skill-output/effects.csv"):
    cell = (r["nbs_id"], r["family"], r["priority"])
    problems = [f"{i} is not a claim on this practice and priority" for i in r["evidence_ids"].split(";")
                if (r["nbs_id"], NEAREST.get(r["priority"], r["priority"]), i) not in cited]
    if cell in seen:
        problems.append("a second row for this cell")
    if r["effect"] not in WEIGHT:
        problems.append(f"unknown effect {r['effect']}")
    if r["confidence"] not in CONFIDENCE:
        problems.append(f"unknown confidence {r['confidence']}")
    if not r["reason"].strip():
        problems.append("no reason")
    errors += [f"{' '.join(cell)}: {problem}" for problem in problems]
    seen.add(cell)
    if not problems:
        sure = CONFIDENCE.index(r["confidence"]) >= CONFIDENCE.index("medium")
        rows.append({**r, "weight": WEIGHT[r["effect"]] if sure else 0})
if errors:
    sys.exit("ai-skill-output/effects.csv:\n" + "\n".join(errors))

rows.sort(key=lambda r: (r["nbs_id"], r["family"], r["priority"]))
write("weights.csv", ["nbs_id", "family", "priority", "effect", "confidence", "weight", "evidence_ids", "reason"], rows)
print(f"{len(claims)} claims routed to priorities, {len(rows)} judgements")
