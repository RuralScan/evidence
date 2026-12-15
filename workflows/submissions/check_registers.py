"""Verify applied-PR lineage and rebuild the published queue from destination records."""

import argparse
from collections import defaultdict
from pathlib import Path
import sys
import json
import shutil
from tempfile import TemporaryDirectory

from registers import (
    ROOT,
    FIRST,
    EV,
    SRC,
    LOG,
    JOURNAL,
    LIVE,
    blob,
    index,
    rows,
    json_bytes,
    content_digest,
    git,
    require,
)
import local_engine

MUTABLE = {EV, SRC, LOG}


def check(*, base=None):
    with TemporaryDirectory() as tmp:
        producer = Path(tmp).resolve() / "engine"
        local_engine.materialize(producer)
        sys.path.insert(0, str(producer / "src"))
        try:
            check_snapshot(producer, base)
        finally:
            sys.path.remove(str(producer / "src"))


def separate_engine_change(root, base):
    """Refuse a change that touches both the engine and the registers it builds."""

    def changed(folder):
        return git("diff", "--name-only", base, "--", folder, cwd=root).strip()

    require(
        not (changed("engine") and changed("registers")),
        "Change the engine and the registers in separate pull requests",
    )


def check_snapshot(producer, base):
    from registration import RECORDS, TRACKED, checked_source_base

    import recipe_rows

    import configuration

    configuration.verify_method(ROOT, configuration.local_method())
    import schema_migration

    schema_migration.verify_contract(ROOT)
    has_operations = (ROOT / RECORDS).exists()
    if not base:
        base = git("rev-parse", "HEAD^1", cwd=ROOT).decode().strip()
    from family_hierarchy import verify_adoption

    verify_adoption(ROOT, base)
    manifest = json.loads((ROOT / "registers/manifest.json").read_bytes())
    require(
        (ROOT / "registers/manifest.json").read_bytes()
        == blob(ROOT, FIRST, "registers/manifest.json"),
        "Migration manifest changed",
    )
    applied = json.loads((ROOT / JOURNAL).read_bytes())
    expected = set(manifest["files"]) | {"manifest.json", "applied-receipts.json"}
    actual = {
        p.relative_to(ROOT / "registers").as_posix()
        for p in (ROOT / "registers").rglob("*")
        if p.is_file()
    }
    require(expected == actual, "Unexpected register inventory")
    for name, meta in manifest["files"].items():
        if name not in {
            recipe_rows.LOG,
            configuration.TOOL,
            *configuration.METHOD_REGISTERS,
        } and not (
            (name in MUTABLE and applied) or (name in TRACKED and has_operations)
        ):
            require(
                content_digest((ROOT / "registers" / name).read_bytes())
                == meta["sha256"],
                f"Unexpected change to {name}",
            )
    if base:
        separate_engine_change(ROOT, base)
        configuration.verify_owned(ROOT, producer, base)
        configuration.overlay(producer, ROOT)
        recipe_rows.verify(ROOT, base)
        from priorities import verify as verify_priorities

        verify_priorities(ROOT, base)

        def previous(path):
            return blob(ROOT, base, path)

        had_journal = bool(git("ls-tree", base, "--", JOURNAL, cwd=ROOT))
        prior = json.loads(previous(JOURNAL)) if had_journal else {}
        require(
            all(applied.get(k) == v for k, v in prior.items()),
            "Removed or altered an applied receipt",
        )
        new = {k: v for k, v in applied.items() if k not in prior}
        expected_ev = schema_migration.expected_previous(ROOT, base)
        old_ev = index(rows(expected_ev), "evidence_id")
        schema_migration.check_rows((ROOT / "registers" / EV).read_bytes())
        source_base = checked_source_base(ROOT, base, producer)
        old_src = index(rows(source_base), "source_id")
        ev = index(rows((ROOT / "registers" / EV).read_bytes()), "evidence_id")
        src = index(rows((ROOT / "registers" / SRC).read_bytes()), "source_id")
        require(
            old_ev.keys() <= ev.keys() and old_src.keys() == src.keys(),
            "Removed finding or changed source inventory",
        )
        prior_log = previous("registers/" + LOG)
        current_log = (ROOT / "registers" / LOG).read_bytes()
        require(
            current_log.startswith(prior_log), "Rewrote historical finding decisions"
        )
        ids = set()
        source_ids = set()
        if new:
            import intake
            from handoff import same_value, scientific_fields
            from registers import scientific_fields_dict, cohort
            from classification import equivalent, proposal, normalize

            cohorts = {}
            from registers import authenticated, participants, checked_votes, reviewer_ballot
            from nbs_ruralscan.schema_tools.review import REASON_CODES

            public = authenticated(intake.submissions())
            from supersession import retirements, journal_record
            selected = {int(k) for k in new}
            selected_ids = set().union(*participants(public, selected, set()).values())
            replacement_related = participants(public, selected, selected_ids)
            retired = retirements(public, replacement_related, prior)
            from restricted_corrections import paired, replay
            prior_events = defaultdict(list)
            for event in rows(prior_log):
                prior_events[event["evidence_id"]].append(event)
            pairs = paired(public, selected, replacement_related, prior_events, old_ev)
            target_ids = set()
            for k, record in new.items():
                n = int(k)
                item = public.get(n)
                require(
                    item
                    and record["base"] == base
                    and record["digest"] == item["digest"]
                    and record["actor"] == item["actor"]
                    and record["revision"] == item["entry"]["revision"]
                    and record["kind"] == item["entry"]["kind"],
                    f"Invalid, edited or stale receipt #{n}. Rebuild on latest main.",
                )
                require(record == journal_record(n, item, base, retired),
                        "Receipt journal differs from authenticated replacement history")
                entry = item["entry"]
                pin = entry["revision"]
                if pin not in cohorts:
                    cohorts[pin] = cohort(ROOT, base, pin)
                seen_ev, seen_src = cohorts[pin]
                if entry["kind"] == "extraction":
                    require(
                        "approved-extraction" in item["labels"],
                        f"Unapproved extraction #{n}",
                    )
                    for u in entry["payload"]:
                        eid, sid = u["evidence_id"], u["source_id"]
                        require(
                            eid not in ids
                            and ev[eid]["source_id"] == sid
                            and equivalent(seen_ev.get(eid), old_ev.get(eid))
                            and seen_src.get(sid) == old_src.get(sid),
                            "Stale or overlapping extraction",
                        )
                        proposal(u, old_ev.get(eid))
                        actual_science = normalize(scientific_fields(ev[eid]))
                        proposed = normalize(scientific_fields_dict(u))
                        if eid in old_ev and old_ev[eid] != ev[eid]:
                            # Reopen writes a review attribution; prove the scientific changes separately.
                            actual_science.pop("attribution", None)
                            proposed.pop("attribution", None)
                        require(
                            same_value(actual_science, proposed),
                            "Register differs from approved extraction",
                        )
                        if eid not in old_ev or old_ev[eid] != ev[eid]:
                            require(
                                ev[eid]["reviewer_ok"].lower() in {"", "false"}
                                and (ev[eid]["review_state"] == "" or eid in pairs),
                                "Extraction granted sign-off or changed quarantine",
                            )
                        ids.add(eid)
                        source_ids.add(sid)
                else:
                    checked_votes(entry, item["actor"], seen_ev, REASON_CODES)
                    if n in retired:
                        continue
                    for eid in participants({n: item}, {n}, set())[n]:
                        require(
                            eid in old_ev
                            and equivalent(seen_ev.get(eid), old_ev[eid])
                            and (entry["kind"] != "reopening" or seen_ev[eid] == old_ev[eid])
                            and seen_src.get(old_ev[eid]["source_id"])
                            == old_src[old_ev[eid]["source_id"]],
                            "Stale finding vote",
                        )
                        target_ids.add(eid)
            # All related currently authenticated ballots participate, including later
            # challenges filed between preparing and checking the PR.
            related = participants(public, set(), target_ids)
            require(
                all(str(n) in applied for n in related),
                "New related vote arrived; rebuild consensus",
            )
            verdicts = {}
            collected = defaultdict(lambda: defaultdict(list))
            added_events = rows(current_log)[len(rows(prior_log)) :]
            from reopening import resolve as resolve_reopenings
            inactive, reopened = resolve_reopenings(public, related, target_ids, prior, prior_events, old_ev)
            require((target_ids & ids) == pairs.keys(), "Overlapping finding vote and extraction")
            for n in sorted(related):
                if n in retired:
                    continue
                from registers import ballot_verdict

                entry = public[n]["entry"]
                pin = entry["revision"]
                if pin not in cohorts:
                    cohorts[pin] = cohort(ROOT, base, pin)
                ballots = checked_votes(
                    entry, public[n]["actor"], cohorts[pin][0], REASON_CODES
                )
                for ballot in ballots:
                    eid = ballot["evidence_id"]
                    if eid in target_ids and ballot["decision"].strip() and (n, eid) not in inactive:
                        vote = ballot_verdict(ballot)
                        from registers import check_applied_decision
                        if eid not in reopened and eid not in pairs:
                            check_applied_decision(prior_events[eid], eid, vote["decision"])
                        if entry["kind"] == "replacement":
                            from supersession import check_current
                            check_current(old_ev[eid], vote["decision"])
                        actor = public[n]["actor"]
                        require(
                            ballot.get("reviewer", actor).casefold()
                            == actor.casefold(),
                            "Spoofed CSV voter",
                        )
                        collected[eid][actor].append((n, vote))
                        verdict = vote["decision"]
                        require(
                            verdicts.setdefault(eid, verdict) == verdict,
                            "Opposing votes remain pending",
                        )
                        row = ev[eid]
                        require(
                            (
                                verdict == "drop"
                                or (row["reviewer_ok"].lower() == "true")
                                == (verdict == "ok")
                            )
                            and (row["review_state"] == "dropped")
                            == (verdict == "drop"),
                            "Register disagrees with vote",
                        )
                        protected = set(row) - {
                            "reviewer_ok",
                            "review_state",
                            "attribution",
                        }
                        require(
                            eid in pairs or all(row[f] == old_ev[eid][f] for f in protected),
                            "Vote changed scientific fields",
                        )
            individual = {
                eid: {actor: reviewer_ballot(eid, actor, entries)
                      for actor, entries in reviewers.items()}
                for eid, reviewers in collected.items()
            }
            reopened_decisions = {}
            for eid, ballot in individual.items():
                actors = sorted(ballot)
                expected = {
                    "source_id": ev[eid]["source_id"],
                    "decision": verdicts[eid],
                    "reviewer": ",".join(actors),
                    "reason": ";".join(
                        sorted({v["reason"] for v in ballot.values() if v["reason"]})
                    ),
                    "note": " | ".join(v["note"] for v in ballot.values() if v["note"]),
                }
                additions = [
                    event for event in added_events if event["evidence_id"] == eid
                ]

                def matches(event):
                    return all(event[k] == v for k, v in expected.items())

                if eid in pairs:
                    replay(eid, pairs[eid], old_ev[eid], ev[eid], prior_events[eid], additions, expected["reviewer"])
                    additions = additions[1:]
                if eid in reopened:
                    require(len(additions) == 2 and additions[0]["decision"] == "reopen",
                            "Missing or misplaced reopening event")
                    reopened_decisions[eid] = expected
                    additions = additions[1:]
                if additions:
                    require(
                        len(additions) == 1 and matches(additions[0]),
                        "Missing or misattributed consensus event",
                    )
                else:
                    require(
                        old_ev[eid] == ev[eid]
                        and any(
                            matches(event)
                            for event in rows(prior_log)
                            if event["evidence_id"] == eid
                        ),
                        "Missing finding decision",
                    )
            if reopened:
                from reopening import verify_replay
                verify_replay(reopened, prior_events, old_ev, ev, reopened_decisions, added_events)
            for eid in ids - target_ids:
                events = [
                    event for event in added_events if event["evidence_id"] == eid
                ]
                if eid in old_ev and old_ev[eid] != ev[eid]:
                    owner = next(
                        k
                        for k in new
                        if public[int(k)]["entry"]["kind"] == "extraction"
                        and any(
                            u["evidence_id"] == eid
                            for u in public[int(k)]["entry"]["payload"]
                        )
                    )
                    require(
                        len(events) == 1
                        and events[0]["decision"] == "reopen"
                        and events[0]["reviewer"] == f"RuralScan receipt #{owner}",
                        "Invalid correction history",
                    )
                else:
                    require(not events, "Extraction created a review decision")
            ids.update(target_ids)
        require(
            all(row == old_ev.get(eid) or eid in ids for eid, row in ev.items()),
            "Finding changed without its receipt",
        )
        require(
            all(row == old_src[sid] or sid in source_ids for sid, row in src.items()),
            "Unrelated source changed",
        )
        require(
            all(
                r["evidence_id"] in ids
                for r in rows(current_log)[len(rows(prior_log)) :]
            ),
            "Unrelated review event",
        )
        if not ids:
            require(
                prior_log == current_log
                and all(
                    (source_base if p == SRC else expected_ev if p == EV else previous("registers/" + p))
                    == (ROOT / "registers" / p).read_bytes()
                    for p in MUTABLE
                ),
                "Register bytes changed without receipts",
            )
        for sid in source_ids:
            allowed = {
                "vars_extracted",
                "extraction_status",
                "extraction_date",
                "extraction_run_id",
                "extractor",
            }
            require(
                all(
                    src[sid][k] == old_src[sid][k]
                    for k in old_src[sid].keys() - allowed
                ),
                "Extraction changed source identity or locator",
            )
    for name in manifest["files"]:
        if (producer / name).is_file():
            shutil.copyfile(ROOT / "registers" / name, producer / name)
    from synthesis.acceptance import verify as verify_scientific_decisions

    from synthesis.contract_pin import verify as verify_synthesis_contract

    verify_synthesis_contract(ROOT)
    verify_scientific_decisions(ROOT, base)
    from t4_synthesis.acceptance import verify as verify_t4_acceptance
    from t4_synthesis.contract_pin import verify as verify_t4_contract

    verify_t4_contract(ROOT)
    verify_t4_acceptance(ROOT, base)
    from queue_view import compile_candidate

    queue, candidate = compile_candidate(producer, ROOT)
    if base and expected_ev != previous("registers/" + EV):
        prior_candidate = json.loads(previous(recipe_rows.CANDIDATE))
        require(candidate["tables"] == prior_candidate["tables"], "Schema migration changed analytical tables; separate scientific review required")
    require(
        (ROOT / recipe_rows.CANDIDATE).read_bytes()
        == (json.dumps(candidate, sort_keys=True, indent=2) + "\n").encode(),
        "Recipe candidate hashes or stale wording differ",
    )
    require(
        (ROOT / LIVE).read_bytes() == json_bytes(queue),
        "Published review queue differs from current registers",
    )
    print(
        "Verified register provenance and accepted scientific outputs; historical rows retained without re-synthesis."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base")
    args = parser.parse_args()
    check(base=args.base)
