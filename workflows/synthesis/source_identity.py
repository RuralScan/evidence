"""Bind effect evidence to admissions, verified migrations and protected repairs."""

import csv
from functools import cache
import io
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from t4_synthesis import source_identity as admissions
from .core import ROOT, digest, git, require

# First protected register snapshot, also used by submissions.registers.FIRST.
MIGRATION = "3d734daa5cf5452b69a5a63c6815efae7be0181d"
QUEUE = "registers/pipeline/acquisition_queue.csv"
SRC = "registers/schema/registers/SRC_source_register.csv"
IDENTITY = ("source_id", "citation", "doi", "artifact_sha1", "library_path", "url")


def _index(data):
    reader = csv.DictReader(io.StringIO(data.decode(), newline=""), strict=True)
    fields = reader.fieldnames or []
    require("source_id" in fields and len(set(fields)) == len(fields),
            "Missing or duplicate identity column")
    result = {}
    for row in reader:
        sid = row["source_id"]
        require(sid and sid not in result, "Missing or duplicate source identity")
        result[sid] = row
    return result


@cache
def _migration():
    # Re-read the immutable origin even when validating an archived packet
    # without current inputs. Never trust a self-declared queue flag in a proposal.
    return tuple(_index(git(ROOT, "show", f"{MIGRATION}:{path}")) for path in (SRC, QUEUE))


def _migrated(source):
    sources, queue = _migration()
    sid = source["source_id"]
    original, row = sources.get(sid), queue.get(sid)
    if not original or not row:
        return None
    field = "doi_verified" if original["doi"] else "title_verified"
    if not (
        all(source.get(k, "") == original[k] for k in IDENTITY)
        and re.fullmatch("[0-9a-f]{40}", original["artifact_sha1"])
        and original["library_path"]
        and original["library_path"] == row["target_library_path"]
        and original["citation"]
        and original["citation"] == row["citation"]
        and original["doi"] == row["doi"]
        and original["url"] == row["url"]
        and (original["doi"] or original["url"])
        and row["status"] in {"acquired", "extracted"}
        and not row["duplicate_of"]
        and row[field] == "true"
    ):
        return None
    return {
        "basis": "verified_migration",
        "revision": MIGRATION,
        "verification_field": field,
        "source_sha256": digest(source),
        "registered_sha256": digest(original),
        "queue_sha256": digest(row),
    }


# Pin the reviewed batches, as for the original migration. A new operation
# in a proposal branch cannot make itself a source of verification.
REPAIR_BATCHES = (
    "816007c2dc30ae02f943cb9bd9999c96f97cbdf5",  # legacy identity in #214
    "9ac5f1a611f70e0c8530e060c71d350f32c7241f",  # registered metadata in #216
)
EDITION_REVISION = "3f2a74c0c6ac96e3290f90af6f6fd63334679e9e"  # editions in #221
EDITION_PATH = "operations/registered-editions-kahinda-cole-pauw.json"


def _stage_registers(stage, base):
    for name in (SRC, QUEUE):
        (stage / name).parent.mkdir(parents=True, exist_ok=True)
        (stage / name).write_bytes(git(ROOT, "show", f"{base}:{name}"))


def _repair_proof(revision, path, raw, src, queue):
    return src, {
        "basis": "verified_repair",
        "operation_revision": revision,
        "operation_path": path,
        "operation_sha256": digest(raw),
        "registered_sha256": digest(src),
        "queue_sha256": digest(queue),
    }


def _edition_repairs():
    """Replay the entire shared operation. Bind each reviewed edition separately."""
    import registered_editions as editions
    import registration

    base = git(ROOT, "rev-parse", EDITION_REVISION + "^1").decode().strip()
    raw = git(ROOT, "show", f"{EDITION_REVISION}:{EDITION_PATH}")
    record = json.loads(raw)
    op = record["operation"]
    require(
        record["base"] == base and op["kind"] == "registered_editions"
        and EDITION_PATH == f"operations/{registration.stem(op)}.json",
        "Edition repair lineage differs",
    )
    editions.verify_plan(ROOT, base)
    with TemporaryDirectory() as directory:
        stage = Path(directory)
        _stage_registers(stage, base)
        require(registration.apply(stage, op, None, ROOT), "Edition replay failed")
        # This merge contained only the edition batch. Verify both tables in full.
        for name in (SRC, QUEUE):
            require((stage / name).read_bytes() == git(ROOT, "show", f"{EDITION_REVISION}:{name}"),
                    "Edition register differs from replay")
        sources, queue = (_index((stage / name).read_bytes()) for name in (SRC, QUEUE))
    return {
        sid: _repair_proof(EDITION_REVISION, EDITION_PATH, raw, sources[sid], queue[sid])
        for sid in (editions.COLE, editions.PAUW, editions.KAHINDA)
    }


@cache
def _replayed_repairs():
    """Reproduce each repair on its own parent, without changing the checkout."""
    sys.path.append(str(ROOT / "workflows" / "submissions"))
    import registration

    repairs = _edition_repairs()
    for revision in REPAIR_BATCHES:
        base = git(ROOT, "rev-parse", revision + "^1").decode().strip()
        paths = git(
            ROOT, "diff", "--name-only", base, revision, "--",
            "operations/legacy-identity-*.json", "operations/registered-metadata-*.json",
        ).decode().splitlines()
        require(paths, "Missing protected source repairs")
        with TemporaryDirectory() as directory:
            stage = Path(directory)
            _stage_registers(stage, base)
            # A discovery operation in the same merge can add unrelated queue
            # rows. Compare only the exact rows produced for this source.
            recorded = [_index(git(ROOT, "show", f"{revision}:{n}")) for n in (SRC, QUEUE)]
            for path in paths:
                raw = git(ROOT, "show", f"{revision}:{path}")
                record = json.loads(raw)
                op = record["operation"]
                sid = op["source_id"]
                require(
                    record["base"] == base and sid not in repairs
                    and op["kind"] in {"legacy_identity", "registered_metadata"}
                    and path == f"operations/{registration.stem(op)}.json",
                    "Repair lineage or source differs",
                )
                if op["kind"] == "registered_metadata":
                    from registered_metadata import verify_plan

                    verify_plan(ROOT, base)
                require(registration.apply(stage, op, None, ROOT), "Source repair failed")
                src, queue = (_index((stage / n).read_bytes())[sid] for n in (SRC, QUEUE))
                require(
                    src == recorded[0][sid] and queue == recorded[1][sid]
                    and src["doi"] and queue["doi_verified"] == "true"
                    and queue["status"] in {"acquired", "extracted"}
                    and not queue["duplicate_of"] and src["library_path"]
                    and queue["target_library_path"] == src["library_path"]
                    and all(queue[k] == src[k] for k in ("citation", "doi", "url")),
                    "Replayed source or acquisition identity differs",
                )
                repairs[sid] = _repair_proof(revision, path, raw, src, queue)
    return repairs


def _repair_basis(source):
    item = _replayed_repairs().get(source["source_id"])
    if item is None:
        return None
    src, proof = item
    if not all(source.get(k, "") == src[k] for k in IDENTITY):
        return None
    return {**proof, "source_sha256": digest(source)}


def _current_repair(root, source, queue, history):
    """Reject drift, a second provenance route or an uncommitted record."""
    sid = source["source_id"]
    proof = _repair_basis(source)
    if not proof or digest(queue) != proof["queue_sha256"]:
        return None
    path = proof["operation_path"]
    candidates = {f"operations/{kind}-{sid}.json" for kind in ("legacy-identity", "registered-metadata")}
    candidates.add(path)
    if candidates & history != {path}:
        return None
    for name in candidates | {SRC}:
        file = root / name
        if name not in {path, SRC}:
            if file.exists() or file.is_symlink():
                return None
            continue
        require(
            file.is_file() and not file.is_symlink() and file.resolve() == root.resolve() / name
            and file.read_bytes() == git(root, "show", f"HEAD:{name}"),
            "Missing, linked or uncommitted repair input",
        )
    latest = git(root, "log", "-1", "--first-parent", "--format=%H", "--", path)
    if latest.decode().strip() != proof["operation_revision"]:
        return None
    if digest((root / path).read_bytes()) != proof["operation_sha256"]:
        return None
    if digest(_index((root / SRC).read_bytes()).get(sid)) != proof["registered_sha256"]:
        return None
    return proof


def project(root, sources):
    # The protected admission replay takes precedence over migration evidence.
    result = admissions.project(root, sources)
    path = root / QUEUE
    if not path.is_file():
        return result
    require(not path.is_symlink() and path.resolve() == root.resolve() / QUEUE,
            "Linked acquisition queue")
    data = path.read_bytes()
    require(data == git(root, "show", f"HEAD:{QUEUE}"), "Uncommitted acquisition queue")
    current = _index(data)
    history = set(git(root, "log", "--format=", "--name-only", "HEAD", "--",
                      "operations/source-*.json", "operations/legacy-identity-*.json",
                      "operations/registered-metadata-*.json", EDITION_PATH).decode().splitlines())
    for source in sources:
        sid = source["source_id"]
        if result[sid]["basis"] != "unverified" or f"operations/source-{sid}.json" in history:
            continue
        if sid in _replayed_repairs():
            repaired = _current_repair(root, source, current.get(sid), history)
            if repaired:
                result[sid] = repaired
            continue
        basis = _migrated(source)
        if basis and digest(current.get(sid)) == basis["queue_sha256"]:
            result[sid] = basis
    return result


def verified(source, packet):
    if "source_identity" not in packet:
        # Historical packets predate explicit provenance. Only literal True counts.
        return admissions.verified(source, None)
    identities = packet["source_identity"]
    require(isinstance(identities, dict), "Invalid source identity map")
    basis = identities.get(source["source_id"])
    require(isinstance(basis, dict), "Missing source identity basis")
    if basis.get("basis") == "verified_repair":
        return basis == _repair_basis(source)
    if basis.get("basis") == "verified_migration":
        return basis == _migrated(source)
    return admissions.verified(source, basis)
