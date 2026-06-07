-- ─────────────────────────────────────────
-- این فایل را یکبار در phpMyAdmin اجرا کنید
-- ─────────────────────────────────────────

CREATE TABLE IF NOT EXISTS `attendance` (
    `id`          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    `user_id`     VARCHAR(50)  NOT NULL,
    `timestamp`   VARCHAR(30)  NOT NULL,
    `punch`       TINYINT      DEFAULT 0,
    `status`      TINYINT      DEFAULT 0,
    `device_ip`   VARCHAR(20)  DEFAULT NULL,
    `received_at` DATETIME     DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY `uq_user_ts` (`user_id`, `timestamp`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `users` (
    `user_id`    VARCHAR(50)  NOT NULL PRIMARY KEY,
    `name`       VARCHAR(100) DEFAULT '',
    `device_ip`  VARCHAR(20)  DEFAULT NULL,
    `updated_at` DATETIME     DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `sync_log` (
    `id`           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    `device_ip`    VARCHAR(20),
    `records_count` INT DEFAULT 0,
    `synced_at`    DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
