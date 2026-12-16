"""Only pinned questionnaire passages may use the transcript verification route."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_synthesis as fixtures

from synthesis import core, source_identity
from synthesis import section_identity as sections


class QuestionnaireSections(unittest.TestCase):
    save = fixtures.AgentSynthesis.save

    @classmethod
    def setUpClass(cls):
        # Later reviews may legitimately change a live target. Exercise the exact
        # historical inputs in an isolated checkout, not today's review state.
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.repo = Path(tmp.name) / "evidence"
        subprocess.run(
            ["git", "clone", "-q", "--shared", "--no-checkout", str(core.ROOT), str(cls.repo)],
            check=True,
        )
        core.git(cls.repo, "checkout", "-q", "--detach", sections.REVISION)
        plan = json.loads((cls.repo / sections.PLAN).read_bytes())["sources"]
        cls.targets = {i for spec in plan.values() for i in spec["target_ids"]}
        data = json.loads((cls.repo / "publication/review-queue.json").read_bytes())["registers"]
        cls.units = [u for u in data["EV_evidence_register"] if u["source_id"] in plan]
        cls.sources = [s for s in data["SRC_source_register"] if s["source_id"] in plan]

    def setUp(self):
        fixtures.AgentSynthesis.setUp(self)
        self.practice = "water_harvesting_conservation"
        self.eid = "ev_flood_hazard_wocat_7778_2026_flood_impacts"

    def prepare(self, practice):
        return core.inputs(
            self.repo,
            self.producer,
            practice,
            {
                "SRC_source_register": self.sources,
                "EV_evidence_register": self.units,
            },
        )

    def test_exact_scope_no_pdf_or_source_wide_verification(self):
        found = set()
        for practice, count in (("forest_restoration", 4), (self.practice, 6)):
            packet = self.prepare(practice)
            self.assertEqual(len(packet["section_identity"]), count)
            sources = {s["source_id"]: s for s in packet["sources"]}
            for source in sources.values():
                self.assertFalse(source_identity.verified(source, packet))
            for unit in packet["evidence"]:
                eid = unit["evidence_id"]
                valid = sections.verified(sources[unit["source_id"]], unit, packet)
                self.assertEqual(valid, eid in self.targets)
                if valid:
                    self.assertEqual(unit["locator_type"], "section")
                    found.add(eid)
        self.assertEqual(found, self.targets)
        self.assertEqual(len(found), 10)
        self.assertNotIn("section_identity", self.prepare("agroforestry"))

    def test_proofs_cannot_be_forged_or_transferred(self):
        packet = self.prepare(self.practice)
        unit = next(u for u in packet["evidence"] if u["evidence_id"] == self.eid)
        src = next(s for s in self.sources if s["source_id"] == unit["source_id"])
        proofs = packet["section_identity"]
        proof = proofs[self.eid]
        other = next(
            p for i, p in proofs.items() if i != self.eid and p["source_id"] == src["source_id"]
        )
        for changed in (
            other,
            {},
            proof | {"version": 0},
            proof | {"transcript_sha256": "0" * 64},
            proof | {"operation_revision": "a" * 40},
        ):
            self.assertFalse(
                sections.verified(src, unit, packet | {"section_identity": {self.eid: changed}})
            )
        for change in (
            {"locator_type": "page", "page": 1},
            {"locator": other["locator"]},
            {"quote": unit["quote"] + "!"},
            {"use_role": "asset_vulnerability"},
            {"suitability_family_id": "other"},
            {"source_id": "other"},
        ):
            altered = unit | change
            forged = proof | {"unit_sha256": core.digest(altered)}
            self.assertFalse(
                sections.verified(src, altered, packet | {"section_identity": {self.eid: forged}})
            )
        self.assertFalse(sections.verified(src, unit, packet | {"practice": "forest_restoration"}))
        self.assertFalse(sections.verified(src | {"url": "changed"}, unit, packet))
        # All page records and non-target sections stay out, even with a copied proof.
        self.assertEqual(sum(u["locator_type"] == "page" for u in self.units), 41)
        for row in self.units:
            if row["evidence_id"] not in self.targets:
                forged = packet | {"section_identity": {row["evidence_id"]: proof}}
                self.assertFalse(sections.verified(src, row, forged))

    def test_validation_keeps_review_gates(self):
        packet = self.prepare(self.practice)
        unit = next(u for u in packet["evidence"] if u["evidence_id"] == self.eid)
        packet["evidence"] = [unit]
        packet.pop("family_hierarchy", None)  # Synthetic proposal fixture
        self.p["practice"] = self.row["nbs_id"] = self.practice
        self.row["evidence_ids"] = [self.eid]
        self.p["candidates"][0]["evidence_id"] = self.eid

        def validate(data):
            (self.folder / "inputs.json").write_bytes(core.encoded(data))
            self.p["inputs_sha256"] = core.digest(data)
            self.save()
            core.validate(self.folder, data, [])

        validate(packet)
        for fields, error in (
            ({"review_state": "held"}, "Held/dropped"),
            ({"reviewer_ok": False}, "scientific review"),
            ({"quote": "altered"}, "identity"),
        ):
            with self.assertRaisesRegex(ValueError, error):
                validate(packet | {"evidence": [unit | fields]})
        with self.assertRaisesRegex(ValueError, "review hold"):
            validate(packet | {"review_log": [{"evidence_id": self.eid, "decision": "reopen"}]})
        with self.assertRaisesRegex(ValueError, "identity"):
            validate(packet | {"section_identity": {}})

    def test_current_register_drift_and_restored_operation(self):
        packet = self.prepare(self.practice)
        src = next(s for s in self.sources if s["source_id"] == "wocat_7778_2026")
        self.addCleanup(core.git, self.repo, "reset", "--hard", sections.REVISION)
        for name, key in (
            (sections.SRC, src["url"]),
            (sections.QUEUE, src["url"]),
            (sections.EV, self.eid),
            (sections.PLAN, self.eid),
            (sections.RECORD, "section_provenance_only"),
        ):
            with self.subTest(path=name):
                path = self.repo / name
                original = path.read_bytes()
                self.assertIn(key.encode(), original)
                path.write_bytes(original.replace(key.encode(), b"changed"))
                with self.assertRaisesRegex(ValueError, "Uncommitted"):
                    sections.project(self.repo, packet)
                for content in (path.read_bytes(), original):
                    path.write_bytes(content)
                    core.git(self.repo, "add", "--", name)
                    core.git(
                        self.repo,
                        "-c",
                        "user.name=Fixture",
                        "-c",
                        "user.email=a@example.invalid",
                        "commit",
                        "-qm",
                        "Fixture change",
                    )
                    projected = sections.project(self.repo, packet)
                    expected = content == original and name != sections.RECORD
                    self.assertEqual(self.eid in projected, expected)

    def test_deleted_competing_admission_blocks_only_that_source(self):
        packet = self.prepare(self.practice)
        sid = "wocat_7778_2026"
        path = f"operations/source-{sid}.json"
        file = self.repo / path
        self.addCleanup(core.git, self.repo, "reset", "--hard", sections.REVISION)
        file.write_text("{}")
        for action in ("add", "rm"):
            core.git(self.repo, action, "--", path)
            core.git(
                self.repo,
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=a@example.invalid",
                "commit",
                "-qm",
                "Competing admission fixture",
            )
        proofs = sections.project(self.repo, packet)
        self.assertEqual(len(proofs), 4)
        self.assertFalse(any(p["source_id"] == sid for p in proofs.values()))
