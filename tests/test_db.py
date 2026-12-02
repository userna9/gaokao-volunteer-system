import os
import sys
import unittest

from common import ROOT, make_dataset

sys.path.insert(0, ROOT)

from src.legacy.data_loader import Dataset
from src.legacy.db import get_engine, import_csv_dir


class TestDB(unittest.TestCase):
    def test_sqlite_roundtrip(self):
        src = make_dataset()
        db_dir = os.path.join(ROOT, "tests", "_tmp_db")
        os.makedirs(db_dir, exist_ok=True)
        db_path = os.path.join(db_dir, "gaokao.db")
        url = "sqlite:///" + db_path.replace("\\", "/")
        engine = get_engine(url)
        counts = import_csv_dir(src.data_dir, engine)
        loaded = Dataset.from_db(engine)
        self.assertEqual(len(loaded.colleges), counts["colleges"])
        self.assertEqual(len(loaded.groups), counts["major_groups"])
        self.assertEqual(len(loaded.admissions), counts["admissions"])
        self.assertEqual(len(loaded.score_rank), counts["score_rank"])

    def test_group_lookup(self):
        src = make_dataset()
        db_dir = os.path.join(ROOT, "tests", "_tmp_db")
        os.makedirs(db_dir, exist_ok=True)
        url = "sqlite:///" + os.path.join(db_dir, "gaokao2.db").replace("\\", "/")
        engine = get_engine(url)
        import_csv_dir(src.data_dir, engine)
        loaded = Dataset.from_db(engine)
        gid = loaded.groups.iloc[0]["group_id"]
        self.assertTrue(loaded.records_for_group(gid))
        self.assertIn(loaded.get_group(gid).college_id, set(loaded.colleges["college_id"]))


if __name__ == "__main__":
    unittest.main()
