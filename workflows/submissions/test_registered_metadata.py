"""Offline checks for bounded repairs. No corpus or live DOI lookup required."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import registered_metadata as repair
import registration as reg
from registers import write_csv


class RegisteredMetadataTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = self.root / "registers" / reg.SRC
        self.queue = self.root / "registers" / reg.QUEUE
        for path in (self.src, self.queue):
            path.parent.mkdir(parents=True, exist_ok=True)

    def fixture(self, sid):
        # Exercise each real bibliographic replay on compact synthetic rows.
        spec = repair.reviewed(sid)
        facts = spec["crossref"]
        doi = facts["DOI"]
        meta = reg.acquisition.replay_metadata(
            dict(doi=doi, citation="Example", title=facts["title"][0]),
            {"crossref": {"outcome": "ok", "record": facts}},
        )
        source = dict(
            source_id=sid, doi=doi, citation=meta["citation"], url="https://doi.org/" + doi,
            artifact_sha1="a" * 40, access_status="oa", nbs_ids="test", library_path="x.pdf",
        )
        if "citation" in spec["source_changes"]:
            source["citation"] = source["citation"].replace(" interventions", "")
        if "url" in spec["source_changes"]:
            source["url"] = "https://doi.org/10.1000/wrong"
        queued = dict(
            source_id=sid, doi=doi, citation=meta["citation"], url="https://doi.org/" + doi,
            access_status="oa", nbs_id="test", target_library_path="x.pdf", status="extracted",
            doi_verified="true", title_verified="true", duplicate_of="", note="Earlier failure",
        )
        if spec["queue_sha256"] is None:
            queued = None
        elif not spec["source_changes"]:
            queued.update(doi_verified="false", citation="Earlier attribution")
        other = dict.fromkeys(queued or {"source_id": "", "doi": "", "duplicate_of": ""}, "")
        other["source_id"] = "other"
        write_csv(self.src, [source])
        write_csv(self.queue, [other] + ([queued] if queued else []))
        after = source | spec["source_changes"]
        if not queued:
            result = dict(
                source_id=sid, nbs_id="test", citation=after["citation"], doi=doi,
                url=after["url"], access_status="oa", target_library_path="x.pdf",
                status="acquired", doi_verified="true", title_verified="true", duplicate_of="",
                note="Existing SRC edition verified against Crossref and opening PDF title.",
            )
            write_csv(self.queue, [dict(dict.fromkeys(result, ""), source_id="other")])
        else:
            result = queued | dict(citation=after["citation"], doi_verified="true")
        spec.update(
            source_sha256=repair.digest(source), queue_sha256=repair.digest(queued),
            expected=dict(source=repair.digest(after), queue=repair.digest(result)),
        )
        return dict(
            kind="registered_metadata", source_id=sid, plan=spec,
            document=dict(
                verified=True, pages=spec["pages"], needs_ocr=False,
                reason="Opening PDF title matches.",
            ),
        )

    def test_bounded_replay(self):
        for sid in ("batcheler_silvopasture_2024", "castle_sr_2021",
                    "era_an0083_sime_2015", "vaast2016_double_dividend"):
            op = self.fixture(sid)
            before = (self.src.read_bytes(), self.queue.read_bytes())
            with self.subTest(source=sid), patch.object(repair, "reviewed", return_value=op["plan"]):
                for key, value in (("pdf_sha256", "0" * 64), ("source_changes", {"doi": ""})):
                    bad = deepcopy(op)
                    bad["plan"][key] = value
                    with self.assertRaises(ValueError):
                        reg.apply(self.root, bad, None, None)
                bad = deepcopy(op)
                bad["document"]["verified"] = False
                with self.assertRaises(ValueError):
                    reg.apply(self.root, bad, None, None)
                self.assertEqual(before, (self.src.read_bytes(), self.queue.read_bytes()))
                self.assertTrue(reg.apply(self.root, op, None, None))
                queue = reg.records(self.root, reg.QUEUE)
                self.assertEqual(len(queue), 2)
                self.assertEqual(queue[-1]["doi_verified"], "true")
                if op["plan"]["queue_sha256"]:
                    self.assertEqual(queue[-1]["note"], "Earlier failure")
                with self.assertRaises(ValueError):
                    reg.apply(self.root, op, None, None)

    def test_data_change_cannot_also_amend_plan(self):
        plan = self.root / repair.PLAN
        plan.parent.mkdir(parents=True)
        plan.write_bytes(b"original")
        with patch.object(repair, "blob", return_value=b"original") as stored:
            repair.verify_plan(self.root, "base")
            stored.assert_called_once_with(self.root, "base", repair.PLAN)
            plan.write_bytes(b"amended")
            with self.assertRaisesRegex(ValueError, "plan changed"):
                repair.verify_plan(self.root, "base")

    def test_unreviewed_id_and_changed_pdf(self):
        with self.assertRaises(ValueError):
            repair.reviewed("other")
        sid = "castle_sr_2021"
        self.fixture(sid)
        (self.root / (sid + ".pdf")).write_bytes(b"different edition")
        with self.assertRaisesRegex(ValueError, "Wrong PDF edition"):
            repair.build(self.root, sid, self.root)
