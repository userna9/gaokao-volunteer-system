import sys
import unittest

from common import ROOT

sys.path.insert(0, ROOT)

from src.api import _mask_url


class TestApiUtils(unittest.TestCase):
    def test_password_is_masked(self):
        masked = _mask_url("mysql+pymysql://root:123456@127.0.0.1:3306/gaokao?charset=utf8mb4")
        self.assertNotIn("123456", masked)
        self.assertIn("root:***@", masked)

    def test_url_without_password(self):
        url = "sqlite:///data/gaokao.db"
        self.assertEqual(_mask_url(url), url)


if __name__ == "__main__":
    unittest.main()
