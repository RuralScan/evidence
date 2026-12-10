"""Explicit, whole-receipt replacement of one author's still-pending finding votes.

No timestamp precedence, applied-vote reversal, extraction replacement or chaining.
Both original receipts remain immutable and are recorded together by the writer.
"""

import re
from git_snapshot import require


def payload(value):
    require(isinstance(value, dict) and set(value) == {"supersedes", "digest", "reason", "votes"},
            "Replacement needs supersedes, digest, reason and votes")
    require(type(value["supersedes"]) is int and value["supersedes"] > 0,
            "Replacement needs a positive original receipt number")
    require(isinstance(value["digest"], str) and re.fullmatch(r"[0-9a-f]{64}", value["digest"]),
            "Replacement needs the original receipt body SHA-256")
    require(isinstance(value["reason"], str) and value["reason"].strip(),
            "Explain why the pending receipt is superseded")
    require(isinstance(value["votes"], str) and value["votes"].strip(),
            "Replacement needs the complete new vote CSV")
    return value


def vote_entry(entry):
    if entry["kind"] == "reopening":
        from reopening import payload as reopening_payload
        return {**entry, "kind": "csv", "payload": reopening_payload(entry["payload"])["votes"]}
    if entry["kind"] != "replacement":
        return entry
    value = payload(entry["payload"])
    return {**entry, "kind": "csv", "payload": value["votes"]}


def raw_votes(entry):
    import intake
    entry = vote_entry(entry)
    if entry["kind"] == "vote":
        return [entry["payload"]]
    if entry["kind"] == "csv" and isinstance(entry["payload"], str):
        return list(intake.csv_reader(entry["payload"]))
    return []


def scope(entry):
    """Whole receipt, with one actual vote per finding; no silent partial retirement."""
    import intake
    rows = raw_votes(entry)
    require(rows, "Original and replacement must contain finding votes")
    result = {}
    for row in rows:
        require(isinstance(row, dict) and row.get("evidence_id")
                and isinstance(row.get("decision"), str)
                and row["decision"].strip().lower() in intake.VERDICT,
                "Replacement cannot retire annotations or empty votes")
        eid = row["evidence_id"]
        require(eid not in result, "Replacement scope contains duplicate findings")
        result[eid] = row.get("lane") if entry["lane"] == intake.MIXED else entry["lane"]
    return result


def retirements(receipts, related, prior):
    """Validate authenticated relations, including prior committed retirements."""
    retired = {}
    for number in sorted(related):
        item = receipts[number]
        if item["entry"]["kind"] != "replacement":
            continue
        value = payload(item["entry"]["payload"])
        old = value["supersedes"]
        require(old != number and old in receipts and old in related,
                "Missing authenticated original receipt in replacement batch")
        original = receipts[old]
        require(original["entry"]["kind"] in {"vote", "csv"},
                "Only pending finding votes can be replaced; no chains or extractions")
        require(item["actor"].casefold() == original["actor"].casefold(),
                "Cannot replace another reviewer's receipt")
        require(value["digest"] == original["digest"], "Original receipt digest changed")
        require(item["entry"]["test"] == original["entry"]["test"]
                and scope(item["entry"]) == scope(original["entry"]),
                "Replacement must cover exactly the original findings and lanes")
        require(old not in retired, "Competing replacements remain pending")
        previous = prior.get(str(old))
        successor = prior.get(str(number))
        if previous or successor:
            require(previous and successor
                    and previous.get("superseded_by") == number
                    and successor.get("supersedes") == old
                    and previous.get("digest") == original["digest"]
                    and successor.get("digest") == item["digest"],
                    "Already applied votes need a separate reconciliation/reopening route")
        retired[old] = number
    return retired


def journal_record(number, item, base, retired):
    record = {key: item[key] for key in ("actor", "digest")}
    record.update(base=base, revision=item["entry"]["revision"], kind=item["entry"]["kind"])
    if number in retired:
        record["superseded_by"] = retired[number]
    if item["entry"]["kind"] == "replacement":
        record["supersedes"] = payload(item["entry"]["payload"])["supersedes"]
    if item["entry"]["kind"] == "reopening":
        value = item["entry"]["payload"]
        record.update(reopens=value["original"], findings=sorted(value["events"]))
    return record


def check_current(row, decision):
    require(row and row.get("review_state") != "dropped"
            and (str(row.get("reviewer_ok")).lower() != "true" or decision == "ok"),
            "Applied findings need a separate reconciliation/reopening route")
