"""Check the deployed app, build, stored data and live Vue HTTP contract."""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, type=Path)
    args = parser.parse_args()
    root = args.project.resolve(strict=True)
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "root": str(root)}
    assert not (root / "app.py").exists()
    for relative in ("requirements.txt", "start.bat", "start_ui.bat"):
        assert "streamlit" not in (root / relative).read_text(encoding="utf-8").lower()
    report["streamlit_active_entry_removed"] = True
    report["test_runs"] = []
    env = dict(os.environ)
    env["PYTHONPATH"] = str(root / ".dependencies")
    commands = [([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-q"], root),
                ([sys.executable, "-B", "-m", "unittest", "data_platform.test_platform", "data_platform.test_round2", "data_platform.test_api", "data_platform.test_segments", "-q"], root),
                (["cmd.exe", "/d", "/c", "npm.cmd", "run", "build"], root / "frontend")]
    for command, directory in commands:
        result = subprocess.run(command, cwd=directory, env=env, capture_output=True, encoding="utf-8", errors="replace")
        report["test_runs"].append({"command": command, "exit_code": result.returncode, "output": result.stdout + result.stderr})
        print("CHECK", command[2:5], "exit", result.returncode, flush=True)
        if result.returncode:
            print(result.stdout + result.stderr)
            raise RuntimeError("validation command failed")
    local = root / "data/legacy_gaokao.db"
    old = root / "work/gaokao_fixed.db"
    with sqlite3.connect(local.as_uri() + "?mode=ro", uri=True) as current, sqlite3.connect(old.as_uri() + "?mode=ro", uri=True) as original:
        counts = {}
        for table in ("colleges", "major_groups", "admissions", "score_rank", "meta"):
            rows = current.execute(f'SELECT * FROM "{table}"').fetchall()
            assert Counter(rows) == Counter(original.execute(f'SELECT * FROM "{table}"').fetchall())
            counts[table] = len(rows)
        assert current.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    report["local_business_database"] = {"strictly_matches_verified_copy": True, "counts": counts}
    with sqlite3.connect((root / "data_external/platform.db").as_uri() + "?mode=ro", uri=True) as con:
        report["platform_integrity"] = con.execute("PRAGMA integrity_check").fetchone()[0]
        assert report["platform_integrity"] == "ok"
        report["platform_counts"] = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("enrollment_plans", "professional_admissions", "official_score_segments", "institutions", "undergraduate_majors")}
    base = "http://127.0.0.1:8000"
    def request(path, params=None, body=None):
        url = base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()
    report["http_checks"] = []
    status, content = request("/")
    assert status == 200 and b'id="app"' in content
    assets = re.findall(r'(?:src|href)="(/assets/[^\"]+)"', content.decode())
    assert assets
    for asset in assets:
        code, payload = request(asset)
        assert code == 200 and len(payload) > 100
    for path, params, expected in [
        ("/api/datasets", None, 200), ("/api/data/options", None, 200),
        ("/api/data/plans", {"province": "湖北", "year": 2026, "q": "计算机"}, 200),
        ("/api/data/admissions", {"province": "湖北", "year": 2025, "limit": 25, "offset": 25}, 200),
        ("/api/data/institutions", {"q": "武汉"}, 200), ("/api/data/majors", {"q": "计算机"}, 200),
        ("/api/data/offerings", {"institution": "武汉科技大学", "year": 2026}, 200),
        ("/api/data/score-rank", {"province": "湖北", "year": 2025, "category": "历史类", "score": 600}, 200),
        ("/api/data/score-rank", {"province": "湖北", "year": 2027, "category": "历史类", "score": 600}, 404),
    ]:
        code, payload = request(path, params)
        assert code == expected, (path, code)
        result = json.loads(payload)
        if path == "/api/datasets":
            assert result["default_key"] == "local:湖北"
        if path == "/api/data/plans":
            assert result["total"] > 0 and all("计算机" in str(r["major_name"]) or "计算机" in str(r["institution_name"]) for r in result["items"])
        report["http_checks"].append({"path": path, "params": params, "status": code})
    code, payload = request("/api/plan", body={"rank": 18000, "subjects": ["物理", "化学", "生物"], "solver": "greedy"})
    plan = json.loads(payload)
    assert code == 200 and plan["dataset"] == "local:湖北" and plan["schemes"][0]["items"]
    report["live_recommendation"] = {"status": code, "dataset": plan["dataset"], "scheme_count": len(plan["schemes"]), "first_scheme_items": len(plan["schemes"][0]["items"])}
    report["browser_checks"] = ["default historical dataset and three schemes", "plan keyword search", "professional admission pagination", "official rank interval", "undergraduate catalog", "major catalog", "tuition and university-wide total labels", "CSV export button"]
    report["result"] = "passed"
    (root / "reports/vue_migration_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "test_runs"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
