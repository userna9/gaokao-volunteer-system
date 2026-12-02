import unittest

from common import ROOT, make_dataset

import sys
sys.path.insert(0, ROOT)

from src.legacy.rank_matching import equivalent_score, rank_to_score, score_to_rank


class TestRankMatching(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = make_dataset()

    def test_monotonic(self):
        s_high = rank_to_score(self.ds.score_rank, 2025, 1000)
        s_low = rank_to_score(self.ds.score_rank, 2025, 50000)
        self.assertGreater(s_high, s_low)

    def test_roundtrip(self):
        for rank in (5000, 18000, 50000):
            for year in (2019, 2025):
                s = rank_to_score(self.ds.score_rank, year, rank)
                r = score_to_rank(self.ds.score_rank, year, s)
                self.assertLess(abs(r - rank) / rank, 0.05)

    def test_equivalent_score(self):
        e = equivalent_score(self.ds.score_rank, 2020, 18000)
        self.assertTrue(0 < e < 750)


if __name__ == "__main__":
    unittest.main()
