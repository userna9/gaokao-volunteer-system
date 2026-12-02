-- Additive migration; existing users and sessions are retained.
USE gaokao_app;
CREATE TABLE IF NOT EXISTS auth_rate_limits (
  bucket_key BINARY(32) NOT NULL,
  hits INT UNSIGNED NOT NULL DEFAULT 0,
  expires_at DATETIME(6) NOT NULL,
  PRIMARY KEY (bucket_key),
  KEY ix_auth_rate_expiry (expires_at)
) ENGINE=InnoDB COMMENT='Shared login and registration request limits';
