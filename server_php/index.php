<?php
require_once __DIR__ . '/includes/config.php';
$pdo   = db();
$today = date('Y-m-d');

// ── داده‌های امروز ──
$todayRows = $pdo->prepare("
    SELECT s.user_id, u.name,
           s.check_in,
           CASE WHEN s.check_out = s.check_in THEN NULL ELSE s.check_out END AS check_out,
           s.punches
    FROM (
        SELECT user_id,
               MIN(timestamp) AS check_in,
               MAX(timestamp) AS check_out,
               COUNT(*)       AS punches
        FROM attendance
        WHERE DATE(timestamp) = ?
        GROUP BY user_id
    ) s
    LEFT JOIN users u ON u.user_id = s.user_id
    ORDER BY s.check_in
");
$todayRows->execute([$today]);
$todayData = $todayRows->fetchAll();

// ── خلاصه امروز ──
$total   = count($todayData);
$present = 0; $late = 0;
foreach ($todayData as $r) {
    $in = substr($r['check_in'], 11, 5);
    if ($in <= '08:15') $present++; else { $present++; $late++; }
}

// ── آخرین سینک ──
$lastSync = $pdo->query("SELECT synced_at, device_ip, records_count FROM sync_log ORDER BY id DESC LIMIT 1")->fetch();

// ── ماه جاری خلاصه ──
$month = date('Y-m');
$monthRows = $pdo->prepare("
    SELECT s.user_id, u.name,
           s.work_days,
           s.late_days
    FROM (
        SELECT user_id,
               COUNT(DISTINCT work_date) AS work_days,
               SUM(is_late) AS late_days
        FROM (
            SELECT user_id,
                   DATE(timestamp) AS work_date,
                   CASE WHEN MIN(TIME(timestamp)) > '08:15:00' THEN 1 ELSE 0 END AS is_late
            FROM attendance
            WHERE DATE_FORMAT(timestamp,'%Y-%m') = ?
            GROUP BY user_id, DATE(timestamp)
        ) daily
        GROUP BY user_id
    ) s
    LEFT JOIN users u ON u.user_id = s.user_id
    ORDER BY u.name
");
$monthRows->execute([$month]);
$monthData = $monthRows->fetchAll();
?>
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>پنل حضور و غیاب</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:Tahoma,sans-serif;background:#f5f5f0;color:#222;font-size:14px}
.topbar{background:#1a1a2e;color:#fff;padding:14px 24px;display:flex;align-items:center;justify-content:space-between}
.topbar h1{font-size:16px;font-weight:600}
.topbar .sync-info{font-size:12px;opacity:.7}
.sync-dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:#4ade80;margin-left:6px}
.container{max-width:1100px;margin:0 auto;padding:20px}
.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:20px}
.metric{background:#fff;border-radius:10px;padding:16px;border:1px solid #e5e5e5}
.metric .lbl{font-size:12px;color:#888;margin-bottom:6px}
.metric .val{font-size:28px;font-weight:700;color:#1a1a2e}
.metric .sub{font-size:11px;color:#aaa;margin-top:3px}
.card{background:#fff;border-radius:10px;border:1px solid #e5e5e5;margin-bottom:20px}
.card-head{padding:14px 18px;border-bottom:1px solid #f0f0f0;font-weight:600;font-size:14px;display:flex;align-items:center;justify-content:space-between}
table{width:100%;border-collapse:collapse}
th{text-align:right;padding:10px 14px;font-size:12px;color:#888;font-weight:400;border-bottom:1px solid #f0f0f0;white-space:nowrap}
td{padding:10px 14px;border-bottom:1px solid #fafafa;vertical-align:middle}
tr:last-child td{border-bottom:none}
tr:hover td{background:#fafaf7}
.badge{display:inline-block;padding:2px 10px;border-radius:20px;font-size:11px;font-weight:600}
.b-ok{background:#dcfce7;color:#166534}
.b-late{background:#fef9c3;color:#854d0e}
.b-out{background:#e0f2fe;color:#075985}
.tabs{display:flex;gap:0;border-bottom:2px solid #f0f0f0;padding:0 18px}
.tab{padding:10px 16px;cursor:pointer;border:none;background:none;font-size:13px;color:#888;border-bottom:2px solid transparent;margin-bottom:-2px;font-family:Tahoma,sans-serif}
.tab.active{color:#1a1a2e;border-bottom-color:#1a1a2e;font-weight:600}
.tab-content{display:none;padding:0}
.tab-content.active{display:block}
.avatar{width:30px;height:30px;border-radius:50%;background:#e0e7ff;color:#4338ca;display:inline-flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;margin-left:8px;vertical-align:middle}
@media(max-width:600px){.metrics{grid-template-columns:1fr 1fr}.container{padding:12px}}
</style>
</head>
<body>

<div class="topbar">
  <h1>&#x1F4CA; سیستم حضور و غیاب</h1>
  <div class="sync-info">
    <span class="sync-dot"></span>
    <?php if($lastSync): ?>
      آخرین سینک: <?= date('H:i - Y/m/d', strtotime($lastSync['synced_at'])) ?>
      &nbsp;|&nbsp; دستگاه: <?= htmlspecialchars($lastSync['device_ip']) ?>
    <?php else: ?>
      هنوز سینک نشده
    <?php endif; ?>
  </div>
</div>

<div class="container">

  <div class="metrics">
    <div class="metric">
      <div class="lbl">تاریخ امروز</div>
      <div class="val" style="font-size:18px"><?= verta_date() ?></div>
      <div class="sub"><?= date('l') ?></div>
    </div>
    <div class="metric">
      <div class="lbl">حاضر امروز</div>
      <div class="val"><?= $present ?></div>
      <div class="sub">نفر</div>
    </div>
    <div class="metric">
      <div class="lbl">تاخیر</div>
      <div class="val" style="color:#d97706"><?= $late ?></div>
      <div class="sub">نفر دیر آمده</div>
    </div>
    <div class="metric">
      <div class="lbl">کل رکورد ماه</div>
      <div class="val"><?= $pdo->query("SELECT COUNT(*) FROM attendance WHERE DATE_FORMAT(timestamp,'%Y-%m')='$month'")->fetchColumn() ?></div>
      <div class="sub">تردد ثبت‌شده</div>
    </div>
  </div>

  <div class="card">
    <div class="tabs">
      <button class="tab active" onclick="switchTab('today',this)">تردد امروز</button>
      <button class="tab" onclick="switchTab('month',this)">گزارش ماهانه</button>
      <button class="tab" onclick="switchTab('log',this)">لاگ سینک</button>
    </div>

    <!-- تردد امروز -->
    <div id="tab-today" class="tab-content active">
      <table>
        <thead><tr><th>کارمند</th><th>ورود</th><th>خروج</th><th>وضعیت</th></tr></thead>
        <tbody>
        <?php foreach($todayData as $r):
          $inTime  = substr($r['check_in'] ?? '', 11, 5);
          $outTime = $r['check_out'] ? substr($r['check_out'], 11, 5) : '—';
          $isLate  = $inTime > '08:15';
          $name    = $r['name'] ?: $r['user_id'];
          $initials = mb_substr($name, 0, 1, 'UTF-8');
        ?>
        <tr>
          <td><span class="avatar"><?= $initials ?></span><?= htmlspecialchars($name) ?></td>
          <td style="font-family:monospace"><?= $inTime ?></td>
          <td style="font-family:monospace"><?= $outTime ?></td>
          <td>
            <?php if($isLate): ?>
              <span class="badge b-late">تاخیر</span>
            <?php else: ?>
              <span class="badge b-ok">به موقع</span>
            <?php endif; ?>
            <?php if($outTime !== '—'): ?>
              <span class="badge b-out" style="margin-right:4px">خروج</span>
            <?php endif; ?>
          </td>
        </tr>
        <?php endforeach; ?>
        <?php if(empty($todayData)): ?>
        <tr><td colspan="4" style="text-align:center;color:#aaa;padding:30px">هنوز داده‌ای برای امروز ثبت نشده</td></tr>
        <?php endif; ?>
        </tbody>
      </table>
    </div>

    <!-- گزارش ماهانه -->
    <div id="tab-month" class="tab-content">
      <table>
        <thead><tr><th>کارمند</th><th>روزهای حضور</th><th>روزهای تاخیر</th></tr></thead>
        <tbody>
        <?php foreach($monthData as $r):
          $name = $r['name'] ?: $r['user_id'];
        ?>
        <tr>
          <td><?= htmlspecialchars($name) ?></td>
          <td><?= $r['work_days'] ?> روز</td>
          <td>
            <?php if($r['late_days'] > 0): ?>
              <span class="badge b-late"><?= $r['late_days'] ?> بار</span>
            <?php else: ?>
              <span class="badge b-ok">بدون تاخیر</span>
            <?php endif; ?>
          </td>
        </tr>
        <?php endforeach; ?>
        </tbody>
      </table>
    </div>

    <!-- لاگ سینک -->
    <div id="tab-log" class="tab-content">
      <table>
        <thead><tr><th>زمان سینک</th><th>دستگاه</th><th>رکورد</th></tr></thead>
        <tbody>
        <?php
        $logs = $pdo->query("SELECT * FROM sync_log ORDER BY id DESC LIMIT 30")->fetchAll();
        foreach($logs as $l):
        ?>
        <tr>
          <td style="font-family:monospace;font-size:12px"><?= $l['synced_at'] ?></td>
          <td><?= htmlspecialchars($l['device_ip']) ?></td>
          <td><span class="badge b-ok"><?= $l['records_count'] ?> رکورد</span></td>
        </tr>
        <?php endforeach; ?>
        </tbody>
      </table>
    </div>
  </div>

</div>

<script>
function switchTab(name, btn) {
  document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.getElementById('tab-' + name).classList.add('active');
  btn.classList.add('active');
}
</script>

</body>
</html>
<?php
function verta_date(): string {
    // تبدیل ساده میلادی به شمسی (بدون کتابخانه)
    $now = new DateTime();
    $jd  = gregoriantojd($now->format('n'), $now->format('j'), $now->format('Y'));
    [$jy, $jm, $jd2] = jdtojalali($jd);
    $months = ['فروردین','اردیبهشت','خرداد','تیر','مرداد','شهریور','مهر','آبان','آذر','دی','بهمن','اسفند'];
    return $jd2 . ' ' . $months[$jm - 1] . ' ' . $jy;
}

function jdtojalali(int $jd): array {
    $l = $jd - 1948440 + 10632;
    $n = intdiv($l - 1, 10631);
    $l = $l - 10631 * $n + 354;
    $j = (intdiv(10985 - $l, 5316)) * (intdiv(50 * $l, 17719)) + (intdiv($l, 5670)) * (intdiv(43 * $l, 15238));
    $l = $l - (intdiv(30 - $j, 15)) * (intdiv(17719 * $j, 50)) - (intdiv($j, 16)) * (intdiv(15238 * $j, 43)) + 29;
    $m = intdiv(24 * $l, 709);
    $d = $l - intdiv(709 * $m, 24);
    $y = 30 * $n + $j - 30;
    return [$y, $m, $d];
}
?>
