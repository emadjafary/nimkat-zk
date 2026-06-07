"""
remote_api.py — endpoint روی سرور وبسایت

این فایل روی سرور اینترنتی شما اجرا می‌شه (نه شبکه محلی).
دستگاه‌های شعبه‌های مختلف به این endpoint ارسال می‌کنند.

pip install flask flask-sqlalchemy
"""

from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import hashlib
import os
import json

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL", "sqlite:///attendance_remote.db"
)
db = SQLAlchemy(app)

API_SECRET = os.getenv("API_SECRET", "your-secret-key-here")  # باید با sync_service یکسان باشد


# ──────────────── مدل‌های DB ────────────────

class AttendanceRecord(db.Model):
    __tablename__ = "attendance"
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.String(50), nullable=False)
    timestamp  = db.Column(db.String(30), nullable=False)
    punch      = db.Column(db.Integer)
    status     = db.Column(db.Integer)
    device_ip  = db.Column(db.String(20))
    received_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("user_id", "timestamp", name="uq_user_ts"),
    )


class UserRecord(db.Model):
    __tablename__ = "users"
    user_id    = db.Column(db.String(50), primary_key=True)
    name       = db.Column(db.String(100))
    device_ip  = db.Column(db.String(20))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


with app.app_context():
    db.create_all()


# ──────────────── احراز هویت ────────────────

def verify_signature(body: bytes, signature: str) -> bool:
    expected = hashlib.sha256(f"{API_SECRET}{body.decode()}".encode()).hexdigest()
    return expected == signature


# ──────────────── Endpoints ────────────────

@app.route("/api/attendance/sync", methods=["POST"])
def receive_sync():
    """دریافت داده از sync_service شعبه‌ها"""
    sig = request.headers.get("X-Signature", "")
    if not verify_signature(request.data, sig):
        return jsonify({"error": "unauthorized"}), 401

    try:
        payload = request.get_json()
        device_ip = request.headers.get("X-Device", "unknown")
        records = payload.get("records", [])
        users = payload.get("users", [])
    except Exception:
        return jsonify({"error": "invalid payload"}), 400

    saved = 0
    for r in records:
        try:
            rec = AttendanceRecord(
                user_id=r["user_id"],
                timestamp=r["timestamp"],
                punch=r.get("punch", 0),
                status=r.get("status", 0),
                device_ip=device_ip,
            )
            db.session.merge(rec)
            saved += 1
        except Exception:
            pass

    for u in users:
        user = UserRecord(
            user_id=u["user_id"],
            name=u.get("name", ""),
            device_ip=device_ip,
        )
        db.session.merge(user)

    db.session.commit()
    return jsonify({"ok": True, "saved": saved}), 200


@app.route("/api/attendance/today")
def today():
    """تردد امروز از دیتابیس مرکزی"""
    today_str = datetime.now().strftime("%Y-%m-%d")
    rows = AttendanceRecord.query.filter(
        AttendanceRecord.timestamp.startswith(today_str)
    ).order_by(AttendanceRecord.timestamp.desc()).all()

    return jsonify([{
        "user_id": r.user_id,
        "timestamp": r.timestamp,
        "punch": r.punch,
        "device": r.device_ip,
    } for r in rows])


@app.route("/api/users")
def users():
    return jsonify([{"user_id": u.user_id, "name": u.name} for u in UserRecord.query.all()])


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
