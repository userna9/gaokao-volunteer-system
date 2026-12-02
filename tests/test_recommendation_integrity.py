"""Regressions for the Hunan 508-point report and lost admission scope."""
import math
from pathlib import Path
from types import SimpleNamespace
import unittest

from common import ROOT
from fastapi import HTTPException
from src import api
from src.legacy.input_basis import resolve_input
from src.legacy.models import AdmissionRecord
from src.legacy.probability import estimate_probability
from src.legacy.solver import rate_groups


class RecommendationIntegrityTests(unittest.TestCase):
    def request(self, **kw):
        return api.PlanRequest(province='gaokao_cn:湖南', subjects=['物理', '化学', '生物'],
                               score=508, exam_year=2026, **kw)

    def test_score_only_uses_exact_official_cohort(self):
        metric, value, result = resolve_input(self.request(), {'province': '湖南', 'metric': 'rank'}, Path(ROOT))
        self.assertEqual(metric, 'rank')
        self.assertEqual(value, 94177)
        self.assertEqual((result['official_rank']['low'], result['official_rank']['high']), (93014, 94177))
        self.assertEqual(result['rank_origin'], 'official_score_segment')

    def test_conflicting_ten_thousand_rank_is_rejected(self):
        with self.assertRaises(HTTPException) as caught:
            resolve_input(self.request(rank=10000), {'province': '湖南', 'metric': 'rank'}, Path(ROOT))
        self.assertEqual(caught.exception.status_code, 422)
        self.assertIn('93014', caught.exception.detail)

    def test_no_default_rank_is_fabricated(self):
        self.assertIsNone(api.PlanRequest().rank)
        with self.assertRaises(HTTPException):
            resolve_input(api.PlanRequest(), {'province': '湖南', 'metric': 'rank'}, Path(ROOT))

    def test_missing_year_never_uses_another_year(self):
        req = self.request().model_copy(update={'exam_year': 2001})
        with self.assertRaises(HTTPException):
            resolve_input(req, {'province': '湖南', 'metric': 'rank'}, Path(ROOT))

    def test_one_year_never_means_certain_admission(self):
        rec = AdmissionRecord('g', 2025, 500, 100000, 0)
        for mode, value in [('rank', 90000), ('score', 508)]:
            est = estimate_probability([rec], value, 'g', mode)
            self.assertEqual(est.sample_size, 1)
            self.assertTrue(math.isnan(est.prob))

    def test_plot_and_list_use_the_same_estimate(self):
        recs = [AdmissionRecord('g', y, s, r, 0) for y, s, r in
                [(2024, 500, 100000), (2025, 510, 90000)]]
        ds = SimpleNamespace(records_for_group=lambda _: recs)
        item = SimpleNamespace(group_id='g', college_name='test', group_name='g')
        estimate = estimate_probability(recs, 94177, 'g', 'rank')
        plot = api._probability(ds, item, 'rank', 94177)
        self.assertAlmostEqual(plot['mark'][1], estimate.prob, places=4)

    def test_reused_group_code_does_not_mix_history_and_physics(self):
        ds = api.get_dataset('gaokao_cn:湖南')
        groups = [ds.get_group(g) for g in ds._group_by_id if g.startswith('S44-本科批-(105)~')]
        self.assertEqual({g.category for g in groups}, {'物理类', '历史类'})
        histories = {g.category: [r.year for r in ds.records_for_group(g.group_id)] for g in groups}
        self.assertEqual(histories['物理类'], [2024])
        self.assertEqual(histories['历史类'], [2025])

    def test_special_programs_are_not_unconditional_safety_choices(self):
        ds = api.get_dataset('secnotes:湖南')
        for gid in ds._group_by_id:
            if gid.startswith(('hunan-11415-313~', 'hunan-10589-218~')):
                self.fail('A national-special/cooperation group escaped the ordinary-only scope')

    def test_hunan_508_pool_is_physics_recent_and_not_single_year(self):
        ds = api.get_dataset('gaokao_cn:湖南')
        from src.legacy.constraints import filter_eligible_groups
        from src.legacy.models import Candidate
        eligible = filter_eligible_groups(ds, Candidate(94177, 508, ['物理', '化学', '生物'], '湖南')).eligible
        rated = rate_groups(ds, eligible, 94177)
        self.assertGreater(len(rated), 0)
        for r in rated:
            self.assertEqual(r.group.category, '物理类')
            self.assertGreaterEqual(r.estimate.sample_size, 2)
            self.assertEqual(r.reference.year, 2025)
            self.assertNotEqual(r.bucket, '保')
            self.assertLessEqual(94177, r.reference.min_rank * 1.2)


if __name__ == '__main__':
    unittest.main()
