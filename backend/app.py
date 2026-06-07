"""
سرور Flask - API حضور و غیاب
اجرا: python app.py
"""

from flask import Flask, jsonify, request, render_template
from flask_cors import CORS
from datetime import date, datetime
import threading
import logging
import os

from zk_connector import ZKTecoConnector
from attendance_processor import (
    get_today_status, monthly_summary, late_report, overtime_report
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__, template_folder="../frontend/templates", static_folder="../frontend/static")
CORS(app)

# ---- تنظیمات دستگاه ----
ZK_IP = os.getenv("ZK_IP", "192.168.1.201")   # آدرس IP دستگاه
ZK_PORT = int(os.getenv("ZK_PORT", "4370"))
ZK_PASSWORD = int(os.getenv("ZK_PASSWORD", "0"))

# کش داده‌ها
_cache = {"users": [], "records": [], "last_sync": None}
_lock = threading.Lock()


def sync_device():
    """همگام‌سازی با دستگاه ZKTeco"""
    try:
        connector = ZKTecoConnector(ZK_IP, ZK_PORT, password=ZK_PASSWORD)
        if not connector.connect():
            return False, "خطا در اتصال به دستگاه"

        with connector:
            users = connector.get_users()
            records = connector.get_attendance()

        with _lock:
            _cache["users"] = users
            _cache["records"] = records
            _cache["last_sync"] = datetime.now().isoformat()

        logger.info(f"Synced: {len(users)} users, {len(records)} records")
        return True, f"{len(records)} رکورد از {len(users)} کارمند"

    except Exception as e:
        logger.error(f"Sync error: {e}")
        return False, str(e)


# ---- مسیرهای API ----

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/status")
def api_status():
    """وضعیت سیستم"""
    return jsonify({
        "device_ip": ZK_IP,
        "last_sync": _cache["last_sync"],
        "users_count": len(_cache["users"]),
        "records_count": len(_cache["records"]),
    })


@app.route("/api/sync", methods=["POST"])
def api_sync():
    """همگام‌سازی دستی"""
    success, message = sync_device()
    return jsonify({"success": success, "message": message})


@app.route("/api/users")
def api_users():
    """لیست کارکنان"""
    return jsonify(_cache["users"])


@app.route("/api/today")
def api_today():
    """تردد امروز"""
    with _lock:
        data = get_today_status(_cache["records"], _cache["users"])
    
    summary = {
        "present": sum(1 for r in data if r["status"] in ("present", "overtime")),
        "absent": sum(1 for r in data if r["status"] == "absent"),
        "late": sum(1 for r in data if r["status"] == "late"),
        "overtime": sum(1 for r in data if r["status"] == "overtime"),
        "total": len(data),
    }
    return jsonify({"summary": summary, "records": data})


@app.route("/api/monthly")
def api_monthly():
    """گزارش ماهانه"""
    year = request.args.get("year", date.today().year, type=int)
    month = request.args.get("month", date.today().month, type=int)
    
    with _lock:
        data = monthly_summary(_cache["records"], _cache["users"], year, month)
    return jsonify({"year": year, "month": month, "records": data})


@app.route("/api/late")
def api_late():
    """گزارش تاخیرها"""
    with _lock:
        data = late_report(_cache["records"], _cache["users"])
    return jsonify(data)


@app.route("/api/overtime")
def api_overtime():
    """گزارش اضافه‌کاری"""
    with _lock:
        data = overtime_report(_cache["records"], _cache["users"])
    return jsonify(data)


@app.route("/api/employee/<user_id>")
def api_employee(user_id):
    """گزارش یک کارمند"""
    year = request.args.get("year", date.today().year, type=int)
    month = request.args.get("month", date.today().month, type=int)
    
    with _lock:
        user = next((u for u in _cache["users"] if u["user_id"] == user_id), None)
        if not user:
            return jsonify({"error": "کارمند یافت نشد"}), 404
        summary = monthly_summary(_cache["records"], [user], year, month)
    
    return jsonify(summary[0] if summary else {})


if __name__ == "__main__":
    # همگام‌سازی اولیه هنگام راه‌اندازی
    logger.info("Starting ZKTeco Attendance Server...")
    sync_device()

    # اجرا روی پورت 5000
    app.run(host="0.0.0.0", port=5000, debug=False)
