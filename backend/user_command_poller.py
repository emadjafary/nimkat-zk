"""
user_command_poller.py — مدیریت کاربران از سمت وب (Polling)

این ماژول به‌صورت دوره‌ای با وب‌سایت تماس می‌گیرد، دستورات «ساخت کاربر جدید»
(فقط Name + User_ID عددی) را می‌گیرد، کاربر را روی دستگاه ZKTeco ثبت می‌کند
(ثبت اثر انگشت/چهره به‌صورت محلی روی خود دستگاه انجام می‌شود) و نتیجه را
به وب‌سایت برمی‌گرداند.

امنیت: هر درخواست با هدر X-Device-Token همراه است (DEVICE_TOKEN) که
سرور از طریق آن، دستگاه فرستنده را تایید می‌کند.

اجرا: مستقل (python user_command_poller.py) یا به‌صورت Thread داخل sync_service
"""

import logging
import os
import time

import requests

from zk_connector import ZKTecoConnector

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# تنظیمات
# ──────────────────────────────────────────────
REMOTE_BASE      = os.getenv("REMOTE_BASE_URL", "https://yourwebsite.com")
COMMANDS_URL     = os.getenv("USER_COMMANDS_URL", f"{REMOTE_BASE}/api/device/commands")
RESULT_URL_TMPL  = os.getenv("USER_COMMAND_RESULT_URL", f"{REMOTE_BASE}/api/device/commands/{{id}}/result")

DEVICE_TOKEN     = os.getenv("DEVICE_TOKEN", "")     # توکن اختصاصی دستگاه - بعد از لاگین در پنل ساخته و اینجا ست می‌شود
POLL_INTERVAL    = int(os.getenv("USER_POLL_INTERVAL", "20"))   # هر چند ثانیه یکبار سوال کند


def _headers() -> dict:
    return {
        "Content-Type": "application/json",
        "X-Device-Token": DEVICE_TOKEN,
    }


def fetch_pending_commands() -> list[dict]:
    """دریافت دستورات «ساخت کاربر» در انتظار از سمت سرور"""
    if not DEVICE_TOKEN:
        logger.warning("DEVICE_TOKEN تنظیم نشده - دریافت دستورات از سرور غیرفعال است")
        return []
    try:
        resp = requests.get(COMMANDS_URL, headers=_headers(), timeout=15)
        if resp.status_code == 401:
            logger.error("DEVICE_TOKEN نامعتبر است - سرور درخواست را رد کرد (401)")
            return []
        if resp.status_code != 200:
            logger.warning(f"دریافت دستورات ناموفق: HTTP {resp.status_code}")
            return []
        data = resp.json()
        return data.get("commands", [])
    except requests.exceptions.RequestException as e:
        logger.warning(f"خطا در ارتباط با سرور برای دریافت دستورات: {e}")
        return []


def report_result(command_id, success: bool, message: str):
    """ارسال نتیجه اجرای دستور به سرور"""
    url = RESULT_URL_TMPL.format(id=command_id)
    try:
        resp = requests.post(
            url,
            json={"success": success, "message": message},
            headers=_headers(),
            timeout=15,
        )
        if resp.status_code != 200:
            logger.warning(f"ارسال نتیجه دستور {command_id} ناموفق بود: HTTP {resp.status_code}")
    except requests.exceptions.RequestException as e:
        logger.warning(f"خطا در ارسال نتیجه دستور {command_id}: {e}")


def create_user_on_device(connector: ZKTecoConnector, user_id: int, name: str) -> tuple[bool, str]:
    """
    ثبت کاربر جدید (فقط نام و آی‌دی) روی دستگاه ZKTeco.
    اثر انگشت/چهره بعدا توسط خود کاربر روی دستگاه ثبت می‌شود.
    """
    try:
        # کتابخانه pyzk متد set_user را برای ساخت/ویرایش کاربر فراهم می‌کند
        connector._conn.set_user(uid=int(user_id), name=name, privilege=0, user_id=str(user_id))
        logger.info(f"کاربر '{name}' (ID={user_id}) روی دستگاه ساخته شد")
        return True, f"user {user_id} ({name}) created on device"
    except Exception as e:
        logger.error(f"ساخت کاربر {user_id} روی دستگاه ناموفق بود: {e}")
        return False, str(e)


def process_pending_commands(ip: str, port: int, password: int = 0):
    """یک دور کامل: گرفتن دستورات در انتظار، اجرای آن‌ها روی دستگاه، گزارش نتیجه"""
    commands = fetch_pending_commands()
    if not commands:
        return

    logger.info(f"{len(commands)} دستور ساخت کاربر در انتظار پردازش است")

    connector = ZKTecoConnector(ip, port, password=password)
    if not connector.connect():
        logger.warning("اتصال به دستگاه برای پردازش دستورات کاربر ناموفق بود - بعدا تلاش می‌شود")
        return

    try:
        for cmd in commands:
            cmd_id = cmd.get("id")
            user_id = cmd.get("user_id")
            name = cmd.get("name", "")

            if user_id is None or not str(user_id).isdigit():
                report_result(cmd_id, False, "user_id باید عددی باشد")
                continue

            success, message = create_user_on_device(connector, int(user_id), name)
            report_result(cmd_id, success, message)
    finally:
        connector.disconnect()


def run(resolve_ip_fn=None, password: int = 0):
    """
    حلقه Polling - مدام (هر POLL_INTERVAL ثانیه) از سرور می‌پرسد آیا
    دستور ساخت کاربر جدیدی هست یا نه.

    resolve_ip_fn: تابعی که (ip, port) فعلی دستگاه را برمی‌گرداند
                   (برای هماهنگی با ماژول device_discovery - در صورت تغییر IP دستگاه، اینجا هم به‌روز می‌شود)
    """
    logger.info(f"سرویس مدیریت کاربران از طریق وب فعال شد | بررسی هر {POLL_INTERVAL} ثانیه")

    while True:
        try:
            if resolve_ip_fn:
                ip, port = resolve_ip_fn()
            else:
                ip = os.getenv("ZK_IP", "192.168.1.201")
                port = int(os.getenv("ZK_PORT", "4370"))

            if ip:
                process_pending_commands(ip, port, password=int(os.getenv("ZK_PASSWORD", "0")))
            else:
                logger.warning("IP دستگاه شناخته‌شده نیست - پردازش دستورات کاربر این دور رد شد")
        except Exception as e:
            logger.error(f"خطای غیرمنتظره در حلقه مدیریت کاربران: {e}")

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    run()
