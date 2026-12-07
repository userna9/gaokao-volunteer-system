-- Additive registration challenge storage for the existing account database.
USE gaokao_app;
CREATE TABLE IF NOT EXISTS auth_registration_email_codes (
  email_key BINARY(32) NOT NULL,
  nonce BINARY(16) NOT NULL,
  code_hash BINARY(32) NOT NULL,
  resend_at DATETIME(6) NOT NULL,
  expires_at DATETIME(6) NOT NULL,
  attempts TINYINT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (email_key)
) ENGINE=InnoDB;
