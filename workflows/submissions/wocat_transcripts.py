"""Reproduce a bounded set of questionnaire transcripts without changing any register."""

import hashlib
import json
from pathlib import Path
import re

from registers import EV, SRC, blob, content_digest, index, json_bytes, require, rows


PLAN = "workflows/submissions/wocat_transcripts.json"
RENDERER = "engine/src/nbs_ruralscan/ingest/wocat.py"
QUEUE = "pipeline/acquisition_queue.csv"
KIND = "wocat_transcripts"
STEM = "wocat-transcripts-v1"


def digest(value):
    return content_digest(json_bytes(value))


def reviewed():
    data = json.loads(Path(__file__).with_suffix(".json").read_bytes())
    require(len(data["sources"]) == 9, "Unexpected questionnaire set")
    return data


def verify_plan(repo, base):
    """The operation can only refer to an independently reviewed, unchanged plan."""
    require(blob(repo, base, PLAN) == (repo / PLAN).read_bytes()
            == Path(__file__).with_suffix(".json").read_bytes(),
            "Transcript plan must already be on the target branch")
    require(content_digest(blob(repo, base, RENDERER)) == reviewed()["renderer_sha256"]
            == content_digest((repo / RENDERER).read_bytes()), "Renderer changed")


def operation(plan):
    return dict(kind=KIND, plan_sha256=digest(plan), prior_render_status="unrecovered",
                scope="section_provenance_only")


def linked_rows(root, plan):
    def read(name, key="source_id"):
        return index(rows((root / "registers" / name).read_bytes()), key)

    sources, queue, ev = read(SRC), read(QUEUE), read(EV, "evidence_id")
    result = {}
    for sid, spec in plan["sources"].items():
        require(re.fullmatch(r"wocat_[0-9]+_[0-9]{4}", sid), "Invalid WOCAT source")
        s, q = sources[sid], queue[sid]
        require(digest(s) == spec["source_sha256"] and digest(q) == spec["queue_sha256"],
                "Source or acquisition record changed")
        require(s["library_path"] and s["library_path"] == q["target_library_path"]
                and s["url"] == q["url"] and not q["duplicate_of"]
                and q["status"] == "extracted", "Acquisition identity differs")
        linked = {eid: r for eid, r in ev.items() if r["source_id"] == sid}
        require(all(r["locator_type"] in {"section", "page"} for r in linked.values()),
                "Unexpected questionnaire locator")
        for kind in ("page", "section"):
            subset = {i: r for i, r in linked.items() if r["locator_type"] == kind}
            require(len(subset) == spec[kind + "_count"]
                    and digest(subset) == spec[kind + "_sha256"],
                    f"Linked {kind} records changed")
            if kind == "section":
                require(set(spec["target_ids"]) <= subset.keys(), "Wrong section scope")
                result[sid] = s, subset
    return result


def verify_lines(text, version, sections):
    aliases = {"establishment_cost_breakdown": "establishment_cost_usd_per_ha",
               "maintenance_cost_breakdown": "maintenance_cost_usd_per_ha_yr"}
    groups = {}
    for block in text.split("\n## ")[1:]:
        name, *lines = block.splitlines()
        require(name not in groups, "Duplicate questionnaire section")
        groups[name] = lines
    for row in sections.values():
        parts = row["locator"].split("/")
        require(len(parts) == 2, "Bad questionnaire locator")
        group, field = parts
        values = version if group == "costs" else version.get(group)
        line = row["quote"]
        require(isinstance(values, dict) and field in values
                and line.startswith("- " + aliases.get(field, field) + ":")
                and groups.get(group, []).count(line) == 1,
                "Questionnaire source field or exact transcript line differs")


def build(root, corpus, library):
    """Read private source files in place. No acquisition, publication or sidecar writes."""
    from nbs_ruralscan.ingest import wocat

    plan = reviewed()
    require(content_digest(Path(wocat.__file__).read_bytes()) == plan["renderer_sha256"]
            == content_digest((root / RENDERER).read_bytes()), "Renderer changed")
    for sid, (source, sections) in linked_rows(root, plan).items():
        spec = plan["sources"][sid]
        raw, side, md, pdf = [
            (corpus / (sid + ext)).read_bytes()
            for ext in (".source.json", ".meta.json", ".md", ".pdf")
        ]
        shared = (library / source["library_path"]).resolve()
        require(shared.is_relative_to(library.resolve()) and shared.read_bytes() == pdf
                and content_digest(pdf) == spec["pdf_sha256"], "PDF edition changed")
        require(content_digest(raw) == spec["retained_payload_sha256"]
                and content_digest(side) == spec["prior_sidecar_sha256"]
                and content_digest(md) == spec["replacement_render_sha256"],
                "Questionnaire artifact changed")
        payload, meta = json.loads(raw), json.loads(side)
        version = payload["selected_version"]
        tid = wocat.tech_id(sid)
        require(payload["id"] == tid and meta["source_id"] == sid
                and meta["api_path"] == f"/api/database/technologies/{tid}/"
                and meta["url"] == wocat.PAGE_URL.format(id=tid)
                and meta["source_sha1"] == hashlib.sha1(raw).hexdigest()
                and meta["render_sha1"] == spec["prior_render_sha1"]
                and meta["render_sha1"] != hashlib.sha1(md).hexdigest()
                and version["id"] == payload["active_version"]
                == meta["selected_version_id"] == spec["retained_version"],
                "Questionnaire source, prior digest or version differs")
        rendered = wocat.render(payload, sid)
        require(rendered.encode("utf-8") == md, "Transcript reproduction differs")
        verify_lines(rendered, version, sections)
    return operation(plan)


def apply(root, op):
    """Validate the reviewed plan and public record bindings, then append only the receipt."""
    plan = reviewed()
    require(digest(op) == digest(operation(plan)), "Unreviewed transcript operation")
    linked_rows(root, plan)
    return True
