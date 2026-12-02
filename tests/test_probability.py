import math
import unittest

from common import ROOT, make_dataset

import sys
sys.path.insert(0, ROOT)

from src.legacy.models import AdmissionRecord
from src.legacy.probability import classify_tier, detect_outliers, estimate_probability


class TestProbability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = make_dataset()

    def _mid_group(self):
        for row in self.ds.groups.itertuples():
            recs = self.ds.records_for_group(row.group_id)
            r24 = next((r for r in recs if r.year == 2024), None)
            if r24 and r24.min_rank >= 25000:
                return row.group_id, recs
        return None, []

    def test_outlier_detection(self):
        gid, recs = self._mid_group()
        self.assertIsNotNone(gid)
        mutated = [
            AdmissionRecord(r.group_id, r.year, r.min_score,
                            r.min_rank - 20000 if r.year == 2024 else r.min_rank, r.plan_count)
            for r in recs
        ]
        clean, outliers = detect_outliers(mutated)
        self.assertIn(2024, [o.year for o in outliers])
        self.assertNotIn(2024, [c.year for c in clean])

    def test_probability_bounds(self):
        for row in self.ds.groups.itertuples():
            est = estimate_probability(self.ds.records_for_group(row.group_id), 18000)
            if est.sample_size >= 3 and not math.isnan(est.prob):
                self.assertTrue(0.0 <= est.prob <= 1.0)
                self.assertGreaterEqual(est.prob_high, est.prob_low - 1e-9)

    def test_tier_classification(self):
        self.assertEqual(classify_tier(0.05), "过高风险")
        self.assertEqual(classify_tier(0.30), "冲")
        self.assertEqual(classify_tier(0.60), "稳")
        self.assertEqual(classify_tier(0.90), "保")

    def test_score_mode(self):
        gid = self.ds.groups.iloc[0]["group_id"]
        est = estimate_probability(self.ds.records_for_group(gid), 550, gid, "score")
        self.assertEqual(est.metric, "score")
        self.assertTrue(0.0 <= est.prob <= 1.0)
        self.assertGreaterEqual(est.prob_high, est.prob_low - 1e-9)


if __name__ == "__main__":
    unittest.main()
