"""Pending forest scoping convention: arithmetic and state checks, not calibration."""
import copy
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from t4_synthesis import override_candidates, profiles


class ForestMoisture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.row = next(r for r in override_candidates.records(override_candidates.DEFAULT)
                       if r['id'] == 'forest_restoration__native_forest_woodland__climate_fallback_v1')
        cls.context = dict(nbs_id='forest_restoration', family_id='forest_restoration__active_planting',
                           subpractice_id='reforestation', pathway='planted', host_state='present',
                           legal_state='clear', water_context='ordinary_rainfed')

    def evaluate(self, ai, monthly=None, **context):
        return profiles.evaluate_candidate(self.row,
            dict(ai=ai, monthly_tas=[25]*12 if monthly is None else monthly), self.context | context)

    def test_exact_anchors_and_midpoint(self):
        for ai, expected in [(.05, .2), (.10, .5), (.20, .8)]:
            with self.subTest(ai=ai):
                out = self.evaluate(ai)
                self.assertAlmostEqual(out['score'], expected, places=12)
                self.assertFalse(self.row['activate'])
                self.assertEqual(self.row['status'], 'pending')
                self.assertIsNone(out['area_ha'])

    def test_hyperarid_tail_zero_and_no_hidden_dry_cutoff(self):
        last = -1
        for ai in [0, .001, .01, .03, .04999, .05, .05001, .1, .19999, .2, .20001]:
            out = self.evaluate(ai)
            self.assertAlmostEqual(out['score'], ai*ai/(ai*ai+.01), places=12)
            self.assertGreater(out['score'], last)
            self.assertFalse(out['screen_reasons'])
            self.assertIsNone(out['area_ha'])
            last = out['score']
        self.assertFalse(any(s['input']=='ai' for s in self.row['profile']['screens']))

    def test_native_dry_woodland_not_excluded_at_dryland_boundary(self):
        for ai in [.3, .5, .64999, .65, .65001]:
            out = self.evaluate(ai)
            self.assertGreaterEqual(out['score'], .9 - 1e-12)
            self.assertFalse(out['screen_reasons'])
        self.assertLess(abs(self.evaluate(.64999)['score']-self.evaluate(.65001)['score']), .001)

    def test_missing_moisture_stays_unknown(self):
        out = self.evaluate(None)
        self.assertIsNone(out['score'])
        self.assertEqual(out['state'], 'unknown_climate')

    def test_cold_cannot_be_rescued_by_wetness_or_missing_moisture(self):
        for ai in [None, .2, 1.0]:
            out = self.evaluate(ai, [-20]*12)
            self.assertEqual(out['state'], 'outside_default_component_screen')
            self.assertIn('cold_duration_below_30d', out['screen_reasons'])
            self.assertIsNone(out['area_ha'])

    def test_refuge_is_conditional_not_automatic_rainfed_opportunity(self):
        out = self.evaluate(.01, water_context='mapped_potential_refuge', water_evidence_ref='synthetic-reviewed-context')
        self.assertEqual(out['state'], 'conditional_water_pathway_unscored')
        self.assertIsNone(out['score'])
        self.assertIsNone(out['area_ha'])

    def test_independent_gate_failure_and_unknown_are_preserved(self):
        # Synthetic host states, not an inferred natural-habitat spatial binding.
        blocked = self.evaluate(.5, host_state='absent')
        self.assertEqual(blocked['state'], 'excluded_existing_gate')
        unknown = self.evaluate(.5, host_state='unknown')
        self.assertEqual(unknown['state'], 'climate_pass_host_or_legal_unresolved')
        for out in [blocked, unknown]:
            self.assertIsNone(out['area_ha'])

    def test_all_scoped_native_recovery_pathways_share_only_climate_convention(self):
        for scope in self.row['profile']['scope']:
            for subpractice in scope['subpractice_ids']:
                out = self.evaluate(.1, family_id=scope['family_id'], subpractice_id=subpractice,
                                    pathway=scope['pathways'][0])
                self.assertAlmostEqual(out['score'], .5)

    def test_afforestation_plantation_protection_and_farmland_fmnr_outside_scope(self):
        for context in [dict(subpractice_id='afforestation'),
                        dict(family_id='forest_restoration__plantation', subpractice_id='plantation_forestry'),
                        dict(family_id='forest_restoration__protection_cbfm', subpractice_id='forest_protection'),
                        dict(nbs_id='agroforestry', family_id='agroforestry__regeneration_farmland',
                             subpractice_id='fmnr', pathway='regeneration')]:
            out = self.evaluate(.2, **context)
            self.assertEqual(out['state'], 'outside_review_scope')
            self.assertIsNone(out['score'])

    def test_invalid_ai_cannot_be_clipped_into_support(self):
        for value in [-.01, True, math.nan, math.inf]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.evaluate(value)

    def test_cannot_activate_or_claim_acceptance(self):
        for key, value in [('activate', True), ('status', 'accepted')]:
            row = copy.deepcopy(self.row)
            row[key] = value
            with self.assertRaises(ValueError):
                profiles.validate_candidate(row)


if __name__ == '__main__':
    unittest.main()
