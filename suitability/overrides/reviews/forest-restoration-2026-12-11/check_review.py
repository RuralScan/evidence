"""Check this non-executable review bundle; never accept or apply its proposals."""
import csv
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "workflows"))
from t4_synthesis import profiles


def check():
    with (HERE / "proposed-overrides.csv").open(newline="") as stream:
        reader = csv.DictReader(stream)
        assert len(reader.fieldnames) == len(set(reader.fieldnames)), "Duplicate header"
        rows = list(reader)
    assert len(rows) == 3 and len({r["id"] for r in rows}) == 3
    families = list(csv.DictReader((ROOT / "registers/schema/registers/FAM_family_registry.csv").open()))
    evidence = {r["evidence_id"] for r in csv.DictReader((ROOT / "registers/schema/registers/EV_evidence_register.csv").open())}
    sources = {r["source_id"] for r in csv.DictReader((ROOT / "registers/schema/registers/SRC_source_register.csv").open())}
    for row in rows:
        assert None not in row and all(v is not None and v != "" for v in row.values())
        assert row["format"] == "ruralscan.override-review.v1"
        assert row["status"] == "pending" and json.loads(row["activate"]) is False
        assert json.loads(row["nbs_ids"]) == ["forest_restoration"]
        assert json.loads(row["replaces"]) == [], "No replacement authorised"
        assert set(json.loads(row["evidence_ids"])) <= evidence
        assert all(ref["source_id"] in sources and ref["locator"] and ref["role"]
                   for ref in json.loads(row["source_refs"]))
        for scope in json.loads(row["scope"]):
            for subpractice in scope["subpractice_ids"]:
                assert any(r["nbs_id"] == scope["nbs_id"] and
                           r["suitability_family_id"] == scope["family_id"] and
                           r["subpractice_id"] == subpractice for r in families)
        assert not (ROOT / "suitability/overrides/candidates" / (row["id"] + ".json")).exists()

    by_kind = {r["review_kind"]: r for r in rows}
    cold = json.loads(by_kind["cold_component"]["relationship"])
    original = json.loads((ROOT / "suitability/overrides/candidates/agroforestry__planted_silvoarable__climate_override_v1.json").read_text())["profile"]
    assert cold["role"] == "cold_component_only"
    assert cold["score"] == original["score"]["children"][1]
    assert cold["screens"] == original["screens"]
    assert cold["thermal_season"] == original["thermal_season"]
    assert cold["combined_climate_score"] is None and cold["combined_score_cutoff"] is None
    for component in cold["score"]["children"]:
        lo, hi = component["x20"], component["x80"]
        for x, expected in [(lo, .2), (hi, .8)]:
            assert math.isclose(profiles.smooth(component["kind"], lo, hi, x), expected)
        assert 0 < profiles.smooth(component["kind"], lo, hi, lo / 2) < .2
        assert profiles.smooth(component["kind"], lo, hi, None) is None
    moisture = json.loads(by_kind["moisture_component"]["relationship"])
    assert by_kind["moisture_component"]["readiness"] == "calibration_hold"
    assert moisture["score"] is None and moisture["anchors"] is None and moisture["screens"] == []
    gate = json.loads(by_kind["independent_ecosystem_gate"]["relationship"])
    assert gate["score"] is None and gate["legal_gate_separate"] is True
    assert set(gate["states"]) == {"exclude", "conditional", "pass_this_gate_only", "unknown"}
    audit = list(csv.DictReader((HERE / "evidence-audit.csv").open()))
    assert len(audit) == 6 and len({r["source_id"] for r in audit}) == 6
    assert {ref["source_id"] for r in rows for ref in json.loads(r["source_refs"])} <= {r["source_id"] for r in audit}
    assert all(len(r["pdf_sha256"]) == 64 and len(r["source_row_sha256"]) == 64 for r in audit)
    return {"review_records": len(rows), "source_audits": len(audit),
            "checks": "scope, references, pending-only state, null moisture, cold anchors/tails and source convention parity",
            "scientific_validation": False, "context_resolver_implemented": False,
            "activated": False}


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
