"""
device_discovery.py — کشف خودکار دستگاه ZKTeco در شبکه محلی

قابلیت‌ها:
- اسکن سریع Subnet با Multi-threading
- Fallback به آخرین IP موفق در config.json
- حالت دستی برای وارد کردن IP و Port
"""

import socket
import json
import logging
import ipaddress
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from zk import ZK

logger = logging.getLogger(__name__)

CONFIG_FILE = Path("config.json")
DEFAULT_PORT = 4370
SCAN_TIMEOUT = 0.5   # ثانیه — برای هر IP
MAX_WORKERS  = 100   # تعداد thread‌های همزمان


# ──────────────────────────────────────────────
# مدیریت config.json
# ──────────────────────────────────────────────

def load_config() -> dict:
    """بارگذاری تنظیمات از config.json"""
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_config(data: dict):
    """ذخیره تنظیمات در config.json"""
    current = load_config()
    current.update(data)
    CONFIG_FILE.write_text(
        json.dumps(current, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    logger.info(f"Config saved: {data}")


# ──────────────────────────────────────────────
# اسکن شبکه
# ──────────────────────────────────────────────

def get_local_subnet() -> str:
    """تشخیص خودکار Subnet شبکه محلی"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        # تبدیل به subnet (مثلاً 192.168.1.0/24)
        parts = local_ip.rsplit(".", 1)
        return f"{parts[0]}.0/24"
    except Exception as e:
        logger.error(f"Cannot detect subnet: {e}")
        return "192.168.1.0/24"


def _test_single_ip(ip: str, port: int) -> str | None:
    """تست اتصال به یک IP — در thread جداگانه"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(SCAN_TIMEOUT)
        result = sock.connect_ex((ip, port))
        sock.close()
        if result == 0:
            return ip
    except Exception:
        pass
    return None


def scan_subnet(port: int = DEFAULT_PORT, progress_callback=None) -> list[str]:
    """
    اسکن سریع Subnet با Multi-threading
    
    :param port: پورت دستگاه ZKTeco (پیش‌فرض 4370)
    :param progress_callback: تابعی که (current, total) می‌گیرد
    :return: لیست IP‌های یافت‌شده
    """
    subnet = get_local_subnet()
    logger.info(f"Scanning subnet: {subnet} on port {port}")
    
    all_ips = [str(ip) for ip in ipaddress.IPv4Network(subnet, strict=False).hosts()]
    found = []
    completed = 0
    total = len(all_ips)

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(_test_single_ip, ip, port): ip for ip in all_ips}
        for future in as_completed(futures):
            completed += 1
            if progress_callback:
                progress_callback(completed, total)
            result = future.result()
            if result:
                found.append(result)
                logger.info(f"Found open port {port} at: {result}")

    return found


def verify_zkteco(ip: str, port: int = DEFAULT_PORT, password: int = 0) -> dict | None:
    """
    تأیید اینکه دستگاه یافت‌شده واقعاً ZKTeco است
    
    :return: dict اطلاعات دستگاه یا None
    """
    try:
        zk = ZK(ip, port=port, timeout=5, password=password)
        conn = zk.connect()
        info = {
            "ip": ip,
            "port": port,
            "firmware": conn.get_firmware_version(),
            "serial": conn.get_serialnumber(),
            "platform": conn.get_platform(),
            "device_name": conn.get_device_name(),
        }
        conn.disconnect()
        return info
    except Exception as e:
        logger.debug(f"{ip}:{port} is not ZKTeco: {e}")
        return None


# ──────────────────────────────────────────────
# منطق اصلی Discovery
# ──────────────────────────────────────────────

def discover_device(
    port: int = DEFAULT_PORT,
    password: int = 0,
    progress_callback=None
) -> dict | None:
    """
    کشف خودکار دستگاه ZKTeco:
    1. ابتدا آخرین IP موفق از config.json تست می‌شود
    2. اگر نبود یا جواب نداد → اسکن شبکه
    3. نتیجه در config.json ذخیره می‌شود
    
    :return: dict اطلاعات دستگاه یا None
    """
    config = load_config()

    # مرحله ۱: تست آخرین IP موفق (Fallback)
    last_ip = config.get("last_successful_ip")
    if last_ip:
        logger.info(f"Trying last known IP: {last_ip}")
        info = verify_zkteco(last_ip, port, password)
        if info:
            logger.info(f"Device found at last known IP: {last_ip}")
            return info
        logger.warning(f"Last known IP {last_ip} not responding, starting scan...")

    # مرحله ۲: اسکن شبکه
    candidates = scan_subnet(port, progress_callback)
    for ip in candidates:
        info = verify_zkteco(ip, port, password)
        if info:
            save_config({
                "last_successful_ip": ip,
                "port": port,
                "password": password,
            })
            return info

    logger.warning("No ZKTeco device found on network")
    return None


def manual_connect(ip: str, port: int = DEFAULT_PORT, password: int = 0) -> dict | None:
    """
    اتصال دستی با IP مشخص
    
    :return: dict اطلاعات دستگاه یا None
    """
    logger.info(f"Manual connect to {ip}:{port}")
    info = verify_zkteco(ip, port, password)
    if info:
        save_config({
            "last_successful_ip": ip,
            "port": port,
            "password": password,
        })
        return info
    return None
