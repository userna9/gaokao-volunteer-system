CREATE TABLE IF NOT EXISTS user_volunteer_folders (
  user_id BIGINT UNSIGNED NOT NULL,
  id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  name VARCHAR(48) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (user_id, id),
  UNIQUE KEY ux_volunteer_folder_name (user_id, name),
  CONSTRAINT fk_volunteer_folder_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS user_volunteer_schools (
  user_id BIGINT UNSIGNED NOT NULL,
  school_id BIGINT UNSIGNED NOT NULL,
  folder_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  placed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (user_id, school_id),
  KEY ix_volunteer_folder_schools (user_id, folder_id, placed_at, school_id),
  CONSTRAINT fk_volunteer_school_folder FOREIGN KEY (user_id, folder_id)
    REFERENCES user_volunteer_folders(user_id, id) ON DELETE CASCADE
) ENGINE=InnoDB;
