"""Bind three existing PDF editions without replacing their files or reviewing claims."""

import hashlib
import json
from pathlib import Path

import pymupdf

import registration as reg
from registered_metadata import digest
from registers import blob, index, require, write_csv


PLAN = "workflows/submissions/registered_editions.json"
KAHINDA = "kahinda_2007_rwh_water_productivity"
COLE = "managing_buffer_strips_es_review_2020"
PAUW = "pauw_2008_cited"


def reviewed():
    plan = json.loads(Path(__file__).with_suffix(".json").read_bytes())
    require(set(plan) == {KAHINDA, COLE, PAUW}, "Unexpected edition batch")
    return plan


def verify_plan(repo, base):
    require(blob(repo, base, PLAN) == Path(__file__).with_suffix(".json").read_bytes(),
            "Edition plan must already be on the target branch")


def normalized(text):
    return " ".join(text.casefold().split())


def check_title(sid, doc, title, spec):
    """Only these pinned files qualify for their specific opening layouts."""
    require(sid in {KAHINDA, COLE, PAUW} and len(doc) == spec["pages"],
            "Unrecognised edition or page count")
    if sid == KAHINDA:
        printed = spec["printed_title"]
        require(printed == title.replace("agriculture", "agricultire")
                and printed != title
                and len(doc[0].get_text("blocks")) >= 3
                and normalized(doc[0].get_text("blocks")[2][4]).startswith(
                    normalized(printed) + " jean-marc mwenge kahinda"),
                "Symposium heading or author differs")
    elif sid == COLE:
        blocks = doc[0].get_text("blocks")
        require(len(blocks) >= 5 and blocks[3][4].strip() == "Review"
                and normalized(blocks[4][4]) == normalized(title)
                # This PDF uses an underscore for the subtitle separator in metadata.
                and doc.metadata["title"] == title.replace(": ", "_ ")
                and doc.metadata["subject"].endswith("doi:" + spec["crossref"]["record"]["DOI"]),
                "Journal heading or DOI differs")
    else:
        blocks = doc[1].get_text("blocks")
        require(len(blocks) >= 2, "Missing report heading")
        heading = blocks[0][4].strip() + ": " + blocks[1][4].strip()
        require(sid == PAUW and normalized(heading) == normalized(title)
                and "R-08/08" in doc[1].get_text(), "Report title or number differs")


def compare_pages(team, other, first):
    require(len(team) == len(other) and 1 <= first <= len(team), "Edition length differs")
    for i in range(first - 1, len(team)):
        a, b = team[i], other[i]
        require(a.rect == b.rect and a.get_text() == b.get_text()
                and a.get_pixmap(dpi=90).samples == b.get_pixmap(dpi=90).samples,
                f"Edition content differs on page {i + 1}")


def build(root, corpus, library, corroboration):
    sources = index(reg.records(root, reg.SRC), "source_id")
    plan = reviewed()
    for sid, spec in plan.items():
        source = sources[sid]
        require(digest(source) == spec["source_sha256"], "Registered source changed")
        shared = (library / source["library_path"]).resolve()
        data = (corpus / (sid + ".pdf")).read_bytes()
        require(shared.is_relative_to(library.resolve())
                and hashlib.sha256(data).hexdigest() == spec["pdf_sha256"]
                and hashlib.sha1(data).hexdigest() == spec["pdf_sha1"]
                and shared.read_bytes() == data, "Wrong team PDF edition")
        proof = spec["corroboration"]
        other = (corroboration / (sid + ".pdf")).read_bytes()
        require(hashlib.sha256(other).hexdigest() == proof["sha256"],
                "Wrong corroborating edition")
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            check_title(sid, doc, reg.acquisition.citation_title(source["citation"]), spec)
            if sid == KAHINDA:
                require(data == other, "Symposium edition differs")
            else:
                with pymupdf.open(stream=other, filetype="pdf") as second:
                    compare_pages(doc, second, proof["first_page"])
    return dict(kind="registered_editions", plan=plan)


def apply(root, op):
    """Offline replay. Check the entire batch before writing either table."""
    plan = reviewed()
    require(digest(op) == digest(dict(kind="registered_editions", plan=plan)),
            "Edition operation differs from reviewed plan")
    sources, queue = (reg.records(root, name) for name in (reg.SRC, reg.QUEUE))
    src, acq = (index(rows, "source_id") for rows in (sources, queue))
    for sid, spec in plan.items():
        s, q = src[sid], acq[sid]
        require(digest(s) == spec["source_sha256"] and digest(q) == spec["queue_sha256"],
                "Registered source or queue changed")
        require(not s["url"] and not q["duplicate_of"] and q["status"] == "extracted"
                and s["library_path"] and s["library_path"] == q["target_library_path"]
                and s["citation"] == q["citation"] and s["doi"] == q["doi"],
                "Source and acquisition identity differ")
        if sid == COLE:
            meta = reg.acquisition.replay_metadata(s, spec)
            require(not s["artifact_sha1"] and q["url"] == spec["url"]
                    and q["doi_verified"] == "true" and meta["status"] == "doi_verified"
                    and meta["crossref"] == spec["crossref"]
                    and meta["title"] == reg.acquisition.citation_title(s["citation"]),
                    "Journal DOI or edition differs")
            s["artifact_sha1"] = spec["pdf_sha1"]
        else:
            require(not s["doi"] and not q["url"] and q["title_verified"] == "true"
                    and s["artifact_sha1"] == spec["pdf_sha1"], "Title-only edition differs")
            q["url"] = spec["url"]
        s["url"] = spec["url"]
        require(spec["expected"] == {"source": digest(s), "queue": digest(q)},
                "Unexpected edition result")
    write_csv(root / "registers" / reg.SRC, sources)
    write_csv(root / "registers" / reg.QUEUE, queue)
    return True


def check_publication(before, after):
    """Only source metadata, derived warnings and basis hashes may move."""
    def stable(queue):
        registers = {k: v for k, v in queue["registers"].items() if k != "SRC_source_register"}
        requests = [{k: v for k, v in row.items() if k != "basis_sha256"}
                    for row in queue["priority_requests"]]
        return dict(queue, registers=registers, priority_requests=requests, stale_wording=None)

    require(stable(before) == stable(after), "Edition repair changed review or scientific data")
    for practice, warnings in before.get("stale_wording", {}).items():
        require(all(row in after.get("stale_wording", {}).get(practice, []) for row in warnings),
                "Edition repair removed an existing warning")
