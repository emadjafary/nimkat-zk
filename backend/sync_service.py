"""
sync_service.py — سرویس سینک خودکار با سرور وبسایت

هر X دقیقه یکبار:
1. داده‌های جدید را از دستگاه ZKTeco می‌گیرد
2. اگر اینترنت وصل است → به سرور وبسایت ارسال می‌کند
3. اگر آفلاین است → در SQLite محلی نگه می‌دارد
4. به محض اتصال اینترنت، صف آفلاین را هم ارسال می‌کند

اجرا: python sync_service.py
"""

import sqlite3
import json
import time
import logging
import socket
import os
import hashlib
from datetime import datetime, date
from pathlib import Path

import requests
from zk_connector import ZKTecoConnector

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("sync.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# تنظیمات — اینجا را ویرایش کنید
# ──────────────────────────────────────────────
ZK_IP          = os.getenv("ZK_IP", "192.168.1.201")
ZK_PORT        = int(os.getenv("ZK_PORT", "4370"))
ZK_PASSWORD    = int(os.getenv("ZK_PASSWORD", "0"))

REMOTE_URL     = os.getenv("REMOTE_URL", "https://yourwebsite.com/api/attendance/sync")
API_SECRET     = os.getenv("API_SECRET", "your-secret-key-here")   # باید با سرور یکسان باشد

SYNC_INTERVAL  = int(os.getenv("SYNC_INTERVAL", "300"))   # هر چند ثانیه یکبار (300 = 5 دقیقه)
LOCAL_DB       = os.getenv("LOCAL_DB", "attendance_local.db")
# ──────────────────────────────────────────────


# ──────────────── دیتابیس محلی ────────────────

def init_db():
    """ساخت جدول‌های SQLite محلی"""
    conn = sqlite3.connect(LOCAL_DB)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS attendance_queue (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     TEXT NOT NULL,
            timestamp   TEXT NOT NULL,
            punch       INTEGER,
            status      INTEGER,
            synced      INTEGER DEFAULT 0,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS users_cache (
            user_id     TEXT PRIMARY KEY,
            name        TEXT,
            updated_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS sync_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            synced_at   TEXT,
            records_sent INTEGER,
            success     INTEGER,
            message     TEXT
        );

        CREATE UNIQUE INDEX IF NOT EXISTS idx_att_unique
            ON attendance_queue(user_id, timestamp);
    """)
    conn.commit()
    conn.close()
    logger.info("Local DB initialized")


def save_records_locally(records: list[dict], users: list[dict]):
    """ذخیره رکوردها و کاربران در SQLite"""
    conn = sqlite3.connect(LOCAL_DB)
    saved = 0
    for r in records:
        try:
            conn.execute(
                "INSERT OR IGNORE INTO attendance_queue (user_id, timestamp, punch, status) VALUES (?,?,?,?)",
                (r["user_id"], r["timestamp"], r.get("punch", 0), r.get("status", 0))
            )
            saved += conn.execute("SELECT changes()").fetchone()[0]
        except Exception as e:
            logger.warning(f"Insert error: {e}")

    for u in users:
        conn.execute(
            "INSERT OR REPLACE INTO users_cache (user_id, name) VALUES (?,?)",
            (u["user_id"], u.get("name", ""))
        )

    conn.commit()
    conn.close()
    logger.info(f"Saved {saved} new records to local DB")
    return saved


def get_unsynced_records() -> list[dict]:
    """دریافت رکوردهایی که هنوز به سرور ارسال نشده‌اند"""
    conn = sqlite3.connect(LOCAL_DB)
    rows = conn.execute(
        "SELECT id, user_id, timestamp, punch, status FROM attendance_queue WHERE synced=0 ORDER BY timestamp LIMIT 500"
    ).fetchall()
    conn.close()
    return [{"_id": r[0], "user_id": r[1], "timestamp": r[2], "punch": r[3], "status": r[4]} for r in rows]


def get_all_users() -> list[dict]:
    conn = sqlite3.connect(LOCAL_DB)
    rows = conn.execute("SELECT user_id, name FROM users_cache").fetchall()
    conn.close()
    return [{"user_id": r[0], "name": r[1]} for r in rows]


def mark_synced(ids: list[int]):
    """علامت‌گذاری رکوردهای ارسال‌شده"""
    if not ids:
        return
    conn = sqlite3.connect(LOCAL_DB)
    conn.execute(f"UPDATE attendance_queue SET synced=1 WHERE id IN ({','.join('?' for _ in ids)})", ids)
    conn.commit()
    conn.close()


def log_sync(count: int, success: bool, message: str):
    conn = sqlite3.connect(LOCAL_DB)
    conn.execute(
        "INSERT INTO sync_log (synced_at, records_sent, success, message) VALUES (?,?,?,?)",
        (datetime.now().isoformat(), count, 1 if success else 0, message)
    )
    conn.commit()
    conn.close()


# ──────────────── بررسی اینترنت ────────────────

def is_internet_available(host="8.8.8.8", port=53, timeout=3) -> bool:
    """بررسی ساده اتصال اینترنت"""
    try:
        socket.setdefaulttimeout(timeout)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect((host, port))
        return True
    except Exception:
        return False


# ──────────────── ارسال به سرور ────────────────

def make_signature(payload: str) -> str:
    """امضای HMAC برای احراز هویت"""
    return hashlib.sha256(f"{API_SECRET}{payload}".encode()).hexdigest()


def push_to_remote(records: list[dict], users: list[dict]) -> tuple[bool, str]:
    """ارسال داده‌ها به سرور وبسایت"""
    if not records:
        return True, "nothing to send"

    payload = {
        "records": records,
        "users": users,
        "sent_at": datetime.now().isoformat(),
        "device_ip": ZK_IP,
    }
    body = json.dumps(payload, ensure_ascii=False)
    signature = make_signature(body)

    try:
        resp = requests.post(
            REMOTE_URL,
            data=body,
            headers={
                "Content-Type": "application/json",
                "X-Signature": signature,
                "X-Device": ZK_IP,
            },
            timeout=15,
        )
        if resp.status_code == 200:
            return True, f"{len(records)} records sent"
        else:
            return False, f"HTTP {resp.status_code}: {resp.text[:200]}"
    except requests.exceptions.ConnectionError:
        return False, "connection error"
    except requests.exceptions.Timeout:
        return False, "request timed out"
    except Exception as e:
        return False, str(e)


# ──────────────── چرخه اصلی ────────────────

def fetch_from_device() -> tuple[list, list]:
    """دریافت داده از دستگاه ZKTeco"""
    try:
        connector = ZKTecoConnector(ZK_IP, ZK_PORT, password=ZK_PASSWORD)
        if not connector.connect():
            logger.warning("Cannot connect to ZKTeco device")
            return [], []
        with connector:
            users = connector.get_users()
            records = connector.get_attendance()
        logger.info(f"Fetched {len(records)} records, {len(users)} users from device")
        return records, users
    except Exception as e:
        logger.error(f"Device fetch error: {e}")
        return [], []


def sync_cycle():
    """یک چرخه کامل سینک"""
    logger.info("── Sync cycle started ──")

    # ۱. دریافت از دستگاه
    records, users = fetch_from_device()
    if records:
        save_records_locally(records, users)

    # ۲. بررسی اینترنت
    if not is_internet_available():
        logger.info("Offline — data saved locally, will sync later")
        return

    # ۳. ارسال رکوردهای صف
    unsynced = get_unsynced_records()
    all_users = get_all_users()

    if not unsynced:
        logger.info("Nothing to sync")
        return

    logger.info(f"Sending {len(unsynced)} records to remote server...")
    clean = [{k: v for k, v in r.items() if k != "_id"} for r in unsynced]
    success, message = push_to_remote(clean, all_users)

    if success:
        mark_synced([r["_id"] for r in unsynced])
        logger.info(f"Sync OK: {message}")
        log_sync(len(unsynced), True, message)
    else:
        logger.warning(f"Sync failed: {message}")
        log_sync(len(unsynced), False, message)


def run():
    """حلقه اصلی سرویس"""
    logger.info(f"Sync service started | Device: {ZK_IP} | Remote: {REMOTE_URL} | Interval: {SYNC_INTERVAL}s")
    init_db()

    while True:
        try:
            sync_cycle()
        except Exception as e:
            logger.error(f"Unexpected error in sync cycle: {e}")

        logger.info(f"Next sync in {SYNC_INTERVAL} seconds...")
        time.sleep(SYNC_INTERVAL)


if __name__ == "__main__":
    run()
