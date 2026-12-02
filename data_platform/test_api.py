"""API smoke tests against the generated local evidence store (no live network)."""
import asyncio
import json
import unittest
import urllib.parse
from types import SimpleNamespace

from fastapi import FastAPI

from .api import ROOT, router


class AsgiClient:
    """Exercise the actual ASGI app without opening sockets or extra HTTP packages."""
    def __init__(self, app):
        self.app = app

    def get(self, path, params=None):
        return self.request("GET", path, params=params)

    def post(self, path, body):
        return self.request("POST", path, body=body)

    def request(self, method, path, params=None, body=None):
        async def execute():
            events = []
            received = False

            async def receive():
                nonlocal received
                if received:
                    await asyncio.Future()
                received = True
                return {"type": "http.request", "body": json.dumps(body).encode() if body is not None else b"", "more_body": False}

            async def send(event):
                events.append(event)

            scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method,
                     "scheme": "http", "path": path, "raw_path": path.encode(), "root_path": "",
                     "query_string": urllib.parse.urlencode(params or {}).encode(), "headers": [(b"content-type", b"application/json")],
                     "server": ("testserver", 80), "client": ("testclient", 123)}
            await asyncio.wait_for(self.app(scope, receive, send), timeout=10)
            status = next(e["status"] for e in events if e["type"] == "http.response.start")
            response_body = b"".join(e.get("body", b"") for e in events if e["type"] == "http.response.body")
            return SimpleNamespace(status_code=status, json=lambda: json.loads(response_body))

        return asyncio.run(execute())


@unittest.skipUnless((ROOT / "data_external/platform.db").exists(), "build evidence store first")
class DataApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = FastAPI()
        app.include_router(router)
        cls.client = AsgiClient(app)

    def test_official_catalog_count(self):
        data = self.client.get("/api/data/institutions").json()
        self.assertEqual(data["total"], 1412)
        self.assertLessEqual(len(data["items"]), 50)

    def test_major_catalog_lookup(self):
        response = self.client.get("/api/data/majors", params={"q": "具身智能"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["items"][0]["major_code"], "140012TK")

    def test_missing_year_does_not_fall_back_to_previous_year(self):
        response = self.client.get("/api/data/score-rank", params={"province": "北京", "year": 2027, "category": "综合", "score": 600})
        self.assertEqual(response.status_code, 404)

    def test_top_merged_score_segment_returns_interval(self):
        response = self.client.get("/api/data/score-rank", params={"province": "北京", "year": 2026, "category": "综合", "score": 700})
        self.assertEqual(response.status_code, 200)
        item = response.json()["items"][0]
        self.assertEqual((item["rank_low"], item["rank_high"]), (1, 111))

    def test_incomplete_plans_explicitly_labeled(self):
        data = self.client.get("/api/data/plans", params={"province": "新疆", "year": 2026}).json()
        self.assertEqual(data["coverage"], "partial")
        self.assertGreaterEqual(data["institution_count"], 1)
        self.assertGreater(data["total"], 0)

    def test_sql_like_input_is_bound_as_data(self):
        response = self.client.get("/api/data/institutions", params={"q": "' OR 1=1 --"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 0)

    def test_pagination_validation(self):
        self.assertEqual(self.client.get("/api/data/majors", params={"limit": 100000}).status_code, 422)

    def test_professional_admissions_are_not_group_thresholds(self):
        response = self.client.get("/api/data/admissions", params={"province": "北京", "year": 2025, "institution": "武汉大学"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["record_level"], "professional_admission")
        self.assertGreater(data["total"], 0)
        self.assertEqual(data["items"][0]["institution_name"], "武汉大学")

    def test_offering_totals_are_separate_from_province_plans(self):
        response = self.client.get("/api/data/offerings", params={"institution": "武汉科技大学", "year": 2026})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["scope"], "university_program_totals")
        self.assertGreater(len(data["items"]), 0)


if __name__ == "__main__":
    unittest.main()
