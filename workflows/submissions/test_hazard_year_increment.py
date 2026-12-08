"""Check the hazard-year benefit rule in the engine this repository runs.

Method decision ``t3t6_hazard_year_increment``: when a source reports the same practice
and outcome in a hazard year and in normal years, the hazard benefit is the hazard-year
effect minus the normal-year effect. That difference is the one magnitude allowed to be
absent from the quote, and only when the relationship records both source figures and
the stored value reproduces exactly.

The quote and source below are invented for the test. They are not evidence.
"""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import local_engine  # noqa: E402

PACKAGE = "nbs_ruralscan"
RULE = "t3t6_hazard_year_increment"
QUOTE = (
    "shelterbelts increase yields of winter barley by 17-18% in dry years "
    "and 13-15% in normal years"
)
CTX = {"normal_year_reference": "present", "hazard_type": "drought"}
EID = "ev_fixture_hazard_year"


def rel(**over):
    base = {
        "metric": "pct_change",
        "direction": "positive",
        "outcome_raw": "barley yield gain larger in dry years than in normal years",
        "magnitude_low": 2,
        "magnitude_high": 5,
        "derivation": {
            "rule": RULE,
            "hazard": {"low": 17, "high": 18},
            "normal": {"low": 13, "high": 15},
        },
    }
    base.update(over)
    return base


class LocalEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.engine = local_engine.materialize(Path(cls.tmp.name).resolve() / "engine")

        # Other suites load the same package from their own short-lived copies.
        def unload():
            return {
                name: sys.modules.pop(name)
                for name in list(sys.modules)
                if name == PACKAGE or name.startswith(PACKAGE + ".")
            }

        previous = unload()
        cls.addClassCleanup(sys.modules.update, previous)
        cls.addClassCleanup(unload)
        source = str(cls.engine / "src")
        sys.path.insert(0, source)
        cls.addClassCleanup(sys.path.remove, source)
        from nbs_ruralscan.schema_tools import check_numbers, evidence_intake

        cls.numbers = check_numbers
        cls.intake = evidence_intake


class Arithmetic(LocalEngine):
    def missing(self, relationship, quote=QUOTE):
        """Relationship numbers the quote does not contain, as the intake gate reads them."""
        quoted = self.numbers._nums(quote)
        return sorted(
            n
            for n in self.numbers._rel_nums(json.dumps(relationship))
            if n not in quoted
            and not (self.numbers._floats({n}) & self.numbers._floats(quoted))
        )

    def test_conservative_range_difference_passes(self):
        r = rel()
        self.assertEqual(self.numbers.derivation_problems(r, CTX), [])
        self.assertEqual(self.missing(r), [])

    def test_single_values_use_magnitude(self):
        r = rel(
            derivation={
                "rule": RULE,
                "hazard": {"value": 18},
                "normal": {"value": 13.5},
            },
            magnitude=4.5,
        )
        del r["magnitude_low"], r["magnitude_high"]
        self.assertEqual(self.numbers.derivation_problems(r, CTX), [])
        self.assertEqual(self.missing(r, QUOTE + " (mean 13.5)"), [])

    def test_value_that_does_not_reproduce_fails_and_is_not_exempt(self):
        r = rel(magnitude_high=4)
        self.assertTrue(
            any(
                "does not reproduce" in p for p in self.numbers.derivation_arithmetic(r)
            )
        )
        self.assertIn("4", self.missing(r))

    def test_endpoint_by_endpoint_difference_is_not_the_rule(self):
        # 17 - 13 and 18 - 15 understate the spread of the two ranges.
        self.assertTrue(
            self.numbers.derivation_arithmetic(rel(magnitude_low=4, magnitude_high=3))
        )

    def test_source_figures_must_be_in_quote(self):
        r = rel(
            derivation={
                "rule": RULE,
                "hazard": {"low": 17, "high": 19},
                "normal": {"low": 13, "high": 15},
            },
            magnitude_high=6,
        )
        self.assertEqual(self.numbers.derivation_arithmetic(r), [])
        self.assertEqual(self.missing(r), ["19"])

    def test_context_required(self):
        problems = self.numbers.derivation_problems
        self.assertTrue(
            any(
                "normal_year_reference" in p
                for p in problems(rel(), {"hazard_type": "drought"})
            )
        )
        self.assertTrue(
            any(
                "hazard_type" in p
                for p in problems(rel(), {"normal_year_reference": "present"})
            )
        )

    def test_wrong_rule_and_shape_rejected(self):
        arithmetic = self.numbers.derivation_arithmetic
        other = rel()
        other["derivation"] = {**other["derivation"], "rule": "other"}
        self.assertTrue(arithmetic(other))
        self.assertTrue(arithmetic(rel(derivation={"rule": RULE})))
        self.assertTrue(arithmetic(rel(metric="narrative")))

    def test_extra_derived_field_rejected(self):
        self.assertTrue(self.numbers.derivation_arithmetic(rel(magnitude=3)))

    def test_without_derivation_unchanged(self):
        r = rel()
        del r["derivation"]
        self.assertEqual(self.numbers.derivation_problems(r, CTX), [])
        self.assertEqual(self.missing(r), ["2", "5"])


class IntakeGate(LocalEngine):
    """The gate the register writer runs applies the rule to a submitted finding."""

    def problems(self, relationship, context=CTX):
        with TemporaryDirectory() as corpus:
            paths = self.intake.EvidenceIntakePaths.from_root(
                self.engine, corpus=Path(corpus)
            )
            unit = dict(
                evidence_id=EID,
                source_id="fixture_shelterbelt_review",
                nbs_id="agroforestry",
                suitability_family_id="agroforestry__planted_silvoarable",
                variable="crop_yield",
                use_role="nbs_effect",
                evidence_type="literature_relationship",
                claim_basis="cited_secondary",
                attribution="Fixture trial cited by the fixture review",
                claim_scope="practice_technology",
                extraction_confidence="medium",
                locator_type="page",
                page=1,
                quote=QUOTE,
                relationship={
                    "strength_class": "slight",
                    "unit": "percent",
                    "framing": "presence",
                    "significance": "not_reported",
                    "design": "observational",
                    "direction_cue": "increase yields",
                }
                | relationship,
                context={"practice_as_described": "Shelterbelts beside barley fields"}
                | context,
                ruleset_version="v1.10.1",
                raw_name="winter barley yield by year type",
            )
            found = self.intake.gate([unit], {"nbs_effect"}, paths=paths)
        # The invented source is not registered, so the gate also reports that. Those
        # lines show the finding was read as far as the checks under test.
        self.assertIn(f"{EID}: no cached PDF for fixture_shelterbelt_review", found)
        self.assertFalse([p for p in found if "invalid evidence unit" in p], found)
        return [
            p.removeprefix(f"{EID}: ")
            for p in found
            if "derivation" in p or "numbers not in quote" in p
        ]

    def test_reproducible_difference_is_accepted(self):
        self.assertEqual(self.problems(rel()), [])

    def test_difference_that_does_not_reproduce_is_refused(self):
        found = self.problems(rel(magnitude_low=4, magnitude_high=3))
        self.assertTrue(
            any(p.startswith("derivation magnitude_low=4 does not") for p in found),
            found,
        )
        self.assertTrue(any(p.startswith("numbers not in quote") for p in found), found)

    def test_missing_normal_year_reference_is_refused(self):
        found = self.problems(rel(), {"hazard_type": "drought"})
        self.assertEqual(len(found), 1, found)
        self.assertIn("needs context.normal_year_reference = 'present'", found[0])

    def test_unquoted_number_without_a_recorded_calculation_is_still_refused(self):
        plain = rel()
        del plain["derivation"]
        found = self.problems(plain)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("numbers not in quote ['2', '5']"), found)


if __name__ == "__main__":
    unittest.main()
