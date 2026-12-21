"""Formula scalping 6 tahap -- fungsi murni (tanpa DB/MT5/LLM).

Dokumen rumus final: ``docs/SCALPING_FORMULA.md``.

Prinsip: semua tahap lolos berurutan, termurah dulu. Gagal satu tahap
= NO TRADE. Modul ini sengaja murni agar bisa ditest deterministik
dan dipakai ulang oleh candidate_score, Hunter, RiskEngine,
ExecutionEngine, dan simulator backtest.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, time as dtime
from typing import Any

# ---------------------------------------------------------------------------
# Ladder grade & sizing persen equity
# ---------------------------------------------------------------------------

DEFAULT_RISK_PCT_BY_GRADE: dict[str, float] = {"A": 0.015, "B": 0.0075, "C": 0.0}
DEFAULT_MAX_RISK_PCT_HARD = 0.03
MIN_EV_R = 0.05


def grade_from_score(score: float) -> str:
    """>=75 -> A, 60..74 -> B, <60 -> C (skip)."""
    s = float(score or 0)
    if s >= 75:
        return "A"
    if s >= 60:
        return "B"
    return "C"


def normalize_risk_pct(value: float) -> float:
    """Normalisasi risiko ke fraksi equity.

    Nilai <= 0.03 dianggap fraksi baru (0.015 = 1.5%). Nilai > 0.03
    dianggap poin persen lama (0.5 = 0.5% -> 0.005, 1.5 -> 0.015).
    """
    v = float(value or 0.0)
    if v <= 0:
        return 0.0
    if v <= 0.03:
        return v
    return v / 100.0


def risk_pct_for_grade(grade: str | None, ladder: dict | None = None) -> float:
    if not grade:
        return 0.0
    table = {str(k).upper(): float(v or 0.0) for k, v in (ladder or DEFAULT_RISK_PCT_BY_GRADE).items()}
    return float(table.get(str(grade).upper(), 0.0))


def _floor_to_step(raw: float, step: float) -> float:
    if step <= 0:
        return float(raw)
    return round(math.floor((float(raw) / step) + 1e-9) * step, 10)


@dataclass
class SizingResult:
    accepted: bool
    lot: float = 0.0
    risk_usd: float = 0.0
    actual_risk_pct: float = 0.0  # fraksi equity
    implied_risk_pct: float = 0.0  # fraksi equity bila lot minimum dipakai
    grade: str = ""
    risk_pct: float = 0.0  # fraksi target grade
    reason: str = ""
    warnings: list[str] = field(default_factory=list)
    account_kind: str = ""  # "cent" | "standard" | "unknown"
    pip_value_per_lot: float | None = None  # uang akun per pip per 1.0 lot


def size_position(
    *,
    equity: float,
    sl_pips: float,
    pip_value_per_lot: float,
    volume_min: float = 0.01,
    volume_step: float = 0.01,
    volume_max: float = 100.0,
    grade: str | None = None,
    risk_pct: float | None = None,
    risk_pct_by_grade: dict | None = None,
    max_risk_pct_hard: float = DEFAULT_MAX_RISK_PCT_HARD,
    allow_min_lot_override: bool = False,
) -> SizingResult:
    """Sizing dari jarak SL dalam uang (bukan dolar tetap).

    lot_raw = (equity * risk_pct_grade) / (sl_pips * pip_value_per_lot)
    lot     = floor_to_step(lot_raw, volume_step)

    Bila lot < volume_min broker tidak bisa diperkecil lagi:
    implied_pct = volume_min * sl_pips * pip_value / equity.
    Bila implied_pct > max_risk_pct_hard (default 3%) -> SKIP dengan
    reason ``min_lot_risk_too_high``. DILARANG fallback diam-diam ke
    lot minimum di luar batas keras itu. Bila implied masih di dalam
    batas keras, lot minimum boleh dipakai tetapi tercatat eksplisit
    sebagai warning ``min_lot_within_hard_cap`` (risiko aktual, bukan
    target grade, yang dilaporkan).

    ``allow_min_lot_override`` HANYA untuk simulasi paper: lot minimum
    diterima walau implied > batas keras, dengan warning eksplisit
    ``paper_min_lot_override``. Jalur real/demo tidak boleh memakai ini
    (RiskEngine hanya mengaktifkannya saat execution_mode == paper).
    """
    grade_u = str(grade or "").upper()
    if grade_u:
        pct = risk_pct_for_grade(grade_u, risk_pct_by_grade)
    elif risk_pct is not None:
        pct = normalize_risk_pct(float(risk_pct))
    else:
        pct = 0.0
    hard = float(max_risk_pct_hard or DEFAULT_MAX_RISK_PCT_HARD)
    eq = float(equity or 0.0)
    sl = float(sl_pips or 0.0)
    pip_val = float(pip_value_per_lot or 0.0)
    vmin = float(volume_min or 0.01)
    step = float(volume_step or 0.01)
    vmax = float(volume_max or 100.0)

    base = SizingResult(accepted=False, grade=grade_u, risk_pct=pct)
    if grade_u == "C" or (grade_u and pct <= 0):
        base.reason = "grade_c_no_trade"
        return base
    if pct <= 0:
        base.reason = "risk_pct_zero"
        return base
    if eq <= 0 or sl <= 0 or pip_val <= 0:
        base.reason = "invalid_sizing_input"
        return base

    loss_per_lot = sl * pip_val
    risk_usd_target = eq * pct
    raw_lot = risk_usd_target / loss_per_lot if loss_per_lot > 0 else 0.0
    lot = min(_floor_to_step(raw_lot, step), vmax)
    warnings: list[str] = []

    if lot < vmin:
        implied = (vmin * loss_per_lot) / eq if eq > 0 else 1.0
        base.implied_risk_pct = round(implied, 6)
        if implied > hard and not allow_min_lot_override:
            base.reason = "min_lot_risk_too_high"
            base.warnings = [
                f"min_lot_risk_too_high: {vmin} lot x {sl:.1f} pip = "
                f"{implied * 100:.2f}% equity > batas keras {hard * 100:.2f}%"
            ]
            return base
        if implied > hard and allow_min_lot_override:
            warnings.append(
                f"paper_min_lot_override: {vmin} lot x {sl:.1f} pip = {implied * 100:.2f}% equity "
                f"> batas keras {hard * 100:.2f}% tetapi diizinkan khusus simulasi paper "
                f"(tanpa order real); jalur demo/live tetap menolak."
            )
        lot = vmin
        if implied <= hard:
            warnings.append(
                f"min_lot_within_hard_cap: lot minimum {vmin} dipakai, "
                f"risiko aktual {implied * 100:.2f}% (di dalam batas keras {hard * 100:.2f}%)"
            )

    actual_risk = lot * loss_per_lot
    actual_pct = actual_risk / eq if eq > 0 else 0.0
    if actual_pct > hard and not (allow_min_lot_override and lot == vmin and raw_lot < vmin):
        base.reason = "risk_above_hard_cap"
        base.lot = 0.0
        base.warnings = warnings + [
            f"risk_above_hard_cap: risiko aktual {actual_pct * 100:.2f}% > {hard * 100:.2f}%"
        ]
        return base

    return SizingResult(
        accepted=True,
        lot=round(float(lot), 10),
        risk_usd=round(actual_risk, 6),
        actual_risk_pct=round(actual_pct, 6),
        implied_risk_pct=round(base.implied_risk_pct, 6),
        grade=grade_u,
        risk_pct=pct,
        reason="",
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Nilai pip dari broker (trade_tick_value / trade_tick_size) & akun cent
# ---------------------------------------------------------------------------

CENT_CURRENCIES = {"USC", "USCENT", "US_CENT", "USCEN", "CENT", "CENTS"}


def _norm_currency(currency: str | None) -> str:
    return str(currency or "").strip().upper().replace(" ", "").replace("-", "")


def is_cent_currency(currency: str | None) -> bool:
    """Deteksi akun cent dari mata uang akun (account_info.currency).

    Bukan dari nama server: nama server adalah label broker yang
    bisa berubah-ubah, sedangkan currency adalah satuan uang
    tempat equity dan tick value benar-benar dihitung.
    """
    c = _norm_currency(currency)
    if c in CENT_CURRENCIES:
        return True
    # Varian seperti USCUSD tetap diawali USC (tetapi bukan USD).
    return bool(c) and c != "USD" and c.startswith("USC")


def pip_value_per_lot_from_tick(
    trade_tick_value: float | None,
    trade_tick_size: float | None,
    pip_size_price: float | None,
) -> float | None:
    """Uang akun per pip per 1.0 lot dari symbol_info broker.

    pip_value_per_lot = trade_tick_value * (pip_size / trade_tick_size)

    Semua input harus > 0 (dan finite); bila tidak, kembalikan
    None sebagai sinyal fail-closed -- pemanggil WAJIB menolak
    trade, bukan menebak nilai pip (mis. 0.10 USD).
    """
    try:
        tv = float(trade_tick_value or 0.0)
        ts = float(trade_tick_size or 0.0)
        ps = float(pip_size_price or 0.0)
    except (TypeError, ValueError):
        return None
    if tv <= 0 or ts <= 0 or ps <= 0:
        return None
    if not (math.isfinite(tv) and math.isfinite(ts) and math.isfinite(ps)):
        return None
    return tv * (ps / ts)


def detect_account_kind(
    currency: str | None = None,
    pip_value_per_lot: float | None = None,
    expected_standard_pip_value: float | None = None,
) -> str:
    """Klasifikasi akun: "cent" | "standard" | "unknown".

    Sumber utama adalah mata uang akun. Nilai pip dari tick value
    hanya dipakai sebagai penguat bila referensi standar diberikan:
    pip value <= 1/50 dari referensi standar pada simbol yang sama
    mengonfirmasi skala cent. Tanpa keduanya -> "unknown" (ukuran
    tetap ditentukan tick value itu sendiri, bukan label ini).
    """
    if is_cent_currency(currency):
        return "cent"
    if (
        expected_standard_pip_value
        and pip_value_per_lot is not None
        and float(expected_standard_pip_value) > 0
        and float(pip_value_per_lot) <= float(expected_standard_pip_value) / 50.0
    ):
        return "cent"
    if _norm_currency(currency):
        return "standard"
    return "unknown"


def size_position_from_tick(
    *,
    equity: float,
    sl_pips: float,
    trade_tick_value: float | None,
    trade_tick_size: float | None,
    pip_size_price: float,
    volume_min: float = 0.01,
    volume_step: float = 0.01,
    volume_max: float = 100.0,
    grade: str | None = None,
    risk_pct: float | None = None,
    risk_pct_by_grade: dict | None = None,
    max_risk_pct_hard: float = DEFAULT_MAX_RISK_PCT_HARD,
    account_currency: str | None = None,
    expected_standard_pip_value: float | None = None,
    allow_min_lot_override: bool = False,
) -> SizingResult:
    """Sizing dengan nilai pip yang diukur dari broker.

    Fail-closed: bila trade_tick_value/trade_tick_size tidak
    tersedia atau tidak valid, trade ditolak
    (``tick_value_unavailable``) -- tidak ada fallback ke nilai
    pip hardcoded maupun tebakan.
    """
    pip_value = pip_value_per_lot_from_tick(trade_tick_value, trade_tick_size, pip_size_price)
    kind = detect_account_kind(account_currency, pip_value, expected_standard_pip_value)
    if pip_value is None:
        return SizingResult(
            accepted=False,
            grade=str(grade or "").upper(),
            reason="tick_value_unavailable",
            account_kind=kind,
            pip_value_per_lot=None,
            warnings=[
                "tick_value_unavailable: trade_tick_value/trade_tick_size dari broker "
                "tidak tersedia atau tidak valid; trade ditolak (fail-closed)."
            ],
        )
    result = size_position(
        equity=float(equity),
        sl_pips=float(sl_pips),
        pip_value_per_lot=float(pip_value),
        volume_min=float(volume_min),
        volume_step=float(volume_step),
        volume_max=float(volume_max),
        grade=grade,
        risk_pct=risk_pct,
        risk_pct_by_grade=risk_pct_by_grade,
        max_risk_pct_hard=float(max_risk_pct_hard),
        allow_min_lot_override=bool(allow_min_lot_override),
    )
    result.account_kind = kind
    result.pip_value_per_lot = float(pip_value)
    result.warnings = [
        f"pip_value_per_lot={float(pip_value):.6g} (dari tick_value={float(trade_tick_value)} "
        f"tick_size={float(trade_tick_size)} pip_size={float(pip_size_price)}); account_kind={kind}"
        + (f" currency={_norm_currency(account_currency)}" if account_currency else "")
    ] + list(result.warnings)
    return result


# ---------------------------------------------------------------------------
# Gerbang ekonomi / EV
# ---------------------------------------------------------------------------


def estimate_ev_r(p_win: float, avg_win_r: float, avg_loss_r: float, cost_r: float) -> float:
    """EV = p*avg_win - (1-p)*avg_loss - cost."""
    p = float(p_win or 0.0)
    return p * float(avg_win_r or 0.0) - (1.0 - p) * float(avg_loss_r or 0.0) - float(cost_r or 0.0)


def passes_ev_gate(ev_r: float, min_ev_r: float = MIN_EV_R) -> bool:
    return float(ev_r or 0.0) > float(min_ev_r)


def weighted_avg_win_r(take_profits_r: list[tuple[float, float]] | None) -> float:
    """Rata-rata win tertimbang persen TP. Contoh [(0.7,50),(1.4,50)] -> 1.05."""
    if not take_profits_r:
        return 0.0
    total_pct = sum(float(p) for _, p in take_profits_r) or 0.0
    if total_pct <= 0:
        return float(take_profits_r[-1][0])
    return sum(float(r) * float(p) for r, p in take_profits_r) / total_pct


# ---------------------------------------------------------------------------
# Helper akses dict fitur yang bentuknya beragam (build_features / kandidat)
# ---------------------------------------------------------------------------


def _f(d: dict | None, *keys: str, default: float = 0.0) -> float:
    if not isinstance(d, dict):
        return default
    for k in keys:
        if k in d and d[k] is not None:
            try:
                return float(d[k])
            except (TypeError, ValueError):
                continue
    # cari di sub-dict trend
    trend = d.get("trend") if isinstance(d.get("trend"), dict) else {}
    for k in keys:
        if k in trend and trend[k] is not None:
            try:
                return float(trend[k])
            except (TypeError, ValueError):
                continue
    return default


def _last_two_candles(tf: dict | None) -> tuple[dict, dict]:
    candles = (tf or {}).get("last_candles") or []
    if len(candles) >= 2:
        return dict(candles[-2]), dict(candles[-1])
    return {}, {}


def _prev_high_low(tf: dict | None) -> tuple[float | None, float | None]:
    """prev_high/prev_low = high/low bar sebelum bar terakhir (definisi kode)."""
    prev, _cur = _last_two_candles(tf or {})
    structure = (tf or {}).get("structure") or {}
    ph = _f(tf or {}, "prev_high", default=0.0) or _f(structure, "prev_high", default=0.0)
    pl = _f(tf or {}, "prev_low", default=0.0) or _f(structure, "prev_low", default=0.0)
    prev_high = float(prev.get("high")) if prev.get("high") is not None else (ph or None)
    prev_low = float(prev.get("low")) if prev.get("low") is not None else (pl or None)
    return prev_high, prev_low


def _ema9(tf: dict | None) -> float:
    return _f(tf or {}, "ema9", "ema_9", default=0.0)


def _vwap(tf: dict | None) -> float:
    return _f(tf or {}, "vwap", default=0.0)


def _close(tf: dict | None) -> float:
    return _f(tf or {}, "close", "price", default=0.0)


# ---------------------------------------------------------------------------
# Tahap 1-4
# ---------------------------------------------------------------------------


def evaluate_stage1(env: dict, *, allowed_sessions: list[str] | None = None) -> tuple[bool, str]:
    env = env or {}
    if env.get("paused"):
        return False, "paused"
    if env.get("kill_switch"):
        return False, "kill_switch"
    if "connected" in env and not env.get("connected"):
        return False, "disconnected"
    allowed = [str(s).lower() for s in (allowed_sessions or env.get("allowed_sessions") or ["london", "newyork"])]
    session = str(env.get("session") or "").lower()
    grade_hint = str(env.get("grade") or "").upper()
    session_ok = False
    if session in allowed:
        session_ok = True
    elif session == "london_newyork" and ({"london", "newyork"} & set(allowed)):
        session_ok = True
    elif session == "asian" and grade_hint == "A":
        session_ok = True
    if not session_ok:
        return False, "outside_session"
    max_spread = env.get("max_spread_points")
    spread = env.get("spread_points")
    if max_spread is not None and spread is not None:
        if float(spread) > float(max_spread) * 1.2:
            return False, "spread_too_wide"
    if env.get("news_blackout_active"):
        return False, "news_blackout"
    news_minutes = env.get("news_blackout_minutes")
    blackout_minutes = env.get("news_blackout_window_minutes", 20)
    if news_minutes is not None:
        try:
            if abs(float(news_minutes)) <= float(blackout_minutes):
                return False, "news_blackout"
        except (TypeError, ValueError):
            pass
    atr_ratio = env.get("atr_ratio", env.get("atr_regime_ratio"))
    if atr_ratio is not None:
        try:
            r = float(atr_ratio)
            if not (0.8 <= r <= 1.6):
                return False, "atr_regime_out_of_range"
        except (TypeError, ValueError):
            return False, "atr_regime_unknown"
    # Jumat setelah cutoff UTC -> tidak ada entry baru
    now = env.get("now") or env.get("utcnow")
    weekday = env.get("weekday")
    hour = env.get("hour")
    minute = env.get("minute")
    if isinstance(now, datetime):
        weekday, hour, minute = now.weekday(), now.hour, now.minute
    cutoff = str(env.get("friday_cutoff_utc") or env.get("no_new_trades_after_friday_utc") or "18:30")
    if weekday is not None and int(weekday) == 4 and hour is not None:
        try:
            hh, mm = map(int, cutoff.split(":"))
            if dtime(int(hour), int(minute or 0)) >= dtime(hh, mm):
                return False, "friday_cutoff"
        except (ValueError, TypeError):
            pass
    tick_age = env.get("tick_age_seconds")
    if tick_age is not None:
        try:
            if float(tick_age) >= 60:
                return False, "tick_too_old"
        except (TypeError, ValueError):
            pass
    return True, ""


def evaluate_stage2(h1: dict) -> tuple[str | None, str]:
    """Bias H1. Mengembalikan ('BUY'|'SELL'|None, reason)."""
    h1 = h1 or {}
    close = _close(h1) or _f(h1, "price", default=0.0)
    ema20 = _f(h1, "ema20")
    ema50 = _f(h1, "ema50")
    rsi = _f(h1, "rsi14", "rsi", default=50.0)
    if close <= 0 or ema20 <= 0 or ema50 <= 0:
        return None, "h1_data_missing"
    if close > ema50 and ema20 > ema50 and rsi > 52:
        return "BUY", ""
    if close < ema50 and ema20 < ema50 and rsi < 48:
        return "SELL", ""
    return None, "h1_sideways_or_no_bias"


def evaluate_stage3(m5: dict, direction: str) -> tuple[bool, str]:
    m5 = m5 or {}
    close = _close(m5)
    ema20 = _f(m5, "ema20")
    rsi = _f(m5, "rsi14", "rsi", default=50.0)
    prev_high, prev_low = _prev_high_low(m5)
    if close <= 0 or ema20 <= 0:
        return False, "m5_data_missing"
    if direction == "BUY":
        if close > ema20 and rsi > 50 and (prev_high is None or close > prev_high):
            return True, ""
        return False, "m5_buy_confirm_failed"
    if direction == "SELL":
        if close < ema20 and rsi < 50 and (prev_low is None or close < prev_low):
            return True, ""
        return False, "m5_sell_confirm_failed"
    return False, "direction_unknown"


def _m1_pattern(m1: dict, direction: str) -> str:
    m1 = m1 or {}
    # flag eksplisit
    flags_buy = ["morning_star", "bullish_engulfing"]
    flags_sell = ["evening_star", "bearish_engulfing"]
    if direction == "BUY":
        for f in flags_buy:
            if m1.get(f):
                return f
    if direction == "SELL":
        for f in flags_sell:
            if m1.get(f):
                return f
    single = str(m1.get("trigger_pattern") or m1.get("pattern") or "")
    if single in (flags_buy if direction == "BUY" else flags_sell):
        return single
    patterns = m1.get("patterns") or []
    wanted = set(flags_buy if direction == "BUY" else flags_sell)
    for p in reversed(patterns):
        if isinstance(p, dict) and str(p.get("pattern") or "") in wanted:
            return str(p.get("pattern"))
    return ""


def m1_trigger_ok(m1: dict, direction: str) -> tuple[bool, str, str]:
    """Cek trigger M1 (tanpa anti-chase/pullback). Return (ok, pattern, reason)."""
    m1 = m1 or {}
    pattern = _m1_pattern(m1, direction)
    if not pattern:
        return False, "", "m1_pattern_missing"
    vol_last = _f(m1, "volume_last", "tick_volume", default=0.0)
    vol_sma = _f(m1, "vol_sma20", "volume_sma20", "vol_sma", default=0.0)
    if vol_sma <= 0 or vol_last <= 1.5 * vol_sma:
        return False, pattern, "m1_volume_spike_below_1_5x"
    wr = _f(m1, "william_r", "williams_r", "willams_r", default=-50.0)
    wr_prev = _f(m1, "william_r_prev", "williams_r_prev", default=wr)
    close = _close(m1)
    ema9 = _ema9(m1)
    if direction == "BUY":
        if not (wr > wr_prev and wr >= -60):
            return False, pattern, "m1_williams_not_rising_for_buy"
        if ema9 > 0 and close > 0 and not (close > ema9):
            return False, pattern, "m1_close_below_ema9_for_buy"
    elif direction == "SELL":
        if not (wr < wr_prev and wr <= -40):
            return False, pattern, "m1_williams_not_falling_for_sell"
        if ema9 > 0 and close > 0 and not (close < ema9):
            return False, pattern, "m1_close_above_ema9_for_sell"
    else:
        return False, pattern, "direction_unknown"
    return True, pattern, ""


def pullback_touched(m1: dict, direction: str) -> bool:
    """Harga menyentuh EMA9/VWAP sebelum trigger (dari last_candles terakhir)."""
    m1 = m1 or {}
    candles = m1.get("last_candles") or []
    ema9 = _ema9(m1)
    vwap = _vwap(m1)
    if ema9 <= 0 and vwap <= 0:
        return False
    # Periksa sampai 5 candle SEBELUM bar trigger (bar terakhir)
    # plus boleh menyertakan representasi bila hanya ada sedikit data:
    # pullback harus menyentuh EMA9/VWAP sebelum trigger, bukan sesudah.
    window = candles[-6:-1] if len(candles) >= 2 else candles
    for c in window:
        if not isinstance(c, dict):
            continue
        low = float(c.get("low") or 0.0)
        high = float(c.get("high") or 0.0)
        if direction == "BUY":
            if ema9 > 0 and low <= ema9:
                return True
            if vwap > 0 and low <= vwap:
                return True
        elif direction == "SELL":
            if ema9 > 0 and high >= ema9:
                return True
            if vwap > 0 and high >= vwap:
                return True
    return False


def evaluate_stage4(
    m1: dict,
    direction: str,
    *,
    entry_price: float | None = None,
    structure_level: float | None = None,
    atr_m5: float | None = None,
) -> tuple[bool, str, str]:
    ok, pattern, reason = m1_trigger_ok(m1, direction)
    if not ok:
        return False, reason, pattern
    if entry_price and structure_level and atr_m5:
        if abs(float(entry_price) - float(structure_level)) > 1.2 * float(atr_m5):
            return False, "m1_anti_chase_failed", pattern
    if not pullback_touched(m1, direction):
        return False, "m1_pullback_missing", pattern
    return True, "", pattern


# ---------------------------------------------------------------------------
# Tahap 5: skor kualitas 0-100
# ---------------------------------------------------------------------------


def quality_score(
    *,
    direction: str | None,
    h1: dict | None = None,
    m5: dict | None = None,
    m1: dict | None = None,
    env: dict | None = None,
    spread_pips: float = 0.0,
    sl_pips: float = 0.0,
    tp_pips: float = 0.0,
    atr_h1_pips: float = 0.0,
    memory: dict | None = None,
) -> dict:
    """Skor 0-100 berbobot 25/20/15/15/15/10 (spec tahap 5)."""
    h1 = h1 or {}
    m5 = m5 or {}
    m1 = m1 or {}
    env = env or {}
    memory = memory or {}
    components: dict[str, float] = {}

    # 25 trend alignment
    trend = 0.0
    if direction in ("BUY", "SELL"):
        ok1, _ = evaluate_stage2(h1)
        if ok1 == direction:
            trend += 10.0
        ok3, _r3 = evaluate_stage3(m5, direction) if direction else (False, "")
        if ok3:
            trend += 10.0
        ema20 = _f(h1, "ema20")
        ema50 = _f(h1, "ema50")
        sep = abs(ema20 - ema50)
        if atr_h1_pips and atr_h1_pips > 0:
            # atr_h1_pips dalam pips; sep harga perlu dikonversi pemanggil
            # bila memakai satuan harga. Pemanggil yang memberi pips
            # juga memberi ema_separation_pips di env/h1 bila tersedia.
            sep_pips = _f(h1, "ema_separation_pips", default=0.0)
            if sep_pips > 0:
                if sep_pips >= 0.3 * float(atr_h1_pips):
                    trend += 5.0
                elif sep_pips >= 0.15 * float(atr_h1_pips):
                    trend += 3.0
                elif sep_pips > 0:
                    trend += 1.0
            elif sep > 0:
                trend += 3.0
        elif sep > 0:
            trend += 3.0
    components["trend"] = round(min(trend, 25.0), 2)

    # 20 kualitas trigger
    trigger = 0.0
    pattern = _m1_pattern(m1, direction or "") if direction else ""
    if pattern:
        trigger += 8.0
    vol_last = _f(m1, "volume_last", default=0.0)
    vol_sma = _f(m1, "vol_sma20", "volume_sma20", default=0.0)
    if vol_sma > 0:
        ratio = vol_last / vol_sma
        if ratio >= 2.0:
            trigger += 7.0
        elif ratio >= 1.5:
            trigger += 5.0
        elif ratio >= 1.2:
            trigger += 3.0
    wr = _f(m1, "william_r", "williams_r", default=-50.0)
    wr_prev = _f(m1, "william_r_prev", "williams_r_prev", default=wr)
    if direction == "BUY" and wr > wr_prev and wr >= -60:
        trigger += 5.0
    elif direction == "SELL" and wr < wr_prev and wr <= -40:
        trigger += 5.0
    components["trigger"] = round(min(trigger, 20.0), 2)

    # 15 lokasi entry
    location = 0.0
    if direction and pullback_touched(m1, direction):
        location += 8.0
    entry = _f(env, "entry_price", "price", default=0.0)
    structure = _f(env, "structure_level", default=0.0)
    atr_m5_price = _f(env, "atr_m5", default=0.0)
    if entry > 0 and structure > 0 and atr_m5_price > 0:
        dist = abs(entry - structure)
        if dist <= 0.6 * atr_m5_price:
            location += 7.0
        elif dist <= 1.2 * atr_m5_price:
            location += 5.0
        elif dist <= 2.0 * atr_m5_price:
            location += 2.0
    elif entry > 0 and atr_m5_price > 0:
        location += 3.0
    components["location"] = round(min(location, 15.0), 2)

    # 15 kondisi biaya
    cost = 0.0
    sp = float(spread_pips or 0.0)
    if sp > 0:
        if sl_pips and float(sl_pips) >= 4 * sp:
            cost += 8.0
        elif sl_pips and float(sl_pips) >= 2.2 * sp:
            cost += 5.0
        elif sl_pips and float(sl_pips) >= 1.5 * sp:
            cost += 2.0
        if tp_pips and float(tp_pips) >= 6 * sp:
            cost += 7.0
        elif tp_pips and float(tp_pips) >= 4 * sp:
            cost += 5.0
        elif tp_pips and float(tp_pips) >= 3 * sp:
            cost += 2.0
    components["cost"] = round(min(cost, 15.0), 2)

    # 15 konteks
    context = 0.0
    session = str(env.get("session") or "").lower()
    if session in ("london", "newyork", "london_newyork"):
        context += 6.0
    elif session == "asian":
        context += 2.0
    elif env.get("session_ok"):
        context += 6.0
    if not env.get("news_blackout_active"):
        # news_minutes=None berarti tidak ada info; tetap beri poin konteks
        # hanya bila blackout eksplisit tidak aktif di pemanggil live.
        context += 5.0
    atr_ratio = env.get("atr_ratio", env.get("atr_regime_ratio"))
    if atr_ratio is not None:
        try:
            r = float(atr_ratio)
            if 0.8 <= r <= 1.6:
                context += 4.0
            elif 0.6 <= r <= 2.0:
                context += 2.0
        except (TypeError, ValueError):
            pass
    components["context"] = round(min(context, 15.0), 2)

    # 10 memory: sampel < 20 -> netral 5
    samples = int(memory.get("samples", memory.get("n", 0)) or 0)
    if samples < 20:
        mem_score = 5.0
    else:
        wr_hist = float(memory.get("win_rate", memory.get("p_win_hist", 0.5)) or 0.5)
        if wr_hist >= 0.60:
            mem_score = 10.0
        elif wr_hist >= 0.55:
            mem_score = 8.0
        elif wr_hist >= 0.50:
            mem_score = 6.0
        elif wr_hist >= 0.45:
            mem_score = 4.0
        elif wr_hist >= 0.40:
            mem_score = 2.0
        else:
            mem_score = 0.0
    components["memory"] = round(float(mem_score), 2)

    total = round(sum(components.values()), 2)
    total = max(0.0, min(100.0, total))
    return {
        "score": total,
        "grade": grade_from_score(total),
        "components": components,
        "pattern": pattern,
        "direction": direction,
    }


# ---------------------------------------------------------------------------
# Evaluasi 6 tahap lengkap
# ---------------------------------------------------------------------------


@dataclass
class EntryDecision:
    approved: bool
    stage: str = ""
    reason: str = ""
    direction: str | None = None
    score: float = 0.0
    grade: str = "C"
    components: dict = field(default_factory=dict)
    pattern: str = ""
    ev_r: float | None = None
    sizing: SizingResult | None = None

    def to_dict(self) -> dict:
        return {
            "approved": self.approved,
            "stage": self.stage,
            "reason": self.reason,
            "direction": self.direction,
            "score": self.score,
            "grade": self.grade,
            "components": self.components,
            "pattern": self.pattern,
            "ev_r": self.ev_r,
            "sizing": vars(self.sizing) if self.sizing else None,
        }


def evaluate_entry_6stage(ctx: dict) -> EntryDecision:
    """Jalankan tahap 1..6 berurutan. ctx lihat docs/SCALPING_FORMULA.md."""
    ctx = ctx or {}
    env = dict(ctx.get("env") or {})
    h1 = ctx.get("h1") or {}
    m5 = ctx.get("m5") or {}
    m1 = ctx.get("m1") or {}

    # Tahap 1
    ok, reason = evaluate_stage1(env, allowed_sessions=ctx.get("allowed_sessions"))
    if not ok:
        return EntryDecision(approved=False, stage="stage1_environment", reason=reason)

    # Tahap 2
    direction, reason2 = evaluate_stage2(h1)
    if direction is None:
        return EntryDecision(approved=False, stage="stage2_h1_bias", reason=reason2)

    # Tahap 3
    ok3, reason3 = evaluate_stage3(m5, direction)
    if not ok3:
        return EntryDecision(approved=False, stage="stage3_m5_confirm", reason=reason3, direction=direction)

    # Tahap 4
    ok4, reason4, pattern = evaluate_stage4(
        m1,
        direction,
        entry_price=ctx.get("entry_price") or env.get("entry_price"),
        structure_level=ctx.get("structure_level") or env.get("structure_level"),
        atr_m5=ctx.get("atr_m5") or env.get("atr_m5"),
    )
    if not ok4:
        return EntryDecision(
            approved=False, stage="stage4_m1_trigger", reason=reason4, direction=direction, pattern=pattern
        )

    # Tahap 5
    q = quality_score(
        direction=direction,
        h1=h1,
        m5=m5,
        m1=m1,
        env={**env, "entry_price": ctx.get("entry_price", env.get("entry_price")), "structure_level": ctx.get("structure_level", env.get("structure_level")), "atr_m5": ctx.get("atr_m5", env.get("atr_m5"))},
        spread_pips=float(ctx.get("spread_pips") or env.get("spread_pips") or 0.0),
        sl_pips=float(ctx.get("sl_pips") or 0.0),
        tp_pips=float(ctx.get("tp_pips") or 0.0),
        atr_h1_pips=float(ctx.get("atr_h1_pips") or 0.0),
        memory=ctx.get("memory") or {},
    )
    score = float(q["score"])
    grade = str(q["grade"])
    if grade == "C" or score < 60:
        return EntryDecision(
            approved=False,
            stage="stage5_quality_score",
            reason="score_below_60",
            direction=direction,
            score=score,
            grade=grade,
            components=q["components"],
            pattern=pattern,
        )

    # Tahap 6: gerbang ekonomi
    sl_pips = float(ctx.get("sl_pips") or 0.0)
    spread_pips = float(ctx.get("spread_pips") or env.get("spread_pips") or 0.0)
    rr = ctx.get("rr")
    tp_pips = float(ctx.get("tp_pips") or 0.0)
    if (rr is None or float(rr) <= 0) and sl_pips > 0 and tp_pips > 0:
        rr = tp_pips / sl_pips
    expected_tp_pips = tp_pips or (float(rr) * sl_pips if rr else 0.0)
    if spread_pips > 0:
        if sl_pips > 0 and sl_pips < 2.2 * spread_pips:
            return EntryDecision(False, "stage6_economics", "sl_below_2_2x_spread", direction, score, grade, q["components"], pattern)
        if expected_tp_pips > 0 and expected_tp_pips < 4.0 * spread_pips:
            return EntryDecision(False, "stage6_economics", "tp_below_4x_spread", direction, score, grade, q["components"], pattern)

    memory = ctx.get("memory") or {}
    p_win = ctx.get("p_win_hist", memory.get("p_win_hist", memory.get("win_rate")))
    p_win_f = 0.50 if p_win is None else float(p_win)
    # Sampel historis < 20 dianggap belum terbukti: pakai prior 0.50.
    samples = int(memory.get("samples", memory.get("n", 0)) or 0)
    if samples < 20:
        p_win_f = 0.50
    avg_win = ctx.get("avg_win_r", memory.get("avg_win_r"))
    if avg_win is None:
        tw = ctx.get("take_profits_r")
        avg_win = weighted_avg_win_r(tw) if tw else (float(rr) if rr else 1.05)
    avg_loss = float(ctx.get("avg_loss_r", memory.get("avg_loss_r", 1.0)) or 1.0)
    cost_r = ctx.get("cost_r", memory.get("cost_r"))
    if cost_r is None:
        cost_r = (spread_pips / sl_pips) if sl_pips > 0 else 0.10
    ev = estimate_ev_r(p_win_f, float(avg_win), avg_loss, float(cost_r))
    min_ev = float(ctx.get("min_ev_r", MIN_EV_R))
    if not passes_ev_gate(ev, min_ev):
        return EntryDecision(
            approved=False,
            stage="stage6_economics",
            reason="ev_below_minimum",
            direction=direction,
            score=score,
            grade=grade,
            components=q["components"],
            pattern=pattern,
            ev_r=round(ev, 6),
        )

    sizing = None
    if ctx.get("equity") is not None and sl_pips > 0 and ctx.get("pip_value_per_lot"):
        sizing = size_position(
            equity=float(ctx["equity"]),
            sl_pips=sl_pips,
            pip_value_per_lot=float(ctx["pip_value_per_lot"]),
            volume_min=float(ctx.get("volume_min", 0.01)),
            volume_step=float(ctx.get("volume_step", 0.01)),
            volume_max=float(ctx.get("volume_max", 100.0)),
            grade=grade,
            risk_pct_by_grade=ctx.get("risk_pct_by_grade"),
            max_risk_pct_hard=float(ctx.get("max_risk_pct_hard", DEFAULT_MAX_RISK_PCT_HARD)),
        )
        if not sizing.accepted:
            return EntryDecision(
                approved=False,
                stage="stage6_economics",
                reason=sizing.reason or "sizing_rejected",
                direction=direction,
                score=score,
                grade=grade,
                components=q["components"],
                pattern=pattern,
                ev_r=round(ev, 6),
                sizing=sizing,
            )

    return EntryDecision(
        approved=True,
        stage="approved",
        reason="",
        direction=direction,
        score=score,
        grade=grade,
        components=q["components"],
        pattern=pattern,
        ev_r=round(ev, 6),
        sizing=sizing,
    )


# ---------------------------------------------------------------------------
# Manajemen posisi (R-space murni)
# ---------------------------------------------------------------------------


def position_management_decision(
    *,
    progress_r: float,
    age_minutes: float,
    current_sl_r: float = -1.0,
    breakeven_done: bool = False,
    partial_done: bool = False,
    invalidation_hit: bool = False,
    be_at_r: float = 0.5,
    be_buffer_r: float = 0.0625,
    partial_at_r: float = 0.7,
    trail_after_r: float = 1.0,
    trail_distance_r: float | None = None,
    time_stop_minutes: float = 12,
    hard_time_stop_minutes: float = 20,
    partial_percent: float = 50.0,
) -> dict:
    """Keputusan manajemen dalam satuan R. Urutan: BE -> partial -> trail.

    Invalidation selalu menutup segera. Time stop 12 menit hanya bila
    progress < 0.35R; hard stop 20 menit untuk semua posisi.
    Trailing hanya boleh maju (candidate harus > SL saat ini).
    """
    progress = float(progress_r or 0.0)
    age = float(age_minutes or 0.0)
    actions: list[str] = []
    new_sl_r = float(current_sl_r)

    if invalidation_hit:
        return {
            "actions": ["close_invalidation"],
            "close_reason": "invalidation",
            "new_sl_r": new_sl_r,
            "take_partial": False,
        }

    if progress >= float(be_at_r) and not breakeven_done:
        actions.append("breakeven")
        new_sl_r = max(new_sl_r, float(be_buffer_r))

    take_partial = False
    if progress >= float(partial_at_r) and not partial_done:
        actions.append("partial_tp")
        take_partial = True

    if progress >= float(trail_after_r) and trail_distance_r is not None:
        candidate = progress - float(trail_distance_r)
        if candidate > new_sl_r:
            actions.append("trailing")
            new_sl_r = candidate

    close_reason = None
    if hard_time_stop_minutes and age >= float(hard_time_stop_minutes):
        close_reason = "hard_time_stop"
    elif time_stop_minutes and age >= float(time_stop_minutes) and progress < 0.35:
        close_reason = "time_stop"

    return {
        "actions": actions,
        "close_reason": close_reason,
        "new_sl_r": new_sl_r,
        "take_partial": take_partial,
        "partial_percent": float(partial_percent or 50.0),
    }
