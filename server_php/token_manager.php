<?php
// token_manager.php — مدیریت توکن‌های API (فقط ادمین)
require_once __DIR__ . '/includes/config.php';
require_once __DIR__ . '/includes/auth.php';

require_login();
$pdo = db();

$new_token = '';
$message   = '';

// ساخت توکن جدید
if ($_SERVER['REQUEST_METHOD'] === 'POST' && isset($_POST['action'])) {
    if ($_POST['action'] === 'generate') {
        $label     = trim($_POST['label'] ?? 'sync-agent');
        $new_token = generate_token($pdo, $label);
        $message   = 'توکن جدید ساخته شد. این مقدار را کپی کنید — دیگر نشان داده نمیشود!';
    }
    if ($_POST['action'] === 'revoke') {
        $tid = intval($_POST['token_id']);
        $pdo->prepare("DELETE FROM api_tokens WHERE id=?")->execute([$tid]);
        $message = 'توکن حذف شد';
    }
}

$tokens = $pdo->query(
    "SELECT id, label, expires_at, created_at FROM api_tokens ORDER BY id DESC"
)->fetchAll();
?>
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="UTF-8">
<title>مدیریت توکن</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:Tahoma,sans-serif;background:#f0f0eb;padding:24px;font-size:14px}
.card{background:#fff;border-radius:10px;padding:24px;max-width:700px;margin:0 auto;box-shadow:0 2px 12px rgba(0,0,0,.07)}
h1{font-size:17px;font-weight:700;margin-bottom:20px;color:#1a1a2e}
.alert{padding:12px 16px;border-radius:8px;margin-bottom:16px;font-size:13px}
.alert-info{background:#eff6ff;border:1px solid #bfdbfe;color:#1d4ed8}
.alert-success{background:#f0fdf4;border:1px solid #bbf7d0;color:#166534}
.token-box{background:#1a1a2e;color:#4ade80;padding:12px 16px;border-radius:8px;font-family:monospace;font-size:13px;word-break:break-all;margin-bottom:16px}
.form-row{display:flex;gap:10px;margin-bottom:20px;flex-wrap:wrap}
input[type=text]{flex:1;padding:9px 12px;border:1px solid #ddd;border-radius:8px;font-family:Tahoma,sans-serif;font-size:13px}
button{padding:9px 18px;border:none;border-radius:8px;cursor:pointer;font-size:13px;font-family:Tahoma,sans-serif}
.btn-primary{background:#1a1a2e;color:#fff}
.btn-danger{background:#fee2e2;color:#dc2626}
table{width:100%;border-collapse:collapse;margin-top:16px}
th{text-align:right;padding:9px 12px;font-size:12px;color:#888;font-weight:400;border-bottom:1px solid #f0f0f0}
td{padding:9px 12px;border-bottom:1px solid #fafafa;font-size:13px}
.back{display:inline-block;margin-bottom:20px;color:#555;font-size:13px;text-decoration:none}
</style>
</head>
<body>
<div class="card">
  <a href="/attendance/" class="back">← بازگشت به داشبورد</a>
  <h1>🔑 مدیریت توکن‌های API</h1>

  <?php if ($message): ?>
  <div class="alert alert-success"><?= htmlspecialchars($message) ?></div>
  <?php endif; ?>

  <?php if ($new_token): ?>
  <div class="alert alert-info">توکن زیر را کپی کرده و در فایل <code>.env</code> سیستم مقابل <code>API_TOKEN</code> قرار دهید:</div>
  <div class="token-box"><?= htmlspecialchars($new_token) ?></div>
  <?php endif; ?>

  <form method="post">
    <input type="hidden" name="action" value="generate">
    <div class="form-row">
      <input type="text" name="label" placeholder="نام توکن (مثلاً: شعبه تهران)" value="sync-agent">
      <button type="submit" class="btn-primary">+ ساخت توکن جدید</button>
    </div>
  </form>

  <table>
    <thead><tr><th>#</th><th>برچسب</th><th>تاریخ انقضا</th><th>ساخته‌شده</th><th>عملیات</th></tr></thead>
    <tbody>
    <?php foreach ($tokens as $t): ?>
    <tr>
      <td><?= $t['id'] ?></td>
      <td><?= htmlspecialchars($t['label']) ?></td>
      <td><?= $t['expires_at'] ?></td>
      <td><?= $t['created_at'] ?></td>
      <td>
        <form method="post" style="display:inline" onsubmit="return confirm('حذف شود؟')">
          <input type="hidden" name="action" value="revoke">
          <input type="hidden" name="token_id" value="<?= $t['id'] ?>">
          <button class="btn-danger">حذف</button>
        </form>
      </td>
    </tr>
    <?php endforeach; ?>
    <?php if (empty($tokens)): ?>
    <tr><td colspan="5" style="text-align:center;color:#aaa;padding:20px">هنوز توکنی ساخته نشده</td></tr>
    <?php endif; ?>
    </tbody>
  </table>
</div>
</body>
</html>
