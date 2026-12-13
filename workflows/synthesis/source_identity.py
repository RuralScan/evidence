"""Bind effect evidence to admitted sources or exact verified migration records."""

import csv
from functools import cache
import io
import re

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
                      "operations/source-*.json").decode().splitlines())
    for source in sources:
        sid = source["source_id"]
        if result[sid]["basis"] != "unverified" or f"operations/source-{sid}.json" in history:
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
    if basis.get("basis") == "verified_migration":
        return basis == _migrated(source)
    return admissions.verified(source, basis)
