"""Read-only MySQL snapshot and record comparisons before any deletion decision."""
import argparse
import csv
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pymysql

TABLES = ["colleges", "major_groups", "admissions", "score_rank", "meta"]
NUMERIC = {"year", "min_score", "min_rank", "plan_count", "score", "cum_rank"}
KEYS = {"colleges": ["college_id"], "major_groups": ["group_id"], "admissions": ["group_id", "year"],
        "score_rank": ["year", "score"], "meta": ["key"]}


def normalized(value, column):
    if value is None or value == "":
        return None
    if column in NUMERIC:
        try:
            number = Decimal(str(value))
            if not number.is_finite():
                return None
            return str(number.quantize(Decimal("0.0001")))
        except InvalidOperation:
            return str(value)
    if column == "single_subject_req":
        try:
            return json.dumps(json.loads(value), sort_keys=True, ensure_ascii=False)
        except (ValueError, TypeError):
            pass
    return str(value)


def signature(row, columns):
    return tuple(normalized(row.get(c), c) for c in columns)


def compare(snapshot, candidate, label):
    result = {"path": label, "tables": {}}
    for table, source in snapshot.items():
        if table not in candidate:
            result["tables"][table] = {"status": "missing_table", "mysql_rows": len(source["rows"])}
            continue
        columns = source["columns"]
        values = candidate[table]
        signatures = {signature(row, columns) for row in values}
        keys = {signature(row, KEYS[table]) for row in values}
        identical, absent, different = 0, 0, 0
        examples = []
        for row in source["rows"]:
            if signature(row, columns) in signatures:
                identical += 1
            elif signature(row, KEYS[table]) in keys:
                different += 1
                if len(examples) < 3:
                    examples.append({"key": {k: row[k] for k in KEYS[table]}, "reason": "same_key_different_values"})
            else:
                absent += 1
        result["tables"][table] = {"status": "compared", "mysql_rows": len(source["rows"]), "candidate_rows": len(values),
                                   "matching_mysql_rows": identical, "missing_mysql_keys": absent,
                                   "same_key_different_values": different, "examples": examples}
    result["all_four_business_tables_contained"] = all(
        result["tables"][t].get("matching_mysql_rows") == len(snapshot[t]["rows"]) for t in TABLES[:4])
    return result


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    project = args.project.resolve()
    output = args.output_root.resolve()
    env = dict(line.split("=", 1) for line in (project / ".env").read_text(encoding="utf-8-sig").splitlines()
               if line and not line.startswith("#") and "=" in line)
    url = urlsplit(env["GAOKAO_DB_URL"])
    if url.scheme != "mysql+pymysql" or url.path.lstrip("/") != "gaokao":
        raise ValueError("expected the configured gaokao MySQL database")
    connection = pymysql.connect(host=url.hostname, port=url.port or 3306, user=unquote(url.username or ""),
                                 password=unquote(url.password or ""), database="gaokao", charset="utf8mb4",
                                 connect_timeout=5, read_timeout=30, write_timeout=10,
                                 cursorclass=pymysql.cursors.DictCursor)
    snapshot = {}
    backup_dir = output / "work" / ("mysql_review_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    backup_dir.mkdir(parents=True, exist_ok=False)
    backup = backup_dir / "gaokao_data_backup.sql"
    try:
        with connection.cursor() as cursor:
            cursor.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
            cursor.execute("SELECT VERSION() AS version")
            version = cursor.fetchone()["version"]
            cursor.execute("SHOW FULL TABLES")
            listed = cursor.fetchall()
            actual_names = [next(iter(row.values())) for row in listed]
            if set(actual_names) != set(TABLES):
                raise ValueError("unexpected tables; do not make a deletion decision from a partial review")
            for table in TABLES:
                cursor.execute("SHOW CREATE TABLE `" + table + "`")
                ddl = cursor.fetchone()["Create Table"]
                cursor.execute("SELECT * FROM `" + table + "`")
                columns = [item[0] for item in cursor.description]
                rows = cursor.fetchall()
                snapshot[table] = {"columns": columns, "ddl": ddl, "rows": rows}
        connection.rollback()
        with backup.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write("-- Complete gaokao table snapshot. Import into an EMPTY MySQL database selected by the operator.\n")
            stream.write("-- No DROP DATABASE/TABLE statements. Source was read with a read-only consistent snapshot.\n")
            stream.write("SET NAMES utf8mb4;\nSET FOREIGN_KEY_CHECKS=0;\n")
            for table, entry in snapshot.items():
                stream.write(entry["ddl"] + ";\n")
                column_sql = ",".join("`" + c + "`" for c in entry["columns"])
                for row in entry["rows"]:
                    values = ",".join(connection.escape(row[c]) for c in entry["columns"])
                    stream.write(f"INSERT INTO `{table}` ({column_sql}) VALUES ({values});\n")
            stream.write("SET FOREIGN_KEY_CHECKS=1;\n")
    finally:
        connection.close()
    # Independently readable snapshot supports exact source-type inspection and SQLite restore validation.
    sqlite_snapshot = backup_dir / "gaokao_readonly_snapshot.db"
    with sqlite3.connect(sqlite_snapshot) as db:
        for table, entry in snapshot.items():
            definitions = ",".join('"' + col + '" ' + ("REAL" if col == "min_score" else "INTEGER" if col in NUMERIC else "TEXT") for col in entry["columns"])
            db.execute(f'CREATE TABLE "{table}" ({definitions})')
            db.executemany(f'INSERT INTO "{table}" VALUES (' + ",".join("?" for _ in entry["columns"]) + ")",
                           [tuple(row[c] for c in entry["columns"]) for row in entry["rows"]])
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        for table, entry in snapshot.items():
            restored = [dict(zip(entry["columns"], row)) for row in db.execute(f'SELECT * FROM "{table}"')]
            assert {signature(r, entry["columns"]) for r in restored} == {signature(r, entry["columns"]) for r in entry["rows"]}
    comparisons = []
    csv_dirs = sorted({p.parent for p in (project / "data").rglob("colleges.csv") if "_raw" not in p.parts})
    for directory in csv_dirs:
        candidate = {}
        for table in TABLES[:4]:
            path = directory / (table + ".csv")
            if path.is_file():
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    candidate[table] = list(csv.DictReader(stream))
        comparisons.append(compare(snapshot, candidate, str(directory)))
    for path in sorted((project / "work").glob("gaokao*.db")):
        with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
            db.row_factory = sqlite3.Row
            existing = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            candidate = {t: [dict(r) for r in db.execute(f'SELECT * FROM "{t}"')] for t in TABLES if t in existing}
        comparisons.append(compare(snapshot, candidate, str(path)))
    platform = project / "data_external/platform.db"
    with sqlite3.connect(platform.as_uri() + "?mode=ro", uri=True) as db:
        tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        platform_summary = {"path": str(platform), "tables": tables,
                            "same_named_legacy_tables": sorted(set(tables) & set(TABLES))}
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "mysql_version": version,
              "database": "gaokao", "host": url.hostname, "port": url.port or 3306,
              "source_access": "read-only consistent transaction; no database data/configuration changed",
              "mysql_table_counts": {t: len(e["rows"]) for t, e in snapshot.items()},
              "admission_years": {str(y): sum(r["year"] == y for r in snapshot["admissions"]["rows"])
                                  for y in sorted({r["year"] for r in snapshot["admissions"]["rows"]})},
              "sql_backup": str(backup), "sql_backup_sha256": hashlib.sha256(backup.read_bytes()).hexdigest(),
              "sqlite_snapshot": str(sqlite_snapshot), "snapshot_roundtrip": "passed",
              "comparison_semantics": "all database columns; empty text and NULL normalized together; numbers to 4 decimal places; constraint JSON canonicalized",
              "comparisons": comparisons, "platform": platform_summary,
              "application_dependency": "Configured GAOKAO_DB_URL is nonempty; src.api._default_key prefers mysql. Deleting it without switching the app data source can break the default recommendation path."}
    (output / "reports").mkdir(parents=True, exist_ok=True)
    (output / "reports/mysql_duplicate_review.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("comparisons", "platform")}, ensure_ascii=False, indent=2))
    for comparison in comparisons:
        if "gaokao_cn" in comparison["path"] or comparison["path"].endswith(".db"):
            print(json.dumps(comparison, ensure_ascii=False))


if __name__ == "__main__":
    main()
