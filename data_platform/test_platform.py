"""Invariant tests for data corruption, category collisions, and withheld values."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from .official import parse_segment_text, validate_segments, hust_plan_rows
from .store import classify_record, connect, import_secnotes_raw, number


def workspace_temp():
    workspace = Path(__file__).resolve().parent.parent
    folder = (workspace / "tmp" / "data-platform-tests").resolve()
    if not folder.is_relative_to(workspace):
        raise ValueError("test temp path escaped workspace")
    folder.mkdir(parents=True, exist_ok=True)
    return tempfile.TemporaryDirectory(dir=folder)


class PlatformTests(unittest.TestCase):
    def test_unknown_numbers_are_null(self):
        for value in (None, "", "--", 0, -1, float("nan"), float("inf")):
            self.assertIsNone(number(value))
        self.assertEqual(number("128", True), 128)

    def test_shifted_school_major_fields_are_quarantined(self):
        status, issues = classify_record({"school_name": "00临床医学", "school_code": "00_hash", "min_rank": 120})
        self.assertEqual(status, "quarantined")
        self.assertIn("suspected_shifted_school_major_fields", issues)

    def test_llm_origin_is_not_officially_verified(self):
        status, issues = classify_record({"school_name": "北京大学", "school_code": "10001", "min_score": 600, "origin": "llm"})
        self.assertEqual(status, "reference_only")
        self.assertIn("requires_original_document_verification", issues)

    def test_top_score_range_and_tied_ranks_preserved(self):
        self.assertEqual(parse_segment_text("692分以上 111 111", 750), [(692, 750, 111, 111)])
        self.assertEqual(parse_segment_text("693↑ 392", 750), [(693, 750, 392, 392)])
        self.assertEqual(parse_segment_text("170→179 16 70961", 750), [(170, 179, 16, 70961)])

    def test_watermarks_do_not_change_numeric_cells(self):
        self.assertEqual(parse_segment_text("600 海63 教626", 660), [(600, 600, 63, 626)])

    def test_arithmetic_errors_rejected(self):
        rows = [(700-i, 700-i, 2, 2*(i+1), 1) for i in range(25)]
        self.assertEqual(len(validate_segments(rows)), 25)
        rows[10] = (690, 690, 2, 9999, 1)
        with self.assertRaises(ValueError):
            validate_segments(rows)

    def test_duplicate_score_segments_rejected(self):
        rows = [(700-i, 700-i, 2, 2*(i+1), 1) for i in range(25)]
        with self.assertRaises(ValueError):
            validate_segments(rows + [rows[0]])

    def test_category_and_source_provenance_survive_idempotent_import(self):
        with workspace_temp() as directory:
            project = Path(directory)
            raw = project / "data/secnotes/_raw"
            raw.mkdir(parents=True)
            for kind, score in (("物理类", 620), ("历史类", 590)):
                obj = {"province": "湖北", "year": 2026, "category": kind, "batch": "本科普通批", "records": [{"school_code": "10001", "school_name": "北京大学", "major_group": "01", "min_score": score, "min_rank": None}]}
                (raw / f"data_by_province_hubei_2026_{kind}_benke.json").write_text(json.dumps(obj), encoding="utf-8")
            database = project / "evidence.db"
            import_secnotes_raw(project, database)
            result = import_secnotes_raw(project, database)
            self.assertEqual(result["stored_rows"], 2)
            con = sqlite3.connect(database)
            self.assertEqual(con.execute("SELECT count(DISTINCT logical_key) FROM admission_observations").fetchone()[0], 2)
            self.assertEqual(con.execute("SELECT count(*) FROM admission_observations WHERE min_rank IS NULL AND plan_count IS NULL").fetchone()[0], 2)
            self.assertEqual(con.execute("SELECT count(*) FROM source_documents WHERE usage_status='research_only_pending_permission'").fetchone()[0], 2)
            con.close()

    def test_transaction_rollback_preserves_previous_dataset(self):
        with workspace_temp() as directory:
            con = connect(Path(directory) / "db.sqlite")
            with con:
                con.execute("INSERT INTO ingestion_runs(started_at,source_id) VALUES ('before','test')")
            with self.assertRaises(sqlite3.IntegrityError):
                with con:
                    con.execute("DELETE FROM ingestion_runs")
                    con.execute("INSERT INTO ingestion_runs(started_at,source_id) VALUES (NULL,'bad')")
            self.assertEqual(con.execute("SELECT started_at FROM ingestion_runs").fetchone()[0], "before")
            con.close()

    def test_remote_javascript_is_never_executed(self):
        with workspace_temp() as directory:
            file = Path(directory) / "page.html"
            file.write_text('var year_listObject = dangerousFunction();', encoding="utf-8")
            with self.assertRaises(json.JSONDecodeError):
                hust_plan_rows(file, [2026])


if __name__ == "__main__":
    unittest.main()
