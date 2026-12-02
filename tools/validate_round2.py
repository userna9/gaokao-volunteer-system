"""Validate stored evidence, ingestion stability, and actual application routes offline."""
import hashlib
import json
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from data_platform.round2 import import_batch


def main():
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "root": str(ROOT)}
    db = ROOT / "data_external/platform.db"
    tables = ["source_documents", "admission_observations", "institutions", "undergraduate_majors",
              "official_score_segments", "enrollment_plans", "professional_admissions", "institution_program_offerings"]
    with sqlite3.connect(db) as con:
        report["integrity_check"] = con.execute("PRAGMA integrity_check").fetchone()[0]
        report["foreign_key_violations"] = con.execute("PRAGMA foreign_key_check").fetchall()
        assert report["integrity_check"] == "ok" and not report["foreign_key_violations"]
        before = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables}
        bad_sources = []
        for source_id, path, expected in con.execute("SELECT source_id,local_path,sha256 FROM source_documents"):
            p = Path(path)
            if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != expected:
                bad_sources.append({"source_id": source_id, "path": path})
        assert not bad_sources, bad_sources
        report["verified_source_documents"] = before["source_documents"]
        report["invalid_professional_score_order"] = con.execute("SELECT count(*) FROM professional_admissions WHERE min_score>average_score OR average_score>max_score OR min_score>max_score OR max_score_rank>min_score_rank").fetchone()[0]
        assert report["invalid_professional_score_order"] == 0
        report["unknown_category_plans"] = con.execute("SELECT count(*) FROM enrollment_plans WHERE category='来源未分科'").fetchone()[0]
        assert report["unknown_category_plans"] == 942
    import_batch(ROOT, db)
    with sqlite3.connect(db) as con:
        after = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables}
    assert before == after, (before, after)
    report["repeat_import_counts_unchanged"] = True
    report["table_counts"] = after
    official = json.loads((ROOT / "reports/official_import.json").read_text(encoding="utf-8"))
    report["official_import_status"] = {entry["id"]: entry["status"] for entry in official}
    assert [e["id"] for e in official if e["status"] != "imported"] == ["shanghai_rank_2025"]
    report["test_runs"] = []
    for command in (["-m", "unittest", "data_platform.test_platform", "data_platform.test_round2", "data_platform.test_api", "data_platform.test_segments", "-q"],
                    ["-m", "unittest", "discover", "-s", "tests", "-q"]):
        run = subprocess.run([sys.executable, "-B", *command], cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace")
        report["test_runs"].append({"arguments": command, "exit_code": run.returncode, "output": run.stdout + run.stderr})
        assert run.returncode == 0, report["test_runs"][-1]
    from data_platform.test_api import AsgiClient
    from src.api import app
    client = AsgiClient(app)
    cases = [
        ("/api/data/admissions", {"province": "北京", "year": 2025, "institution": "武汉大学"}, 200),
        ("/api/data/plans", {"province": "广西", "year": 2026, "institution": "广西科技大学"}, 200),
        ("/api/data/offerings", {"institution": "武汉科技大学", "year": 2026}, 200),
        ("/api/data/score-rank", {"province": "广西", "year": 2026, "category": "物理类", "score": 600}, 200),
        ("/api/data/score-rank", {"province": "上海", "year": 2025, "category": "综合", "score": 600}, 404),
        ("/api/data/score-rank", {"province": "湖南", "year": 2026, "category": "物理类", "score": 700}, 404),
        ("/api/data/score-rank", {"province": "黑龙江", "year": 2026, "category": "物理类", "score": 705}, 200),
        ("/api/data/status", {}, 200),
    ]
    report["application_routes"] = []
    for path, params, expected in cases:
        response = client.get(path, params)
        assert response.status_code == expected, (path, response.status_code)
        data = response.json()
        if path.endswith("/admissions"):
            assert data["total"] > 0 and data["record_level"] == "professional_admission"
        if path.endswith("/plans"):
            assert data["total"] > 0 and all(r["category"] == "来源未分科" for r in data["items"])
        if path.endswith("/offerings"):
            assert len(data["items"]) == 66 and data["scope"] == "university_program_totals"
        report["application_routes"].append({"path": path, "params": params, "status": response.status_code})
    report["result"] = "passed"
    (ROOT / "reports/round2_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("test_runs", "application_routes", "official_import_status")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
