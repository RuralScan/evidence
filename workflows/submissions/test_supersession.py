"""Adversarial checks for explicit replacement, never latest-vote-wins."""

import copy
import hashlib
import json
import unittest
from unittest.mock import patch

import intake
from supersession import retirements, journal_record

PIN = "a" * 40
CSV = "evidence_id,reviewer,decision,note\ne1,reader,approve,Original\ne2,reader,approve,Original\n"


def fixture():
    old = dict(actor="reader", digest=hashlib.sha256(CSV.encode()).hexdigest(),
               entry=dict(kind="csv", lane="T4", revision=PIN, test=False, payload=CSV))
    value = dict(supersedes=1, digest=old["digest"], reason="New scope review",
                 votes=CSV.replace("e2,reader,approve", "e2,reader,hold"))
    new = dict(actor="reader", digest="b" * 64,
               entry=dict(kind="replacement", lane="T4", revision=PIN, test=False, payload=value))
    return {1: old, 2: new}


class SupersessionTests(unittest.TestCase):
    def test_round_trip_and_explicit_history(self):
        items = fixture()
        entry = items[2]["entry"]
        self.assertEqual(intake.decode({"body": intake.encode("replacement", "T4", PIN, entry["payload"])}), entry)
        retired = retirements(items, {1, 2}, {})
        self.assertEqual(retired, {1: 2})
        history = {str(n): journal_record(n, item, PIN, retired) for n, item in items.items()}
        self.assertEqual(history["1"]["superseded_by"], 2)
        self.assertEqual(history["2"]["supersedes"], 1)
        self.assertEqual(retirements(items, {1, 2}, history), retired)
        self.assertEqual(items[1]["entry"]["payload"], CSV)

    def test_cross_author_wrong_hash_missing_original_and_partial_scope(self):
        for mutation in ("actor", "hash", "missing", "partial", "lane", "duplicate", "annotation", "extra"):
            with self.subTest(mutation=mutation):
                items = fixture(); value = items[2]["entry"]["payload"]
                if mutation == "actor": items[2]["actor"] = "someone_else"
                if mutation == "hash": value["digest"] = "c" * 64
                if mutation == "missing": del items[1]
                if mutation == "partial": value["votes"] = "\n".join(value["votes"].splitlines()[:2]) + "\n"
                if mutation == "lane": items[2]["entry"]["lane"] = "M2b"
                if mutation == "duplicate": value["votes"] += "e2,reader,hold,Again\n"
                if mutation == "annotation": value["votes"] = value["votes"].replace(",hold,", ",,")
                if mutation == "extra": value["votes"] += "e3,reader,hold,Extra\n"
                with self.assertRaises(ValueError): retirements(items, set(items), {})

    def test_applied_votes_chains_and_competing_replacements_block(self):
        items = fixture()
        prior = {"1": journal_record(1, items[1], PIN, {})}
        with self.assertRaisesRegex(ValueError, "Already applied"):
            retirements(items, {1, 2}, prior)
        items[3] = copy.deepcopy(items[2])
        with self.assertRaisesRegex(ValueError, "Competing"):
            retirements(items, {1, 2, 3}, {})
        items[3]["entry"]["payload"]["supersedes"] = 2
        with self.assertRaisesRegex(ValueError, "no chains"):
            retirements(items, {1, 2, 3}, {})

    def test_malformed_payload_and_spoofed_csv_cannot_publish(self):
        items = fixture(); good = items[2]["entry"]["payload"]
        for field, value in (("supersedes", True), ("digest", "bad"), ("reason", " "), ("votes", [])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                intake.encode("replacement", "T4", PIN, {**good, field: value})
        with patch("intake.signed_in", return_value="reader"), patch("intake.gh") as api:
            with self.assertRaisesRegex(ValueError, "signed-in"):
                intake.receive("replacement", "T4", PIN, {**good, "votes": good["votes"].replace(",reader,", ",other,")})
            api.assert_not_called()
