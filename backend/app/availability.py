from datetime import date, timedelta

try:
    import jpholiday
except ImportError:  # 無くても動く(祝日除外のみ無効)
    jpholiday = None

BUDGET = {"study": 0.75, "review": 0.10, "buffer": 0.15}
# 現在レベル n → n+1 に上げるための目安学習時間
STEP_HOURS = {1: 15, 2: 35, 3: 60, 4: 90}


def _is_off(d: date) -> bool:
    if (d.month == 12 and d.day >= 29) or (d.month == 1 and d.day <= 3):
        return True
    return bool(jpholiday and jpholiday.is_holiday(d))


def working_days(start: date, end: date, excluded_weekdays: list[int]) -> tuple[list[date], int]:
    days, skipped = [], 0
    d = start
    while d <= end:
        if d.weekday() in excluded_weekdays:
            pass  # 曜日除外は「休暇」件数に含めない
        elif _is_off(d):
            skipped += 1
        else:
            days.append(d)
        d += timedelta(days=1)
    return days, skipped


def required_hours(cur: int, target: int) -> tuple[float, float]:
    need = sum(STEP_HOURS[l] for l in range(cur, target))
    return round(need * 0.85), round(need * 1.15)


def calc(start, end, hpd, excluded, cur, target) -> dict:
    days, skipped = working_days(start, end, excluded)
    total = round(len(days) * hpd, 1)
    lo, hi = required_hours(cur, target)
    if target <= cur:
        status, message = "warn", "目標レベルは現在のレベルより高く設定してください。"
    elif total < lo:
        status = "warn"
        message = f"Lv{cur} → Lv{target} には目安 {lo}〜{hi} 時間が必要です。現在の条件では不足する見込みです(期間か学習時間を増やしてください)。"
    else:
        status = "ok"
        message = f"Lv{cur} → Lv{target} には目安 {lo}〜{hi} 時間が必要です。現在の条件で達成可能な見込みです。"
    return {
        "working_days": len(days), "skipped_days": skipped, "total_hours": total,
        "study_hours": round(total * BUDGET["study"], 1),
        "review_hours": round(total * BUDGET["review"], 1),
        "buffer_hours": round(total * BUDGET["buffer"], 1),
        "need_low": lo, "need_high": hi, "status": status, "message": message,
    }
