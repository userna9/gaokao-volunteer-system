import unittest

from common import ROOT, make_dataset

import sys
sys.path.insert(0, ROOT)

from src.legacy.constraints import filter_eligible_groups
from src.legacy.models import Candidate


class TestConstraints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = make_dataset()

    def test_batch_filter(self):
        c = Candidate(18000, 570, ["物理", "化学", "生物"], "示例省", "本科批")
        res = filter_eligible_groups(self.ds, c)
        for g in res.eligible:
            self.assertEqual(g.batch, "本科批")

    def test_clinical_eligible_for_biology(self):
        c = Candidate(18000, 570, ["物理", "化学", "生物"], "示例省", "本科批",
                      single_scores={"数学": 120, "外语": 120})
        res = filter_eligible_groups(self.ds, c)
        self.assertTrue(any(g.group_name == "临床医学类" for g in res.eligible))

    def test_subject_switch_filters_biology(self):
        c1 = Candidate(18000, 570, ["物理", "化学", "生物"], "示例省", "本科批",
                       single_scores={"数学": 120, "外语": 120})
        c2 = Candidate(18000, 570, ["物理", "化学", "地理"], "示例省", "本科批",
                       single_scores={"数学": 120, "外语": 120})
        r1 = filter_eligible_groups(self.ds, c1)
        r2 = filter_eligible_groups(self.ds, c2)
        self.assertGreater(len(r1.eligible), len(r2.eligible))
        bio = [f for f in r2.filtered if "物理+化学+生物" in f.reason]
        self.assertEqual(len(bio), 7)

    def test_single_subject_filter(self):
        c = Candidate(18000, 570, ["物理", "化学", "生物"], "示例省", "本科批",
                      single_scores={"数学": 50, "外语": 50})
        res = filter_eligible_groups(self.ds, c)
        self.assertTrue(any("单科成绩要求未满足" in f.reason for f in res.filtered))


if __name__ == "__main__":
    unittest.main()
