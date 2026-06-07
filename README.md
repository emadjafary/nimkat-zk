# سیستم مدیریت حضور و غیاب ZKTeco

پنل وب مدیریت دستگاه‌های حضور و غیاب ZKTeco از طریق شبکه محلی.

## قابلیت‌ها

- اتصال مستقیم به دستگاه ZKTeco از طریق IP شبکه محلی
- نمایش تردد روزانه (ورود/خروج) همه کارکنان
- گزارش ماهانه کارکرد هر کارمند
- محاسبه تاخیر و اضافه‌کاری
- مدیریت لیست کارکنان
- API کامل برای اتصال به سیستم‌های دیگر

## نصب و راه‌اندازی

### ۱. نصب پیش‌نیازها

```bash
pip install -r requirements.txt
```

### ۲. تنظیم آدرس دستگاه

فایل `.env` بسازید یا متغیرهای محیطی را تنظیم کنید:

```env
ZK_IP=192.168.1.201        # آدرس IP دستگاه ZKTeco
ZK_PORT=4370               # پورت پیش‌فرض (معمولاً تغییر نمی‌دهید)
ZK_PASSWORD=0              # رمز دستگاه (اگر تنظیم شده)
```

### ۳. اجرای سرور

```bash
cd backend
python app.py
```

سرور روی `http://localhost:5000` اجرا می‌شود.

## ساختار پروژه

```
zkteco_attendance/
├── backend/
│   ├── app.py                  ← سرور Flask (API)
│   ├── zk_connector.py         ← اتصال به دستگاه ZKTeco
│   └── attendance_processor.py ← پردازش داده‌ها
├── frontend/
│   ├── templates/index.html    ← پنل وب
│   └── static/                 ← فایل‌های CSS/JS
└── requirements.txt
```

## API Endpoints

| مسیر | متد | توضیح |
|------|-----|-------|
| `/api/status` | GET | وضعیت سیستم و آخرین همگام‌سازی |
| `/api/sync` | POST | همگام‌سازی دستی با دستگاه |
| `/api/users` | GET | لیست کارکنان |
| `/api/today` | GET | تردد امروز + خلاصه |
| `/api/monthly?year=&month=` | GET | گزارش ماهانه |
| `/api/late` | GET | لیست تاخیرها |
| `/api/overtime` | GET | لیست اضافه‌کاری |
| `/api/employee/<id>` | GET | گزارش یک کارمند |

## تنظیمات شیفت کاری

در فایل `attendance_processor.py` می‌توانید تنظیم کنید:

```python
SHIFT_START = "08:00"           # ساعت شروع کار
SHIFT_END = "17:00"             # ساعت پایان کار
LATE_TOLERANCE_MINUTES = 15     # تسامح تاخیر (دقیقه)
```

## نکات مهم

- دستگاه ZKTeco و سرور باید در یک شبکه محلی باشند
- مدل‌های پشتیبانی‌شده: ZK4500, iClock360, MA300, F18 و اکثر مدل‌های ZKTeco
- برای همگام‌سازی خودکار می‌توانید از cron job استفاده کنید:
  ```bash
  # هر ۵ دقیقه یک‌بار
  */5 * * * * curl -X POST http://localhost:5000/api/sync
  ```
