-- AI 会话记录，保存在现有用户业务库；账号删除时级联清理。
CREATE TABLE IF NOT EXISTS ai_conversations (
 id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
 user_id BIGINT UNSIGNED NOT NULL,
 title VARCHAR(100) NOT NULL,
 version INT UNSIGNED NOT NULL DEFAULT 0,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
 PRIMARY KEY (id), KEY ix_ai_user_updated (user_id,updated_at),
 CONSTRAINT fk_ai_conv_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE IF NOT EXISTS ai_messages (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
 conversation_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
 role ENUM('user','assistant') NOT NULL,
 content TEXT NOT NULL,
 sources JSON NULL,
 truncated BOOLEAN NOT NULL DEFAULT FALSE,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 PRIMARY KEY (id), KEY ix_ai_message_conversation (conversation_id,id),
 CONSTRAINT fk_ai_message_conversation FOREIGN KEY (conversation_id) REFERENCES ai_conversations(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
