"""Finding-level provenance for the WOCAT sections reviewed in #227 and #229."""

import json
import sys
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory

from .core import ROOT, digest, git, require, strings
from .source_identity import QUEUE, SRC

REVISION = "9667e3f398c366ef458631418095816ff1d5a9dc"
RECORD = "operations/wocat-transcripts-v1.json"
PLAN = "workflows/submissions/wocat_transcripts.json"
EV = "registers/schema/registers/EV_evidence_register.csv"


@cache
def _reviewed():
    """Rebuild the public proof from immutable history, never from proposal data."""
    submissions = str(ROOT / "workflows/submissions")
    if submissions not in sys.path:
        sys.path.append(submissions)
    import wocat_transcripts as wt

    from registers import LIVE, index

    base = git(ROOT, "rev-parse", REVISION + "^1").decode().strip()
    raw = git(ROOT, "show", f"{REVISION}:{RECORD}")
    plan = json.loads(git(ROOT, "show", f"{base}:{PLAN}"))
    require(
        json.loads(raw) == {"base": base, "operation": wt.operation(plan)}
        and git(ROOT, "diff", "--name-only", base, REVISION).decode().splitlines() == [RECORD],
        "Questionnaire operation differs from reviewed plan",
    )
    require(
        digest(git(ROOT, "show", f"{base}:{wt.RENDERER}")) == plan["renderer_sha256"],
        "Questionnaire renderer differs",
    )

    # Replay both section and PDF register fingerprints. Only the reviewed
    # section IDs can receive proofs. Pin their typed packet representation too.
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for name in (SRC, QUEUE, EV):
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(git(ROOT, "show", f"{base}:{name}"))
        linked = wt.linked_rows(stage, plan)
    registers = json.loads(git(ROOT, "show", f"{base}:{LIVE}"))["registers"]
    sources = index(registers["SRC_source_register"], "source_id")
    evidence = index(registers["EV_evidence_register"], "evidence_id")
    proofs = {}
    for sid, spec in plan["sources"].items():
        for eid in spec["target_ids"]:
            unit = evidence[eid]
            row = linked[sid][1][eid]
            require(
                eid not in proofs
                and unit["source_id"] == sid
                and unit["locator_type"] == "section"
                and unit.get("page") is None
                and unit["locator"] == row["locator"]
                and unit["quote"] == row["quote"],
                "Questionnaire passage differs from registered section",
            )
            proofs[eid] = {
                "basis": "verified_wocat_section",
                "operation_revision": REVISION,
                "operation_sha256": digest(raw),
                "plan_sha256": digest(plan),
                "source_id": sid,
                "version": spec["retained_version"],
                "transcript_sha256": spec["replacement_render_sha256"],
                "locator": unit["locator"],
                "registered_sha256": spec["source_sha256"],
                "queue_sha256": spec["queue_sha256"],
                "row_sha256": digest(row),
                "source_sha256": digest(sources[sid]),
                "unit_sha256": digest(unit),
            }
    return proofs


def _committed(root, path):
    file = root / path
    require(
        file.is_file() and not file.is_symlink() and file.resolve() == root.resolve() / path,
        "Missing or linked questionnaire input",
    )
    data = file.read_bytes()
    require(data == git(root, "show", f"HEAD:{path}"), "Uncommitted questionnaire input")
    return data


def project(root, packet):
    """Match current rows independently. A later review must not certify new text."""
    if not any(
        u.get("locator_type") == "section" and u["source_id"].startswith("wocat_")
        for u in packet["evidence"]
    ):
        return {}
    reviewed = _reviewed()
    from registers import index, rows

    targets = [u for u in packet["evidence"] if u["evidence_id"] in reviewed]
    if not targets or not (root / ".git").exists():
        return {}
    latest = git(root, "log", "-1", "--first-parent", "--format=%H", "--", RECORD)
    if latest.decode().strip() != REVISION:
        return {}
    for name in (RECORD, PLAN):
        if _committed(root, name) != git(ROOT, "show", f"{REVISION}:{name}"):
            return {}
    src = index(rows(_committed(root, SRC)), "source_id")
    queue = index(rows(_committed(root, QUEUE)), "source_id")
    ev = index(rows(_committed(root, EV)), "evidence_id")
    sources = index(packet["sources"], "source_id")
    # A competing admission, even if later deleted, needs explicit reconciliation.
    admissions = set(
        git(root, "log", "--format=", "--name-only", "HEAD", "--", "operations/source-*.json")
        .decode()
        .splitlines()
    )
    result = {}
    for unit in targets:
        eid = unit["evidence_id"]
        proof = reviewed[eid]
        sid = proof["source_id"]
        if (
            f"operations/source-{sid}.json" not in admissions
            and digest(src.get(sid)) == proof["registered_sha256"]
            and digest(queue.get(sid)) == proof["queue_sha256"]
            and digest(ev.get(eid)) == proof["row_sha256"]
            and _matches(proof, sources.get(sid), unit, packet)
        ):
            result[eid] = proof.copy()
    return result


def _matches(proof, source, unit, packet):
    return (
        digest(source) == proof["source_sha256"]
        and digest(unit) == proof["unit_sha256"]
        and packet["practice"] in strings(unit["nbs_id"])
        and packet["source_identity"].get(proof["source_id"])
        == {
            "basis": "unverified",
            "source_sha256": proof["source_sha256"],
            "verification_field": "title_verified",
        }
    )


def verified(source, unit, packet):
    eid = unit["evidence_id"]
    supplied = packet.get("section_identity", {}).get(eid)
    if not supplied:
        return False
    proof = _reviewed().get(eid)
    return proof is not None and supplied == proof and _matches(proof, source, unit, packet)
