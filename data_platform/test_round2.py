"""Second batch: scope, arithmetic, subtype, and table alignment regression tests."""
import json
import unittest
from pathlib import Path

from .html_tables import parse_tables
from .official import guangxi_segments
from .round2 import lsu_matrix, nonnegative_int, validate_whu_payload, gxust_matrix
from .test_platform import workspace_temp

ROOT = Path(__file__).resolve().parent.parent


class Round2Tests(unittest.TestCase):
    def test_rowspan_does_not_shift_plan_columns(self):
        table = parse_tables('<table><tr><td rowspan="2">学院</td><td>专业A</td><td>3</td></tr><tr><td>专业B</td><td>5</td></tr></table>')[0]
        self.assertEqual(table[1], ["学院", "专业B", "5"])

    def test_colspan_preserves_matrix_positions(self):
        table = parse_tables('<table><tr><td colspan="2">专业</td><td>浙江</td></tr><tr><td>A</td><td>B</td><td>30</td></tr></table>')[0]
        self.assertEqual(table[0], ["专业", "专业", "浙江"])

    def test_explicit_zero_count_is_not_unknown(self):
        self.assertEqual(nonnegative_int("0"), 0)
        self.assertIsNone(nonnegative_int(""))
        self.assertIsNone(nonnegative_int("1.5"))

    def test_plan_subtotal_mismatch_rejected(self):
        row = {"sf": "北京", "nf": "2026", "cclx": "本科", "zslb": "普通类", "klmc": "综合改革", "zymc": "法学", "jhrs": 3}
        data = {"code": 200, "success": True, "list": [row], "sumLists": [{"jhrs": 4}]}
        with self.assertRaisesRegex(ValueError, "reconcile"):
            validate_whu_payload(data, "北京", 2026, "zsjh")

    def test_wrong_province_is_rejected(self):
        data = {"code": 200, "success": True, "list": [{"sf": "湖北", "nf": "2026"}]}
        with self.assertRaisesRegex(ValueError, "scope"):
            validate_whu_payload(data, "北京", 2026, "lnfs")

    def test_art_score_scales_do_not_reject_unrelated_ordinary_records(self):
        ordinary = {"sf": "浙江", "nf": "2023", "cclx": "本科", "zslb": "普通类", "klmc": "综合改革", "zymc": "法学", "zdf": 650, "pjf": 651, "zgf": 652}
        art = {**ordinary, "zslb": "艺术类专业", "zymc": "表演", "zdf": 89, "pjf": 464.33, "zgf": 92}
        rows = validate_whu_payload({"code": 200, "success": True, "list": [ordinary, art]}, "浙江", 2023, "lnfs")
        self.assertEqual(rows, [ordinary])

    def test_invalid_ordinary_score_order_is_rejected(self):
        row = {"sf": "北京", "nf": "2025", "cclx": "本科", "zslb": "普通类", "klmc": "综合改革", "zymc": "法学", "zdf": 650, "pjf": 670, "zgf": 660}
        with self.assertRaisesRegex(ValueError, "score order"):
            validate_whu_payload({"code": 200, "success": True, "list": [row]}, "北京", 2025, "lnfs")

    @unittest.skipUnless((ROOT / "data_external/round2/probes/zsw.lsu.edu.cn_2026_0616_c583a368912_page.htm").exists(), "source snapshot missing")
    def test_unclassified_matrix_does_not_invent_subject_category(self):
        path = ROOT / "data_external/round2/probes/zsw.lsu.edu.cn_2026_0616_c583a368912_page.htm"
        rows, _ = lsu_matrix(path)
        self.assertTrue(rows)
        self.assertTrue(all(r["category"] == "来源未分科" for r in rows))
        self.assertTrue(all(r.get("subject_requirements_raw") is None for r in rows))

    @unittest.skipUnless((ROOT / "data_external/round2/probes/www.gxust.edu.cn___local_5_97_82_997B9E1EA9E6445FC596205466C_D956A348_159B9.pdf").exists(), "source snapshot missing")
    def test_pdf_province_columns_match_original_cells(self):
        rows, notes = gxust_matrix(ROOT / "data_external/round2/probes/www.gxust.edu.cn___local_5_97_82_997B9E1EA9E6445FC596205466C_D956A348_159B9.pdf")
        self.assertEqual(next(r["plan_count"] for r in rows if r["major_name"] == "车辆工程" and r["province"] == "广西"), 153)
        self.assertEqual(next(r["plan_count"] for r in rows if r["major_name"] == "车辆工程" and r["province"] == "安徽"), 2)
        self.assertEqual(notes["published_total"], 7100)


if __name__ == "__main__":
    unittest.main()
