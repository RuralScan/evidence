"""Chapter identity and claim-page boundaries using invented PDF fixtures."""

import csv
from dataclasses import replace
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import fitz

from test_hazard_year_increment import LocalEngine

TITLE = "Farm trees buffer wheat against climatic extremes"
CITATION = f"Example et al. (2020). {TITLE}. Example Journal."
QUOTE = "Farm trees increase wheat grain yield by 20% compared with open fields."
SID = "fixture_chapter_source"


class ChapterIdentity(LocalEngine):
    def setUp(self):
        from nbs_ruralscan.ingest.integrity import pdf_title_scope, pdf_title_error

        self.scope = pdf_title_scope
        self.error = pdf_title_error
        self.tmp_run = TemporaryDirectory()
        self.addCleanup(self.tmp_run.cleanup)
        self.root = Path(self.tmp_run.name)
        self.pdf = self.root / f"{SID}.pdf"

    def document(self, *, title=TITLE, chapter="Chapter 4", repeat=False,
                 reference=False, contents=False, opening=False):
        doc = fitz.open()
        for i in range(8):
            page = doc.new_page()
            if opening and i == 0:
                page.insert_text((40, 50), TITLE)
            elif i == 3:
                if reference:
                    page.insert_text((40, 40), "References")
                    page.insert_text((40, 100), CITATION, fontsize=9)
                elif contents:
                    page.insert_text((40, 40), "Contents")
                    page.insert_text((40, 100), f"Chapter 4: {TITLE} ... 40", fontsize=9)
                else:
                    page.insert_text((40, 40), chapter)
                    # Separate PDF blocks reproduce a title wrapped across lines.
                    words = title.split()
                    page.insert_text((40, 100), " ".join(words[:5]))
                    page.insert_text((40, 118), " ".join(words[5:]))
                    page.insert_text((40, 300), "This chapter reports the experiment.")
            elif i == 5:
                page.insert_text((40, 40), "Chapter 4")
                page.insert_text((40, 150), QUOTE, fontsize=9)
            elif i == 6:
                page.insert_text((40, 40), "Chapter 5")
                page.insert_text((40, 100), TITLE if repeat else "Another experiment")
            else:
                page.insert_text((40, 40), "Unrelated thesis front matter" if i < 3 else QUOTE,
                                 fontsize=9)
        doc.save(self.pdf)
        doc.close()

    def test_exact_chapter_and_wrapped_heading_define_page_scope(self):
        self.document()
        self.assertEqual(self.scope(self.pdf, CITATION), ((4, 6), None))
        self.assertIsNone(self.error(self.pdf, CITATION))

    def test_opening_document_identity_remains_supported(self):
        self.document(opening=True, title="A different chapter title")
        self.assertEqual(self.scope(self.pdf, CITATION), ((1, 8), None))

    def test_reference_and_contents_mentions_do_not_establish_chapter(self):
        for options in ({"reference": True}, {"contents": True},
                        {"chapter": "Discussion"}):
            with self.subTest(options=options):
                self.pdf.unlink(missing_ok=True)
                self.document(**options)
                self.assertIsNone(self.scope(self.pdf, CITATION)[0])
                self.assertIsNotNone(self.error(self.pdf, CITATION))

    def test_partial_or_extended_title_does_not_match(self):
        for title in ("Farm trees buffer wheat", TITLE + " a critical review"):
            with self.subTest(title=title):
                self.pdf.unlink(missing_ok=True)
                self.document(title=title)
                self.assertIsNotNone(self.error(self.pdf, CITATION))

    def test_repeated_chapter_title_is_ambiguous(self):
        self.document(repeat=True)
        self.assertIn("ambiguous", self.error(self.pdf, CITATION))

    def gate(self, units, *, hash_override=None, verified="true"):
        def table(name, row):
            path = self.root / name
            with path.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(row))
                writer.writeheader()
                writer.writerow(row)
            return path

        identity = dict(source_id=SID, citation=CITATION, doi="10.1234/fixture")
        source = table("sources.csv", identity | {
            "artifact_sha1": hash_override or hashlib.sha1(self.pdf.read_bytes()).hexdigest()
        })
        queue = table("queue.csv", identity | {"doi_verified": verified})
        paths = replace(self.intake.EvidenceIntakePaths.from_root(self.engine, corpus=self.root),
                        sources=source, queue=queue)
        return self.intake.gate(units, {"nbs_effect"}, paths=paths)

    def unit(self, page=5, eid="ev_fixture_chapter"):
        return dict(
            evidence_id=eid, source_id=SID, nbs_id="agroforestry",
            suitability_family_id="agroforestry__planted_silvoarable",
            variable="crop_yield", use_role="nbs_effect",
            evidence_type="literature_relationship", claim_basis="primary_measured",
            claim_scope="practice_technology", extraction_confidence="medium",
            locator_type="page", page=page, quote=QUOTE,
            relationship=dict(direction="positive", metric="pct_change", magnitude=20,
                              unit="percent", strength_class="moderate", framing="presence",
                              significance="not_reported", design="quasi_experimental",
                              outcome_raw="wheat grain yield", direction_cue="increase wheat"),
            context={"practice_as_described": "Retained trees in wheat fields"},
            ruleset_version="v1.10.1", raw_name="wheat grain yield",
        )

    def test_full_intake_accepts_verified_chapter_quote(self):
        self.document()
        self.assertEqual(self.gate([self.unit()]), [])

    def test_current_extraction_stamp_still_requires_verified_pages(self):
        self.document()
        unit = self.unit() | {"ruleset_version": "v1.10.3"}
        self.assertEqual(self.gate([unit]), [])
        self.assertTrue(any("outside verified source pages" in problem
                            for problem in self.gate([unit | {"page": 8}])))

    def test_unrecognised_extraction_stamp_is_rejected(self):
        self.document()
        problems = self.gate([self.unit() | {"ruleset_version": "v99.0.0"}])
        self.assertTrue(any("ruleset_version 'v99.0.0' not in" in p for p in problems))

    def test_every_unit_is_bound_to_chapter_even_after_document_cached(self):
        self.document()
        units = [self.unit(), self.unit(8, "ev_fixture_other_chapter")]
        problems = self.gate(units)
        self.assertEqual(problems, [
            "ev_fixture_other_chapter: page 8 is outside verified source pages 4-6"
        ])

    def test_invalid_document_is_rejected_for_every_cached_unit(self):
        self.document(reference=True)
        problems = self.gate([self.unit(), self.unit(8, "ev_fixture_other")])
        self.assertEqual(sum("source document identity hold" in p for p in problems), 2)

    def test_supplementary_quote_cannot_borrow_from_another_chapter(self):
        self.document()
        for quote_key, page_key in (("justification_quote", "justification_page"),
                                   ("selection_justification", "selection_justification_page")):
            with self.subTest(field=page_key):
                unit = self.unit()
                unit.update({quote_key: QUOTE, page_key: 8})
                self.assertTrue(any(f"{page_key} 8 is outside" in p for p in self.gate([unit])))

    def test_chapter_identity_does_not_bypass_hash_doi_or_quote_checks(self):
        self.document()
        self.assertTrue(any("hash differs" in p for p in self.gate(
            [self.unit()], hash_override="0" * 40)))
        self.assertTrue(any("DOI is not verified" in p for p in self.gate(
            [self.unit()], verified="false")))
        unit = self.unit()
        unit["quote"] = QUOTE.replace("20%", "25%")
        self.assertTrue(any("quote not verbatim" in p for p in self.gate([unit])))


if __name__ == "__main__":
    unittest.main()
