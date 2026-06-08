-- setup.sql نسخه ۲ — در phpMyAdmin اجرا کنید
-- ────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS `attendance` (
    `id`             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    `user_id`        VARCHAR(50)  NOT NULL,
    `timestamp`      VARCHAR(30)  NOT NULL,
    `punch`          TINYINT      DEFAULT 0,
    `status`         TINYINT      DEFAULT 0,
    `device_ip`      VARCHAR(20)  DEFAULT NULL,
    `received_at`    DATETIME     DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY `uq_user_ts` (`user_id`, `timestamp`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `users` (
    `user_id`        VARCHAR(50)  NOT NULL PRIMARY KEY,
    `name`           VARCHAR(100) DEFAULT '',
    `shift_start`    VARCHAR(5)   DEFAULT '08:00',
    `shift_end`      VARCHAR(5)   DEFAULT '17:00',
    `device_ip`      VARCHAR(20)  DEFAULT NULL,
    `updated_at`     DATETIME     DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `sync_log` (
    `id`             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    `device_ip`      VARCHAR(20),
    `records_count`  INT          DEFAULT 0,
    `synced_at`      DATETIME     DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- جدول توکن‌های API
CREATE TABLE IF NOT EXISTS `api_tokens` (
    `id`             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    `token_hash`     VARCHAR(64)  NOT NULL UNIQUE,
    `label`          VARCHAR(100) DEFAULT 'sync-agent',
    `expires_at`     DATETIME     NOT NULL,
    `created_at`     DATETIME     DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- جدول دستورات دستگاه (مدیریت کاربران)
CREATE TABLE IF NOT EXISTS `device_commands` (
    `id`             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    `action`         VARCHAR(50)  NOT NULL,   -- create_user | delete_user
    `user_id`        VARCHAR(50)  NOT NULL,
    `name`           VARCHAR(100) DEFAULT '',
    `status`         ENUM('pending','done','failed') DEFAULT 'pending',
    `result_message` TEXT,
    `executed_at`    DATETIME     DEFAULT NULL,
    `created_at`     DATETIME     DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
