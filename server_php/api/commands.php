<?php
// api/commands.php — دریافت دستورات و ارسال نتیجه

require_once __DIR__ . '/../includes/config.php';
require_once __DIR__ . '/../includes/auth.php';

$pdo    = db();
$method = $_SERVER['REQUEST_METHOD'];
$action = $_GET['action'] ?? '';

// احراز هویت با توکن
require_token($pdo);

header('Content-Type: application/json; charset=utf-8');

// ─── GET /api/commands.php?action=pending ───
if ($method === 'GET' && $action === 'pending') {
    $rows = $pdo->query(
        "SELECT id, action, user_id, name, created_at
         FROM device_commands
         WHERE status = 'pending'
         ORDER BY id ASC
         LIMIT 20"
    )->fetchAll();
    echo json_encode(['commands' => $rows], JSON_UNESCAPED_UNICODE);
    exit;
}

// ─── POST /api/commands.php?action=result ───
if ($method === 'POST' && $action === 'result') {
    $body       = json_decode(file_get_contents('php://input'), true);
    $cmd_id     = intval($body['command_id'] ?? 0);
    $success    = (bool)($body['success'] ?? false);
    $message    = $body['message'] ?? '';

    if (!$cmd_id) {
        http_response_code(400);
        echo json_encode(['error' => 'command_id الزامی است']);
        exit;
    }

    $pdo->prepare(
        "UPDATE device_commands
         SET status = ?, result_message = ?, executed_at = NOW()
         WHERE id = ?"
    )->execute([$success ? 'done' : 'failed', $message, $cmd_id]);

    echo json_encode(['ok' => true], JSON_UNESCAPED_UNICODE);
    exit;
}

http_response_code(404);
echo json_encode(['error' => 'endpoint not found']);
