from __future__ import annotations

import hashlib
import json
import math
import time
from datetime import datetime, time as dtime, timedelta, timezone
from typing import Any, Callable, TypeVar

T = TypeVar("T")

UTC = timezone.utc


_ID_ZONES = {7: "WIB", 8: "WITA", 9: "WIT"}


def local_offset_hours(now: datetime | None = None) -> float:
    """Selisih jam zona waktu komputer ini terhadap UTC (deteksi otomatis)."""
    ref = (now or datetime.now(UTC)).astimezone()
    off = ref.utcoffset() or timedelta(0)
    return off.total_seconds() / 3600.0


def local_tz_label(offset_hours: float | None = None) -> str:
    """Label zona waktu lokal: WIB/WITA/WIT untuk Indonesia, selain itu UTC+X."""
    off = local_offset_hours() if offset_hours is None else float(offset_hours)
    if off in _ID_ZONES:
        return _ID_ZONES[int(off)]
    sign = "+" if off >= 0 else "-"
    h, m = divmod(int(round(abs(off) * 60)), 60)
    return f"UTC{sign}{h}" + (f":{m:02d}" if m else "")


def utc_hour_to_local(hour: float, offset_hours: float | None = None) -> str:
    """Jam UTC (0-24) -> 'HH:MM' waktu lokal komputer."""
    off = local_offset_hours() if offset_hours is None else float(offset_hours)
    total = int(round((float(hour) + off) * 60)) % (24 * 60)
    return f"{total // 60:02d}:{total % 60:02d}"


def local_hours_text(start_utc: float, end_utc: float, offset_hours: float | None = None) -> str:
    """'14:00-03:00 WIB' untuk rentang jam UTC."""
    return (
        f"{utc_hour_to_local(start_utc, offset_hours)}-{utc_hour_to_local(end_utc, offset_hours)} "
        f"{local_tz_label(offset_hours)}"
    )


def utcnow() -> datetime:
    return datetime.now(UTC)


def db_now() -> datetime:
    """Naive UTC timestamp for SQLite DateTime columns."""
    return datetime.now(UTC).replace(tzinfo=None)


def utc_iso(dt: datetime | None = None) -> str:
    dt = dt or utcnow()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).isoformat()


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except (ValueError, TypeError):
        return None


def safe_float(value: Any, default: float | None = None) -> float | None:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (ValueError, TypeError):
        return default


def round_step(value: float, step: float, mode: str = "down") -> float:
    if step <= 0:
        return value
    if mode == "down":
        return math.floor(value / step) * step
    if mode == "up":
        return math.ceil(value / step) * step
    return round(value / step) * step


def pip_size(symbol: str) -> float:
    s = symbol.upper()
    if "XAU" in s or "GOLD" in s:
        return 0.1
    if "XAG" in s or "SILVER" in s:
        return 0.01
    if "JPY" in s:
        return 0.01
    if any(k in s for k in ("US500", "US30", "US100", "US2000", "DE40", "GER", "DAX", "NAS", "DJI", "SPX", "UK100", "AUS200", "JPN", "FTSE")):
        return 1.0
    if any(k in s for k in ("OIL", "WTI", "BRENT", "XTI", "XBR", "XNG")):
        return 0.01
    if any(k in s for k in ("BTC", "ETH", "XRP", "LTC", "SOL", "ADA", "DOGE")):
        return 1.0
    return 0.0001


def price_to_pips(symbol: str, distance: float) -> float:
    ps = pip_size(symbol)
    return abs(distance) / ps if ps else 0.0


def pips_to_price(symbol: str, pips: float) -> float:
    return pips * pip_size(symbol)


def price_distance_to_points(point: float, distance: float) -> float:
    if point <= 0:
        return 0.0
    return abs(distance) / point


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


def json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return utc_iso(value)
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(v) for v in value]
    if hasattr(value, "_asdict"):
        return json_safe(value._asdict())
    return str(value)


def json_dumps(value: Any, indent: int | None = None) -> str:
    return json.dumps(json_safe(value), ensure_ascii=False, indent=indent, default=str)


def truncate(value: str | None, limit: int = 4000) -> str:
    if not value:
        return ""
    return value if len(value) <= limit else value[: limit - 3] + "..."


def retry(times: int = 3, base_delay: float = 0.6, exceptions=(Exception,)):
    def decorator(fn: Callable[..., T]) -> Callable[..., T]:
        def wrapper(*args, **kwargs) -> T:
            last: Exception | None = None
            for attempt in range(times):
                try:
                    return fn(*args, **kwargs)
                except exceptions as exc:  # noqa: BLE001
                    last = exc
                    if attempt < times - 1:
                        time.sleep(base_delay * (2**attempt))
            raise last  # type: ignore[misc]
        return wrapper
    return decorator


def session_name(now: datetime | None = None) -> str:
    """Return a coarse trading session label based on UTC time."""
    now = now or utcnow()
    minutes = now.hour * 60 + now.minute
    if 7 * 60 <= minutes < 12 * 60:
        return "london"
    if 12 * 60 <= minutes < 16 * 60:
        return "london_newyork"
    if 16 * 60 <= minutes < 21 * 60:
        return "newyork"
    if 0 <= minutes < 7 * 60:
        return "asian"
    return "closed"


def in_time_window(now: datetime, start_utc: str, end_utc: str) -> bool:
    sh, sm = map(int, start_utc.split(":"))
    eh, em = map(int, end_utc.split(":"))
    start = dtime(sh, sm)
    end = dtime(eh, em)
    current = now.timetz().replace(tzinfo=None)
    if start <= end:
        return start <= current < end
    return current >= start or current < end


def is_weekend(now: datetime | None = None) -> bool:
    now = now or utcnow()
    return now.weekday() >= 5


def minutes_until(target: datetime, now: datetime | None = None) -> float:
    now = now or utcnow()
    return (target - now).total_seconds() / 60.0


def next_weekday_open(now: datetime | None = None) -> datetime:
    now = now or utcnow()
    candidate = now
    while candidate.weekday() >= 5:
        candidate = candidate + timedelta(days=1)
    return candidate


def pct_points(value: float) -> float:
    """Ubah batas persen config menjadi satuan poin persen.

    Config baru memakai fraksi (0.03 = 3%); stats lama memakai poin
    persen (3.0). Nilai <= 1 dianggap fraksi, nilai > 1 dianggap poin.
    """
    v = float(value or 0.0)
    return v * 100.0 if 0 < v <= 1.0 else v


def session_name_from_utc(now: datetime | None = None) -> str:
    return session_name(now)


def format_money(value: float | None, currency: str = "") -> str:
    if value is None:
        return "-"
    sign = "-" if value < 0 else ""
    return f"{sign}{abs(value):,.2f}{(' ' + currency) if currency else ''}"
