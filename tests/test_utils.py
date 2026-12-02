import unittest

from common import ROOT

import sys
sys.path.insert(0, ROOT)

from src.utils import normal_cdf, physical_matches, subject_matches


class TestUtils(unittest.TestCase):
    def test_normal_cdf(self):
        self.assertAlmostEqual(normal_cdf(0.0), 0.5, places=6)
        self.assertGreater(normal_cdf(1.0), normal_cdf(0.0))
        self.assertLess(normal_cdf(-1.0), normal_cdf(0.0))

    def test_subject_matches(self):
        self.assertTrue(subject_matches("不限", ["物理"]))
        self.assertTrue(subject_matches("物理", ["物理", "化学"]))
        self.assertTrue(subject_matches("物理+化学", ["物理", "化学", "生物"]))
        self.assertFalse(subject_matches("物理+化学", ["物理", "生物"]))
        self.assertTrue(subject_matches("物理或历史", ["物理"]))
        self.assertTrue(subject_matches("物理或历史", ["历史"]))
        self.assertFalse(subject_matches("历史", ["物理", "化学"]))
        self.assertTrue(subject_matches("物理+化学+生物", ["物理", "化学", "生物"]))

    def test_physical_matches(self):
        self.assertTrue(physical_matches("不限", "无"))
        self.assertTrue(physical_matches("色盲", "无"))
        self.assertFalse(physical_matches("色盲", "色盲"))


if __name__ == "__main__":
    unittest.main()
