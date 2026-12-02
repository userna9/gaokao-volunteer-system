import sys
import unittest

from common import ROOT

sys.path.insert(0, ROOT)

from src.legacy.gaokao_cn import PROVINCE_CODE, parse_subject


class TestGaokaoCn(unittest.TestCase):
    def test_parse_subject(self):
        cases = {
            "不限": "不限",
            "": "不限",
            "物理必选": "物理",
            "历史必选": "历史",
            "地理必选": "地理",
            "思想政治必选": "政治",
            "物理、化学(2科必选)": "物理+化学",
            "物理、化学、生物(3科必选)": "物理+化学+生物",
            "化学、生物(2科必选)": "化学+生物",
            "物理或历史均可": "物理或历史",
            "首选物理，再选不限": "物理",
            "首选历史，再选不限": "历史",
            "首选物理，再选化学或生物": "物理+化学或物理+生物",
        }
        for src, want in cases.items():
            self.assertEqual(parse_subject(src), want, msg=f"输入 {src!r}")

    def test_province_code(self):
        self.assertEqual(PROVINCE_CODE["湖北"], 42)
        self.assertEqual(PROVINCE_CODE["广东"], 44)
        self.assertEqual(PROVINCE_CODE["海南"], 46)


if __name__ == "__main__":
    unittest.main()
