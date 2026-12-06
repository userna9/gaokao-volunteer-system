"""Contract: /api/data routes must be served by the main app, not swallowed by the static mount.

200 means the evidence database is present; 503 means the router is mounted but the
database has not been built yet. Both prove registration; only 404 would mean the
router is missing from src.api.
"""
import unittest

from common import ROOT  # noqa: F401  导入 common 以复用测试套件的 sys.path 约定
from data_platform.test_api import AsgiClient
from src import api


class DataPlatformMountedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = AsgiClient(api.app)

    def test_options_is_registered(self):
        response = self.client.get("/api/data/options")
        self.assertIn(response.status_code, (200, 503))

    def test_institutions_is_registered(self):
        response = self.client.get("/api/data/institutions", {"q": "武汉大学"})
        self.assertIn(response.status_code, (200, 503))


if __name__ == "__main__":
    unittest.main()
