import unittest

from common import ROOT, make_dataset

import sys
sys.path.insert(0, ROOT)

from src.legacy.config import SOLVER
from src.legacy.constraints import filter_eligible_groups
from src.legacy.models import Candidate, Scheme, SchemeItem
from src.legacy.risk import review_scheme
from src.legacy.solver import generate_schemes


def _item(tier, prob):
    return SchemeItem(
        group_id="x", college_id="c", college_name="示例大学", group_name="示例组",
        province="示例省", city="示例市", level="普通一本", tier=tier,
        prob=prob, prob_low=prob, prob_high=prob, sample_size=7,
        years=[2019, 2020, 2021, 2022, 2023, 2024, 2025],
        min_ranks=[18000] * 7, min_scores=[570.0] * 7,
    )


class TestRisk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = make_dataset()
        c = Candidate(18000, 570, ["物理", "化学", "生物"], "示例省", "本科批",
                      single_scores={"数学": 120, "外语": 120})
        res = filter_eligible_groups(cls.ds, c)
        cls.schemes = generate_schemes(cls.ds, res.eligible, 18000, SOLVER)

    def test_no_sliding_when_safe_sufficient(self):
        issues = review_scheme(self.schemes[0], self.ds, SOLVER)
        self.assertFalse(any(i.kind == "滑档风险" for i in issues))

    def test_sliding_detected_when_no_safe(self):
        scheme = Scheme("x", [_item("冲", 0.2), _item("稳", 0.6)])
        issues = review_scheme(scheme, self.ds, SOLVER)
        self.assertTrue(any(i.kind == "滑档风险" for i in issues))

    def test_gradient_gap_detected(self):
        scheme = Scheme("x", [
            _item("冲", 0.2), _item("冲", 0.18), _item("冲", 0.16),
            _item("稳", 0.6), _item("稳", 0.55), _item("稳", 0.5),
            _item("保", 0.95), _item("保", 0.96), _item("保", 0.97),
            _item("保", 0.98), _item("保", 0.99),
        ])
        issues = review_scheme(scheme, self.ds, SOLVER)
        self.assertTrue(any(i.kind == "梯度断层" for i in issues))


if __name__ == "__main__":
    unittest.main()
