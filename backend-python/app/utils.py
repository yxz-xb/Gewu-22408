# -*- coding: utf-8 -*-
import hashlib
import secrets
from datetime import date, datetime, timedelta


def now() -> datetime:
    return datetime.now()


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def today_str() -> str:
    return date.today().isoformat()


def date_str(offset_days: int = 0) -> str:
    return (date.today() + timedelta(days=offset_days)).isoformat()


def dt_iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def new_id(prefix: str, length: int = 10) -> str:
    return f"{prefix}_{secrets.token_hex(length // 2)}"


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def parse_iso(value: str) -> datetime:
    try:
        return datetime.fromisoformat(value)
    except Exception:
        return datetime.now()


def avatar_color(seed: str) -> str:
    palette = ["#C9502C", "#2E6B57", "#3D5A80", "#B8832C", "#8A5A9E", "#A8583E"]
    idx = int(hashlib.md5(seed.encode("utf-8")).hexdigest()[:6], 16) % len(palette)
    return palette[idx]
