"""Exercise pending replacement through the real writer and independent CI replay."""

import csv
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import registers as reg


@unittest.skipUnless(os.environ.get("CIAT_TEST_REPO"), "Set CIAT_TEST_REPO for protected replay")
class ReplacementReplayTests(unittest.TestCase):
    def test_whole_receipt_replay_forgery_and_late_opposition(self):
        import intake
        import configuration
        import check_registers
        from queue_view import publish_files

        ciat = Path(os.environ["CIAT_TEST_REPO"]).resolve()
        base = reg.git("rev-parse", "HEAD", cwd=reg.ROOT).decode().strip()
        with TemporaryDirectory() as tmp:
            dest, engine = Path(tmp).resolve() / "repo", Path(tmp).resolve() / "engine"
            reg.snapshot(dest, "", base, ["/*"], reg.ROOT)
            reg.snapshot(engine, "", reg.SEED,
                         ["/src/", "/schema/", "/pipeline/", "/docs/review/*.json", "!/docs/review/*/"], ciat)
            # Other integration fixtures load this package from temporary checkouts.
            # Resolve every lazy submodule from this test's live pinned engine.
            def unload():
                return {name: sys.modules.pop(name) for name in list(sys.modules)
                        if name == "nbs_ruralscan" or name.startswith("nbs_ruralscan.")}

            previous_modules = unload()
            self.addCleanup(sys.modules.update, previous_modules)
            self.addCleanup(unload)
            sys.path.insert(0, str(engine / "src"))
            self.addCleanup(sys.path.remove, str(engine / "src"))
            for p in (dest / "registers").rglob("*"):
                target = engine / p.relative_to(dest / "registers")
                if p.is_file() and target.is_file():
                    shutil.copyfile(p, target)
            configuration.overlay(engine, dest)
            prior_log = (engine / reg.LOG).read_bytes()
            latest = {e["evidence_id"]: e["decision"] for e in reg.rows(prior_log)}
            ids = [r["evidence_id"] for r in reg.rows((engine / reg.EV).read_bytes())
                   if r["use_role"] == "structural_suitability" and not r["review_state"]
                   and r["reviewer_ok"] != "true"
                   and latest.get(r["evidence_id"]) not in {"ok", "drop", "reclassify"}][:2]
            self.assertEqual(len(ids), 2)
            journal = json.loads((dest / reg.JOURNAL).read_bytes())
            old = max(map(int, journal)) + 10000
            new = old + 1

            def entry(kind, payload):
                body = intake.encode(kind, "T4", base, payload)
                return dict(actor="fixture_reader", digest=hashlib.sha256(body.encode()).hexdigest(),
                            labels={"confirmed-reviewer"}, entry=intake.decode({"body": body}))

            stream = io.StringIO(newline="")
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["evidence_id", "reviewer", "decision", "note"])
            for eid in ids:
                writer.writerow([eid, "fixture_reader", "approve", "Original"])
            original = stream.getvalue()
            public = {old: entry("csv", original)}
            public[new] = entry("replacement", dict(supersedes=old, digest=public[old]["digest"],
                reason="Reassessed source scope", votes=original.replace(f"{ids[1]},fixture_reader,approve,Original",
                    f"{ids[1]},fixture_reader,hold,Scope clarification")))
            before = (engine / reg.EV).read_bytes()
            reg.apply_batch(reg.ROOT, ciat, base, engine, public, [old, new], journal, None)
            for p in (reg.EV, reg.SRC, reg.LOG):
                shutil.copyfile(engine / p, dest / "registers" / p)
            (dest / reg.JOURNAL).write_bytes(reg.json_bytes(journal))
            publish_files(engine, dest)
            self.assertTrue((engine / reg.LOG).read_bytes().startswith(prior_log))
            added = reg.rows((engine / reg.LOG).read_bytes())[len(reg.rows(prior_log)):]
            self.assertEqual({r["evidence_id"]: r["decision"] for r in added}, dict(zip(ids, ("ok", "flag"))))
            prior_rows = reg.index(reg.rows(before), "evidence_id")
            for row in reg.rows((engine / reg.EV).read_bytes()):
                for key in set(row) - {"reviewer_ok", "review_state", "attribution"}:
                    self.assertEqual(row[key], prior_rows[row["evidence_id"]][key])
            with patch.object(check_registers, "ROOT", dest), \
                 patch.object(reg, "authenticated", return_value=public), \
                 patch.object(intake, "submissions", return_value=[]):
                check_registers.check_snapshot(engine, ciat, base)
                forged = json.loads(json.dumps(journal))
                del forged[str(old)]["superseded_by"]
                (dest / reg.JOURNAL).write_bytes(reg.json_bytes(forged))
                with self.assertRaisesRegex(ValueError, "replacement history"):
                    check_registers.check_snapshot(engine, ciat, base)
                (dest / reg.JOURNAL).write_bytes(reg.json_bytes(journal))
                late = entry("vote", dict(evidence_id=ids[1], decision="approve"))
                late["actor"] = "independent_reader"
                public[new + 1] = late
                with self.assertRaisesRegex(ValueError, "New related vote"):
                    check_registers.check_snapshot(engine, ciat, base)
