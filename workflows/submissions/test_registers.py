"""Run authenticated-receipt fixtures against the real register schema and reducer."""

import hashlib
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import registers as reg


@unittest.skipUnless(
    os.environ.get("CIAT_TEST_REPO"),
    "Set CIAT_TEST_REPO to the pinned producer history",
)
class RegisterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.root = Path(cls.temp.name).resolve()
        cls.engine = cls.root / "engine"
        cls.ciat = Path(os.environ["CIAT_TEST_REPO"]).resolve()
        reg.snapshot(
            cls.engine,
            "",
            reg.SEED,
            ["/src/", "/schema/", "/scripts/", "/pipeline/"],
            cls.ciat,
        )
        sys.path.insert(0, str(cls.engine / "src"))
        cls.ev, cls.src = reg.cohort(reg.ROOT, reg.FIRST, cls.ciat, reg.SEED)
        cls.original_corpus = cls.root / "corpus"
        cls.original_corpus.mkdir()
        log = {r["evidence_id"] for r in reg.rows((cls.engine / reg.LOG).read_bytes())}

        def first(role):
            return next(
                e
                for e, r in cls.ev.items()
                if r["use_role"] == role
                and not r["review_state"]
                and str(r["reviewer_ok"]).lower() in {"false", ""}
                and e not in log
            )

        cls.t4 = first("structural_suitability")
        cls.effect = first("nbs_effect")

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(str(cls.engine / "src"))
        cls.temp.cleanup()

    def setUp(self):
        for path in (reg.EV, reg.LOG, reg.SRC):
            (self.engine / path).write_bytes(reg.blob(self.ciat, reg.SEED, path))
        self.items = {}
        self.journal = {}
        mock = patch.object(reg, "cohort", return_value=(self.ev, self.src))
        mock.start()
        self.addCleanup(mock.stop)

    def receipt(self, n, actor, kind, lane, payload, labels=()):
        self.items[n] = dict(
            actor=actor,
            digest=hashlib.sha256(str(payload).encode()).hexdigest(),
            labels=set(labels),
            entry=dict(
                test=False, revision=reg.SEED, kind=kind, lane=lane, payload=payload
            ),
        )

    def apply(self, *numbers):
        return reg.apply_batch(
            reg.ROOT,
            self.ciat,
            reg.FIRST,
            self.engine,
            self.items,
            numbers,
            self.journal,
            self.original_corpus,
        )

    def test_dashboard_csv_hold_reject_and_retry(self):
        self.receipt(
            1,
            "reader_a",
            "vote",
            "T4",
            dict(evidence_id=self.t4, decision="hold", note="Check rainfall"),
        )
        self.receipt(
            2,
            "reader_b",
            "csv",
            "T3/T6",
            f"evidence_id,reviewer,decision,reason\n{self.effect},reader_b,reject,wrong_practice\n",
        )
        self.assertEqual(self.apply(1, 2), [1, 2])
        latest = reg.index(reg.rows((self.engine / reg.EV).read_bytes()), "evidence_id")
        self.assertEqual(
            (latest[self.t4]["review_state"], latest[self.t4]["reviewer_ok"]),
            ("", "false"),
        )
        self.assertEqual(latest[self.effect]["review_state"], "dropped")
        before = (self.engine / reg.LOG).read_bytes()
        self.assertEqual(self.apply(1, 2), [])
        self.assertEqual((self.engine / reg.LOG).read_bytes(), before)

    def test_reopen_applied_drop_preserves_other_votes_and_retries(self):
        from reopening import history_digest
        reader = "reader_a"
        self.receipt(1, reader, "csv", "T4",
                     f"evidence_id,reviewer,decision,reason\n{self.t4},{reader},reject,wrong_practice\n")
        self.apply(1)
        events = [r for r in reg.rows((self.engine / reg.LOG).read_bytes()) if r["evidence_id"] == self.t4]
        current = reg.index(reg.rows((self.engine / reg.EV).read_bytes()), "evidence_id")
        with patch.object(reg, "cohort", return_value=(current, self.src)):
            value = dict(original=1, digest=self.items[1]["digest"], reason="Reassessed scope",
                         events={self.t4: history_digest(events)},
                         votes=f"evidence_id,reviewer,decision,note\n{self.t4},{reader},hold,Need [site] context\n")
            self.receipt(2, reader, "reopening", "T4", value)
            self.receipt(3, "reader_b", "vote", "T4", dict(evidence_id=self.t4, decision="approve"))
            before = (self.engine / reg.LOG).read_bytes()
            with self.assertRaisesRegex(ValueError, "Opposing votes"):
                self.apply(2, 3)
            self.assertEqual(before, (self.engine / reg.LOG).read_bytes())
            del self.items[3]
            self.apply(2)
            self.assertEqual(self.journal["2"]["findings"], [self.t4])
            log = (self.engine / reg.LOG).read_bytes()
            added = reg.rows(log)[len(reg.rows(before)):]
            self.assertEqual([(e["decision"], e["reviewer"]) for e in added],
                             [("reopen", "RuralScan receipt #2"), ("flag", reader)])
            from reopening import verify_replay
            after = reg.index(reg.rows((self.engine / reg.EV).read_bytes()), "evidence_id")
            decisions = {self.t4: added[-1]}
            args = ({self.t4: 2}, {self.t4: events}, current, after, decisions)
            verify_replay(*args, added)
            with self.assertRaisesRegex(ValueError, "history differs"):
                verify_replay(*args, [dict(added[0], reviewer="someone_else"), added[1]])
            changed = {self.t4: {**after[self.t4], "attribution": "altered provenance"}}
            with self.assertRaisesRegex(ValueError, "differs from protected replay"):
                verify_replay(*args[:3], changed, decisions, added)
            self.assertEqual(self.apply(2), [])
            self.assertEqual((self.engine / reg.LOG).read_bytes(), log)
            self.receipt(4, "reader_b", "vote", "T4", dict(evidence_id=self.t4, decision="hold"))
            with patch.object(reg, "cohort", return_value=(after, self.src)):
                self.apply(4)
            self.assertEqual(reg.rows((self.engine / reg.LOG).read_bytes())[-1]["reviewer"], "reader_a,reader_b")

    def test_attached_wetland_votes_use_real_consensus_and_retry(self):
        from test_attachments import body, issue
        operational = "ev_tenure_security_gour20_6"
        structural = "ev_wet_slope_worley22_1"
        effect = "ev_wet_carbon_sequestration_ramsar18_1"
        votes = ("lane,evidence_id,reviewer,decision,reason,note\n"
                 f"M2b,{operational},reader_a,hold,,Check tenure\n"
                 f"T4,{structural},reader_a,approve,,\n"
                 f"T3/T6,{effect},reader_a,approve,,\n")
        receipt = issue(body(votes, lane="Mixed", revision=reg.SEED, test=False, count=3))
        with patch("intake.original", return_value="reader_a"), patch("attachments.download", return_value=votes.encode()):
            self.items = reg.authenticated([receipt])
        self.receipt(2, "reader_b", "vote", "T4", dict(evidence_id=structural,decision="reject",reason="wrong_variable"))
        before = (self.engine / reg.LOG).read_bytes()
        with self.assertRaisesRegex(ValueError,"Opposing"):
            self.apply(123,2)
        self.assertEqual((self.engine / reg.LOG).read_bytes(),before)
        self.items.pop(2)
        self.assertEqual(self.apply(123),[123])
        recorded = {r["evidence_id"]:r["decision"] for r in reg.rows((self.engine / reg.LOG).read_bytes()) if r["reviewer"]=="reader_a"}
        self.assertEqual({k:recorded[k] for k in (operational,structural,effect)}, {operational:"flag",structural:"ok",effect:"ok"})
        after = (self.engine / reg.LOG).read_bytes()
        self.assertEqual(self.apply(123),[])
        self.assertEqual((self.engine / reg.LOG).read_bytes(),after)

    def test_hosted_wetland_batch_and_m2b_csv_consensus(self):
        operational = "ev_tenure_security_gour20_6"
        structural = "ev_wet_slope_worley22_1"
        effect = "ev_wet_carbon_sequestration_ramsar18_1"
        votes = (
            "lane,evidence_id,reviewer,decision,reason,note\n"
            f"M2b,{operational},reader_a,hold,,Check tenure\n"
            f"T4,{structural},reader_a,approve,,\n"
            f"T3/T6,{effect},reader_a,approve,,\n"
        )
        self.receipt(1, "reader_a", "csv", "Mixed", votes)
        self.receipt(
            2,
            "reader_b",
            "csv",
            "M2b",
            f"evidence_id,reviewer,decision\n{operational},reader_b,approve\n",
        )
        before = (self.engine / reg.LOG).read_bytes()
        with self.assertRaisesRegex(ValueError, "Opposing"):
            self.apply(1, 2)
        self.assertEqual((self.engine / reg.LOG).read_bytes(), before)
        self.assertFalse(self.journal)
        self.items.pop(2)
        self.items[1]["entry"]["payload"] = votes.replace("M2b,", "T4,")
        with self.assertRaisesRegex(ValueError, "outside selected lane"):
            self.apply(1)
        self.items[1]["entry"]["payload"] = votes
        self.assertEqual(self.apply(1), [1])
        recorded = {
            r["evidence_id"]: r["decision"]
            for r in reg.rows((self.engine / reg.LOG).read_bytes())
            if r["reviewer"] == "reader_a"
        }
        self.assertEqual(
            {k: recorded[k] for k in (operational, structural, effect)},
            {operational: "flag", structural: "ok", effect: "ok"},
        )
        self.assertEqual(self.apply(1), [])
        with self.assertRaisesRegex(ValueError, "Unknown submission"):
            reg.intake.encode("extraction", "M2b", reg.SEED, [])

    def test_opposition_before_or_after_first_application(self):
        self.receipt(
            1, "reader_a", "vote", "T4", dict(evidence_id=self.t4, decision="approve")
        )
        self.receipt(
            2,
            "reader_b",
            "vote",
            "T4",
            dict(evidence_id=self.t4, decision="reject", reason="wrong_practice"),
        )
        before = (self.engine / reg.LOG).read_bytes()
        with self.assertRaisesRegex(ValueError, "Include all"):
            self.apply(1)
        with self.assertRaisesRegex(ValueError, "Opposing"):
            self.apply(1, 2)
        self.assertEqual(before, (self.engine / reg.LOG).read_bytes())
        b = self.items.pop(2)
        self.apply(1)
        self.items[2] = b
        after = (self.engine / reg.LOG).read_bytes()
        with self.assertRaisesRegex(ValueError, "(changed|Opposing)"):
            self.apply(2)
        self.assertEqual(after, (self.engine / reg.LOG).read_bytes())

    def test_excel_csv_conflict_and_annotation(self):
        self.receipt(
            10, "reader_a", "vote", "T4", dict(evidence_id=self.t4, decision="approve")
        )
        self.receipt(
            11,
            "reader_b",
            "csv",
            "T4",
            f"\ufeffevidence_id,reviewer,decision,reason,note\r\n"
            f"{self.t4},reader_b,reject,wrong_practice,\r\n",
        )
        before = (self.engine / reg.LOG).read_bytes()
        with self.assertRaisesRegex(ValueError, "Include all"):
            self.apply(10)
        with self.assertRaisesRegex(ValueError, "Opposing"):
            self.apply(10, 11)
        self.assertEqual(before, (self.engine / reg.LOG).read_bytes())
        self.receipt(
            12,
            "reader_c",
            "csv",
            "T4",
            f"\ufeffevidence_id,reviewer,decision,note\r\n"
            f"{self.t4},reader_c,,Check transferability\r\n",
        )
        self.assertEqual(self.apply(12), [12])
        self.assertEqual(before, (self.engine / reg.LOG).read_bytes())

    def test_changed_locator_rejected(self):
        ev = self.ev[self.t4]
        self.receipt(
            1, "reader", "vote", "T4", dict(evidence_id=self.t4, decision="approve")
        )
        with patch.object(
            reg,
            "cohort",
            return_value=(
                {self.t4: {**ev, "locator": "different source section"}},
                self.src,
            ),
        ):
            with self.assertRaisesRegex(ValueError, "changed"):
                self.apply(1)

    def test_repeated_approvals_preserve_reasons_notes_and_one_reviewer(self):
        self.receipt(1, "reader", "vote", "T4",
                     dict(evidence_id=self.t4, decision="approve", reason="other", note="Regional only"))
        self.receipt(2, "reader", "vote", "T4",
                     dict(evidence_id=self.t4, decision="approve", note="No shared cutoff"))
        before = (self.engine / reg.LOG).read_bytes()
        self.assertEqual(self.apply(1, 2), [1, 2])
        added = reg.rows((self.engine / reg.LOG).read_bytes())[len(reg.rows(before)):]
        self.assertEqual(len(added), 1)
        self.assertEqual(added[0]["reviewer"], "reader")
        self.assertIn("Receipt #1 [other]: Regional only", added[0]["note"])
        self.assertIn("Receipt #2 [confirmed_pass]: No shared cutoff", added[0]["note"])
        after = (self.engine / reg.LOG).read_bytes()
        self.assertEqual(self.apply(1, 2), [])
        self.assertEqual(after, (self.engine / reg.LOG).read_bytes())

    def test_same_reviewer_opposition_and_different_holds_still_block(self):
        for left, right in [("approve", "reject"), ("hold", "hold")]:
            self.receipt(1, "reader", "vote", "T4",
                         dict(evidence_id=self.t4, decision=left, note="First"))
            self.receipt(2, "reader", "vote", "T4",
                         dict(evidence_id=self.t4, decision=right, reason="other", note="Second"))
            before = (self.engine / reg.LOG).read_bytes()
            with self.assertRaisesRegex(ValueError, "Conflicting receipts"):
                self.apply(1, 2)
            self.assertEqual(before, (self.engine / reg.LOG).read_bytes())
            self.assertFalse(self.journal)

    def test_historical_vote_survives_additive_classification_migration(self):
        from classification import migrate_csv, normalize
        path = self.engine / reg.EV
        path.write_bytes(migrate_csv(path.read_bytes()))
        self.receipt(1, "reader", "vote", "T4", dict(evidence_id=self.t4, decision="approve"))
        self.assertEqual(self.apply(1), [1])
        row = reg.index(reg.rows(path.read_bytes()), "evidence_id")[self.t4]
        self.assertEqual(row["knowledge_basis"], normalize(self.ev[self.t4])["knowledge_basis"])
        self.assertEqual(row["extraction_format"], normalize(self.ev[self.t4])["extraction_format"])
        self.assertEqual(row["reviewer_ok"], "true")

    def test_pinned_writer_preserves_classification_for_new_claim(self):
        from classification import migrate_csv, new_claim, normalize
        from nbs_ruralscan.schema_tools.migrate_effects import append_to_register
        path = self.engine / reg.EV
        path.write_bytes(migrate_csv(path.read_bytes()))
        unit = normalize(dict(self.ev[self.t4]))
        unit.update(evidence_id="test_classified_new_claim", claim_basis="primary_measured", knowledge_basis="primary_measured", extraction_format="table")
        new_claim(unit)
        self.assertEqual(append_to_register([unit], path), 1)
        row = reg.index(reg.rows(path.read_bytes()), "evidence_id")[unit["evidence_id"]]
        self.assertEqual(row["knowledge_basis"], "primary_measured")
        self.assertEqual(row["extraction_format"], "table")
        self.assertEqual(row["quote"], unit["quote"])

    def test_extraction_approval_required(self):
        self.receipt(1, "agent", "extraction", "T4", [])
        with self.assertRaisesRegex(ValueError, "awaits scientific approval"):
            self.apply(1)
        self.assertFalse(self.journal)

    def replacement(self, actor="reader"):
        self.receipt(71, actor, "vote", "T4", dict(evidence_id=self.t4, decision="approve", note="Original"))
        self.receipt(72, actor, "replacement", "T4", dict(
            supersedes=71, digest=self.items[71]["digest"], reason="Reassessed scope",
            votes=f"evidence_id,reviewer,decision,note\n{self.t4},{actor},hold,Clarification required\n"))

    def test_pending_replacement_records_only_new_vote_and_preserves_history(self):
        self.replacement()
        before = (self.engine / reg.LOG).read_bytes()
        with self.assertRaisesRegex(ValueError, "Include all"):
            self.apply(71)
        with self.assertRaisesRegex(ValueError, "Include all"):
            self.apply(72)
        self.assertEqual(self.apply(71, 72), [71, 72])
        after = (self.engine / reg.LOG).read_bytes()
        self.assertTrue(after.startswith(before))
        added = reg.rows(after)[len(reg.rows(before)):]
        self.assertEqual([(r["decision"], r["note"]) for r in added], [("flag", "Clarification required")])
        self.assertEqual(self.journal["71"]["superseded_by"], 72)
        self.assertEqual(self.journal["72"]["supersedes"], 71)
        self.assertEqual(self.apply(71, 72), [])
        self.assertEqual((self.engine / reg.LOG).read_bytes(), after)

    def test_replacement_keeps_independent_opposition_and_applied_decisions(self):
        self.replacement()
        self.receipt(73, "independent", "vote", "T4", dict(evidence_id=self.t4, decision="approve"))
        before = (self.engine / reg.LOG).read_bytes()
        with self.assertRaisesRegex(ValueError, "Opposing"):
            self.apply(71, 72, 73)
        self.assertEqual((self.engine / reg.LOG).read_bytes(), before)
        replacement = self.items.pop(72)
        self.items.pop(73)
        self.apply(71)
        self.items[72] = replacement
        with self.assertRaisesRegex(ValueError, "Already applied"):
            self.apply(72)

    def test_replacement_still_checks_current_source_and_existing_applied_vote(self):
        self.replacement()
        original = self.items.pop(72)
        self.items.pop(71)
        self.receipt(70, "reader", "vote", "T4", dict(evidence_id=self.t4, decision="approve"))
        self.apply(70)
        self.items.pop(70)
        self.replacement()
        with self.assertRaisesRegex(ValueError, "(changed|Late challenge|Applied findings)"):
            self.apply(71, 72)
