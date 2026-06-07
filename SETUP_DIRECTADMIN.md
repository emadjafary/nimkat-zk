# راهنمای نصب روی DirectAdmin

## ساختار فایل‌ها

```
public_html/
└── attendance/          ← یک پوشه در سایتتون
    ├── index.php        ← پنل وب
    ├── includes/
    │   └── config.php   ← تنظیمات DB
    └── api/
        └── sync.php     ← endpoint دریافت داده
```

---

## مرحله ۱ — دیتابیس در DirectAdmin

1. وارد DirectAdmin شوید
2. برو به **MySQL Management** ← **Create Database**
3. نام دیتابیس، نام کاربر، و رمز را انتخاب کنید
4. وارد **phpMyAdmin** شوید
5. فایل `setup.sql` را کپی کرده و در تب **SQL** اجرا کنید

---

## مرحله ۲ — آپلود فایل‌ها

از **File Manager** یا FTP:

```
public_html/attendance/index.php
public_html/attendance/includes/config.php
public_html/attendance/api/sync.php
```

---

## مرحله ۳ — تنظیم config.php

فایل `includes/config.php` را باز کنید و پر کنید:

```php
define('DB_HOST', 'localhost');
define('DB_NAME', 'youruser_dbname');   // پیشوند username_ را فراموش نکنید
define('DB_USER', 'youruser_dbuser');
define('DB_PASS', 'رمز-دیتابیس');
define('API_SECRET', 'یک-کلید-امن-بسازید');
```

> نکته: در DirectAdmin نام دیتابیس و کاربر معمولاً با نام کاربر هاست شروع می‌شود
> مثلاً: `mysite_attendance` و `mysite_attuser`

---

## مرحله ۴ — تنظیم sync_service روی کامپیوتر شرکت

فایل `.env` بسازید (کنار sync_service.py):

```
REMOTE_URL=https://yoursite.com/attendance/api/sync.php
API_SECRET=همان-کلیدی-که-در-config.php-گذاشتید
ZK_IP=192.168.1.201
```

سپس:
```bash
pip install -r requirements.txt
python sync_service.py
```

---

## مرحله ۵ — محافظت از پنل (اختیاری اما توصیه‌شده)

یک فایل `.htaccess` در پوشه `attendance/` بسازید:

```apache
AuthType Basic
AuthName "Attendance Panel"
AuthUserFile /home/youruser/.htpasswd
Require valid-user
```

سپس از DirectAdmin → **Password Protected Directories** پوشه را رمزگذاری کنید.

---

## تست

بعد از راه‌اندازی:

1. پنل را باز کنید: `https://yoursite.com/attendance/`
2. یک تست دستی از sync_service بفرستید:
   ```bash
   python -c "from sync_service import sync_cycle; sync_cycle()"
   ```
3. اگر در لاگ سینک رکورد دیدید، همه چیز درست است

---

## اجرای خودکار sync_service (Windows)

در **Task Scheduler** ویندوز یک task بسازید:
- **Trigger**: At startup
- **Action**: `python C:\path\to\sync_service.py`
- **Run whether user is logged on or not**: ✓

برای لینوکس از `systemd` یا `cron` استفاده کنید.
