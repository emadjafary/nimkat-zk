<?php
// ─────────────────────────────────────────
//  تنظیمات — فقط این بخش را ویرایش کنید
// ─────────────────────────────────────────

define('DB_HOST', 'localhost');
define('DB_NAME', 'your_db_name');       // نام دیتابیس در DirectAdmin
define('DB_USER', 'your_db_user');       // نام کاربر دیتابیس
define('DB_PASS', 'your_db_password');   // رمز دیتابیس

// همین کلید را در sync_service.py هم بگذارید
define('API_SECRET', 'your-secret-key-change-this');

// تنظیمات timezone
date_default_timezone_set('Asia/Tehran');

// ─────────────────────────────────────────

function db(): PDO {
    static $pdo = null;
    if ($pdo === null) {
        $pdo = new PDO(
            'mysql:host=' . DB_HOST . ';dbname=' . DB_NAME . ';charset=utf8mb4',
            DB_USER,
            DB_PASS,
            [
                PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
                PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            ]
        );
    }
    return $pdo;
}

function verify_signature(string $body, string $signature): bool {
    $expected = hash('sha256', API_SECRET . $body);
    return hash_equals($expected, $signature);
}

function json_response(mixed $data, int $code = 200): void {
    http_response_code($code);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($data, JSON_UNESCAPED_UNICODE);
    exit;
}
