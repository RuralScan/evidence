"""Exercise source verification through effect input preparation and validation."""

import copy
import csv
import json
import subprocess
import unittest

import test_synthesis as fixtures
from synthesis import core, source_identity as identity


DOI = "jones_grant_1996_peakflow_clearcut"
TITLE = "roose_1993_zai_fr"
MODERN = "adhikary_2016_cited"


class EffectIdentity(unittest.TestCase):
    save = fixtures.AgentSynthesis.save

    def setUp(self):
        fixtures.AgentSynthesis.setUp(self)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.path = self.root / identity.QUEUE
        self.path.parent.mkdir(parents=True)
        sources, queue = identity._migration()
        self.sources = {
            sid: {k: value for k, value in row.items() if value}
            for sid, row in sources.items()
        }
        self.rows = [queue[DOI].copy(), queue[TITLE].copy()]
        self.write_queue()
        self.commit()

    def commit(self):
        core.git(self.root, "add", ".")
        core.git(self.root, "-c", "user.name=Fixture", "-c",
                 "user.email=fixture@example.invalid", "commit", "-qm", "Fixture provenance")

    def write_queue(self):
        with self.path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, self.rows[0])
            writer.writeheader()
            writer.writerows(self.rows)

    def prepare(self, source):
        self.registers["SRC_source_register"] = [source]
        self.registers["EV_evidence_register"][0]["source_id"] = source["source_id"]
        original = copy.deepcopy(self.registers)
        packet = core.inputs(self.root, self.producer, "practice", self.registers)
        self.assertEqual(self.registers, original)
        self.freeze(packet)
        return packet

    def freeze(self, packet):
        (self.folder / "inputs.json").write_bytes(core.encoded(packet))
        self.p["inputs_sha256"] = core.digest(packet)
        self.save()

    def test_migrated_doi_and_title_support_reviewed_evidence_only(self):
        for sid, field in ((DOI, "doi_verified"), (TITLE, "title_verified")):
            with self.subTest(sid=sid):
                packet = self.prepare(self.sources[sid])
                self.assertNotIn(field, packet["sources"][0])
                basis = packet["source_identity"][sid]
                self.assertEqual(basis["basis"], "verified_migration")
                self.assertEqual(basis["verification_field"], field)
                core.validate(self.folder, packet, [])
                for change, error in (({"reviewer_ok": False}, "scientific review"),
                                      ({"review_state": "held"}, "Held/dropped")):
                    changed = copy.deepcopy(packet)
                    changed["evidence"][0].update(change)
                    self.freeze(changed)
                    with self.assertRaisesRegex(ValueError, error):
                        core.validate(self.folder)

    def test_t3_keeps_reopened_review_blocked_after_identity_passes(self):
        self.p["table"] = "T3"
        self.registers["EV_evidence_register"][0]["use_role"] = "asset_vulnerability"
        self.row = dict.fromkeys(core.policy()["tables"]["T3"]["columns"])
        self.row.update(
            record_id="asset", nbs_id="practice", hazard_type="drought",
            farming_system="all", risk_role="asset_threat", asset_sensitivity="high",
            asset_risk_weight=1.0, mitigation_mechanism="Synthetic asset exposure.",
            confidence="low", evidence_level="robust", agreement_level="high",
            timescale_of_effect="immediate", landscape_scale_only=False,
            context_dependent=False, evidence_ids=["ev"],
            justification={"rationale": "Synthetic fixture."},
        )
        packet = self.prepare(self.sources[DOI])
        core.validate(self.folder, packet, [])
        packet["review_log"] = [{"evidence_id": "ev", "decision": "reopen"}]
        self.freeze(packet)
        with self.assertRaisesRegex(ValueError, "review hold"):
            core.validate(self.folder)

    def test_different_edition_or_bibliography_stays_unverified(self):
        for key in ("artifact_sha1", "citation", "doi", "url", "library_path"):
            with self.subTest(key=key):
                self.prepare(self.sources[DOI] | {key: "a" * 40})
                with self.assertRaisesRegex(ValueError, "identity"):
                    core.validate(self.folder)

    def test_uncommitted_replaced_and_duplicate_queue_records(self):
        original = self.prepare(self.sources[DOI])
        self.rows[0]["doi_verified"] = "false"
        self.rows[0]["title_verified"] = "true"
        self.write_queue()
        with self.assertRaisesRegex(ValueError, "Uncommitted"):
            self.prepare(self.sources[DOI])
        self.commit()
        current = self.prepare(self.sources[DOI])
        with self.assertRaisesRegex(ValueError, "identity"):
            core.validate(self.folder)
        self.freeze(original)
        with self.assertRaisesRegex(ValueError, "Stale"):
            core.validate(self.folder, current)
        self.rows.append(self.rows[0])
        self.write_queue()
        self.commit()
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.prepare(self.sources[DOI])

    def test_missing_row_and_forged_packet_cannot_prove_identity(self):
        self.rows.pop()
        self.write_queue()
        self.commit()
        packet = self.prepare(self.sources[TITLE])
        with self.assertRaisesRegex(ValueError, "identity"):
            core.validate(self.folder)
        packet = self.prepare(self.sources[DOI])
        packet["source_identity"][DOI]["queue_sha256"] = "b" * 64
        self.freeze(packet)
        with self.assertRaisesRegex(ValueError, "identity"):
            core.validate(self.folder)

    def test_migration_requires_document_hash_and_no_conflicting_url(self):
        for sid in ("wocat_1537_2012", "era_an0083_sime_2015"):
            with self.subTest(sid=sid):
                self.rows.append(identity._migration()[1][sid])
                self.write_queue()
                self.commit()
                self.prepare(self.sources[sid])
                with self.assertRaisesRegex(ValueError, "identity"):
                    core.validate(self.folder)

    def test_modern_source_uses_committed_admission_and_replays_it(self):
        path = self.root / "operations" / f"source-{MODERN}.json"
        path.parent.mkdir()
        path.write_bytes((core.ROOT / path.relative_to(self.root)).read_bytes())
        self.commit()
        source = next(row for row in json.loads(
            (core.ROOT / "publication/review-queue.json").read_bytes()
        )["registers"]["SRC_source_register"] if row["source_id"] == MODERN)
        packet = self.prepare(source)
        basis = packet["source_identity"][MODERN]
        self.assertEqual(basis["basis"], "admitted_acquisition")
        core.validate(self.folder, packet, [])
        basis["operation_json"] += " "
        self.freeze(packet)
        with self.assertRaisesRegex(ValueError, "recorded hash"):
            core.validate(self.folder)

    def test_deleted_admission_cannot_fall_back_to_migration(self):
        path = self.root / "operations" / f"source-{DOI}.json"
        path.parent.mkdir()
        path.write_text("{}")
        self.commit()
        core.git(self.root, "rm", str(path.relative_to(self.root)))
        self.commit()
        self.prepare(self.sources[DOI])
        with self.assertRaisesRegex(ValueError, "identity"):
            core.validate(self.folder)

    def test_original_packets_keep_literal_boolean_rule(self):
        del self.packet["source_identity"]
        self.freeze(self.packet)
        core.validate(self.folder)
        self.packet["sources"][0]["doi_verified"] = "true"
        self.freeze(self.packet)
        with self.assertRaisesRegex(ValueError, "identity"):
            core.validate(self.folder)
