"""Vue contract and data-isolation regressions against the actual FastAPI app."""
import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from common import ROOT
from data_platform.test_api import AsgiClient
from src import api
from src.legacy.config import SOLVER
from src.legacy.models import Scheme
from src.legacy.risk import review_scheme
from test_risk import _item


class VueBackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = AsgiClient(api.app)

    def test_default_uses_verified_local_copy(self):
        self.assertEqual(api._default_key(), "local:湖北")
        meta = self.client.get("/api/meta").json()
        self.assertEqual(meta["admissions"], 11808)
        self.assertTrue(meta["available"])
        self.assertNotIn("mysql+pymysql", meta["source"])

    def test_unavailable_source_does_not_fail_catalog(self):
        broken = {"key": "broken", "label": "不可用", "province": "湖北", "source": "测试", "kind": "csv", "path": "/missing"}
        catalog = dict(api._catalog())
        catalog["broken"] = broken
        try:
            api.dataset_meta.cache_clear()
            with patch.object(api, "_catalog", return_value=catalog):
                data = self.client.get("/api/datasets").json()
                self.assertEqual(data["default_key"], "local:湖北")
                self.assertFalse(next(r for r in data["items"] if r["key"] == "broken")["available"])
        finally:
            api.dataset_meta.cache_clear()

    def test_unknown_dataset_is_a_json_404(self):
        self.assertEqual(self.client.get("/api/meta", {"dataset": "missing"}).status_code, 404)
        self.assertEqual(self.client.post("/api/plan", {"province": "missing"}).status_code, 404)

    def test_request_validation(self):
        for body in ({"subjects": ["物理"]}, {"subjects": ["物理", "物理", "化学"]}, {"solver": "unknown"}, {"single_scores": {"数学": -1}}):
            self.assertEqual(self.client.post("/api/plan", body).status_code, 422, body)

    def test_per_request_config_and_single_scores(self):
        initial = copy.deepcopy(SOLVER)
        configs = []
        def solve(ds, eligible, value, config, metric):
            configs.append(config)
            return []
        with patch.object(api, "generate_schemes", side_effect=solve):
            first = self.client.post("/api/plan", {"province": "sim", "rank": 18000, "solver": "greedy", "rush": 1, "single_scores": {"数学": 120, "外语": 120}})
            second = self.client.post("/api/plan", {"province": "sim", "rank": 18000, "solver": "greedy", "rush": 3})
        self.assertEqual(first.status_code, 200)
        self.assertGreater(first.json()["eligible"], second.json()["eligible"])
        self.assertEqual([c.rush for c in configs], [1, 3])
        self.assertIsNot(configs[0], configs[1])
        self.assertEqual(SOLVER, initial)
        self.assertIn("filtered_details", second.json())

    def test_constant_history_does_not_divide_by_zero(self):
        record = SimpleNamespace(min_score=600, min_rank=10000)
        ds = SimpleNamespace(records_for_group=lambda _: [record, record, record])
        item = SimpleNamespace(group_id="x", college_name="测试大学", group_name="组")
        for metric, value in (("score", 600), ("rank", 10000)):
            result = api._probability(ds, item, metric, value)
            self.assertEqual(result["points"], [])
            self.assertIn("note", result)

    def test_unknown_plan_does_not_claim_zero_admissions(self):
        scheme = Scheme("test", [_item("稳", .6)])
        for count, expected in ((0, False), (10, True)):
            ds = SimpleNamespace(records_for_group=lambda _: [SimpleNamespace(plan_count=count)])
            issues = review_scheme(scheme, ds)
            self.assertEqual(any("招生计划仅" in i.message for i in issues), expected)

    def test_data_scope_and_page_filters(self):
        data = self.client.get("/api/data/options").json()
        self.assertEqual(len(data["provinces"]), 31)
        self.assertTrue(data["scopes"]["admissions"])
        args = {"province": "湖北", "year": 2026, "institution": "武汉大学", "category": "物理类", "q": "计算机", "limit": 1}
        one = self.client.get("/api/data/plans", args).json()
        two = self.client.get("/api/data/plans", {**args, "offset": 1}).json()
        self.assertGreater(one["total"], 1)
        self.assertEqual(one["items"][0]["category"], "物理类")
        self.assertNotEqual(one["items"][0]["row_number"], two["items"][0]["row_number"])
        self.assertTrue(one["items"][0]["source_url"].startswith("http"))
        self.assertEqual(one["items"][0]["source_page_url"], "https://aoff.whu.edu.cn/")

    def test_missing_official_year_is_not_estimated(self):
        result = self.client.get("/api/data/score-rank", {"province": "湖北", "year": 2027, "category": "物理类", "score": 600})
        self.assertEqual(result.status_code, 404)


if __name__ == "__main__":
    unittest.main()
