"""
user_manager.py — مدیریت کاربران از سمت وب

وظایف:
- Polling مداوم سرور وب برای دریافت دستورات جدید
- ساخت کاربر روی دستگاه ZKTeco (فقط نام + ID)
- ارسال نتیجه به وب‌سایت
"""

import time
import logging
import requests
import hashlib
import json
from zk import ZK
from device_discovery import load_config

logger = logging.getLogger(__name__)

POLL_INTERVAL = 30   # هر چند ثانیه یکبار poll شود


# ──────────────────────────────────────────────
# ارتباط با سرور وب
# ──────────────────────────────────────────────

def _headers(token: str) -> dict:
    """هدرهای احراز هویت"""
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
    }


def fetch_pending_commands(remote_url: str, token: str) -> list[dict]:
    """
    دریافت دستورات در انتظار از سرور
    endpoint: GET /api/commands/pending
    """
    try:
        resp = requests.get(
            f"{remote_url.rstrip('/')}/api/commands/pending",
            headers=_headers(token),
            timeout=10,
        )
        if resp.status_code == 200:
            return resp.json().get("commands", [])
        elif resp.status_code == 401:
            logger.error("Token نامعتبر است — لطفاً توکن را بررسی کنید")
        else:
            logger.warning(f"Fetch commands: HTTP {resp.status_code}")
    except requests.exceptions.ConnectionError:
        logger.debug("Offline — cannot fetch commands")
    except Exception as e:
        logger.error(f"fetch_pending_commands error: {e}")
    return []


def report_command_result(
    remote_url: str,
    token: str,
    command_id: int,
    success: bool,
    message: str
):
    """
    ارسال نتیجه اجرای دستور به سرور
    endpoint: POST /api/commands/result
    """
    try:
        requests.post(
            f"{remote_url.rstrip('/')}/api/commands/result",
            headers=_headers(token),
            json={
                "command_id": command_id,
                "success": success,
                "message": message,
            },
            timeout=10,
        )
    except Exception as e:
        logger.error(f"report_command_result error: {e}")


# ──────────────────────────────────────────────
# عملیات روی دستگاه
# ──────────────────────────────────────────────

def create_user_on_device(
    ip: str,
    port: int,
    password: int,
    user_id: str,
    name: str,
) -> tuple[bool, str]:
    """
    ساخت کاربر جدید روی دستگاه ZKTeco
    
    :return: (موفق, پیام)
    """
    try:
        zk = ZK(ip, port=port, timeout=5, password=password)
        conn = zk.connect()

        # بررسی تکراری نبودن user_id
        existing_users = conn.get_users()
        for u in existing_users:
            if str(u.user_id) == str(user_id):
                conn.disconnect()
                return False, f"کاربر با ID {user_id} قبلاً وجود دارد"

        conn.set_user(
            uid=int(user_id),
            name=name,
            privilege=0,      # کاربر عادی
            password="",
            group_id="",
            user_id=str(user_id),
        )
        conn.disconnect()
        logger.info(f"User created on device: {user_id} - {name}")
        return True, f"کاربر '{name}' با موفقیت روی دستگاه ثبت شد"

    except Exception as e:
        logger.error(f"create_user_on_device error: {e}")
        return False, f"خطا در ساخت کاربر: {str(e)}"


def delete_user_on_device(
    ip: str,
    port: int,
    password: int,
    user_id: str,
) -> tuple[bool, str]:
    """حذف کاربر از دستگاه"""
    try:
        zk = ZK(ip, port=port, timeout=5, password=password)
        conn = zk.connect()
        conn.delete_user(uid=int(user_id))
        conn.disconnect()
        return True, f"کاربر {user_id} از دستگاه حذف شد"
    except Exception as e:
        return False, f"خطا در حذف کاربر: {str(e)}"


# ──────────────────────────────────────────────
# حلقه Polling
# ──────────────────────────────────────────────

def process_command(cmd: dict, ip: str, port: int, password: int) -> tuple[bool, str]:
    """پردازش یک دستور دریافتی"""
    action = cmd.get("action", "")

    if action == "create_user":
        user_id = cmd.get("user_id")
        name    = cmd.get("name", "")
        if not user_id or not name:
            return False, "user_id و name الزامی هستند"
        return create_user_on_device(ip, port, password, user_id, name)

    elif action == "delete_user":
        user_id = cmd.get("user_id")
        if not user_id:
            return False, "user_id الزامی است"
        return delete_user_on_device(ip, port, password, user_id)

    else:
        return False, f"دستور ناشناخته: {action}"


def run_user_manager_loop(remote_url: str, token: str, stop_event=None):
    """
    حلقه اصلی Polling — در یک thread جداگانه اجرا می‌شود
    
    :param stop_event: threading.Event برای توقف حلقه
    """
    logger.info("User manager polling started")

    while True:
        if stop_event and stop_event.is_set():
            break

        try:
            config = load_config()
            ip       = config.get("last_successful_ip")
            port     = config.get("port", 4370)
            password = config.get("password", 0)

            if not ip:
                logger.warning("No device IP configured — skipping user commands")
                time.sleep(POLL_INTERVAL)
                continue

            commands = fetch_pending_commands(remote_url, token)
            for cmd in commands:
                cmd_id = cmd.get("id")
                logger.info(f"Processing command #{cmd_id}: {cmd.get('action')}")
                success, message = process_command(cmd, ip, port, password)
                report_command_result(remote_url, token, cmd_id, success, message)

        except Exception as e:
            logger.error(f"User manager loop error: {e}")

        time.sleep(POLL_INTERVAL)
