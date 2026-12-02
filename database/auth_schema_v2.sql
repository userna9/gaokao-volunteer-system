-- 用户系统实施设计 v2；目标：MySQL 8.0.16+ / InnoDB。
-- 新建库脚本，替代v1；已执行v1的库需单独迁移。部署状态见 reports/auth_database_initialization.json。
-- 脚本不包含默认管理员或测试密码；测试账号由 tools/init_auth_database.py 单独初始化。
-- gaokao_data2 继续用于院校数据查询，本业务库使用单独的数据库连接与权限。
CREATE DATABASE IF NOT EXISTS gaokao_app
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE gaokao_app;
SET time_zone = '+00:00';

CREATE TABLE users (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '内部用户ID，对外序列化为字符串',
  username VARCHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL COMMENT '小写账号；应用限制为4至32位字母数字下划线，字母开头',
  password_hash VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL COMMENT 'Argon2id完整编码，含算法版本、参数、随机盐和哈希',
  email VARCHAR(254) CHARACTER SET ascii COLLATE ascii_bin NULL COMMENT '可选邮箱；应用校验并按约定规范化后保存',
  email_verified_at DATETIME(6) NULL,
  phone VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NULL COMMENT '可选手机号，统一E.164格式',
  phone_verified_at DATETIME(6) NULL,
  role ENUM('user','admin') NOT NULL DEFAULT 'user' COMMENT '仅服务端可修改；注册请求不可指定角色',
  status ENUM('active','disabled','closed') NOT NULL DEFAULT 'active',
  auth_version BIGINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '改密、禁用、全设备退出时原子递增',
  failed_login_count INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '结合时间窗口使用，不作为唯一限流手段',
  failed_login_window_started_at DATETIME(6) NULL,
  locked_until DATETIME(6) NULL COMMENT '短时限流结束时间，禁止永久自动锁定',
  password_changed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  last_login_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_username (username),
  UNIQUE KEY uq_users_email (email),
  UNIQUE KEY uq_users_phone (phone),
  CONSTRAINT chk_users_username_length CHECK (CHAR_LENGTH(username) BETWEEN 4 AND 32),
  CONSTRAINT chk_users_email_not_empty CHECK (email IS NULL OR CHAR_LENGTH(email) > 0),
  CONSTRAINT chk_users_phone_not_empty CHECK (phone IS NULL OR CHAR_LENGTH(phone) > 0),
  CONSTRAINT chk_users_email_verification CHECK (email_verified_at IS NULL OR email IS NOT NULL),
  CONSTRAINT chk_users_phone_verification CHECK (phone_verified_at IS NULL OR phone IS NOT NULL)
) ENGINE=InnoDB COMMENT='账号与认证信息；禁止存储明文密码';

CREATE TABLE user_profiles (
  user_id BIGINT UNSIGNED NOT NULL,
  nickname VARCHAR(50) NOT NULL DEFAULT '',
  avatar_key VARCHAR(255) NULL COMMENT '平台上传资源标识，不接收任意HTML或不受控URL',
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (user_id),
  CONSTRAINT fk_profiles_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='可公开展示的资料，与密码字段分开读取';

CREATE TABLE user_sessions (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  auth_version BIGINT UNSIGNED NOT NULL COMMENT '创建时的用户认证版本，鉴权时须与users一致',
  token_hash BINARY(32) NOT NULL COMMENT '32随机字节会话令牌的SHA-256摘要；原令牌仅发给Cookie',
  csrf_token_hash BINARY(32) NOT NULL COMMENT '独立随机CSRF令牌的SHA-256摘要',
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  last_seen_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  expires_at DATETIME(6) NOT NULL COMMENT '绝对到期时间，不能因访问而无限延长',
  revoked_at DATETIME(6) NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_sessions_token_hash (token_hash),
  KEY ix_sessions_user_revoked (user_id, revoked_at),
  KEY ix_sessions_expires (expires_at),
  CONSTRAINT fk_sessions_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT chk_sessions_expiry CHECK (expires_at > created_at)
) ENGINE=InnoDB COMMENT='服务端会话，支持退出、失效和全设备撤销';

CREATE TABLE user_action_tokens (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  purpose ENUM('password_reset','email_verify') NOT NULL,
  token_hash BINARY(32) NOT NULL COMMENT '32随机字节令牌的SHA-256摘要；不存明文令牌',
  target_email VARCHAR(254) CHARACTER SET ascii COLLATE ascii_bin NOT NULL COMMENT '绑定发放时的邮箱，防止更换邮箱后复用',
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  expires_at DATETIME(6) NOT NULL,
  consumed_at DATETIME(6) NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_action_tokens_hash (token_hash),
  KEY ix_action_tokens_user_purpose (user_id, purpose, consumed_at),
  KEY ix_action_tokens_expires (expires_at),
  CONSTRAINT fk_action_tokens_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT chk_action_tokens_expiry CHECK (expires_at > created_at)
) ENGINE=InnoDB COMMENT='一次性邮箱验证和密码重置令牌；短信验证码需另行设计';
