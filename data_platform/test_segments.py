"""Check official score-table boundaries without supplying unpublished ranks."""
import unittest
from pathlib import Path

from .official import heilongjiang_segments, hunan_segments

ROOT = Path(__file__).resolve().parent.parent / "data_external/official"


class AdditionalSegmentTests(unittest.TestCase):
    def test_hunan_physics_missing_top_is_not_filled(self):
        rows = hunan_segments(ROOT / "hunan_physics_rank_2026.html")
        self.assertEqual(rows[0][:4], (694, 694, 11, 62))
        self.assertFalse(any(low <= 700 <= high for low, high, *_ in rows))
        self.assertEqual(rows[-1][:4], (0, 99, 1533, 300023))

    def test_hunan_history_merged_lower_range_keeps_published_count(self):
        rows = hunan_segments(ROOT / "hunan_history_rank_2026.html")
        self.assertEqual(rows[0][:4], (656, 656, 6, 58))
        self.assertEqual(rows[-1][:4], (0, 99, 1219, 139201))

    def test_heilongjiang_history_top_is_merged_and_bottom_is_omitted(self):
        rows = heilongjiang_segments(ROOT / "heilongjiang_history_rank_2026.xls")
        self.assertEqual(rows[0][:4], (670, 750, 15, 15))
        self.assertEqual(rows[-1][:4], (150, 150, 9, 44608))
        self.assertFalse(any(low <= 149 <= high for low, high, *_ in rows))

    def test_heilongjiang_physics_uses_culture_score_population(self):
        rows = heilongjiang_segments(ROOT / "heilongjiang_physics_rank_2026.xls")
        self.assertEqual(rows[0][:4], (700, 750, 17, 17))
        self.assertEqual(rows[-1][:4], (150, 150, 4, 109811))


if __name__ == "__main__":
    unittest.main()
