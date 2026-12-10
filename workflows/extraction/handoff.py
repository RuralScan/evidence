"""Check staged units against a private copy of an engine working copy and its intake registers."""

import argparse
import csv
from collections import defaultdict
from difflib import SequenceMatcher
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
from types import SimpleNamespace

from classification import normalize
from tempfile import TemporaryDirectory

EV = "schema/registers/EV_evidence_register.csv"
INPUTS = (
    EV,
    "schema/registers/SRC_source_register.csv",
    "pipeline/acquisition_queue.csv",
    "schema/registers/FAM_family_registry.csv",
    "schema/registers/VONT_variable_ontology.csv",
    "schema/registers/BANDS_magnitude_bands.csv",
    "schema/T7_geographic_context.csv",
    "schema/lookups/variable_direction_sense.csv",
    "schema/lookups/m2b_variable_policy.csv",
)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def invalid_number(value):
    raise ValueError(f"Non-finite number: {value}")


def finite_float(text):
    value = float(text)
    if not math.isfinite(value):
        invalid_number(text)
    return value


def anchor(unit):
    """Identify exact reuse of a passage for the same source, variable and scope."""
    fields = (
        "source_id",
        "nbs_id",
        "suitability_family_id",
        "variable",
        "use_role",
        "claim_scope",
        "taxon",
        "locator_type",
        "page",
        "locator",
    )
    return tuple(str(unit.get(k) or "") for k in fields)


def overlap(a, b):
    """Distinguish an exact quote from substantial contiguous shared wording."""
    a, b = a.split(), b.split()
    if a == b:
        return "same passage"
    shared = SequenceMatcher(None, a, b, autojunk=False).find_longest_match().size
    shorter = min(len(a), len(b))
    if (shared >= 4 and shared == shorter) or (shared >= 12 and shared * 2 >= shorter):
        return "overlapping passage"
    return None


def scientific_fields(row):
    """Decode stored CSV values to intake types, excluding review fields owned by the register workflow."""
    values = {}
    for key, value in row.items():
        if value == "" or key in {"reviewer_ok", "review_state"}:
            continue
        if key in {"context", "relationship"}:
            value = json.loads(value)
        if key in {"page", "justification_page", "selection_justification_page"}:
            value = int(value)
        values[key] = value
    return values


def same_value(left, right):
    """Compare JSON fields, distinguishing booleans from numbers at every depth."""
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(
            same_value(v, right[k]) for k, v in left.items()
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            same_value(a, b) for a, b in zip(left, right)
        )
    return left == right


def changed_fields(historical, unit):
    historical = normalize(historical)
    proposed = {
        k: v
        for k, v in normalize(unit).items()
        if v is not None and v != "" and k not in {"reviewer_ok", "review_state"}
    }
    return sorted(
        k
        for k in historical.keys() | proposed.keys()
        if not same_value(historical.get(k), proposed.get(k))
    )


@lru_cache(maxsize=1)
def number_checks():
    """Reuse the repository's arithmetic validator without importing an engine package."""
    path = (Path(__file__).resolve().parents[2] / "engine/src/nbs_ruralscan"
            / "schema_tools/check_numbers.py")
    # run_path executes this standalone validator without creating __pycache__
    # inside the engine; the register preview requires a clean checkout.
    return SimpleNamespace(**runpy.run_path(str(path)))


def object_field(unit, field):
    """Read a structured field from a staged unit or a stored CSV row."""
    value = unit.get(field)
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return None
    return value if isinstance(value, dict) else None


def hazard_reference_pair(left, right):
    """Recognise only a reproducible increment and its matching ordinary-year effect.

    Call only for the same passage and anchor. This is an append distinction, not
    source verification or scientific approval; the content gates still apply.
    """
    if left.get("use_role") != "nbs_effect" or right.get("use_role") != "nbs_effect":
        return False
    lr, rr = object_field(left, "relationship"), object_field(right, "relationship")
    if not lr or not rr or ("derivation" in lr) == ("derivation" in rr):
        return False
    if "derivation" in rr:
        left, right, lr, rr = right, left, rr, lr
    lc, rc = object_field(left, "context"), object_field(right, "context")
    if lc is None or rc is None or number_checks().derivation_problems(lr, lc):
        return False
    year_fields = {"hazard_type", "hazard_severity", "hazard_magnitude",
                   "severity_cue", "normal_year_reference"}
    if any(rc.get(k) for k in year_fields):
        return False
    if not same_value(
        {k: v for k, v in lc.items() if k not in year_fields | {"note"}},
        {k: v for k, v in rc.items() if k not in year_fields | {"note"}},
    ):
        return False
    if left.get("attribution") != right.get("attribution"):
        return False
    if not lr.get("unit") or any(lr.get(k) != rr.get(k)
                                 for k in ("metric", "unit", "framing", "design")):
        return False
    normal = lr["derivation"]["normal"]
    expected = ({"magnitude": normal["value"]} if "value" in normal else
                {"magnitude_low": normal["low"], "magnitude_high": normal["high"]})
    actual = {k: rr[k] for k in ("magnitude", "magnitude_low", "magnitude_high") if k in rr}
    return same_value(actual, expected)


def check_replays(register, units, *, check_existing=False):
    """A renamed duplicate or a changed/omitted scientific field needs reconciliation."""
    with register.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    known = {row["evidence_id"]: row for row in rows}
    anchors = defaultdict(list)
    for row in rows:
        anchors[anchor(row)].append(row)
    archived = []
    for unit in units:
        eid = unit["evidence_id"]
        old = known.get(eid)
        if old is None:
            if check_existing:
                raise ValueError(f"{eid}: no stored row for archived identity check")
            neighbours = anchors[anchor(unit)]
            for prior in neighbours:
                reason = overlap(unit["quote"], prior["quote"])
                if reason == "same passage" and hazard_reference_pair(unit, prior):
                    continue
                if reason:
                    raise ValueError(
                        f"{eid}: {reason} and scope as {prior['evidence_id']}; hold for claim reconciliation"
                    )
            neighbours.append(unit)
            continue
        historical = scientific_fields(old)
        differences = changed_fields(historical, unit)
        if differences:
            msg = f"{eid}: existing {', '.join(differences)} differs; proposed change held for audited correction"
            if not check_existing:
                raise ValueError(msg)
            print(msg, flush=True)
        archived.append(historical)
    return archived


GATE_ONLY = """
import json
from pathlib import Path
import sys
from nbs_ruralscan.schema_tools import evidence_intake
staging, root, corpus, *roles = sys.argv[1:]
paths = evidence_intake.EvidenceIntakePaths.from_root(Path(root), corpus=Path(corpus))
problems = evidence_intake.gate(json.loads(Path(staging).read_bytes()), set(roles), paths=paths)
for problem in problems:
    print(problem)
if not problems:
    print("Proposal content gates passed. Append eligibility and human review are separate checks.")
sys.exit(1 if problems else 0)
"""


def check(
    engine, staging, corpus, flags=(), *, check_existing=False, validate_only=False
):
    if check_existing and validate_only:
        raise ValueError("Choose one check mode")
    engine = engine.resolve()
    corpus = corpus.resolve()
    script = engine / "scripts/ingest-effects-staging.py"
    if not script.is_file() or not corpus.is_dir():
        raise ValueError(
            "Supply an engine working copy with evidence intake scripts and an acquired corpus directory"
        )
    payload = staging.read_bytes()
    units = json.loads(
        payload,
        object_pairs_hook=unique_object,
        parse_constant=invalid_number,
        parse_float=finite_float,
    )
    if (
        not isinstance(units, list)
        or not units
        or not all(
            isinstance(unit, dict)
            and isinstance(unit.get("evidence_id"), str)
            and isinstance(unit.get("quote"), str)
            for unit in units
        )
    ):
        raise ValueError(
            "Staging must contain a nonempty list of evidence units with IDs and quotes"
        )
    if any(flag not in {"--allow-structural", "--allow-operational"} for flag in flags):
        raise ValueError("Unknown scope option")
    with TemporaryDirectory(prefix="evidence-intake-") as temp:
        data = Path(temp)
        for relative in INPUTS:
            target = data / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(engine / relative, target)
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from submissions.family_hierarchy import intake_family_bytes

        input_file = data / "units.json"
        env = {**os.environ, "PYTHONPATH": str(engine / "src")}
        if validate_only:
            (data / "schema/registers/FAM_family_registry.csv").write_bytes(
                intake_family_bytes(engine, units)
            )
            input_file.write_bytes(payload)
            roles = ["nbs_effect", "asset_vulnerability"]
            if "--allow-structural" in flags:
                roles.append("structural_suitability")
            if "--allow-operational" in flags:
                roles.append("operational_risk")
            args = [
                sys.executable,
                "-B",
                "-c",
                GATE_ONLY,
                str(input_file),
                str(data),
                str(corpus),
                *roles,
            ]
            return subprocess.run(args, cwd=data, env=env).returncode
        if check_existing:
            print(
                "Archived identity check: validating stored scientific fields. This mode does not validate a changed proposal.",
                flush=True,
            )
        archived = check_replays(data / EV, units, check_existing=check_existing)
        if check_existing:
            input_file.write_text(
                json.dumps(archived, allow_nan=False), encoding="utf-8"
            )
        else:
            input_file.write_bytes(payload)
        (data / "schema/registers/FAM_family_registry.csv").write_bytes(
            intake_family_bytes(engine, archived if check_existing else units)
        )
        args = [
            sys.executable,
            "-B",
            str(script),
            str(input_file),
            "--root",
            str(data),
            "--corpus-dir",
            str(corpus),
            "--dry-run",
            *flags,
        ]
        return subprocess.run(args, cwd=data, env=env).returncode


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--engine",
        "--ciat",
        dest="engine",
        type=Path,
        required=True,
        help="Engine working copy with the registers laid over it (--ciat is an older name)",
    )
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--corpus-dir", type=Path, required=True)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument(
        "--validate-only",
        action="store_true",
        help="Run the engine content gates against the staged proposal without evaluating append eligibility",
    )
    modes.add_argument(
        "--check-existing",
        action="store_true",
        help="Test stored versions of the proposed evidence IDs",
    )
    p.add_argument("--allow-structural", action="store_true")
    p.add_argument("--allow-operational", action="store_true")
    args = p.parse_args()
    flags = []
    if args.allow_structural:
        flags.append("--allow-structural")
    if args.allow_operational:
        flags.append("--allow-operational")
    try:
        return check(
            args.engine,
            args.staging,
            args.corpus_dir,
            flags,
            check_existing=args.check_existing,
            validate_only=args.validate_only,
        )
    except (KeyError, OSError, ValueError) as error:
        print(f"Handoff held: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
