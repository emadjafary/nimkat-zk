<?php
// includes/auth.php — سیستم لاگین و احراز هویت

session_start();

// ─── کاربران مجاز ───────────────────────────
// رمزها با password_hash('رمز', PASSWORD_BCRYPT) ساخته شده‌اند
// برای تغییر رمز: echo password_hash('رمز-جدید', PASSWORD_BCRYPT);
$ADMIN_USERS = [
    'admin' => '$2y$10$YourHashedPasswordHere',  // رمز: admin123
];

// مدت اعتبار توکن (ثانیه) — 30 روز
define('TOKEN_TTL', 30 * 24 * 3600);

// ─── توابع ──────────────────────────────────

function is_logged_in(): bool {
    return isset($_SESSION['admin_user']) && !empty($_SESSION['admin_user']);
}

function require_login(): void {
    if (!is_logged_in()) {
        header('Location: /attendance/login.php');
        exit;
    }
}

function do_login(string $username, string $password): bool {
    global $ADMIN_USERS;
    if (!isset($ADMIN_USERS[$username])) return false;
    if (!password_verify($password, $ADMIN_USERS[$username])) return false;
    $_SESSION['admin_user'] = $username;
    $_SESSION['login_time'] = time();
    return true;
}

function do_logout(): void {
    session_destroy();
    header('Location: /attendance/login.php');
    exit;
}

// ─── مدیریت توکن API ─────────────────────────

function generate_token(PDO $pdo, string $label = 'sync-agent'): string {
    $token = bin2hex(random_bytes(32));
    $hash  = hash('sha256', $token);
    $pdo->prepare(
        "INSERT INTO api_tokens (token_hash, label, expires_at)
         VALUES (?, ?, DATE_ADD(NOW(), INTERVAL ? SECOND))
         ON DUPLICATE KEY UPDATE token_hash=VALUES(token_hash), expires_at=VALUES(expires_at)"
    )->execute([$hash, $label, TOKEN_TTL]);
    return $token;   // این مقدار را فقط یکبار نشان بده
}

function verify_token(PDO $pdo, string $token): bool {
    if (empty($token)) return false;
    $hash = hash('sha256', $token);
    $row  = $pdo->prepare(
        "SELECT id FROM api_tokens WHERE token_hash=? AND expires_at > NOW()"
    );
    $row->execute([$hash]);
    return (bool) $row->fetch();
}

function get_bearer_token(): string {
    $header = $_SERVER['HTTP_AUTHORIZATION'] ?? '';
    if (preg_match('/Bearer\s+(.+)/i', $header, $m)) {
        return trim($m[1]);
    }
    return '';
}

function require_token(PDO $pdo): void {
    $token = get_bearer_token();
    if (!verify_token($pdo, $token)) {
        http_response_code(401);
        header('Content-Type: application/json');
        echo json_encode(['error' => 'unauthorized', 'message' => 'توکن نامعتبر است']);
        exit;
    }
}
