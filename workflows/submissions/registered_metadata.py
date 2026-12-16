"""Bounded, replayable metadata repairs for reviewed registered PDF editions."""

import hashlib
import json
from pathlib import Path

import legacy_identity
import registration as reg
from registers import blob, index, require, write_csv

PLAN = "workflows/submissions/registered_metadata.json"


def verify_plan(repo, base):
    """A data PR must use the plan already reviewed on its target branch."""
    require(
        blob(repo, base, PLAN) == (repo / PLAN).read_bytes(),
        "Registered metadata plan changed in the data proposal",
    )


def digest(row):
    if row is None:
        return None
    data = json.dumps(row, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(data).hexdigest()


def reviewed(sid):
    plan = json.loads(Path(__file__).with_suffix(".json").read_bytes())
    require(sid in plan, "No reviewed registered metadata repair")
    return plan[sid]


def build(root, sid, corpus):
    spec = reviewed(sid)
    source = index(reg.records(root, reg.SRC), "source_id")[sid]
    data = (corpus / (sid + ".pdf")).read_bytes()
    require(
        hashlib.sha256(data).hexdigest() == spec["pdf_sha256"]
        and hashlib.sha1(data).hexdigest() == source["artifact_sha1"],
        "Wrong PDF edition",
    )
    document = reg.acquisition.verify_document(data, "pdf", spec["crossref"]["title"][0])
    return dict(kind="registered_metadata", source_id=sid, plan=spec, document=document)


def apply(root, op):
    sid = op["source_id"]
    spec = reviewed(sid)
    document = dict(
        verified=True, pages=spec["pages"], needs_ocr=False, reason="Opening PDF title matches."
    )
    expected = dict(kind="registered_metadata", source_id=sid, plan=spec, document=document)
    require(digest(op) == digest(expected), "Unreviewed repair or unverified PDF")

    sources = reg.records(root, reg.SRC)
    queue = reg.records(root, reg.QUEUE)
    source = index(sources, "source_id")[sid]
    queued = index(queue, "source_id").get(sid)
    require(
        digest(source) == spec["source_sha256"] and digest(queued) == spec["queue_sha256"],
        "Registered source or queue has changed",
    )
    changes = spec["source_changes"]
    require(set(changes) <= {"citation", "url"}, "Unsupported source metadata field")
    source.update(changes)
    doi = source["doi"].casefold()
    require(
        doi and sum(s["doi"].casefold() == doi for s in sources) == 1
        and not any(q["source_id"] != sid and q["doi"].casefold() == doi for q in queue),
        "Ambiguous DOI",
    )
    facts = dict(outcome="ok", record=spec["crossref"])
    meta = reg.acquisition.replay_metadata(source, {"crossref": facts})
    require(
        meta["status"] == "doi_verified"
        and meta["crossref"] == facts
        and reg.screen.title_key(meta["title"]) == reg.screen.title_key(
            reg.acquisition.citation_title(source["citation"])
        ),
        "Crossref identity differs",
    )

    if queued is None:
        evidence = dict(
            title=meta["title"], metadata=meta, sha1=source["artifact_sha1"],
            sha256=spec["pdf_sha256"], document=document,
        )
        queued = legacy_identity.recovered_row(source, sources, queue, evidence)
        queue.append(queued)
    else:
        require(
            queued["doi"].casefold() == doi and not queued["duplicate_of"]
            and queued["url"] == source["url"]
            and queued["target_library_path"] == source["library_path"],
            "Registered locator or edition differs from queue",
        )
        if "url" in changes:
            require(source["url"] == "https://doi.org/" + doi, "Wrong DOI locator")
        else:
            # Keep the historical failure in the queue note and the base record.
            queued.update(citation=source["citation"], doi_verified="true")

    require(
        spec["expected"] == {"source": digest(source), "queue": digest(queued)},
        "Unreviewed repair result",
    )
    if changes:
        write_csv(root / "registers" / reg.SRC, sources)
    if spec["queue_sha256"] != digest(queued):
        write_csv(root / "registers" / reg.QUEUE, queue)
    return True
