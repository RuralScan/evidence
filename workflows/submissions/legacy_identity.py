"""Recover an acquisition identity for a source already present in SRC."""

import hashlib
import re

import registration as reg
from registers import index, require, write_csv


def apply(root, op):
    sid = reg.screen.identifier(op["source_id"])
    sources = reg.records(root, reg.SRC)
    source = index(sources, "source_id")[sid]
    queue = reg.records(root, reg.QUEUE)
    queue.append(recovered_row(source, sources, queue, op))
    write_csv(root / "registers" / reg.QUEUE, queue)
    return True


def recovered_row(source, sources, queue, op):
    """Check a legacy identity before either register is written."""
    sid = source["source_id"]
    doi = source["doi"].casefold()
    require(
        doi
        and sum(s["doi"].casefold() == doi for s in sources) == 1
        and not any(q["source_id"] == sid or q["doi"].casefold() == doi for q in queue),
        "Existing or ambiguous source identity",
    )
    require(
        op["sha1"] == source["artifact_sha1"]
        and re.fullmatch("[0-9a-f]{40}", op["sha1"])
        and re.fullmatch("[0-9a-f]{64}", op["sha256"]),
        "Registered edition mismatch",
    )
    candidate = {"doi": doi, "citation": source["citation"], "title": op["title"]}
    title = reg.screen.title_key(op["title"])
    require(
        title and f" {title} " in f" {reg.screen.title_key(source['citation'])} ",
        "Document title differs from registered citation",
    )
    meta = op["metadata"]
    require(
        reg.acquisition.replay_metadata(candidate, meta) == meta
        and meta["status"] == "doi_verified"
        and reg.screen.title_key(meta["crossref"]["record"]["title"][0]) == title,
        "Crossref facts must verify the registered DOI and title",
    )
    doc = op["document"]
    require(
        doc["verified"] is True
        and type(doc["pages"]) is int
        and doc["pages"] > 0
        and doc["needs_ocr"] is False
        and doc["reason"] == "Opening PDF title matches.",
        "Opening PDF title was not verified",
    )
    row = dict.fromkeys(queue[0], "")
    row.update(
        source_id=sid,
        nbs_id=source["nbs_ids"],
        citation=source["citation"],
        doi=source["doi"],
        url=source["url"],
        access_status=source["access_status"],
        target_library_path=source["library_path"],
        status="acquired",
        doi_verified="true",
        title_verified="true",
        note="Existing SRC edition verified against Crossref and opening PDF title.",
    )
    return row


def build(root, sid, corpus):
    source = index(reg.records(root, reg.SRC), "source_id")[reg.screen.identifier(sid)]
    data = (corpus / (sid + ".pdf")).read_bytes()
    # Older title-first citations end with (year). Venue. Bind that title to the
    # actual DOI record as strictly as a conventional author-first citation.
    meta = reg.acquisition.verify_metadata(source)
    if meta["status"] != "doi_verified":
        title = re.split(r" \(\d{4}\)\. ", source["citation"], maxsplit=1)[0]
        meta = reg.acquisition.verify_metadata({**source, "title": title})
    require(meta["status"] == "doi_verified", f"Crossref identity unresolved: {sid}")
    title = meta["title"]
    document = reg.acquisition.verify_document(data, "pdf", title)
    return dict(
        kind="legacy_identity",
        source_id=sid,
        title=title,
        metadata=meta,
        document=document,
        sha1=hashlib.sha1(data).hexdigest(),
        sha256=hashlib.sha256(data).hexdigest(),
    )
