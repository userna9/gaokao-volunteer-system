import sys
import unittest

from common import ROOT

sys.path.insert(0, ROOT)

from src.legacy.secnotes import parse_subject


class TestSecnotes(unittest.TestCase):
    def test_physics_track(self):
        self.assertEqual(parse_subject("04 化学", "物理类"), "物理+化学")
        self.assertEqual(parse_subject("02 不限", "物理类"), "物理")

    def test_history_track(self):
        self.assertEqual(parse_subject("06 不限", "历史类"), "历史")
        self.assertEqual(parse_subject("03 政治", "历史类"), "历史+政治")

    def test_comprehensive(self):
        self.assertEqual(parse_subject("03 物理＋化学", "综合"), "物理+化学")
        self.assertEqual(parse_subject("01 不限", "综合"), "不限")
        self.assertEqual(parse_subject("02 2.0", "综合"), "不限")


if __name__ == "__main__":
    unittest.main()
