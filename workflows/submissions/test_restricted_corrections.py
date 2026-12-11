import unittest
from copy import deepcopy
from restricted_corrections import archived_variable, paired
from registers import content_digest, json_bytes
from reopening import history_digest


class RestrictedCorrectionTests(unittest.TestCase):
    def setUp(self):
        self.unit = {
            "evidence_id": "ev",
            "source_id": "src",
            "use_role": "structural_suitability",
            "variable": "old_variable",
            "relationship": {"source_profile": {"note": "species timing"}},
        }
        self.before = {"ev": {**self.unit, "review_state": ""}}
        self.history = {"ev": [{"decision": "ok"}]}
        tail = (
            "Correction "
            + content_digest(json_bytes(self.unit))
            + ", prior review "
            + history_digest(self.history["ev"])
        )
        self.entries = {
            1: {
                "actor": "reader",
                "entry": {
                    "kind": "extraction",
                    "lane": "T4",
                    "revision": "rev",
                    "payload": [self.unit],
                },
                "labels": {"approved-extraction"},
            },
            2: {
                "actor": "reader",
                "entry": {
                    "kind": "csv",
                    "lane": "T4",
                    "revision": "rev",
                    "payload": 'evidence_id,decision,reason,note\nev,reject,wrong_table,"Timing only. '
                    + tail
                    + '"\n',
                },
            },
        }

    def result(self):
        return paired(self.entries, {1, 2}, {2: {"ev"}}, self.history, self.before)

    def test_only_archived_source_profile_can_retain_old_variable(self):
        pair = self.result()["ev"]
        self.assertTrue(archived_variable(self.unit, self.before["ev"], pair))
        self.assertFalse(archived_variable(self.unit, self.before["ev"], None))
        for change in ({"variable": "other"}, {"relationship": {"abs_min": 2}}):
            self.assertFalse(
                archived_variable(self.unit | change, self.before["ev"], pair)
            )

    def test_changed_review_or_science_needs_new_ballot(self):
        self.history["ev"].append({"decision": "flag"})
        with self.assertRaises(ValueError):
            self.result()
        self.history["ev"].pop()
        self.unit["relationship"]["source_profile"]["note"] = "different"
        with self.assertRaises(ValueError):
            self.result()

    def test_pair_cannot_grant_signoff_or_override_another_actor(self):
        for change in ("actor", "approve", "pin", "unlabelled"):
            with self.subTest(change=change):
                original = deepcopy(self.entries)
                if change == "actor":
                    self.entries[2]["actor"] = "another"
                if change == "approve":
                    self.entries[2]["entry"]["payload"] = self.entries[2]["entry"][
                        "payload"
                    ].replace("reject", "approve")
                if change == "pin":
                    self.entries[2]["entry"]["revision"] = "older"
                if change == "unlabelled":
                    self.entries[1]["labels"].clear()
                with self.assertRaises(ValueError):
                    self.result()
                self.entries = original
