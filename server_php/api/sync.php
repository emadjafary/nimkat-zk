<?php
// api/sync.php — دریافت داده از sync_service.py شرکت
require_once __DIR__ . '/../includes/config.php';

header('Access-Control-Allow-Origin: *');

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    json_response(['error' => 'method not allowed'], 405);
}

$body      = file_get_contents('php://input');
$signature = $_SERVER['HTTP_X_SIGNATURE'] ?? '';
$device_ip = $_SERVER['HTTP_X_DEVICE']    ?? $_SERVER['REMOTE_ADDR'];

if (!verify_signature($body, $signature)) {
    json_response(['error' => 'unauthorized'], 401);
}

$payload = json_decode($body, true);
if (!$payload || !isset($payload['records'])) {
    json_response(['error' => 'invalid payload'], 400);
}

$records = $payload['records'] ?? [];
$users   = $payload['users']   ?? [];
$pdo     = db();
$saved   = 0;

// ذخیره کاربران
$stmtUser = $pdo->prepare(
    'INSERT INTO users (user_id, name, device_ip)
     VALUES (:uid, :name, :ip)
     ON DUPLICATE KEY UPDATE name=VALUES(name), device_ip=VALUES(device_ip), updated_at=NOW()'
);
foreach ($users as $u) {
    $stmtUser->execute([
        ':uid'  => $u['user_id'],
        ':name' => $u['name'] ?? '',
        ':ip'   => $device_ip,
    ]);
}

// ذخیره رکوردهای تردد
$stmtAtt = $pdo->prepare(
    'INSERT IGNORE INTO attendance (user_id, timestamp, punch, status, device_ip)
     VALUES (:uid, :ts, :punch, :status, :ip)'
);
foreach ($records as $r) {
    $stmtAtt->execute([
        ':uid'    => $r['user_id'],
        ':ts'     => $r['timestamp'],
        ':punch'  => $r['punch']  ?? 0,
        ':status' => $r['status'] ?? 0,
        ':ip'     => $device_ip,
    ]);
    $saved += $stmtAtt->rowCount();
}

// لاگ سینک
$pdo->prepare('INSERT INTO sync_log (device_ip, records_count) VALUES (?, ?)')
    ->execute([$device_ip, $saved]);

json_response(['ok' => true, 'saved' => $saved]);
