"""Reopen a named subset of one reviewer's applied ballot, preserving its history."""

import hashlib
import json
import re

from git_snapshot import require


def history_digest(events):
    """Hash ordered review-log rows, including repeated events."""
    return hashlib.sha256(json.dumps(events, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def valid_digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def payload(value):
    require(isinstance(value, dict) and set(value) == {"original", "digest", "reason", "events", "votes"},
            "Reopening needs an original receipt, digest, reason, event hashes and vote CSV")
    require(type(value["original"]) is int and value["original"] > 0 and valid_digest(value["digest"]),
            "Supply the original receipt number and body SHA-256")
    require(isinstance(value["reason"], str) and value["reason"].strip(),
            "Explain the changed review decision")
    require(isinstance(value["events"], dict) and value["events"]
            and all(isinstance(eid, str) and eid and valid_digest(d) for eid, d in value["events"].items()),
            "Pin the current review history for every reopened finding")
    require(isinstance(value["votes"], str) and value["votes"].strip(), "Supply the new vote CSV")
    return value


def resolve(receipts, related, targets, prior, history, current):
    """Return inactive original ballot/finding pairs and new reopen event owners."""
    from registers import ballot_verdict
    from supersession import raw_votes, scope

    inactive = set()
    owners = {}
    for key, record in prior.items():
        if record["kind"] == "reopening" and targets.intersection(record["findings"]):
            require(int(key) in related and record["reopens"] in related,
                    "Missing authenticated receipt for an applied reopening")

    for number in sorted(related):
        item = receipts[number]
        entry = item["entry"]
        if entry["kind"] != "reopening":
            continue
        value = payload(entry["payload"])
        old = value["original"]
        ids = scope(entry)
        require(ids.keys() == value["events"].keys(), "Vote scope differs from pinned histories")
        affected = targets.intersection(ids)
        if not affected:
            continue
        original = receipts.get(old)
        applied = prior.get(str(old))
        require(original and applied and original["entry"]["kind"] in {"csv", "vote"}
                and applied["kind"] == original["entry"]["kind"] and "superseded_by" not in applied,
                "Reopening requires an authenticated, applied original vote")
        require(original["digest"] == applied["digest"] == value["digest"]
                and original["actor"] == applied["actor"] == item["actor"],
                "Original receipt digest or reviewer differs")
        # Original CSV may contain annotations or findings in other lanes.
        old_rows = {}
        for ballot in raw_votes(original["entry"]):
            eid = ballot["evidence_id"]
            if eid in affected and ballot.get("decision", "").strip():
                lane = ballot.get("lane", original["entry"]["lane"])
                require(eid not in old_rows and lane == ids[eid], "Ambiguous original ballot or lane")
                old_rows[eid] = ballot
        require(affected == old_rows.keys(), "Original receipt does not cover reopened findings")
        committed = prior.get(str(number))
        if committed:
            require(committed["digest"] == item["digest"] and committed["reopens"] == old
                    and committed["findings"] == sorted(ids), "Applied reopening differs from its receipt")
        new_votes = {r["evidence_id"]: ballot_verdict(r) for r in raw_votes(entry)}
        for eid in affected:
            require((old, eid) not in inactive, "Competing reopenings for one applied ballot")
            inactive.add((old, eid))
            if committed:
                continue
            events = history.get(eid, [])
            require(events and history_digest(events) == value["events"][eid], "Stale review history: " + eid)
            latest = events[-1]
            before = ballot_verdict(old_rows[eid])
            row = current[eid]
            require(latest["reviewer"] == item["actor"] and latest["source_id"] == row["source_id"]
                    and all(latest[k] == v for k, v in before.items()),
                    "Latest event differs from original reviewer's ballot: " + eid)
            require((before["decision"] == "drop" and row["review_state"] == "dropped")
                    or (before["decision"] == "ok" and row["review_state"] == "" and row["reviewer_ok"] == "true"),
                    "Only an applied approval or drop can be reopened: " + eid)
            require(eid not in owners and new_votes[eid]["decision"] != before["decision"],
                    "Expected one changed decision per reopened finding: " + eid)
            owners[eid] = number
    return inactive, owners


def reopen_findings(producer, owners, history):
    from nbs_ruralscan.schema_tools import review
    from registers import EV, rows, write_csv

    for number in sorted(set(owners.values())):
        ids = [eid for eid, owner in owners.items() if owner == number]
        review.reopen_units(ids, reviewer=f"RuralScan receipt #{number}",
                            files=review.ReviewFiles.from_root(producer))

    # The frozen engine emits an empty verifier stamp when the original ballot
    # had no machine verdict. Strip only that generated prefix before voting.
    empty = {eid: f"[VERIFY-FLAG : {history[eid][-1]['reason']}]"
             for eid in owners if not history[eid][-1]["verdict"]}
    if empty:
        path = producer / EV
        records = rows(path.read_bytes())
        for row in records:
            prefix = empty.get(row["evidence_id"])
            if prefix:
                require(row["attribution"].startswith(prefix), "Unexpected reopening attribution")
                row["attribution"] = row["attribution"][len(prefix):].lstrip()
        write_csv(path, records)


def verify_replay(owners, history, before, after, decisions, additions):
    """Reproduce review stamps and both events from base rows, including bracketed notes."""
    from datetime import date
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from nbs_ruralscan.schema_tools import review
    from registers import EV, LOG, rows, write_csv

    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        files = review.ReviewFiles.from_root(root)
        for path in (files.evidence, files.log):
            path.parent.mkdir(parents=True, exist_ok=True)
        write_csv(root / EV, [before[eid] for eid in owners])
        seed = [event for eid in owners for event in history[eid]]
        write_csv(root / LOG, seed)
        reopen_findings(root, owners, history)
        review.apply_decisions(decisions, files=files)
        replay = rows(files.log.read_bytes())[len(seed):]
        actual = {(e["evidence_id"], e["decision"]): e for e in additions if e["evidence_id"] in owners}
        require(len(actual) == len(replay) == 2 * len(owners), "Incomplete reopening history")
        for event in replay:
            recorded = actual.get((event["evidence_id"], event["decision"]))
            require(recorded and event == {**recorded, "date": event["date"]}, "Reopening history differs from replay")
            date.fromisoformat(recorded["date"])
        for row in rows(files.evidence.read_bytes()):
            eid = row["evidence_id"]
            outcome = decisions[eid]["decision"]
            event = actual[eid, outcome]
            # Only the new leading review stamp depends on the replay day.
            row["attribution"] = re.sub(r"^(\[\w+ )\d{4}-\d{2}-\d{2}( by )",
                                        lambda m: m[1] + event["date"] + m[2], row["attribution"], count=1)
            require(row == after[eid], "Reopened finding differs from protected replay: " + eid)
