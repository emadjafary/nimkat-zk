<?php
// login.php
require_once __DIR__ . '/includes/config.php';
require_once __DIR__ . '/includes/auth.php';

if (is_logged_in()) {
    header('Location: /attendance/');
    exit;
}

$error = '';
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $user = trim($_POST['username'] ?? '');
    $pass = trim($_POST['password'] ?? '');
    if (do_login($user, $pass)) {
        header('Location: /attendance/');
        exit;
    }
    $error = 'نام کاربری یا رمز اشتباه است';
}
?>
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ورود — پنل حضور و غیاب</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:Tahoma,sans-serif;background:#f0f0eb;display:flex;align-items:center;justify-content:center;min-height:100vh}
.card{background:#fff;border-radius:12px;padding:40px 32px;width:340px;box-shadow:0 4px 20px rgba(0,0,0,.08)}
h1{font-size:18px;font-weight:700;color:#1a1a2e;margin-bottom:8px;text-align:center}
.sub{text-align:center;font-size:13px;color:#888;margin-bottom:28px}
label{display:block;font-size:13px;color:#555;margin-bottom:5px}
input{width:100%;padding:10px 12px;border:1px solid #ddd;border-radius:8px;font-size:14px;font-family:Tahoma,sans-serif;outline:none}
input:focus{border-color:#1a1a2e}
.field{margin-bottom:18px}
button{width:100%;padding:11px;background:#1a1a2e;color:#fff;border:none;border-radius:8px;font-size:14px;cursor:pointer;font-family:Tahoma,sans-serif;font-weight:600}
button:hover{background:#2d2d4e}
.error{background:#fef2f2;border:1px solid #fecaca;color:#dc2626;padding:10px 14px;border-radius:8px;font-size:13px;margin-bottom:18px;text-align:center}
</style>
</head>
<body>
<div class="card">
  <h1>&#x1F4CA; سیستم حضور و غیاب</h1>
  <div class="sub">برای ادامه وارد شوید</div>

  <?php if ($error): ?>
  <div class="error"><?= htmlspecialchars($error) ?></div>
  <?php endif; ?>

  <form method="post">
    <div class="field">
      <label>نام کاربری</label>
      <input type="text" name="username" autofocus autocomplete="username">
    </div>
    <div class="field">
      <label>رمز عبور</label>
      <input type="password" name="password" autocomplete="current-password">
    </div>
    <button type="submit">ورود</button>
  </form>
</div>
</body>
</html>
