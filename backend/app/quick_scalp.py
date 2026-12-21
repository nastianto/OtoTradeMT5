"""Profil strategi "quick scalp": ambil selisih kecil, posisi cepat ditutup.

Fungsi murni (tanpa DB/MT5/LLM) agar sama persis antara live, test,
dan riset backtest.

Aturan entry (hanya bar yang SUDAH tutup):
- Arah dari M5: EMA20 > EMA50, close M5 > EMA20, EMA20 naik dalam
  3 bar terakhir (BUY). Kebalikannya untuk SELL.
- Trigger M1: harga menyentuh EMA20 M1 dalam 3 bar terakhir
  (pullback), lalu bar M1 terakhir tutup searah (bullish untuk BUY)
  dan di atas EMA9 M1 (di bawah untuk SELL).
- Jam 07:00-20:00 UTC (London + New York) = 14:00-03:00 WIB.
  Pesan status menampilkan jam ini dalam zona waktu komputer.

Aturan keluar:
- TP kecil  = tp_atr_mult x ATR14 M5 (default 0.35).
- SL        = sl_atr_mult x ATR14 M5 (default 1.2).
- TP wajib >= min_tp_spread_multiple x spread (default 5x) agar
  spread tidak memakan seluruh profit.
- Kunci profit: saat profit mencapai lock_at_tp_fraction x TP
  (default 60%), SL dipindah ke entry + lock_buffer_tp_fraction x TP
  (default 10%) sehingga posisi itu tidak bisa berakhir rugi lagi.
- Time stop 10 menit, hard stop 15 menit: posisi tidak dibiarkan lama.

Hasil riset (scripts/quick_scalp_backtest.py, data M1 broker 7 Sep -
16 Des 2026, 9 simbol, 2527 trade, 86% XAUUSD): 73.7% posisi ditutup
profit, tetapi rugi rata-rata (0.69R) ~3.4x profit rata-rata (0.20R);
ekspektasi bersih -0.032R per trade. Tanpa spread ekspektasi ~0R: sinyal
entry belum punya edge, spread yang membuatnya negatif. Grid SL 0.6-1.2 x
TP 0.35-1.0 (dengan/tanpa kunci profit) semuanya negatif; setelan default
ini yang paling kecil ruginya. Filter "kelelahan tren" (slope EMA, jarak
EMA20-50, kompresi ATR, jarak harga dari EMA, urutan trade searah) tidak
memisahkan trade menang/kalah sehingga tidak dipasang. Profil ini karena itu
DIBATASI ke akun demo/paper: gerbang EV tetap keras pada mode live.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

PROFILE_NAME = "quick_scalp"

# Statistik riset (scripts/quick_scalp_backtest.py, 7 Sep - 16 Des 2026,
# 9 simbol, 2527 trade, spread per bar sudah dikurangkan). Dipakai untuk gerbang EV dan
# laporan -- BUKAN jaminan hasil ke depan.
RESEARCH_STATS = {
    "trades": 2527,
    "p_win": 0.737,
    "avg_win_r": 0.202,
    "avg_loss_r": 0.687,
    "expectancy_r": -0.032,
}

DEFAULT_PARAMS: dict[str, float] = {
    "tp_atr_mult": 0.35,
    "sl_atr_mult": 1.2,
    "min_tp_spread_multiple": 5.0,
    "lock_at_tp_fraction": 0.6,
    "lock_buffer_tp_fraction": 0.1,
    "time_stop_minutes": 10,
    "hard_time_stop_minutes": 15,
    "min_sl_pips": 2.0,
    "max_sl_pips": 25.0,
    "min_rr": 0.2,
    "session_start_utc_hour": 7,
    "session_end_utc_hour": 20,
    "pullback_bars": 3,
    # --- Fokus sesi pasar (per simbol, dari symbols.yaml `sessions`) ---------
    # Di luar sesi pasar simbol: hanya screening ringan (rates M1/M5), tanpa
    # analisa penuh. Entry hanya bila sinyal KUAT dan semua uji lolos, lalu
    # dengan kehati-hatian ekstra (risiko lebih kecil, posisi lebih singkat).
    "off_session_enabled": 1,
    "off_min_slope_atr": 0.15,         # |slope EMA20 M5 3 bar| >= 0.15 x ATR
    "off_min_sep_atr": 0.5,            # |EMA20 - EMA50| M5 >= 0.5 x ATR
    "off_atr_ratio_min": 0.9,          # ATR / SMA20(ATR) dalam 0.9 - 1.4
    "off_atr_ratio_max": 1.4,
    "off_min_tp_spread_multiple": 8.0, # target >= 8x spread (normal 5x)
    "off_max_spread_fraction": 0.6,    # spread <= 60% batas spread simbol
    "off_risk_fraction": 0.5,          # risiko = 50% risk_pct quick scalp
    "off_max_trades_per_day": 2,
    "off_max_open": 1,
    "off_time_stop_minutes": 7,
    "off_hard_time_stop_minutes": 10,
    # Rollover broker (spread melebar): tidak ada entry sama sekali.
    "rollover_start_utc_hour": 20.75,  # 20:45 UTC
    "rollover_end_utc_hour": 23.25,    # 23:15 UTC
}

OFF_SESSION_PATTERN = "quick_scalp_pullback_offsession"


def profile_active(risk_cfg: Any) -> bool:
    """True bila risk.yaml memilih ``strategy_profile: quick_scalp``."""
    try:
        value = risk_cfg.get("strategy_profile", "") if risk_cfg is not None else ""
    except Exception:  # noqa: BLE001
        value = ""
    return str(value or "").strip().lower() == PROFILE_NAME


def params_from_config(risk_cfg: Any) -> dict[str, float]:
    raw: dict = {}
    try:
        raw = (risk_cfg.get(PROFILE_NAME, {}) if risk_cfg is not None else {}) or {}
    except Exception:  # noqa: BLE001
        raw = {}
    out = dict(DEFAULT_PARAMS)
    if isinstance(raw, dict):
        for key, default in DEFAULT_PARAMS.items():
            if key in raw:
                try:
                    out[key] = float(raw[key])
                except (TypeError, ValueError):
                    out[key] = default
        # Parameter mesin "extreme_fade" (extreme_scalp.py), prefiks ex_.
        from .extreme_scalp import DEFAULT_PARAMS as _EX_DEFAULTS

        for key, default in _EX_DEFAULTS.items():
            out[key] = default
            if key in raw:
                try:
                    out[key] = float(raw[key])
                except (TypeError, ValueError):
                    out[key] = default
    else:
        from .extreme_scalp import DEFAULT_PARAMS as _EX_DEFAULTS

        out.update(_EX_DEFAULTS)
    return out


# ---------------------------------------------------------------------------
# Fitur dari bar tertutup
# ---------------------------------------------------------------------------


def _ema(values: pd.Series, span: int) -> pd.Series:
    return values.ewm(span=span, adjust=False).mean()


def _closed(df: pd.DataFrame | None, now: datetime | None, minutes: int) -> pd.DataFrame | None:
    """Buang bar yang masih berjalan (waktu buka + durasi > sekarang)."""
    if df is None or len(df) == 0:
        return None
    if now is None:
        return df.iloc[:-1]
    last_open = df.index[-1]
    try:
        last_open = last_open.to_pydatetime()
    except AttributeError:
        pass
    if last_open.tzinfo is None:
        last_open = last_open.replace(tzinfo=timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    if (now - last_open).total_seconds() < minutes * 60:
        return df.iloc[:-1]
    return df


def compute_features(
    m1: pd.DataFrame | None,
    m5: pd.DataFrame | None,
    *,
    now: datetime | None = None,
    pullback_bars: int = 3,
    symbol: str | None = None,
    params: dict | None = None,
) -> dict:
    """Ringkasan fitur quick scalp dari bar M1/M5 yang sudah tutup.

    Bila ``params["ex_enabled"]`` >= 1, fitur mesin extreme_fade ikut dihitung
    di kunci ``"extreme"`` (hanya simbol emas)."""
    feat = _compute_features_base(m1, m5, now=now, pullback_bars=pullback_bars)
    if params and float(params.get("ex_enabled", 0) or 0) >= 1:
        try:
            from .extreme_scalp import compute_features as _ex_features

            feat["extreme"] = _ex_features(m1, m5, now=now, symbol=symbol, params=params)
        except Exception as exc:  # noqa: BLE001
            feat["extreme"] = {"ok": False, "reason": f"error: {exc}"}
    return feat


def _compute_features_base(
    m1: pd.DataFrame | None,
    m5: pd.DataFrame | None,
    *,
    now: datetime | None = None,
    pullback_bars: int = 3,
) -> dict:
    m1c = _closed(m1, now, 1)
    m5c = _closed(m5, now, 5)
    if m1c is None or m5c is None or len(m1c) < 30 or len(m5c) < 60:
        return {"ok": False, "reason": "data_kurang"}
    c5 = m5c["close"].astype(float)
    e20_5 = _ema(c5, 20)
    e50_5 = _ema(c5, 50)
    prev_close = c5.shift()
    tr = pd.concat(
        [
            m5c["high"].astype(float) - m5c["low"].astype(float),
            (m5c["high"].astype(float) - prev_close).abs(),
            (m5c["low"].astype(float) - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr5 = tr.rolling(14).mean()
    c1 = m1c["close"].astype(float)
    e9_1 = _ema(c1, 9)
    e20_1 = _ema(c1, 20)
    n = max(1, int(pullback_bars))
    lows = m1c["low"].astype(float).values[-n:]
    highs = m1c["high"].astype(float).values[-n:]
    e20_tail = e20_1.values[-n:]
    last = m1c.iloc[-1]
    sig_time = m1c.index[-1]
    try:
        sig_time = sig_time.to_pydatetime()
    except AttributeError:
        pass
    if getattr(sig_time, "tzinfo", None) is None:
        sig_time = sig_time.replace(tzinfo=timezone.utc)
    atr_val = float(atr5.iloc[-1]) if np.isfinite(atr5.iloc[-1]) else 0.0
    return {
        "ok": True,
        "signal_bar_time": sig_time.isoformat(),
        "signal_hour_utc": int(sig_time.hour),
        "m5_close": float(c5.iloc[-1]),
        "m5_ema20": float(e20_5.iloc[-1]),
        "m5_ema50": float(e50_5.iloc[-1]),
        "m5_ema20_slope3": float(e20_5.iloc[-1] - e20_5.iloc[-4]),
        "m5_atr14": atr_val,
        "m5_atr_sma20": float(atr5.rolling(20).mean().iloc[-1]) if np.isfinite(atr5.rolling(20).mean().iloc[-1]) else 0.0,
        "m1_open": float(last["open"]),
        "m1_close": float(last["close"]),
        "m1_ema9": float(e9_1.iloc[-1]),
        "m1_ema20": float(e20_1.iloc[-1]),
        "m1_touch_ema20_up": bool(np.any(lows <= e20_tail)),
        "m1_touch_ema20_down": bool(np.any(highs >= e20_tail)),
    }


# ---------------------------------------------------------------------------
# Fokus sesi pasar
# ---------------------------------------------------------------------------

DEFAULT_SESSION_WINDOWS = {
    "asian": ("00:00", "08:00"),
    "london": ("07:00", "16:00"),
    "newyork": ("12:00", "21:00"),
}


def _hm(value: str) -> float:
    h, m = str(value).split(":")
    return int(h) + int(m) / 60.0


def _in_window(hour: float, start: float, end: float) -> bool:
    if start <= end:
        return start <= hour < end
    return hour >= start or hour < end


def session_windows_from_config(risk_cfg: Any) -> dict[str, tuple[str, str]]:
    out = dict(DEFAULT_SESSION_WINDOWS)
    try:
        raw = (risk_cfg.get("sessions", {}) if risk_cfg is not None else {}) or {}
    except Exception:  # noqa: BLE001
        raw = {}
    if isinstance(raw, dict):
        for name, win in raw.items():
            if isinstance(win, dict) and win.get("start_utc") and win.get("end_utc"):
                out[str(name)] = (str(win["start_utc"]), str(win["end_utc"]))
    return out


def in_rollover(now: datetime, params: dict | None = None) -> bool:
    p = dict(DEFAULT_PARAMS)
    p.update(params or {})
    hour = now.hour + now.minute / 60.0
    return _in_window(hour, float(p["rollover_start_utc_hour"]), float(p["rollover_end_utc_hour"]))


def session_focus(
    symbol_sessions: list[str] | None,
    now: datetime,
    *,
    windows: dict[str, tuple[str, str]] | None = None,
    params: dict | None = None,
) -> dict:
    """Apakah pasar simbol sedang dalam sesinya sendiri.

    ``mode`` = "in" (fokus penuh), "off" (screening saja; entry hanya
    sinyal kuat) atau "rollover" (tidak ada entry).
    """
    win = windows or DEFAULT_SESSION_WINDOWS
    sessions = [s for s in (symbol_sessions or ["london", "newyork"]) if s in win]
    hour = now.hour + now.minute / 60.0
    open_now = [s for s in sessions if _in_window(hour, _hm(win[s][0]), _hm(win[s][1]))]
    if in_rollover(now, params):
        mode = "rollover"
    else:
        mode = "in" if open_now else "off"
    return {"mode": mode, "open_sessions": open_now, "symbol_sessions": sessions}


def session_label(focus: dict, windows: dict[str, tuple[str, str]] | None = None) -> str:
    """Teks ringkas sesi simbol dalam waktu lokal komputer."""
    from .utils import local_hours_text

    win = windows or DEFAULT_SESSION_WINDOWS
    parts = []
    for s in focus.get("symbol_sessions") or []:
        if s in win:
            parts.append(f"{s} {local_hours_text(_hm(win[s][0]), _hm(win[s][1]))}")
    return ", ".join(parts) or "-"


# ---------------------------------------------------------------------------
# Sinyal & geometri
# ---------------------------------------------------------------------------


def evaluate_signal(
    feat: dict | None,
    *,
    spread_price: float,
    params: dict | None = None,
    session_mode: str | None = None,
    max_spread_price: float | None = None,
) -> dict:
    """Kembalikan {direction, reason, tp_dist, sl_dist, ...}. direction None = tidak ada setup.

    ``session_mode`` None = gerbang jam global (session_start/end_utc_hour).
    "in" = sesi pasar simbol buka (aturan normal). "off" = di luar sesi:
    hanya sinyal KUAT (trend tegas, volatilitas normal, spread rendah,
    target >= 8x spread). "rollover" = tidak ada entry.
    """
    p = dict(DEFAULT_PARAMS)
    p.update(params or {})
    out: dict[str, Any] = {"direction": None, "reason": "", "tp_dist": 0.0, "sl_dist": 0.0,
                           "off_session": session_mode == "off"}
    if not feat or not feat.get("ok"):
        out["reason"] = (feat or {}).get("reason") or "fitur_tidak_ada"
        return out
    hour = int(feat.get("signal_hour_utc", -1))
    if session_mode == "rollover":
        out["reason"] = "jam rollover broker (spread melebar): tidak ada entry"
        return out
    if session_mode == "off" and not int(p["off_session_enabled"]):
        out["reason"] = "di luar sesi pasar simbol: screening saja (entry luar sesi dimatikan)"
        return out
    if session_mode is None and not (int(p["session_start_utc_hour"]) <= hour < int(p["session_end_utc_hour"])):
        from .utils import local_hours_text, local_tz_label

        sh, eh = int(p["session_start_utc_hour"]), int(p["session_end_utc_hour"])
        out["reason"] = (
            f"di luar jam quick scalp (sekarang {datetime.now().astimezone():%H:%M} {local_tz_label()}); "
            f"jam scalp {local_hours_text(sh, eh)}"
        )
        return out
    if float(p.get("ex_enabled", 0) or 0) >= 1:
        # Mesin extreme_fade menggantikan sinyal pullback. Hanya di dalam sesi
        # pasar simbol (luar sesi = screening saja, tanpa entry).
        if session_mode == "off":
            out["reason"] = "extreme_fade: di luar sesi pasar simbol, tanpa entry"
            return out
        from .extreme_scalp import evaluate as _ex_evaluate

        return _ex_evaluate(feat.get("extreme"), spread_price=spread_price, params=p, out=out)
    atr = float(feat.get("m5_atr14") or 0.0)
    if atr <= 0:
        out["reason"] = "ATR M5 tidak tersedia"
        return out
    up =feat["m5_ema20"] > feat["m5_ema50"] and feat["m5_close"] > feat["m5_ema20"] and feat["m5_ema20_slope3"] > 0
    down = feat["m5_ema20"] < feat["m5_ema50"] and feat["m5_close"] < feat["m5_ema20"] and feat["m5_ema20_slope3"] < 0
    bull = feat["m1_close"] > feat["m1_open"] and feat["m1_close"] > feat["m1_ema9"]
    bear = feat["m1_close"] < feat["m1_open"] and feat["m1_close"] < feat["m1_ema9"]
    if up and feat.get("m1_touch_ema20_up") and bull:
        direction = "BUY"
    elif down and feat.get("m1_touch_ema20_down") and bear:
        direction = "SELL"
    else:
        if not (up or down):
            out["reason"] = "M5 tidak sedang trend jelas"
        elif up:
            out["reason"] = "trend M5 naik, belum ada pullback + candle konfirmasi M1"
        else:
            out["reason"] = "trend M5 turun, belum ada pullback + candle konfirmasi M1"
        return out
    tp_dist = float(p["tp_atr_mult"]) * atr
    sl_dist = float(p["sl_atr_mult"]) * atr
    spread = max(0.0, float(spread_price or 0.0))
    min_tp_mult = float(p["min_tp_spread_multiple"])
    if session_mode == "off":
        weak = off_session_weakness(feat, p, spread_price=spread, max_spread_price=max_spread_price)
        if weak:
            out["reason"] = f"screening luar sesi: sinyal {direction} belum cukup kuat ({weak})"
            return out
        min_tp_mult = float(p["off_min_tp_spread_multiple"])
    if spread > 0 and tp_dist < min_tp_mult * spread:
        out["reason"] = (
            f"target {tp_dist:.5g} < {min_tp_mult:.0f}x spread {spread:.5g}: "
            "profit akan habis dimakan spread"
        )
        out["direction"] = None
        return out
    out.update(
        direction=direction,
        reason=(
            "SINYAL KUAT di luar sesi: pullback EMA20 M1 searah trend M5 tegas"
            if session_mode == "off"
            else "pullback ke EMA20 M1 searah trend M5 + candle konfirmasi"
        ),
        tp_dist=tp_dist,
        sl_dist=sl_dist,
        atr_m5=atr,
        signal_bar_time=feat.get("signal_bar_time"),
    )
    return out


def off_session_weakness(
    feat: dict, params: dict | None = None, *, spread_price: float = 0.0, max_spread_price: float | None = None
) -> str:
    """'' bila sinyal cukup kuat untuk entry di luar sesi; selain itu alasan penolakannya."""
    p = dict(DEFAULT_PARAMS)
    p.update(params or {})
    atr = float(feat.get("m5_atr14") or 0.0)
    if atr <= 0:
        return "ATR tidak tersedia"
    slope = abs(float(feat.get("m5_ema20_slope3") or 0.0)) / atr
    sep = abs(float(feat.get("m5_ema20") or 0.0) - float(feat.get("m5_ema50") or 0.0)) / atr
    issues = []
    if slope < float(p["off_min_slope_atr"]):
        issues.append(f"slope EMA20 {slope:.2f}<{p['off_min_slope_atr']:.2f} ATR")
    if sep < float(p["off_min_sep_atr"]):
        issues.append(f"jarak EMA20-50 {sep:.2f}<{p['off_min_sep_atr']:.2f} ATR")
    sma = float(feat.get("m5_atr_sma20") or 0.0)
    if sma > 0:
        ratio = atr / sma
        if not (float(p["off_atr_ratio_min"]) <= ratio <= float(p["off_atr_ratio_max"])):
            issues.append(f"rasio ATR {ratio:.2f} di luar {p['off_atr_ratio_min']:.1f}-{p['off_atr_ratio_max']:.1f}")
    else:
        issues.append("rasio ATR tidak tersedia")
    if max_spread_price and max_spread_price > 0:
        lim = float(p["off_max_spread_fraction"]) * float(max_spread_price)
        if float(spread_price or 0.0) > lim:
            issues.append(f"spread {spread_price:.5g} > {p['off_max_spread_fraction'] * 100:.0f}% batas")
    return "; ".join(issues)


def build_levels(direction: str, price: float, tp_dist: float, sl_dist: float) -> tuple[float, float]:
    """(sl, tp) untuk entry market di ``price``."""
    if direction == "BUY":
        return price - sl_dist, price + tp_dist
    return price + sl_dist, price - tp_dist


def management_for(params: dict, *, tp_dist: float, sl_dist: float, pip: float, off_session: bool = False) -> dict:
    """ManagementPlan: kunci profit kecil, tanpa partial/trailing, time stop pendek."""
    p = dict(DEFAULT_PARAMS)
    p.update(params or {})
    if off_session:
        p["time_stop_minutes"] = p["off_time_stop_minutes"]
        p["hard_time_stop_minutes"] = p["off_hard_time_stop_minutes"]
    tp_r = tp_dist / sl_dist if sl_dist > 0 else 0.3
    lock_r = round(float(p["lock_at_tp_fraction"]) * tp_r, 4)
    buffer_pips = (float(p["lock_buffer_tp_fraction"]) * tp_dist / pip) if pip > 0 else 0.3
    return {
        "breakeven_at_r": max(lock_r, 0.05),
        "be_buffer_pips": round(max(buffer_pips, 0.2), 2),
        "partial_tp_percent": 50.0,
        "partial_at_r": 99.0,  # tidak ada partial: TP kecil diambil penuh
        "trail_atr_mult": 1.1,
        "trail_after_r": 99.0,  # tidak ada trailing
        "time_stop_minutes": int(p["time_stop_minutes"]),
        "hard_time_stop_minutes": int(p["hard_time_stop_minutes"]),
    }
