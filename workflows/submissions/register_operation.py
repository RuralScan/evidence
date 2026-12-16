"""Prepare a protected data PR for an executed workflow step. Default is preview."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import registration as reg
import local_engine
from registers import (
    ROOT,
    LIVE,
    SRC,
    git,
    snapshot,
    require,
    content_digest,
    intake,
    blob,
)


def read(path):
    return json.loads(path.read_bytes())


def operation(args, dest):
    if args.kind == "wocat-transcripts":
        from wocat_transcripts import build

        return build(dest, args.corpus, args.library_root)
    if args.kind == "registered-editions":
        from registered_editions import build

        return build(dest, args.corpus, args.library_root, args.corroboration)
    if args.kind == "discovery":
        plan = read(args.plan)
        reg.capture_names(plan)
        loaded = reg.screen.load_run(args.plan)
        decisions = read(args.decisions)
        reg.screen.screen(*loaded, decisions)

        # The private worksheet binds the entire provider capture, including abstracts.
        # Reproduce the screening from public bibliographic fields and retain both pins.
        def select(row, keys):
            return {k: row[k] for k in keys if k in row}

        plan = select(
            plan,
            (
                "nbs_id",
                "family",
                "table",
                "process",
                "run_id",
                "date",
                "purpose",
                "searched_by",
                "screened_by",
                "limits",
                "stop_reason",
                "omissions",
                "captures",
                "inclusion_criteria",
            ),
        )
        captures = []
        for capture in loaded[1]:
            public = select(capture, ("channel", "process", "date", "limits", "query"))
            public["records"] = [
                select(
                    row,
                    (
                        "record_id",
                        "title",
                        "citation",
                        "url",
                        "oa_status",
                        *reg.screen.BIB_FIELDS,
                    ),
                )
                for row in capture["records"]
            ]
            captures.append(public)
        dispositions = (
            "record_id",
            "title",
            "disposition",
            "reason",
            "duplicate_of",
            "reuse_source_id",
            "families",
            "hazards",
            "t6_targets",
            "lineage",
            "referral",
            "parent_source_id",
            "credibility",
            "proposed_benchmark_tier",
            "tier_rationale",
        )
        return dict(
            kind="discovery",
            plan=plan,
            captures=captures,
            original_sha256=decisions["input_sha256"],
            decisions={
                "input_sha256": reg.screen.fingerprint([plan, captures]),
                "records": [select(row, dispositions) for row in decisions["records"]],
            },
            ruleset=reg.screen.RULESET,
            stamp=args.stamp,
        )
    if args.kind == "verification":
        return dict(
            kind=args.kind,
            nbs_id=args.practice,
            table=args.table,
            family=args.family,
            process=args.process,
            date=args.date,
            by=args.operator,
            status=args.status,
            run_id=args.run_id,
            receipts=[
                {
                    "number": n,
                    "body": intake.gh(f"repos/{intake.INBOX}/issues/{n}")["body"],
                }
                for n in sorted(set(args.receipts))
            ],
        )
    plan = reg.acquisition.read_plan(args.plan)
    candidate = reg.acquisition.selected(args.candidates, plan["candidate_id"])
    receipt = reg.acquisition.check(
        args.bundle, plan, candidate, dest / "registers" / SRC
    )
    require(
        receipt["status"] == "acquired",
        "Resolve the acquisition hold before registration",
    )
    if plan["kind"] == "pdf" or args.library_path:
        require(
            args.library_root and args.library_path,
            "Select the synchronized team library and shared path",
        )
        path = Path(args.library_path)
        require(
            "library" in path.parts
            and not path.is_absolute()
            and ".." not in path.parts,
            "Invalid library path",
        )
        shared = args.library_root.joinpath(
            *path.parts[path.parts.index("library") + 1 :]
        ).resolve()
        require(
            shared.is_relative_to(args.library_root.resolve())
            and content_digest(shared.read_bytes()) == receipt["artifact"]["sha256"],
            "Shared library edition differs from acquired copy",
        )
    # Publish bibliographic identity and artifact fingerprints only. Network attempt
    # logs and the acquired files stay in the operator's bundle.
    public = {
        k: receipt[k]
        for k in (
            "format_version",
            "status",
            "candidate_id",
            "candidate_sha256",
            "source_id",
            "kind",
            "plan_sha256",
            "checked_at",
            "canonical_source",
            "metadata",
            "artifact",
            "document",
        )
    }
    return dict(
        kind="source",
        plan=plan,
        candidate=candidate,
        receipt=public,
        assessment=read(args.assessment),
        library_path=args.library_path,
    )


def install(dest, base, op, engine):
    path = dest / reg.RECORDS / (reg.stem(op) + ".json")
    if path.exists():
        require(
            read(path)["operation"] == op, "Same run or source ID has different inputs"
        )
        return False
    if not reg.apply(dest, op, engine, dest):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(reg.screen.encode(dict(base=base, operation=op)), encoding="utf-8")
    return True


def operations(args, dest):
    """Load a batch without changing the checkout or publishing partial results."""
    if args.kind == "registered-metadata":
        from registered_metadata import build

        return [build(dest, sid, args.corpus) for sid in args.source_ids]
    if args.kind == "legacy-identity":
        from legacy_identity import build
        return [build(dest, sid, args.corpus) for sid in args.source_ids]
    if args.kind == "queue":
        from queue_corrections import build

        requests = read(args.corrections)
        requests = requests if isinstance(requests, list) else [requests]
        require(requests, "Empty queue correction batch")
        ids = [r["source_id"] for r in requests]
        require(len(set(ids)) == len(ids), "Duplicate source in queue corrections")
        result = []
        for request in requests:
            try:
                result.append(build(dest, request))
            except (ValueError, OSError, KeyError, TypeError) as exc:
                raise ValueError(f"Queue {request['source_id']}: {exc}") from exc
        return result
    if args.kind != "source-batch":
        return [operation(args, dest)]
    entries = read(args.manifest)
    require(
        isinstance(entries, list) and entries, "Expected a nonempty source manifest"
    )
    result = []
    for n, entry in enumerate(entries, 1):
        label = f"manifest entry {n}"
        try:
            require(
                isinstance(entry, dict)
                and set(entry)
                <= {
                    "candidates",
                    "plan",
                    "bundle",
                    "assessment",
                    "library_root",
                    "library_path",
                },
                "Unknown source manifest field",
            )
            values = dict(kind="source", library_root=None, library_path="") | entry
            for key in ("candidates", "plan", "bundle", "assessment", "library_root"):
                if key == "library_root" and not values[key]:
                    continue
                require(
                    isinstance(values[key], str) and values[key],
                    f"Missing manifest path: {key}",
                )
                values[key] = (args.manifest.parent / values[key]).resolve()
            label = read(values["plan"])["candidate_id"]
            result.append(operation(argparse.Namespace(**values), dest))
        except (ValueError, OSError, KeyError, TypeError) as exc:
            raise ValueError(f"Source {label}: {exc}") from exc
    require(
        len({reg.stem(op) for op in result}) == len(result),
        "Duplicate source in manifest",
    )
    return result


def install_many(dest, base, ops, engine):
    """Validate the whole batch on disposable copies before replacing any output."""
    require(
        ops and len({reg.stem(op) for op in ops}) == len(ops),
        "Empty or duplicate operation batch",
    )
    with TemporaryDirectory() as folder:
        stage = Path(folder)
        for name in ("registers", reg.RECORDS, reg.REPORTS):
            if (dest / name).exists():
                shutil.copytree(dest / name, stage / name)
        added = []
        # Match CI's operation-file order, including SRC append order.
        for op in sorted(ops, key=reg.stem):
            try:
                if install(stage, base, op, engine):
                    added.append(op)
            except (ValueError, OSError, KeyError, TypeError) as exc:
                raise ValueError(f"{reg.stem(op)}: {exc}") from exc
        for name in reg.TRACKED:
            path = stage / "registers" / name
            if path.exists():
                shutil.copyfile(path, dest / "registers" / name)
        for name in (reg.RECORDS, reg.REPORTS):
            if (stage / name).exists():
                shutil.copytree(stage / name, dest / name, dirs_exist_ok=True)
        return added


def prepare(args):
    remote = (
        git("remote", "get-url", "origin", cwd=ROOT)
        .decode()
        .strip()
        .lower()
        .removesuffix(".git")
    )
    require(
        remote
        in {
            "https://github.com/ruralscan/evidence",
            "git@github.com:ruralscan/evidence",
        },
        "Expected RuralScan/evidence checkout",
    )
    git("fetch", "--quiet", "origin", "main", cwd=ROOT)
    base = git("rev-parse", "origin/main", cwd=ROOT).decode().strip()
    require(
        args.base == base,
        "Stale register base. Inspect changes before preparing a new proposal.",
    )
    with TemporaryDirectory() as folder:
        tmp = Path(folder).resolve()
        dest, engine = tmp / "evidence", tmp / "engine"
        snapshot(dest, "", base, ["/*"], ROOT)
        local_engine.materialize(engine, dest / "engine")
        sys.path.insert(0, str(engine / "src"))
        from configuration import overlay

        overlay(engine, dest)
        if args.kind in {"row", "priority"}:
            if args.kind == "row":
                from recipe_rows import append, fetch
            else:
                from priorities import append, fetch

            event = fetch(args.receipt)
            op = {"kind": event["entry"]["kind"]}
            name = f"{args.kind}-{args.receipt}"
            added = append(dest, event, base)
        else:
            ops = operations(args, dest)
            op = ops[0]
            name = (
                reg.stem(op)
                if len(ops) == 1
                else args.kind
                + "-"
                + reg.screen.fingerprint(sorted(ops, key=reg.stem))[:24]
            )
            added = (
                install_many(dest, base, ops, engine)
                if args.kind in {"source-batch", "queue", "legacy-identity", "registered-metadata"}
                else install(dest, base, op, engine)
            )
            if args.kind in {"source-batch", "queue", "legacy-identity", "registered-metadata"}:
                details = (
                    "Recorded operations (review each identity and locator):\n\n"
                    + "\n".join("- `" + reg.stem(item) + "`" for item in added)
                )
                if args.kind == "queue":
                    for item in added:
                        request = item["request"]
                        details += (
                            "\n\n" + request["source_id"] + ": " + request["reason"]
                        )
                        details += (
                            "\n\n```json\n"
                            + json.dumps(
                                {
                                    "before": {
                                        k: item["before"][k]
                                        for k in ("url", "citation", "doi")
                                    },
                                    "requested_changes": request["changes"],
                                    "doi_locator": request.get("doi_locator", False),
                                },
                                indent=2,
                            )
                            + "\n```"
                        )
                        if request.get("confirm_title_change"):
                            details += (
                                "\n\n**Title change explicitly proposed. Confirm this is the same screened work before merging.** Identity reference: "
                                + request["identity_reference"]
                            )
        if not added:
            print("Already registered. No change.")
            return
        if (
            args.kind in {"row", "priority", "source-batch", "queue", "legacy-identity", "registered-metadata"}
            or op["kind"] in {"source", "registered_editions"}
        ):
            from queue_view import publish_files

            for path in (dest / "registers").rglob("*"):
                target = engine / path.relative_to(dest / "registers")
                if path.is_file() and target.is_file():
                    shutil.copyfile(path, target)
            candidate = publish_files(engine, dest)
            if args.kind == "registered-editions":
                from registered_editions import check_publication

                check_publication(json.loads(blob(dest, base, LIVE)), read(dest / LIVE))
            if args.kind == "row":
                from recipe_candidate import changes

                before = json.loads(blob(dest, base, LIVE))
                after = read(dest / LIVE)
                diffs = list(changes(before["recipes"], after["recipes"]))
                e = event["entry"]
                if e["kind"] == "rating":
                    require(not diffs, "Rating decision changed compiled rows")
                else:
                    require(
                        not any(
                            w.get("receipt") == args.receipt
                            for w in candidate["stale_wording"].get(e["practice"], [])
                        ),
                        "Wording did not apply against the compiled evidence",
                    )
                    require(
                        all(
                            d["practice"] == e["practice"]
                            and d["record"] == e["record"]
                            and d["table"].split("_")[0] == e["table"]
                            for d in diffs
                        ),
                        "Unrelated compiled rows changed",
                    )
                details = (
                    f"Receipt #{args.receipt} from @{event['actor']}: {e['practice']} / {e['table']} / `{e['record']}`.\n\n"
                    + (
                        f"Rating: **{e['decision']}**. Reason and note are in the linked original receipt. No compiled values change."
                        if e["kind"] == "rating"
                        else "Inspect changed row fields (JSON):\n\n"
                        + json.dumps(diffs, ensure_ascii=False, indent=2)
                    )
                )
                print(details)
            if args.kind == "priority":
                before = json.loads(blob(dest, base, LIVE))
                after = read(dest / LIVE)
                require(
                    all(
                        before[k] == after[k]
                        for k in (
                            "registers",
                            "review_log",
                            "row_reviews",
                            "recipes",
                            "membership",
                            "corrections",
                        )
                    ),
                    "Priority change altered scientific records",
                )
                details = f"Priority receipt #{args.receipt} from @{event['actor']}: {event['entry']['action']}.\n\nRecorded reason: {event['entry']['reason']}\n\nFinding decisions and ratings are unchanged."
                print(details)
        git("add", "-A", cwd=dest)
        print(git("diff", "--cached", "--stat", cwd=dest).decode(), flush=True)
        if not args.open_pr:
            return
        require(
            git("merge-base", "HEAD", base, cwd=ROOT)
            == git("rev-parse", "HEAD", cwd=ROOT)
            and not git("status", "--porcelain", cwd=ROOT),
            "Use the merged writer from a clean checkout",
        )
        intake.check_destination()
        branch = f"registers/{base[:12]}-{name}"
        title = f"Register {name}"
        git("commit", "-qm", title, cwd=dest)
        git(
            "remote",
            "set-url",
            "origin",
            "https://github.com/RuralScan/evidence.git",
            cwd=dest,
        )
        if git("ls-remote", "--heads", "origin", "refs/heads/" + branch, cwd=dest):
            git("fetch", "--quiet", "origin", branch, cwd=dest)
            require(
                git("rev-parse", "FETCH_HEAD^{tree}", cwd=dest)
                == git("rev-parse", "HEAD^{tree}", cwd=dest),
                "An existing proposal differs. Inspect its inputs.",
            )
            existing = intake.gh(
                f"repos/{intake.INBOX}/pulls?state=all&head=RuralScan:{branch}&base=main"
            )
            if existing:
                print(existing[0]["html_url"])
                return
        else:
            git("push", "origin", "HEAD:refs/heads/" + branch, cwd=dest)
        body = tmp / "pr.md"
        body.write_text(
            f"Apply the recorded {op['kind']} operation against RuralScan/evidence revision `{base}`.\n"
            + (
                details[:48000]
                if args.kind in {"row", "priority", "source-batch", "queue", "legacy-identity", "registered-metadata"}
                else ""
            )
        )
        subprocess.run(
            [
                "gh",
                "pr",
                "create",
                "-R",
                intake.INBOX,
                "--head",
                branch,
                "--base",
                "main",
                "--title",
                title,
                "--body-file",
                str(body),
            ],
            cwd=dest,
            check=True,
        )


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base", required=True, help="Full RuralScan revision examined by the operator"
    )
    parser.add_argument("--open-pr", action="store_true")
    sub = parser.add_subparsers(dest="kind", required=True)
    row = sub.add_parser(
        "row", help="Replay an authenticated rating or wording receipt"
    )
    row.add_argument("receipt", type=int)
    priority = sub.add_parser(
        "priority", help="Replay authenticated team priority status with its reason"
    )
    priority.add_argument("receipt", type=int)
    discovery = sub.add_parser("discovery")
    discovery.add_argument("--plan", type=Path, required=True)
    discovery.add_argument("--decisions", type=Path, required=True)
    discovery.add_argument("--stamp", action="store_true")
    source = sub.add_parser("source")
    for field in ("candidates", "plan", "bundle", "assessment"):
        source.add_argument("--" + field, type=Path, required=True)
    source.add_argument("--library-path", default="")
    source.add_argument("--library-root", type=Path)
    batch = sub.add_parser(
        "source-batch", help="Register all verified sources in one manifest atomically"
    )
    batch.add_argument("--manifest", type=Path, required=True)
    transcripts = sub.add_parser(
        "wocat-transcripts", help="Record only the reviewed questionnaire transcript hashes"
    )
    for field in ("corpus", "library-root"):
        transcripts.add_argument("--" + field, required=True, type=Path)
    editions = sub.add_parser(
        "registered-editions", help="Bind the reviewed Kahinda, Cole and Pauw editions"
    )
    for field in ("corpus", "library-root", "corroboration"):
        editions.add_argument("--" + field, required=True, type=Path)
    repair = sub.add_parser(
        "registered-metadata", help="Replay reviewed metadata repairs for existing PDFs"
    )
    repair.add_argument("--corpus", required=True, type=Path)
    repair.add_argument("source_ids", nargs="+")
    legacy = sub.add_parser("legacy-identity", help="Verify and recover missing queue identities for registered PDFs")
    legacy.add_argument("--corpus", required=True, type=Path)
    legacy.add_argument("source_ids", nargs="+")
    queue = sub.add_parser(
        "queue", help="Repair queued metadata through recorded operations"
    )
    queue.add_argument("--corrections", type=Path, required=True)
    verification = sub.add_parser("verification")
    for field in ("practice", "table", "process", "run-id", "date", "operator"):
        verification.add_argument("--" + field, required=True)
    verification.add_argument(
        "--status", choices=("in_progress", "done"), required=True
    )
    verification.add_argument("--family", default="")
    verification.add_argument("--receipts", nargs="+", type=int, required=True)
    prepare(parser.parse_args())


if __name__ == "__main__":
    try:
        cli()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"Registration stopped: {exc}")
