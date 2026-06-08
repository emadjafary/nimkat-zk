<?php
// users.php — مدیریت کارکنان از سمت وب
require_once __DIR__ . '/includes/config.php';
require_once __DIR__ . '/includes/auth.php';

require_login();
$pdo     = db();
$message = '';
$error   = '';

// ─── ثبت دستور جدید ─────────────────────────
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $action  = $_POST['action'] ?? '';
    $user_id = trim($_POST['user_id'] ?? '');
    $name    = trim($_POST['name'] ?? '');

    if ($action === 'create_user') {
        if (!$user_id || !$name) {
            $error = 'کد پرسنلی و نام الزامی هستند';
        } elseif (!ctype_digit($user_id)) {
            $error = 'کد پرسنلی باید عدد باشد';
        } else {
            // ثبت در جدول users (محلی سایت)
            try {
                $pdo->prepare(
                    "INSERT INTO users (user_id, name) VALUES (?,?)
                     ON DUPLICATE KEY UPDATE name=VALUES(name)"
                )->execute([$user_id, $name]);

                // ایجاد دستور برای دستگاه
                $pdo->prepare(
                    "INSERT INTO device_commands (action, user_id, name, status)
                     VALUES ('create_user', ?, ?, 'pending')"
                )->execute([$user_id, $name]);

                $message = "کاربر '{$name}' ثبت شد و دستور برای دستگاه ارسال خواهد شد";
            } catch (Exception $e) {
                $error = 'خطا: ' . $e->getMessage();
            }
        }
    }

    if ($action === 'delete_user') {
        $pdo->prepare(
            "INSERT INTO device_commands (action, user_id, name, status)
             VALUES ('delete_user', ?, '', 'pending')"
        )->execute([$user_id]);
        $message = "دستور حذف کاربر {$user_id} ارسال شد";
    }
}

// ─── لیست کارکنان ────────────────────────────
$users = $pdo->query(
    "SELECT u.user_id, u.name,
            dc.status AS last_cmd_status,
            dc.result_message,
            dc.executed_at
     FROM users u
     LEFT JOIN device_commands dc ON dc.user_id = u.user_id
         AND dc.id = (SELECT MAX(id) FROM device_commands WHERE user_id = u.user_id)
     ORDER BY u.name"
)->fetchAll();

// ─── لاگ دستورات اخیر ─────────────────────────
$cmd_log = $pdo->query(
    "SELECT * FROM device_commands ORDER BY id DESC LIMIT 20"
)->fetchAll();
?>
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="UTF-8">
<title>مدیریت کارکنان</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:Tahoma,sans-serif;background:#f0f0eb;padding:20px;font-size:14px}
.wrap{max-width:900px;margin:0 auto}
.card{background:#fff;border-radius:10px;padding:20px 24px;margin-bottom:16px;box-shadow:0 2px 10px rgba(0,0,0,.06)}
h2{font-size:15px;font-weight:700;color:#1a1a2e;margin-bottom:16px}
.alert{padding:10px 14px;border-radius:8px;font-size:13px;margin-bottom:14px}
.alert-ok{background:#f0fdf4;border:1px solid #bbf7d0;color:#166534}
.alert-err{background:#fef2f2;border:1px solid #fecaca;color:#dc2626}
.form-row{display:grid;grid-template-columns:120px 1fr auto;gap:10px}
input{padding:9px 12px;border:1px solid #ddd;border-radius:8px;font-family:Tahoma;font-size:13px;width:100%}
button{padding:9px 16px;border:none;border-radius:8px;cursor:pointer;font-family:Tahoma;font-size:13px;white-space:nowrap}
.btn-add{background:#1a1a2e;color:#fff}
.btn-del{background:#fee2e2;color:#dc2626;padding:5px 10px;font-size:12px}
table{width:100%;border-collapse:collapse}
th{text-align:right;padding:9px 12px;font-size:12px;color:#888;font-weight:400;border-bottom:1px solid #f0f0f0}
td{padding:9px 12px;border-bottom:1px solid #fafafa;font-size:13px;vertical-align:middle}
.badge{display:inline-block;padding:2px 9px;border-radius:12px;font-size:11px;font-weight:600}
.b-done{background:#dcfce7;color:#166534}
.b-pending{background:#fef9c3;color:#854d0e}
.b-failed{background:#fee2e2;color:#dc2626}
.back{display:inline-block;margin-bottom:16px;color:#555;font-size:13px;text-decoration:none}
</style>
</head>
<body>
<div class="wrap">
  <a href="/attendance/" class="back">← داشبورد</a>

  <div class="card">
    <h2>➕ افزودن کارمند جدید</h2>
    <?php if ($message): ?><div class="alert alert-ok"><?= htmlspecialchars($message) ?></div><?php endif; ?>
    <?php if ($error):   ?><div class="alert alert-err"><?= htmlspecialchars($error) ?></div><?php endif; ?>

    <form method="post">
      <input type="hidden" name="action" value="create_user">
      <div class="form-row">
        <input type="text" name="user_id" placeholder="کد پرسنلی" pattern="\d+" required>
        <input type="text" name="name"    placeholder="نام و نام‌خانوادگی" required>
        <button type="submit" class="btn-add">ثبت روی دستگاه</button>
      </div>
    </form>
  </div>

  <div class="card">
    <h2>👥 لیست کارکنان</h2>
    <table>
      <thead><tr><th>کد</th><th>نام</th><th>وضعیت دستگاه</th><th>نتیجه</th><th>عملیات</th></tr></thead>
      <tbody>
      <?php foreach ($users as $u): ?>
      <tr>
        <td style="font-family:monospace"><?= htmlspecialchars($u['user_id']) ?></td>
        <td><?= htmlspecialchars($u['name']) ?></td>
        <td>
          <?php
          $s = $u['last_cmd_status'] ?? '';
          $cls = ['done'=>'b-done','pending'=>'b-pending','failed'=>'b-failed'][$s] ?? '';
          $lbl = ['done'=>'ثبت‌شده','pending'=>'در انتظار','failed'=>'خطا'][$s] ?? '—';
          ?>
          <?php if ($cls): ?><span class="badge <?= $cls ?>"><?= $lbl ?></span><?php else: ?>—<?php endif; ?>
        </td>
        <td style="font-size:12px;color:#666"><?= htmlspecialchars($u['result_message'] ?? '') ?></td>
        <td>
          <form method="post" onsubmit="return confirm('حذف از دستگاه؟')">
            <input type="hidden" name="action"  value="delete_user">
            <input type="hidden" name="user_id" value="<?= $u['user_id'] ?>">
            <button class="btn-del">حذف از دستگاه</button>
          </form>
        </td>
      </tr>
      <?php endforeach; ?>
      </tbody>
    </table>
  </div>

  <div class="card">
    <h2>📋 لاگ دستورات اخیر</h2>
    <table>
      <thead><tr><th>#</th><th>دستور</th><th>کد</th><th>نام</th><th>وضعیت</th><th>زمان اجرا</th></tr></thead>
      <tbody>
      <?php foreach ($cmd_log as $c): ?>
      <?php $cls = ['done'=>'b-done','pending'=>'b-pending','failed'=>'b-failed'][$c['status']] ?? ''; ?>
      <tr>
        <td><?= $c['id'] ?></td>
        <td><?= $c['action'] === 'create_user' ? 'ساخت' : 'حذف' ?></td>
        <td style="font-family:monospace"><?= htmlspecialchars($c['user_id']) ?></td>
        <td><?= htmlspecialchars($c['name']) ?></td>
        <td><span class="badge <?= $cls ?>"><?= $c['status'] ?></span></td>
        <td style="font-size:12px"><?= $c['executed_at'] ?? '—' ?></td>
      </tr>
      <?php endforeach; ?>
      </tbody>
    </table>
  </div>
</div>
</body>
</html>
