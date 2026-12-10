import csv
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

    def hazard_year_units(self):
        quote = "Yield rose 27 to 52 percent in drought years and 13 to 26 percent otherwise."
        derived = self.unit | {
            "evidence_id": "derived",
            "quote": quote,
            "relationship": {
                "metric": "pct_change",
                "magnitude_low": 1,
                "magnitude_high": 39,
                "derivation": {
                    "rule": "t3t6_hazard_year_increment",
                    "hazard": {"low": 27, "high": 52},
                    "normal": {"low": 13, "high": 26},
                },
            },
        }
        plain = self.unit | {
            "evidence_id": "plain",
            "quote": quote,
            "relationship": {
                "metric": "pct_change",
                "magnitude": None,
                "magnitude_low": 13.0,
                "magnitude_high": 26,
                "derivation": None,
            },
        }
        return derived, plain

    def test_hazard_year_pair_may_share_a_passage(self):
        derived, plain = self.hazard_year_units()
        handoff.check_replays(self.ev, [derived, plain])
        handoff.check_replays(self.ev, [plain, derived])
        shorter = plain | {"quote": "13 to 26 percent otherwise."}
        self.assertEqual(
            handoff.overlap(derived["quote"], shorter["quote"]), "overlapping passage"
        )
        handoff.check_replays(self.ev, [derived, shorter])

        single = derived | {
            "relationship": derived["relationship"]
            | {
                "derivation": {
                    "rule": "t3t6_hazard_year_increment",
                    "hazard": {"value": 30},
                    "normal": {"value": 12},
                }
            }
        }
        handoff.check_replays(
            self.ev,
            [
                single,
                plain | {"relationship": {"metric": "pct_change", "magnitude": 12}},
            ],
        )

    def test_hazard_year_pair_recognised_against_stored_row(self):
        derived, plain = self.hazard_year_units()
        for stored, staged in ((derived, plain), (plain, derived)):
            with self.ev.open("a", newline="") as f:
                csv.DictWriter(f, fieldnames=self.unit).writerow(
                    stored
                    | {
                        "evidence_id": f"stored_{stored['evidence_id']}",
                        "page": 9 if stored is derived else 10,
                        "relationship": json.dumps(stored["relationship"]),
                    }
                )
            handoff.check_replays(
                self.ev, [staged | {"page": 9 if stored is derived else 10}]
            )

    def test_other_shared_passages_stay_held(self):
        derived, plain = self.hazard_year_units()
        relationship = plain["relationship"]
        cases = {
            "normal-year figures differ": [
                derived,
                plain | {"relationship": relationship | {"magnitude_low": 14}},
            ],
            "metric differs": [
                derived,
                plain | {"relationship": relationship | {"metric": "absolute"}},
            ],
            "two derived findings": [derived, derived | {"evidence_id": "again"}],
            "two plain findings": [plain, plain | {"evidence_id": "again"}],
            "second companion": [derived, plain, plain | {"evidence_id": "again"}],
            "another rule": [
                derived
                | {
                    "relationship": derived["relationship"]
                    | {
                        "derivation": {
                            "rule": "other",
                            "normal": {"low": 13, "high": 26},
                        }
                    }
                },
                plain,
            ],
            "figures are not numbers": [
                derived
                | {
                    "relationship": derived["relationship"]
                    | {
                        "derivation": {
                            "rule": "t3t6_hazard_year_increment",
                            "hazard": {"value": 30},
                            "normal": {"value": True},
                        }
                    }
                },
                plain | {"relationship": {"metric": "pct_change", "magnitude": True}},
            ],
        }
        for label, units in cases.items():
            with (
                self.subTest(label),
                self.assertRaisesRegex(ValueError, "same passage"),
            ):
                handoff.check_replays(self.ev, units)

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
