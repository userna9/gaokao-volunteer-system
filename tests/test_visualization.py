import sys
import unittest

from common import ROOT

sys.path.insert(0, ROOT)

from src.legacy.visualization import line_chart_categorical, yearly_score_series


class _Rec:
    def __init__(self, year, score):
        self.year = year
        self.min_score = score


class TestVisualization(unittest.TestCase):
    def test_ragged_years_aligned(self):
        """各院校年份数不一致时，按统一年份轴对齐后不应越界。"""
        named = [
            ("A", [_Rec(2019, 500), _Rec(2020, 510)]),
            ("B", [_Rec(2018, 480), _Rec(2019, 490), _Rec(2020, 500), _Rec(2022, 520)]),
            ("C", [_Rec(2017, 470)]),
        ]
        years = sorted({r.year for _, recs in named for r in recs})
        series = yearly_score_series(named, years)
        svg = line_chart_categorical("t", years, series, "最低分")
        self.assertIn("<svg", svg)
        for _, vals, _ in series:
            self.assertEqual(len(vals), len(years))

    def test_series_longer_than_axis_no_crash(self):
        """序列比 X 轴更长时也不应崩溃（防御性）。"""
        svg = line_chart_categorical("t", [2019, 2020],
                                     [("A", [1.0, 2.0, 3.0, 4.0], "#000")], "y")
        self.assertIn("<svg", svg)


if __name__ == "__main__":
    unittest.main()
