"""
اتصال به دستگاه ZKTeco از طریق شبکه محلی
نیاز به نصب: pip install zk
"""

from zk import ZK, const
from datetime import datetime, date
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class ZKTecoConnector:
    def __init__(self, ip: str, port: int = 4370, timeout: int = 5, password: int = 0):
        self.ip = ip
        self.port = port
        self.timeout = timeout
        self.password = password
        self._zk = ZK(ip, port=port, timeout=timeout, password=password, force_udp=False, ommit_ping=False)
        self._conn = None

    def connect(self):
        """اتصال به دستگاه"""
        try:
            self._conn = self._zk.connect()
            logger.info(f"Connected to ZKTeco device at {self.ip}:{self.port}")
            return True
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            return False

    def disconnect(self):
        """قطع اتصال"""
        if self._conn:
            self._conn.disconnect()
            self._conn = None

    def get_users(self) -> list[dict]:
        """دریافت لیست کارکنان از دستگاه"""
        if not self._conn:
            raise ConnectionError("Not connected to device")
        users = self._conn.get_users()
        result = []
        for u in users:
            result.append({
                "user_id": u.user_id,
                "name": u.name,
                "privilege": u.privilege,
                "uid": u.uid,
            })
        return result

    def get_attendance(self, start_date: Optional[date] = None, end_date: Optional[date] = None) -> list[dict]:
        """دریافت تراکنش‌های حضور و غیاب"""
        if not self._conn:
            raise ConnectionError("Not connected to device")

        attendance = self._conn.get_attendance()
        result = []

        for att in attendance:
            att_date = att.timestamp.date() if hasattr(att.timestamp, 'date') else att.timestamp

            if start_date and att_date < start_date:
                continue
            if end_date and att_date > end_date:
                continue

            result.append({
                "user_id": att.user_id,
                "timestamp": att.timestamp.isoformat() if isinstance(att.timestamp, datetime) else str(att.timestamp),
                "punch": att.punch,  # 0=check-in, 1=check-out
                "status": att.status,
            })

        return sorted(result, key=lambda x: x["timestamp"])

    def get_today_attendance(self) -> list[dict]:
        """تردد امروز"""
        today = date.today()
        return self.get_attendance(start_date=today, end_date=today)

    def get_device_info(self) -> dict:
        """اطلاعات دستگاه"""
        if not self._conn:
            raise ConnectionError("Not connected to device")
        return {
            "firmware": self._conn.get_firmware_version(),
            "serial": self._conn.get_serialnumber(),
            "platform": self._conn.get_platform(),
            "device_name": self._conn.get_device_name(),
            "users_count": self._conn.read_sizes().att_count,
        }

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *args):
        self.disconnect()
