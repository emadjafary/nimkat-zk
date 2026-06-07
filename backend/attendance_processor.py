"""
پردازش داده‌های حضور و غیاب
محاسبه تاخیر، اضافه‌کاری، کارکرد ماهانه
"""

from datetime import datetime, date, timedelta
from collections import defaultdict
from typing import Optional


SHIFT_START = "08:00"   # ساعت شروع کار
SHIFT_END = "17:00"     # ساعت پایان کار
LATE_TOLERANCE_MINUTES = 15  # تسامح تاخیر (دقیقه)


def parse_time(t: str) -> datetime:
    return datetime.strptime(t, "%H:%M")


def group_by_user_and_date(records: list[dict]) -> dict:
    """گروه‌بندی تراکنش‌ها بر اساس کاربر و تاریخ"""
    grouped = defaultdict(lambda: defaultdict(list))
    for r in records:
        ts = datetime.fromisoformat(r["timestamp"])
        day = ts.date().isoformat()
        grouped[r["user_id"]][day].append(ts)
    return grouped


def process_daily(timestamps: list[datetime]) -> dict:
    """
    پردازش تردد یک روز:
    - اولین تایم‌استمپ = ورود
    - آخرین تایم‌استمپ = خروج
    """
    if not timestamps:
        return {"check_in": None, "check_out": None, "worked_hours": 0,
                "late_minutes": 0, "overtime_minutes": 0, "status": "absent"}

    timestamps_sorted = sorted(timestamps)
    check_in = timestamps_sorted[0]
    check_out = timestamps_sorted[-1] if len(timestamps_sorted) > 1 else None

    shift_start = check_in.replace(
        hour=int(SHIFT_START.split(":")[0]),
        minute=int(SHIFT_START.split(":")[1]),
        second=0
    )
    shift_end = check_in.replace(
        hour=int(SHIFT_END.split(":")[0]),
        minute=int(SHIFT_END.split(":")[1]),
        second=0
    )

    # محاسبه تاخیر
    late_minutes = 0
    if check_in > shift_start + timedelta(minutes=LATE_TOLERANCE_MINUTES):
        late_minutes = int((check_in - shift_start).total_seconds() / 60)

    # محاسبه ساعت کارکرد و اضافه‌کاری
    worked_minutes = 0
    overtime_minutes = 0
    if check_out:
        worked_minutes = int((check_out - check_in).total_seconds() / 60)
        shift_duration = int((shift_end - shift_start).total_seconds() / 60)
        if worked_minutes > shift_duration:
            overtime_minutes = worked_minutes - shift_duration

    # وضعیت
    if not check_out:
        status = "present"
    elif late_minutes > 0:
        status = "late"
    elif overtime_minutes > 0:
        status = "overtime"
    else:
        status = "present"

    return {
        "check_in": check_in.strftime("%H:%M"),
        "check_out": check_out.strftime("%H:%M") if check_out else None,
        "worked_hours": round(worked_minutes / 60, 1),
        "late_minutes": late_minutes,
        "overtime_minutes": overtime_minutes,
        "status": status,
    }


def get_today_status(records: list[dict], users: list[dict]) -> list[dict]:
    """وضعیت تردد امروز برای همه کارکنان"""
    today = date.today().isoformat()
    grouped = group_by_user_and_date(records)

    user_map = {u["user_id"]: u["name"] for u in users}
    result = []

    for user in users:
        uid = user["user_id"]
        daily_records = grouped.get(uid, {}).get(today, [])
        daily = process_daily(daily_records)
        result.append({
            "user_id": uid,
            "name": user_map.get(uid, uid),
            **daily
        })

    return result


def monthly_summary(records: list[dict], users: list[dict], year: int, month: int) -> list[dict]:
    """گزارش ماهانه هر کارمند"""
    grouped = group_by_user_and_date(records)
    user_map = {u["user_id"]: u["name"] for u in users}
    result = []

    for user in users:
        uid = user["user_id"]
        user_days = grouped.get(uid, {})
        
        work_days = 0
        total_hours = 0.0
        total_late = 0
        total_overtime = 0

        for day_str, timestamps in user_days.items():
            day = date.fromisoformat(day_str)
            if day.year == year and day.month == month and day.weekday() < 5:
                daily = process_daily(timestamps)
                work_days += 1
                total_hours += daily["worked_hours"]
                total_late += daily["late_minutes"]
                total_overtime += daily["overtime_minutes"]

        result.append({
            "user_id": uid,
            "name": user_map.get(uid, uid),
            "work_days": work_days,
            "total_hours": round(total_hours, 1),
            "total_late_minutes": total_late,
            "total_overtime_minutes": total_overtime,
            "total_overtime_hours": round(total_overtime / 60, 1),
        })

    return result


def late_report(records: list[dict], users: list[dict]) -> list[dict]:
    """لیست تاخیرها"""
    grouped = group_by_user_and_date(records)
    user_map = {u["user_id"]: u["name"] for u in users}
    result = []

    for uid, days in grouped.items():
        for day_str, timestamps in days.items():
            daily = process_daily(timestamps)
            if daily["late_minutes"] > 0:
                result.append({
                    "user_id": uid,
                    "name": user_map.get(uid, uid),
                    "date": day_str,
                    "late_minutes": daily["late_minutes"],
                    "check_in": daily["check_in"],
                })

    return sorted(result, key=lambda x: x["date"], reverse=True)


def overtime_report(records: list[dict], users: list[dict]) -> list[dict]:
    """لیست اضافه‌کاری"""
    grouped = group_by_user_and_date(records)
    user_map = {u["user_id"]: u["name"] for u in users}
    result = []

    for uid, days in grouped.items():
        for day_str, timestamps in days.items():
            daily = process_daily(timestamps)
            if daily["overtime_minutes"] > 0:
                result.append({
                    "user_id": uid,
                    "name": user_map.get(uid, uid),
                    "date": day_str,
                    "overtime_minutes": daily["overtime_minutes"],
                    "overtime_hours": round(daily["overtime_minutes"] / 60, 1),
                    "check_out": daily["check_out"],
                })

    return sorted(result, key=lambda x: x["date"], reverse=True)
