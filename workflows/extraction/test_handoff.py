import csv
from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import handoff


class HandoffTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.temp = Path(t.name)
        self.unit = {
            "evidence_id": "old",
            "source_id": "paper",
            "variable": "rain",
            "page": 2,
            "quote": "Rainfall at example site.",
            "relationship": {"unit": "mm"},
            "reviewer_ok": False,
        }
        self.ev = self.temp / "ev.csv"
        with self.ev.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self.unit)
            writer.writeheader()
            writer.writerow(
                self.unit | {"relationship": '{"unit":"mm"}', "reviewer_ok": "true"}
            )

    def test_registered_source_replay_keeps_live_review(self):
        before = self.ev.read_bytes()
        handoff.check_replays(self.ev, [self.unit])
        self.assertEqual(before, self.ev.read_bytes())

    def test_changed_or_missing_scientific_field_is_held(self):
        for changed in (
            self.unit | {"quote": "Changed"},
            {k: v for k, v in self.unit.items() if k != "relationship"},
        ):
            with self.assertRaisesRegex(ValueError, "correction"):
                handoff.check_replays(self.ev, [changed])

    def test_archived_check_returns_only_original_fields_and_reports_changes(self):
        message = io.StringIO()
        with redirect_stdout(message):
            (stored,) = handoff.check_replays(
                self.ev,
                [self.unit | {"relationship": None, "page": 3}],
                check_existing=True,
            )
        self.assertEqual(
            stored, {k: v for k, v in self.unit.items() if k != "reviewer_ok"}
        )
        self.assertIn("page, relationship", message.getvalue())
        self.assertIn("held", message.getvalue())
        with self.assertRaisesRegex(ValueError, "no stored row"):
            handoff.check_replays(
                self.ev, [self.unit | {"evidence_id": "new"}], check_existing=True
            )

    def test_renamed_duplicate_held(self):
        with self.assertRaisesRegex(ValueError, "same passage"):
            handoff.check_replays(self.ev, [self.unit | {"evidence_id": "invented"}])

    def test_quote_extension_and_shortening_hold_renamed_unit(self):
        long_quote = "Rainfall at example site. Bench terraces can trap sediment."
        changed = self.unit | {"evidence_id": "invented", "quote": long_quote}
        with self.assertRaisesRegex(ValueError, "overlapping passage"):
            handoff.check_replays(self.ev, [changed])
        self.assertEqual(
            handoff.overlap(long_quote, self.unit["quote"]), "overlapping passage"
        )
        handoff.check_replays(self.ev, [changed | {"page": 3}])
        handoff.check_replays(
            self.ev,
            [changed | {"quote": "Water availability was measured twice annually."}],
        )

    def hazard_pair(self, *, scalar=False):
        # Invented source and figures: regression fixtures, never evidence.
        common = dict(
            source_id="fixture_shelter", nbs_id="agroforestry",
            suitability_family_id="agroforestry__wind_shelter",
            variable="crop_yield", use_role="nbs_effect",
            claim_scope="practice_technology", locator_type="page", page=1,
            quote="Yield gains were 17-18% in dry years and 13-15% in normal years.",
            attribution="Fixture trial",
        )
        normal = {"value": 13} if scalar else {"low": 13, "high": 15}
        hazard = {"value": 18} if scalar else {"low": 17, "high": 18}
        relationship = dict(metric="pct_change", unit="percent", framing="presence",
                            design="observational")
        context = dict(country=["XXX"], practice_as_described="Fixture shelterbelt")
        increment = common | dict(
            evidence_id="fixture_increment",
            relationship=relationship | dict(
                derivation=dict(rule="t3t6_hazard_year_increment",
                                hazard=hazard, normal=normal),
                **({"magnitude": 5} if scalar else
                   {"magnitude_low": 2, "magnitude_high": 5}),
            ),
            context=context | dict(hazard_type="drought", normal_year_reference="present"),
        )
        reference = common | dict(
            evidence_id="fixture_reference",
            relationship=relationship | (
                {"magnitude": 13} if scalar else
                {"magnitude_low": 13, "magnitude_high": 15}
            ),
            context=context | dict(note="Ordinary-year reference"),
        )
        return increment, reference

    def store_fixture(self, unit):
        with self.ev.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=unit)
            writer.writeheader()
            writer.writerow({k: json.dumps(v) if isinstance(v, (dict, list)) else v
                             for k, v in unit.items()})

    def test_hazard_increment_and_reference_pass_in_either_order(self):
        for scalar in (False, True):
            pair = self.hazard_pair(scalar=scalar)
            for units in (pair, pair[::-1]):
                with self.subTest(scalar=scalar, first=units[0]["evidence_id"]):
                    before_units, before_register = deepcopy(units), self.ev.read_bytes()
                    handoff.check_replays(self.ev, units)
                    self.assertEqual(units, before_units)
                    self.assertEqual(self.ev.read_bytes(), before_register)

    def test_hazard_pair_accepts_existing_csv_member_in_either_order(self):
        pair = self.hazard_pair()
        for stored, new in (pair, pair[::-1]):
            with self.subTest(stored=stored["evidence_id"]):
                self.store_fixture(stored)
                before = self.ev.read_bytes()
                handoff.check_replays(self.ev, [new])
                self.assertEqual(self.ev.read_bytes(), before)

    def test_hazard_pair_still_refuses_renamed_duplicates(self):
        pair = self.hazard_pair()
        for member in pair:
            duplicate = member | {"evidence_id": "renamed"}
            for units in ([member, duplicate], [*pair, duplicate]):
                with self.subTest(duplicate=member["evidence_id"], size=len(units)):
                    with self.assertRaisesRegex(ValueError, "same passage"):
                        handoff.check_replays(self.ev, units)
            self.store_fixture(member)
            with self.assertRaisesRegex(ValueError, "same passage"):
                handoff.check_replays(self.ev, [duplicate])
            # Restore the unrelated register for the next fixture.
            self.store_fixture(self.unit)

    def test_hazard_pair_requires_valid_derivation_and_matching_reference(self):
        cases = (
            (0, "relationship", {"magnitude_high": 6}),
            (0, "relationship", {"derivation": {"rule": "other"}}),
            (0, "relationship", {"derivation": None}),
            (0, "context", {"normal_year_reference": "absent"}),
            (0, "context", {"hazard_type": ""}),
            (1, "relationship", {"magnitude_high": 16}),
            (1, "relationship", {"magnitude": 14}),
            (1, "relationship", {"magnitude_low": True}),
            (1, "relationship", {"metric": "absolute"}),
            (1, "relationship", {"unit": "kg/ha"}),
            (1, "context", {"hazard_type": "drought"}),
            (1, "context", {"normal_year_reference": "present"}),
            (1, "context", {"country": ["YYY"]}),
        )
        for index, field, changes in cases:
            units = deepcopy(self.hazard_pair())
            units[index][field].update(changes)
            with self.subTest(index=index, field=field, changes=changes):
                with self.assertRaisesRegex(ValueError, "same passage"):
                    handoff.check_replays(self.ev, units)

    def test_hazard_pair_does_not_exempt_partial_quotes_or_other_studies(self):
        for change in (
            {"quote": self.hazard_pair()[1]["quote"] + " A separate result followed."},
            {"attribution": "Another trial"},
        ):
            increment, reference = self.hazard_pair()
            reference.update(change)
            with self.subTest(change=change):
                with self.assertRaisesRegex(ValueError, "passage"):
                    handoff.check_replays(self.ev, [increment, reference])

    def test_dry_run_isolated_from_supplied_checkout(self):
        engine = self.temp / "engine"
        for path in handoff.INPUTS:
            target = engine / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(
                self.ev.read_bytes() if path == handoff.EV else b"untouched"
            )
        script = engine / "scripts/ingest-effects-staging.py"
        script.parent.mkdir()
        script.write_text(
            "import sys\nfrom pathlib import Path\n"
            "assert '--dry-run' in sys.argv and '--allow-structural' in sys.argv\n"
            "root = Path(sys.argv[sys.argv.index('--root') + 1])\n"
            "assert root.resolve() == Path.cwd().resolve()\n"
            f"(root / {handoff.EV!r}).write_text('mutated scratch')\n"
            "raise SystemExit(7)\n"
        )
        staging = self.temp / "staged.json"
        staging.write_text(json.dumps([self.unit]))
        corpus = self.temp / "cache"
        corpus.mkdir()
        result = handoff.check(engine, staging, corpus, ["--allow-structural"])
        self.assertEqual(result, 7)
        self.assertEqual((engine / handoff.EV).read_bytes(), self.ev.read_bytes())
        self.assertEqual(json.loads(staging.read_bytes()), [self.unit])
        self.assertEqual(list(corpus.iterdir()), [])
        # The content-only mode calls gate(), never the intake writer script.
        package = engine / "src/nbs_ruralscan/schema_tools"
        package.mkdir(parents=True)
        (package.parent / "__init__.py").touch()
        (package / "__init__.py").touch()
        (package / "evidence_intake.py").write_text(
            "class EvidenceIntakePaths:\n"
            "    @staticmethod\n    def from_root(root, *, corpus): return root\n"
            "def gate(units, roles, *, paths):\n"
            "    assert 'structural_suitability' in roles and units[0]['quote'] == 'Changed.'\n"
            "    return []\n"
        )
        staging.write_text(json.dumps([self.unit | {"quote": "Changed."}]))
        self.assertEqual(
            handoff.check(
                engine, staging, corpus, ["--allow-structural"], validate_only=True
            ),
            0,
        )
        # Historical replay must validate the stored scope, even when the proposal changes it.
        with patch(
            "submissions.family_hierarchy.intake_family_bytes",
            return_value=b"untouched",
        ) as families:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    handoff.check(
                        engine,
                        staging,
                        corpus,
                        ["--allow-structural"],
                        check_existing=True,
                    ),
                    7,
                )
            self.assertEqual(families.call_args.args[1][0]["quote"], self.unit["quote"])
        with self.assertRaisesRegex(ValueError, "scope option"):
            handoff.check(engine, staging, corpus, ["--run-id=bad"])

    def test_engine_option_and_older_name(self):
        for option in ("--engine", "--ciat"):
            argv = ["handoff.py", option, "/e", "--staging", "/s", "--corpus-dir", "/c"]
            with patch("sys.argv", argv), patch.object(
                handoff, "check", return_value=0
            ) as check:
                self.assertEqual(handoff.main(), 0)
            self.assertEqual(check.call_args.args[0], Path("/e"))


if __name__ == "__main__":
    unittest.main()
