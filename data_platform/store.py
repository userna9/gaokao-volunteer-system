"""Evidence store. Unknown values remain NULL; no silent cross-category merges."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS source_documents (
  document_id TEXT PRIMARY KEY, source_id TEXT NOT NULL, source_url TEXT,
  local_path TEXT NOT NULL, sha256 TEXT NOT NULL, retrieved_at TEXT NOT NULL,
  evidence_level TEXT NOT NULL, usage_status TEXT NOT NULL, notes TEXT
);
CREATE TABLE IF NOT EXISTS admission_observations (
  document_id TEXT NOT NULL REFERENCES source_documents(document_id), row_number INTEGER NOT NULL,
  province TEXT NOT NULL, year INTEGER NOT NULL, category TEXT NOT NULL, batch TEXT NOT NULL,
  school_code_raw TEXT, school_name_raw TEXT, group_name_raw TEXT,
  min_score REAL, min_rank INTEGER, plan_count INTEGER,
  origin TEXT, review_status TEXT NOT NULL, issues_json TEXT NOT NULL, payload_json TEXT NOT NULL,
  logical_key TEXT NOT NULL, PRIMARY KEY(document_id, row_number)
);
CREATE INDEX IF NOT EXISTS ix_observation_scope ON admission_observations(province, year, category, batch);
CREATE INDEX IF NOT EXISTS ix_observation_key ON admission_observations(logical_key);
CREATE TABLE IF NOT EXISTS institutions (
  document_id TEXT NOT NULL REFERENCES source_documents(document_id), ministry_code TEXT NOT NULL,
  name TEXT NOT NULL, supervising_body TEXT, location TEXT, province TEXT,
  education_level TEXT, remarks TEXT, row_number INTEGER,
  PRIMARY KEY(document_id, ministry_code)
);
CREATE TABLE IF NOT EXISTS undergraduate_majors (
  document_id TEXT NOT NULL REFERENCES source_documents(document_id), major_code TEXT NOT NULL,
  name TEXT NOT NULL, discipline_name TEXT, class_code TEXT, class_name TEXT,
  degree_category TEXT, duration TEXT, catalog_year INTEGER, page_number INTEGER, raw_text TEXT,
  PRIMARY KEY(document_id, major_code)
);
CREATE TABLE IF NOT EXISTS official_score_segments (
  document_id TEXT NOT NULL REFERENCES source_documents(document_id), province TEXT NOT NULL,
  year INTEGER NOT NULL, category TEXT NOT NULL, score_basis TEXT NOT NULL,
  score_low INTEGER NOT NULL, score_high INTEGER NOT NULL, segment_count INTEGER,
  cumulative_count INTEGER NOT NULL, page_number INTEGER, verification_status TEXT NOT NULL,
  PRIMARY KEY(document_id, category, score_basis, score_low, score_high)
);
CREATE TABLE IF NOT EXISTS enrollment_plans (
  document_id TEXT NOT NULL REFERENCES source_documents(document_id), row_number INTEGER NOT NULL,
  province TEXT NOT NULL, year INTEGER NOT NULL, category TEXT NOT NULL, batch TEXT,
  institution_name TEXT NOT NULL, institution_code TEXT, group_code TEXT, major_code TEXT, major_name TEXT NOT NULL,
  plan_count INTEGER NOT NULL CHECK(plan_count >= 0), subject_requirements_raw TEXT,
  tuition_raw TEXT, duration_raw TEXT, campus TEXT, restrictions_raw TEXT, verification_status TEXT NOT NULL,
  plan_type TEXT, payload_json TEXT, notes_raw TEXT,
  PRIMARY KEY(document_id, row_number)
);
CREATE TABLE IF NOT EXISTS admission_rules (
  document_id TEXT NOT NULL REFERENCES source_documents(document_id), rule_id TEXT NOT NULL,
  province TEXT NOT NULL, year INTEGER NOT NULL, category TEXT NOT NULL, batch TEXT NOT NULL,
  rule_name TEXT NOT NULL, rule_value_json TEXT NOT NULL, raw_quote TEXT, verification_status TEXT NOT NULL,
  PRIMARY KEY(document_id, rule_id)
);
CREATE TABLE IF NOT EXISTS professional_admissions (
  document_id TEXT NOT NULL REFERENCES source_documents(document_id), row_number INTEGER NOT NULL,
  province TEXT NOT NULL, year INTEGER NOT NULL, category TEXT NOT NULL, batch TEXT,
  institution_code TEXT NOT NULL, institution_name TEXT NOT NULL, admission_type TEXT NOT NULL,
  major_code_raw TEXT, major_name TEXT NOT NULL, group_code_raw TEXT, campus_raw TEXT,
  min_score REAL, average_score REAL, max_score REAL, min_score_rank INTEGER, max_score_rank INTEGER,
  admitted_count INTEGER, subject_requirements_raw TEXT, duration_raw TEXT,
  verification_status TEXT NOT NULL, payload_json TEXT NOT NULL,
  PRIMARY KEY(document_id, row_number)
);
CREATE INDEX IF NOT EXISTS ix_professional_scope ON professional_admissions(province,year,institution_code);
CREATE TABLE IF NOT EXISTS institution_program_offerings (
  document_id TEXT NOT NULL REFERENCES source_documents(document_id), row_number INTEGER NOT NULL,
  institution_code TEXT NOT NULL, institution_name TEXT NOT NULL, year INTEGER NOT NULL,
  department_raw TEXT, major_name TEXT NOT NULL, university_total_plan INTEGER, duration_raw TEXT,
  tuition_raw TEXT, subject_requirements_raw TEXT, legacy_category_raw TEXT,
  verification_status TEXT NOT NULL, payload_json TEXT NOT NULL,
  PRIMARY KEY(document_id,row_number)
);
CREATE INDEX IF NOT EXISTS ix_plan_scope ON enrollment_plans(province,year,institution_code);
CREATE TABLE IF NOT EXISTS ingestion_runs (
  run_id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, completed_at TEXT,
  source_id TEXT NOT NULL, input_rows INTEGER, stored_rows INTEGER, quarantined_rows INTEGER, notes TEXT
);
CREATE VIEW IF NOT EXISTS admission_conflicts AS
 SELECT logical_key, count(*) AS observations, count(DISTINCT coalesce(min_score,'NULL') || ':' || coalesce(min_rank,'NULL')) AS value_versions
 FROM admission_observations GROUP BY logical_key HAVING count(*) > 1;
"""


def connect(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    columns = {r[1] for r in connection.execute("PRAGMA table_info(enrollment_plans)")}
    for name in ("plan_type", "payload_json", "notes_raw"):
        if name not in columns:
            connection.execute(f"ALTER TABLE enrollment_plans ADD COLUMN {name} TEXT")
    return connection


def register(connection, path, source_id, url, evidence_level, usage_status, notes=""):
    path = Path(path).resolve()
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    document_id = hashlib.sha256((source_id + ":" + digest).encode()).hexdigest()
    connection.execute("INSERT OR IGNORE INTO source_documents VALUES (?,?,?,?,?,?,?,?,?)", (
        document_id, source_id, url, str(path), digest, datetime.now(timezone.utc).isoformat(), evidence_level, usage_status, notes))
    return document_id


def number(value, integer=False):
    try:
        value = float(value)
        if value <= 0 or value != value or value == float("inf"):
            return None
        return int(value) if integer else value
    except (ValueError, TypeError):
        return None


def classify_record(row):
    issues = []
    name = str(row.get("school_name") or "").strip()
    code = str(row.get("school_code") or "")
    if not name:
        issues.append("missing_school_name")
    if name[:1].isdigit() or "_" in code:
        issues.append("suspected_shifted_school_major_fields")
    if row.get("origin") in ("llm", "unrepaired", "ocr"):
        issues.append("requires_original_document_verification")
    if number(row.get("min_score")) is None and number(row.get("min_rank")) is None:
        issues.append("missing_score_and_rank")
    if number(row.get("min_score")) is not None and number(row["min_score"]) > 900:
        issues.append("implausible_score")
    quarantine = any(x in issues for x in ("missing_school_name", "suspected_shifted_school_major_fields", "missing_score_and_rank", "implausible_score"))
    return ("quarantined" if quarantine else "reference_only"), issues


def import_secnotes_raw(project: Path, db_path: Path):
    raw_dir = project / "data" / "secnotes" / "_raw"
    summary = {"files": 0, "input_rows": 0, "stored_rows": 0, "quarantined_rows": 0, "by_province": {}}
    connection = connect(db_path)
    try:
        with connection:
            for path in sorted(raw_dir.glob("data_by_province_*.json")):
                obj = json.loads(path.read_text(encoding="utf-8"))
                records = obj.get("records", [])
                province, year = obj["province"], int(obj["year"])
                slug = path.name.removeprefix("data_by_province_").split("_")[0]
                upstream_path = f"data/by_province/{slug}/" + path.name.removeprefix(f"data_by_province_{slug}_")
                doc = register(connection, path, "secnotes", "https://github.com/secnotes/gaokao/blob/main/" + upstream_path,
                               "third_party_cleaned", "research_only_pending_permission",
                               "README states non-commercial use; repository MIT metadata does not resolve data usage. Preserve origin/fixes. No inferred ranks/plans.")
                # Replace only this exact content-addressed document, in the same transaction.
                connection.execute("DELETE FROM admission_observations WHERE document_id=?", (doc,))
                rows = []
                quarantined = 0
                for index, record in enumerate(records, 1):
                    status, issues = classify_record(record)
                    quarantined += status == "quarantined"
                    logical = [province, year, obj.get("category", "未知"), obj.get("batch", "未知"), record.get("school_code"), record.get("school_name"), record.get("major_group")]
                    key = hashlib.sha256(json.dumps(logical, ensure_ascii=False).encode()).hexdigest()
                    rows.append((doc, index, province, year, obj.get("category", "未知"), obj.get("batch", "未知"),
                                 record.get("school_code"), record.get("school_name"), record.get("major_group"),
                                 number(record.get("min_score")), number(record.get("min_rank"), True), None,
                                 record.get("origin"), status, json.dumps(issues), json.dumps(record, ensure_ascii=False), key))
                connection.executemany("INSERT INTO admission_observations VALUES (" + ",".join("?" for _ in range(17)) + ")", rows)
                summary["files"] += 1
                summary["input_rows"] += len(records)
                summary["quarantined_rows"] += quarantined
                scope = summary["by_province"].setdefault(province, {"rows": 0, "quarantined": 0, "years": [], "categories": []})
                scope["rows"] += len(records)
                scope["quarantined"] += quarantined
                scope["years"] = sorted(set(scope["years"]) | {year})
                scope["categories"] = sorted(set(scope["categories"]) | {obj.get("category", "未知")})
            summary["stored_rows"] = connection.execute("SELECT count(*) FROM admission_observations").fetchone()[0]
            summary["conflicting_keys"] = connection.execute("SELECT count(*) FROM admission_conflicts WHERE value_versions>1").fetchone()[0]
            now = datetime.now(timezone.utc).isoformat()
            connection.execute("INSERT INTO ingestion_runs(started_at,completed_at,source_id,input_rows,stored_rows,quarantined_rows,notes) VALUES (?,?,?,?,?,?,?)",
                               (now, now, "secnotes", summary["input_rows"], summary["stored_rows"], summary["quarantined_rows"], "Reference evidence only; not production approved."))
    finally:
        connection.close()
    return summary
