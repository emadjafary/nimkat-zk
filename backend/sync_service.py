"""
sync_service.py — سرویس اصلی (نسخه ۲)

قابلیت‌های جدید:
- Auto-Discovery دستگاه در شبکه + Fallback به config.json
- Polling دستورات کاربر از وب‌سایت (user_manager)
- احراز هویت با Bearer Token
- همه قابلیت‌های قبلی (sync، آفلاین صف، HMAC)
"""

import sqlite3
import json
import time
import logging
import socket
import os
import hashlib
import threading
from datetime import datetime, date
from pathlib import Path

import requests
from dotenv import load_dotenv
from zk import ZK

from device_discovery import discover_device, manual_connect, load_config, save_config
from user_manager import run_user_manager_loop

load_dotenv()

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
# تنظیمات
# ──────────────────────────────────────────────
ZK_PORT        = int(os.getenv("ZK_PORT", "4370"))
ZK_PASSWORD    = int(os.getenv("ZK_PASSWORD", "0"))
ZK_IP_MANUAL   = os.getenv("ZK_IP", "")           # اگر خالی باشد → Auto-Discovery

REMOTE_URL     = os.getenv("REMOTE_URL", "https://yourwebsite.com")
API_SECRET     = os.getenv("API_SECRET", "your-secret-key")
API_TOKEN      = os.getenv("API_TOKEN", "")        # توکن احراز هویت وب‌سایت

SYNC_INTERVAL  = int(os.getenv("SYNC_INTERVAL", "300"))
LOCAL_DB       = os.getenv("LOCAL_DB", "attendance_local.db")
# ──────────────────────────────────────────────


# ──────────────────────────────────────────────
# دیتابیس محلی (بدون تغییر از نسخه قبل)
# ──────────────────────────────────────────────

def init_db():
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
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            synced_at    TEXT,
            records_sent INTEGER,
            success      INTEGER,
            message      TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_att_unique
            ON attendance_queue(user_id, timestamp);
    """)
    conn.commit()
    conn.close()


def save_records_locally(records: list, users: list) -> int:
    conn = sqlite3.connect(LOCAL_DB)
    saved = 0
    for r in records:
        try:
            conn.execute(
                "INSERT OR IGNORE INTO attendance_queue (user_id, timestamp, punch, status) VALUES (?,?,?,?)",
                (r["user_id"], r["timestamp"], r.get("punch", 0), r.get("status", 0))
            )
            saved += conn.execute("SELECT changes()").fetchone()[0]
        except Exception:
            pass
    for u in users:
        conn.execute(
            "INSERT OR REPLACE INTO users_cache (user_id, name) VALUES (?,?)",
            (u["user_id"], u.get("name", ""))
        )
    conn.commit()
    conn.close()
    return saved


def get_unsynced_records() -> list:
    conn = sqlite3.connect(LOCAL_DB)
    rows = conn.execute(
        "SELECT id, user_id, timestamp, punch, status FROM attendance_queue WHERE synced=0 ORDER BY timestamp LIMIT 500"
    ).fetchall()
    conn.close()
    return [{"_id": r[0], "user_id": r[1], "timestamp": r[2], "punch": r[3], "status": r[4]} for r in rows]


def get_all_users() -> list:
    conn = sqlite3.connect(LOCAL_DB)
    rows = conn.execute("SELECT user_id, name FROM users_cache").fetchall()
    conn.close()
    return [{"user_id": r[0], "name": r[1]} for r in rows]


def mark_synced(ids: list):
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


# ──────────────────────────────────────────────
# بررسی اینترنت
# ──────────────────────────────────────────────

def is_internet_available() -> bool:
    try:
        socket.setdefaulttimeout(3)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(("8.8.8.8", 53))
        return True
    except Exception:
        return False


# ──────────────────────────────────────────────
# ارسال به سرور (با HMAC امضا)
# ──────────────────────────────────────────────

def make_signature(payload: str) -> str:
    return hashlib.sha256(f"{API_SECRET}{payload}".encode()).hexdigest()


def push_to_remote(records: list, users: list) -> tuple[bool, str]:
    if not records:
        return True, "nothing to send"

    payload = {
        "records": records,
        "users": users,
        "sent_at": datetime.now().isoformat(),
    }
    body = json.dumps(payload, ensure_ascii=False)
    signature = make_signature(body)

    headers = {
        "Content-Type": "application/json",
        "X-Signature": signature,
    }
    # اگر Token تنظیم شده، آن را هم اضافه کن
    if API_TOKEN:
        headers["Authorization"] = f"Bearer {API_TOKEN}"

    try:
        resp = requests.post(
            f"{REMOTE_URL.rstrip('/')}/attendance/api/sync.php",
            data=body,
            headers=headers,
            timeout=15,
        )
        if resp.status_code == 200:
            return True, f"{len(records)} records sent"
        else:
            return False, f"HTTP {resp.status_code}: {resp.text[:200]}"
    except requests.exceptions.ConnectionError:
        return False, "connection error"
    except Exception as e:
        return False, str(e)


# ──────────────────────────────────────────────
# کشف / اتصال دستگاه
# ──────────────────────────────────────────────

def get_device_ip() -> str | None:
    """
    تعیین IP دستگاه:
    1. اگر ZK_IP_MANUAL تنظیم شده → حالت دستی
    2. در غیر این صورت → Auto-Discovery
    """
    if ZK_IP_MANUAL:
        logger.info(f"Manual mode: using IP {ZK_IP_MANUAL}")
        result = manual_connect(ZK_IP_MANUAL, ZK_PORT, ZK_PASSWORD)
        if result:
            return ZK_IP_MANUAL
        logger.error(f"Cannot connect to manual IP: {ZK_IP_MANUAL}")
        return None

    logger.info("Auto-Discovery mode: scanning network...")
    result = discover_device(ZK_PORT, ZK_PASSWORD)
    if result:
        return result["ip"]
    return None


# ──────────────────────────────────────────────
# چرخه اصلی Sync
# ──────────────────────────────────────────────

def fetch_from_device(ip: str) -> tuple[list, list]:
    try:
        zk = ZK(ip, port=ZK_PORT, timeout=10, password=ZK_PASSWORD)
        conn = zk.connect()
        users   = [{"user_id": u.user_id, "name": u.name} for u in conn.get_users()]
        records = []
        for att in conn.get_attendance():
            records.append({
                "user_id": att.user_id,
                "timestamp": att.timestamp.isoformat() if hasattr(att.timestamp, "isoformat") else str(att.timestamp),
                "punch": att.punch,
                "status": att.status,
            })
        conn.disconnect()
        logger.info(f"Fetched {len(records)} records, {len(users)} users from device")
        return records, users
    except Exception as e:
        logger.error(f"Device fetch error: {e}")
        return [], []


def sync_cycle(device_ip: str):
    logger.info("── Sync cycle started ──")

    records, users = fetch_from_device(device_ip)
    if records:
        saved = save_records_locally(records, users)
        logger.info(f"Saved {saved} new records to local DB")

    if not is_internet_available():
        logger.info("Offline — data queued locally")
        return

    unsynced   = get_unsynced_records()
    all_users  = get_all_users()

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


# ──────────────────────────────────────────────
# نقطه شروع
# ──────────────────────────────────────────────

def run():
    logger.info("ZKTeco Sync Service v2 starting...")
    init_db()

    # کشف دستگاه
    device_ip = get_device_ip()
    if not device_ip:
        logger.error("No device found. Set ZK_IP manually or check network.")
        return

    logger.info(f"Device IP: {device_ip}")

    # راه‌اندازی User Manager در thread جداگانه
    if API_TOKEN:
        stop_event = threading.Event()
        um_thread = threading.Thread(
            target=run_user_manager_loop,
            args=(REMOTE_URL, API_TOKEN, stop_event),
            daemon=True,
            name="UserManager"
        )
        um_thread.start()
        logger.info("User manager polling thread started")
    else:
        logger.warning("API_TOKEN not set — user management disabled")

    # حلقه اصلی Sync
    while True:
        try:
            sync_cycle(device_ip)
        except Exception as e:
            logger.error(f"Sync cycle error: {e}")
        logger.info(f"Next sync in {SYNC_INTERVAL} seconds...")
        time.sleep(SYNC_INTERVAL)


if __name__ == "__main__":
    run()
