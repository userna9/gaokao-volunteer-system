import unittest
from collections import Counter

from common import ROOT, make_dataset

import sys
sys.path.insert(0, ROOT)

from src.legacy.config import SOLVER
from src.legacy.constraints import filter_eligible_groups
from src.legacy.models import Candidate
from src.legacy.solver import generate_schemes


class TestSolver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = make_dataset()
        cls.c = Candidate(25000, 570, ["物理", "化学", "生物"], "示例省", "本科批",
                          single_scores={"数学": 120, "外语": 120})
        cls.res = filter_eligible_groups(cls.ds, cls.c)
        cls.schemes = generate_schemes(cls.ds, cls.res.eligible, 25000, SOLVER)

    def test_counts(self):
        self.assertEqual(len(self.schemes), 3)
        s = self.schemes[0]
        tiers = Counter(i.tier for i in s.items)
        self.assertEqual(tiers["冲"], 6)
        self.assertEqual(tiers["稳"], 12)
        self.assertEqual(tiers["保"], 8)
        self.assertEqual(len(s.items), 26)

    def test_no_duplicate(self):
        for s in self.schemes:
            ids = [i.group_id for i in s.items]
            self.assertEqual(len(ids), len(set(ids)))

    def test_diversity(self):
        for s in self.schemes:
            cities = Counter(i.city for i in s.items)
            self.assertLessEqual(max(cities.values()), SOLVER.max_same_city)
            provinces = Counter(i.province for i in s.items)
            self.assertLessEqual(max(provinces.values()), SOLVER.max_same_province)

    def test_ordering(self):
        order = {"冲": 0, "稳": 1, "保": 2}
        for s in self.schemes:
            tiers = [i.tier for i in s.items]
            self.assertEqual(tiers, sorted(tiers, key=order.get))

    def test_probability_in_bucket(self):
        for s in self.schemes:
            for i in s.items:
                if i.tier == "冲":
                    self.assertTrue(0.15 <= i.prob < 0.45, i)
                elif i.tier == "稳":
                    self.assertTrue(0.45 <= i.prob < 0.85, i)
                else:
                    self.assertGreaterEqual(i.prob, 0.85, i)


if __name__ == "__main__":
    unittest.main()
