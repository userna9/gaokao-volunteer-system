-- MySQL 8+ schema（可选：也可由 src/db.py 自动建表）
CREATE DATABASE IF NOT EXISTS gaokao
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE gaokao;

CREATE TABLE IF NOT EXISTS colleges (
  college_id VARCHAR(32) PRIMARY KEY,
  name VARCHAR(128) NOT NULL,
  province VARCHAR(32),
  city VARCHAR(32),
  level VARCHAR(32),
  category VARCHAR(32)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS major_groups (
  group_id VARCHAR(128) PRIMARY KEY,
  college_id VARCHAR(32),
  group_name VARCHAR(128),
  batch VARCHAR(32),
  subject_req VARCHAR(64),
  physical_req VARCHAR(64),
  single_subject_req TEXT,
  KEY ix_mg_college (college_id),
  CONSTRAINT fk_mg_college FOREIGN KEY (college_id) REFERENCES colleges(college_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS admissions (
  group_id VARCHAR(128),
  year INT,
  min_score FLOAT,
  min_rank INT,
  plan_count INT,
  PRIMARY KEY (group_id, year),
  KEY ix_adm_year (year),
  KEY ix_adm_rank (min_rank),
  CONSTRAINT fk_adm_group FOREIGN KEY (group_id) REFERENCES major_groups(group_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS score_rank (
  year INT,
  score INT,
  cum_rank INT,
  PRIMARY KEY (year, score)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS meta (
  `key` VARCHAR(64) PRIMARY KEY,
  value TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
