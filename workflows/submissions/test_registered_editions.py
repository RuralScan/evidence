"""Exercise the reviewed edition batch without distributing the PDFs."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pymupdf

import registered_editions as editions
import registration as reg
from registers import ROOT, blob, index, write_csv


# Keep the pre-repair records in tests even after the data PR merges.
BASE = "434d6097e6959af6ce677a3b1249e39512d6c6e5"


class EditionTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.op = dict(kind="registered_editions", plan=editions.reviewed())
        self.original = {}
        for name in (reg.SRC, reg.QUEUE):
            path = self.root / "registers" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(blob(ROOT, BASE, "registers/" + name))
            self.original[name] = index(reg.records(self.root, name), "source_id")

    def test_exact_delta(self):
        self.assertTrue(reg.apply(self.root, self.op, None, ROOT))
        for name, before in self.original.items():
            after = index(reg.records(self.root, name), "source_id")
            self.assertEqual(list(before), list(after))
            for sid, spec in self.op["plan"].items():
                if name == reg.SRC or sid != editions.COLE:
                    self.assertFalse(before[sid]["url"])
                    before[sid]["url"] = spec["url"]
                if name == reg.SRC and sid == editions.COLE:
                    self.assertFalse(before[sid]["artifact_sha1"])
                    before[sid]["artifact_sha1"] = spec["pdf_sha1"]
            self.assertEqual(before, after)
        with self.assertRaisesRegex(ValueError, "source or queue changed"):
            reg.apply(self.root, self.op, None, ROOT)

    def test_reject_different_plan_or_edited_operation(self):
        with patch.object(editions, "blob", return_value=b"{}"):
            with self.assertRaisesRegex(ValueError, "target branch"):
                editions.verify_plan(ROOT, BASE)
        for sid, spec in self.op["plan"].items():
            for field in spec:
                with self.subTest(sid=sid, field=field):
                    changed = deepcopy(self.op)
                    changed["plan"][sid][field] = "edited"
                    with self.assertRaisesRegex(ValueError, "reviewed plan"):
                        reg.apply(self.root, changed, None, ROOT)

    def test_late_drift_writes_neither_file(self):
        queue = reg.records(self.root, reg.QUEUE)
        index(queue, "source_id")[editions.PAUW]["duplicate_of"] = "other"
        write_csv(self.root / "registers" / reg.QUEUE, queue)
        files = [self.root / "registers" / name for name in self.original]
        before = [p.read_bytes() for p in files]
        with self.assertRaisesRegex(ValueError, "source or queue changed"):
            reg.apply(self.root, self.op, None, ROOT)
        self.assertEqual(before, [p.read_bytes() for p in files])

    def test_reject_substituted_file(self):
        sid = editions.KAHINDA
        (self.root / (sid + ".pdf")).write_bytes(b"later edition")
        with self.assertRaisesRegex(ValueError, "team PDF"):
            editions.build(self.root, self.root, self.root, self.root)

    def test_cover_exception_does_not_extend_to_report_body(self):
        with pymupdf.open() as left, pymupdf.open() as right:
            for doc, cover in ((left, "original"), (right, "alternate")):
                doc.new_page().insert_text((40, 40), cover)
                doc.new_page().insert_text((40, 40), "report")
            editions.compare_pages(left, right, 2)
            with self.assertRaisesRegex(ValueError, "page 1"):
                editions.compare_pages(left, right, 1)
            right[1].draw_rect((15, 15, 20, 20))
            with self.assertRaisesRegex(ValueError, "page 2"):
                editions.compare_pages(left, right, 2)
            right.new_page()
            with self.assertRaisesRegex(ValueError, "length"):
                editions.compare_pages(left, right, 2)

    def test_publication_guard(self):
        before = dict(registers={"SRC_source_register": [], "EV_evidence_register": ["held"]},
                      row_reviews=[{"decision": "hold"}], stale_wording={"p": ["original"]},
                      priority_requests=[dict(basis_sha256="old", priority="normal")])
        after = deepcopy(before)
        after["priority_requests"][0]["basis_sha256"] = "new"
        after["stale_wording"]["p"].append("new")
        editions.check_publication(before, after)
        for key in ("registers", "row_reviews", "stale_wording", "priority_requests"):
            with self.subTest(field=key), self.assertRaises(ValueError):
                editions.check_publication(before, after | {key: {}})

    def test_wrong_headings(self):
        with pymupdf.open() as doc:
            for _ in range(2):
                doc.new_page().insert_text((35, 35), "References")
            for sid, spec in self.op["plan"].items():
                title = reg.acquisition.citation_title(self.original[reg.SRC][sid]["citation"])
                with self.subTest(sid=sid), self.assertRaises(ValueError):
                    editions.check_title(sid, doc, title, spec | {"pages": 2})
