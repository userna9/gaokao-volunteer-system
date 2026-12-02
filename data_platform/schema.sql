-- SQLite evidence-store schema. Schema only; records are in data_external/platform.db.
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
