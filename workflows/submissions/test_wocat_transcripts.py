"""Offline checks of a strictly provenance-only questionnaire operation."""

from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

import wocat_transcripts as wt


class TranscriptTests(unittest.TestCase):
    def test_fixed_scope(self):
        plan = wt.reviewed()
        sources = plan["sources"]
        self.assertEqual(len(sources), 9)
        self.assertEqual(sum(v["section_count"] for v in sources.values()), 202)
        self.assertEqual(sum(v["page_count"] for v in sources.values()), 41)
        self.assertEqual(len({i for v in sources.values() for i in v["target_ids"]}), 10)
        for sid, spec in sources.items():
            self.assertTrue(all(sid in i for i in spec["target_ids"]))
        op = wt.operation(plan)
        self.assertEqual(op["prior_render_status"], "unrecovered")
        self.assertEqual(op["scope"], "section_provenance_only")

    def test_operation_rejects_tampering_and_extra_keys(self):
        op = wt.operation(wt.reviewed())
        for field in (*op, "approved", "reviewer_ok"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "Unreviewed"):
                wt.apply(Path("."), op | {field: True})

    def test_private_plan_cannot_replace_reviewed_plan(self):
        with patch.object(wt, "blob", return_value=b"{}"):
            with self.assertRaisesRegex(ValueError, "target branch"):
                wt.verify_plan(Path(__file__).resolve().parents[2], "test")

    def test_exact_section_and_field(self):
        groups = {"g": {"value": {}}, "costs": {}}
        claim = {"key": {"locator": "g/value", "quote": "- value: sample"}}
        text = "header\n## g\n- value: sample\n"
        wt.verify_lines(text, groups, claim)
        for bad in (text.replace("g\n", "other\n"), text + "- value: sample\n",
                    text + "## g\n", text.replace("sample", "new")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                wt.verify_lines(bad, groups, claim)
        with self.assertRaises(ValueError):
            wt.verify_lines(text, {"g": {}}, claim)
        with self.assertRaises(ValueError):
            wt.verify_lines(text, groups, {"key": claim["key"] | {"locator": "g/other"}})

    def test_row_replay_including_held_and_page_records(self):
        sid, eid, page = "wocat_123_2020", "section", "pdf"
        s = dict(source_id=sid, library_path="x", url="a")
        q = dict(source_id=sid, target_library_path="x", url="a",
                 duplicate_of="", status="extracted")
        section = dict(evidence_id=eid, source_id=sid, locator_type="section",
                       quote="sample", review_state="held")
        pdf = dict(evidence_id=page, source_id=sid, locator_type="page",
                   quote="other", review_state="dropped")
        spec = dict(source_sha256=wt.digest(s), queue_sha256=wt.digest(q),
                    target_ids=[eid], page_count=1, section_count=1,
                    page_sha256=wt.digest({page: pdf}),
                    section_sha256=wt.digest({eid: section}))
        plan = {"sources": {sid: spec}}
        op = wt.operation(plan)
        records = [[s], [q], [section, pdf]]

        def replay(data):
            with patch.object(wt, "reviewed", return_value=plan), \
                    patch.object(wt, "rows", side_effect=data), \
                    patch.object(Path, "read_bytes", return_value=b""):
                wt.apply(Path("."), op)

        original = deepcopy(records)
        replay(records)
        self.assertEqual(records, original)
        for i, j, field in ((0, 0, "url"), (1, 0, "status"), (2, 0, "review_state"),
                            (2, 1, "review_state"), (2, 0, "quote"), (2, 1, "locator_type")):
            changed = deepcopy(records)
            changed[i][j][field] = "different"
            with self.subTest(field=field), self.assertRaises(ValueError):
                replay(changed)
        for i in (0, 1):
            changed = deepcopy(records)
            changed[2].pop(i)
            with self.assertRaises(ValueError):
                replay(changed)
