import unittest
from copy import deepcopy

import intake
from reopening import history_digest, resolve
from supersession import journal_record


class ReopeningTests(unittest.TestCase):
    def setUp(self):
        pin = "f" * 40
        first = {"kind": "csv", "lane": "T4", "revision": pin, "test": False,
                 "payload": "evidence_id,reviewer,decision,note\nx,ann,approve,First\ny,ann,approve,Second\n"}
        self.original = dict(entry=first, actor="ann", digest="1" * 64)
        self.history = {"x": [dict(source_id="s", reviewer="ann", decision="ok", reason="confirmed_pass", note="First")]}
        value = dict(original=1, digest=self.original["digest"], reason="Clarified scope",
                     events={"x": history_digest(self.history["x"])},
                     votes="evidence_id,reviewer,decision,note\nx,ann,hold,Await site context\n")
        self.new = dict(entry=intake.decode({"body": intake.encode("reopening", "T4", pin, value)}),
                        actor="ann", digest="2" * 64)
        self.items = {1: self.original, 2: self.new}
        self.prior = {"1": journal_record(1, self.original, pin, {})}
        self.current = {"x": dict(source_id="s", reviewer_ok="true", review_state="")}

    def resolve(self):
        return resolve(self.items, self.items, {"x", "y"}, self.prior, self.history, self.current)

    def test_subset_and_immutable_journal(self):
        self.assertEqual(self.resolve(), ({(1, "x")}, {"x": 2}))
        self.prior["2"] = journal_record(2, self.new, "f" * 40, {})
        self.assertEqual(self.prior["2"]["reopens"], 1)
        self.history["x"].append({"decision": "flag"})
        self.assertEqual(self.resolve(), ({(1, "x")}, {}))
        del self.items[2]
        with self.assertRaisesRegex(ValueError, "Missing authenticated"):
            self.resolve()

    def test_conflicting_reopenings(self):
        self.items[3] = deepcopy(self.new)
        with self.assertRaisesRegex(ValueError, "Competing"):
            self.resolve()

    def test_stale_history_and_joint_decision(self):
        self.history["x"].append(dict(self.history["x"][0], reviewer="ann,bob"))
        with self.assertRaisesRegex(ValueError, "Stale review history"):
            self.resolve()
        self.new["entry"]["payload"]["events"]["x"] = history_digest(self.history["x"])
        with self.assertRaisesRegex(ValueError, "Latest event differs"):
            self.resolve()

    def test_digest_author_scope_and_original_application(self):
        for field, value, error in [
            ("digest", "0" * 64, "digest or reviewer"), ("original", 9, "authenticated, applied"),
            ("events", {"y": "1" * 64}, "scope differs"),
        ]:
            with self.subTest(field=field):
                changed = deepcopy(self.new)
                changed["entry"]["payload"][field] = value
                self.items[2] = changed
                with self.assertRaisesRegex(ValueError, error):
                    self.resolve()
        self.items[2] = dict(self.new, actor="bob")
        with self.assertRaisesRegex(ValueError, "digest or reviewer"):
            self.resolve()
