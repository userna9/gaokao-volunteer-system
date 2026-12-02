-- Personal school bookmarks stay in the same database as the account.
CREATE TABLE IF NOT EXISTS user_school_favorites (
  user_id BIGINT UNSIGNED NOT NULL,
  school_id BIGINT UNSIGNED NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (user_id, school_id),
  KEY ix_school_favorite_recent (user_id, created_at, school_id),
  CONSTRAINT fk_school_favorite_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

