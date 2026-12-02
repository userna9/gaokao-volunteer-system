import sys
import unittest
from collections import Counter

from common import ROOT, make_dataset

sys.path.insert(0, ROOT)

from src.legacy.config import SOLVER
from src.legacy.constraints import filter_eligible_groups
from src.legacy.models import Candidate
from src.legacy.solver_ortools import compare_solvers, generate_schemes_ortools


class TestOrtools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = make_dataset()
        cls.c = Candidate(25000, 570, ["物理", "化学", "生物"], "示例省", "本科批",
                          single_scores={"数学": 120, "外语": 120})
        cls.res = filter_eligible_groups(cls.ds, cls.c)
        cls.schemes = generate_schemes_ortools(cls.ds, cls.res.eligible, 25000, SOLVER)

    def test_counts(self):
        self.assertEqual(len(self.schemes), 3)
        tiers = Counter(i.tier for i in self.schemes[0].items)
        self.assertEqual(tiers["冲"], 6)
        self.assertEqual(tiers["稳"], 12)
        self.assertEqual(tiers["保"], 8)
        self.assertEqual(len(self.schemes[0].items), 26)

    def test_no_duplicate(self):
        for s in self.schemes:
            ids = [i.group_id for i in s.items]
            self.assertEqual(len(ids), len(set(ids)))

    def test_diversity(self):
        for s in self.schemes:
            cities = Counter(i.city for i in s.items)
            self.assertLessEqual(max(cities.values()), SOLVER.max_same_city)

    def test_compare(self):
        cmp = compare_solvers(self.ds, self.res.eligible, 25000, SOLVER)
        self.assertEqual(cmp["cp_sat"]["items"], 26)
        self.assertEqual(cmp["greedy"]["items"], 26)


if __name__ == "__main__":
    unittest.main()
