"""Regression checks for protected source repairs."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import test_synthesis as fixtures
from synthesis import core, source_identity as identity


CASTLE = "castle_sr_2021"
COLE = "managing_buffer_strips_es_review_2020"
PAUW = "pauw_2008_cited"
KAHINDA = "kahinda_2007_rwh_water_productivity"
SOURCES = {
    COLE, PAUW,
    CASTLE, "batcheler_silvopasture_2024", "era_an0083_sime_2015",
    "vaast2016_double_dividend",
}


class RepairedSources(unittest.TestCase):
    save = fixtures.AgentSynthesis.save

    def setUp(self):
        fixtures.AgentSynthesis.setUp(self)
        queue = json.loads((core.ROOT / "publication/review-queue.json").read_bytes())
        self.sources = {r["source_id"]: r for r in queue["registers"]["SRC_source_register"]
                        if r["source_id"] in SOURCES}

    def test_proof_and_scientific_review_are_independent(self):
        self.assertEqual(set(self.sources), SOURCES)
        for sid, source in self.sources.items():
            with self.subTest(sid=sid):
                packet = deepcopy(self.packet)
                packet["sources"] = [source]
                packet["evidence"][0]["source_id"] = sid
                packet["source_identity"] = identity.project(core.ROOT, [source])
                self.assertEqual(packet["source_identity"][sid]["basis"], "verified_repair")
                self.freeze(packet)
                core.validate(self.folder, packet, [])
                for fields, error in (({"review_state": "held"}, "Held/dropped"),
                                      ({"reviewer_ok": False}, "scientific review")):
                    changed = deepcopy(packet)
                    changed["evidence"][0].update(fields)
                    self.freeze(changed)
                    with self.assertRaisesRegex(ValueError, error):
                        core.validate(self.folder)
                reopened = deepcopy(packet)
                reopened["review_log"] = [{"evidence_id": "ev", "decision": "reopen"}]
                self.freeze(reopened)
                with self.assertRaisesRegex(ValueError, "review hold"):
                    core.validate(self.folder)

    def freeze(self, packet):
        (self.folder / "inputs.json").write_bytes(core.encoded(packet))
        self.p["inputs_sha256"] = core.digest(packet)
        self.save()

    def test_tampered_packet_and_swapped_identity(self):
        source = self.sources[CASTLE]
        basis = identity.project(core.ROOT, [source])[CASTLE]
        for field in basis:
            changed = basis | {field: "0" * 64}
            with self.subTest(field=field):
                self.assertFalse(identity.verified(source, {"source_identity": {CASTLE: changed}}))
        for field in identity.IDENTITY[1:]:
            altered = source | {field: "a" * 40}
            forged = basis | {"source_sha256": core.digest(altered)}
            with self.subTest(field=field):
                self.assertFalse(identity.verified(altered, {"source_identity": {CASTLE: forged}}))

    def test_edition_proofs_cannot_be_swapped_or_extended(self):
        queue = json.loads((core.ROOT / "publication/review-queue.json").read_bytes())
        rows = [s for s in queue["registers"]["SRC_source_register"]
                if s["source_id"] in {COLE, PAUW, KAHINDA}]
        proofs = identity.project(core.ROOT, rows)
        self.assertEqual(proofs[KAHINDA]["basis"], "unverified")
        self.assertEqual(proofs[COLE]["operation_path"], identity.EDITION_PATH)
        self.assertEqual(proofs[COLE]["operation_sha256"], proofs[PAUW]["operation_sha256"])
        self.assertNotEqual(proofs[COLE]["registered_sha256"], proofs[PAUW]["registered_sha256"])
        self.assertTrue(self.sources[COLE]["doi"])
        self.assertFalse(self.sources[PAUW].get("doi"))
        for source in rows:
            sid = source["source_id"]
            other = PAUW if sid == COLE else COLE
            swapped = proofs[other] | {"source_sha256": core.digest(source)}
            self.assertFalse(identity.verified(source, {"source_identity": {sid: swapped}}))
        altered = self.sources[PAUW] | {"url": "https://example.org/different-edition"}
        self.assertEqual(identity.project(core.ROOT, [altered])[PAUW]["basis"], "unverified")

    def test_queue_drift_and_edited_deleted_or_restored_operation(self):
        self.check_history(CASTLE)

    def test_shared_edition_history_and_title_only_queue_drift(self):
        self.check_history(PAUW)

    def check_history(self, sid):
        source = self.sources[sid]
        path = identity._repair_basis(source)["operation_path"]
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "snapshot"
            subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout",
                            str(core.ROOT), str(repo)], check=True)
            core.git(repo, "read-tree", "HEAD")
            core.git(repo, "checkout", "HEAD", "--", identity.QUEUE, identity.SRC, path)

            def commit(name):
                core.git(repo, "add", "--", name)
                core.git(repo, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                         "commit", "-qm", "Fixture")

            def basis():
                return identity.project(repo, [source])[sid]["basis"]

            self.assertEqual(basis(), "verified_repair")
            raw = (repo / path).read_bytes()
            (repo / path).write_bytes(raw + b" ")
            with self.assertRaisesRegex(ValueError, "uncommitted"):
                basis()
            (repo / path).write_bytes(raw)
            queue = repo / identity.QUEUE
            original = queue.read_bytes()
            key = (source.get("doi") or source["url"]).encode()
            self.assertTrue(key)
            queue.write_bytes(original.replace(key, b"wrong"))
            commit(identity.QUEUE)
            self.assertEqual(basis(), "unverified")
            queue.write_bytes(original)
            commit(identity.QUEUE)
            self.assertEqual(basis(), "verified_repair")
            (repo / path).unlink()
            commit(path)
            with self.assertRaisesRegex(ValueError, "Missing"):
                basis()
            (repo / path).write_bytes(raw)
            commit(path)
            self.assertEqual(basis(), "unverified")
