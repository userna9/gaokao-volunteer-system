import sys
import unittest

from common import ROOT, make_dataset

sys.path.insert(0, ROOT)

from src.legacy.collaborative import ItemCF


class TestCollaborative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = make_dataset()
        cls.cf = ItemCF(cls.ds)

    def test_similar_range_and_self_exclusion(self):
        gid = self.ds.groups.iloc[0]["group_id"]
        sims = self.cf.similar(gid, 5)
        self.assertTrue(sims)
        for other, score in sims:
            self.assertNotEqual(other, gid)
            self.assertGreaterEqual(score, 0.0)
            self.assertLessEqual(score, 1.0)

    def test_unknown_group(self):
        self.assertEqual(self.cf.similar("NOT-EXIST", 3), [])


if __name__ == "__main__":
    unittest.main()
