"""Bind a restrictive review ballot to the exact correction it evaluates."""

from registers import require
from supersession import raw_votes


def paired(receipts, selected, related, history, before):
    from registers import ballot_verdict, content_digest, json_bytes
    from reopening import history_digest

    corrections = {}
    for n in selected:
        item = receipts[n]
        if item["entry"]["kind"] == "extraction":
            for u in item["entry"]["payload"]:
                eid = u["evidence_id"]
                require(eid not in corrections, "Repeated correction for " + eid)
                corrections[eid] = (n, u)
    result = {}
    for n in related:
        ballot = receipts[n]
        for row in raw_votes(ballot["entry"]):
            eid = row.get("evidence_id")
            if eid not in corrections or not row.get("decision", "").strip():
                continue
            owner, unit = corrections[eid]
            correction = receipts[owner]
            verdict = ballot_verdict(row)
            require(
                eid in before
                and history[eid]
                and before[eid]["review_state"] != "dropped"
                and n in selected
                and eid not in result
                and ballot["entry"]["kind"] == "csv"
                and correction["actor"] == ballot["actor"]
                and correction["entry"]["revision"] == ballot["entry"]["revision"]
                and correction["entry"]["lane"] == ballot["entry"]["lane"] == "T4"
                and "approved-extraction" in correction["labels"]
                and unit["source_id"] == before[eid]["source_id"]
                and unit["use_role"]
                == before[eid]["use_role"]
                == "structural_suitability"
                and (
                    verdict["decision"] == "flag"
                    or (verdict["decision"], verdict["reason"])
                    == ("drop", "wrong_table")
                ),
                "Overlapping correction needs an explicit same-reviewer hold or wrong-table ballot",
            )
            marker = (
                "Correction "
                + content_digest(json_bytes(unit))
                + ", prior review "
                + history_digest(history[eid])
            )
            require(
                verdict["note"].endswith(marker),
                "Ballot does not identify the exact correction and review history",
            )
            result[eid] = (owner, unit, verdict)
    return result


def archived_variable(unit, before, disposition):
    """Only a corrected, soft-dropped historical ID may retain a retired variable."""
    return (
        disposition is not None
        and disposition[2]["decision"] == "drop"
        and disposition[2]["reason"] == "wrong_table"
        and before["variable"] == unit["variable"]
        and set(unit["relationship"]) == {"source_profile"}
    )


def replay(eid, pair, before, after, prior, events, reviewer):
    """Reproduce corrected science, both review events and the final review stamp."""
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from datetime import date
    import re
    from nbs_ruralscan.schema_tools import review
    from nbs_ruralscan.schema_tools.migrate_effects import _cell
    from registers import EV, LOG, rows, write_csv

    owner, unit, verdict = pair
    require(
        len(events) == 2
        and events[0]["decision"] == "reopen"
        and events[1]["decision"] == verdict["decision"],
        "Invalid paired correction history",
    )
    corrected = {
        k: before[k] if k in {"review_state", "reviewer_ok"} else _cell(unit.get(k))
        for k in before
    }
    require(
        any(corrected[k] != before[k] for k in corrected if k != "attribution"),
        "Empty scientific correction",
    )
    with TemporaryDirectory() as folder:
        root = Path(folder)
        files = review.ReviewFiles.from_root(root)
        for path in (files.evidence, files.log):
            path.parent.mkdir(parents=True, exist_ok=True)
        write_csv(root / EV, [corrected])
        write_csv(root / LOG, prior)
        review.reopen_units([eid], reviewer=f"RuralScan receipt #{owner}", files=files)
        review.apply_decisions({eid: {**verdict, "reviewer": reviewer}}, files=files)
        generated = rows((root / LOG).read_bytes())[len(prior) :]
        for event in events:
            date.fromisoformat(event["date"])
        require(
            len(generated) == 2
            and all(
                {**actual, "date": saved["date"]} == saved
                for actual, saved in zip(generated, events)
            ),
            "Paired review events differ from replay",
        )
        row = rows((root / EV).read_bytes())[0]
        row["attribution"] = re.sub(
            r"^(\[\w+ )\d{4}-\d{2}-\d{2}( by )",
            lambda match: match[1] + events[1]["date"] + match[2],
            row["attribution"],
            count=1,
        )
        require(row == after, "Paired correction differs from protected replay")
