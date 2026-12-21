"""Riset TERISOLASI strategi tren H1 -- tidak terhubung ke live.

HIPOTESIS TERPREREGISTRASI (dibekukan sebelum dijalankan; jangan
diubah setelah melihat hasil):

Bias tren H1 (pada bar H1 terakhir yang selesai):
- BUY : close > EMA50 dan EMA20 > EMA50 dan (struktur HH+HL pada
  20 bar H1 terakhir ATAU ADX > 20)
- SELL: close < EMA50 dan EMA20 < EMA50 dan (struktur LH+LL pada
  20 bar H1 terakhir ATAU ADX > 20)
Struktur 20 bar: high tertinggi separuh kedua (bar 11-20) >
separuh pertama (bar 1-10) untuk HH (kebalikannya LH), dan low
terendah separuh kedua > separuh pertama untuk HL (kebalikannya LL).
Klasifikasi ADX hanya memperkuat arah EMA; ADX saja tanpa
keselarasan EMA tidak menentukan arah.

Entry pullback:
- Dengan bias aktif, tunggu bar M5 menyentuh zona EMA20-EMA50 H1:
  BUY bila low M5 <= EMA20_H1 dan >= EMA50_H1 - 0.25*ATR_H1;
  SELL bila high M5 >= EMA20_H1 dan <= EMA50_H1 + 0.25*ATR_H1.
  Nilai EMA/ATR dari H1 terakhir selesai pada saat itu.
- Konfirmasi adalah bar M5 SETELAH bar sentuh (pending berlaku
  selama bias sama): BUY close>open dan close > high bar M5
  sebelumnya; SELL close<open dan close < low sebelumnya.
- Entry pada open bar M1 berikutnya setelah bar konfirmasi.

Anti-chase: |entry - EMA20_H1| <= 1.5 * ATR_H1 (H1 terakhir selesai).

Stop: BUY di bawah swing low M5 terakhir (minimum low 20 bar M5
termasuk bar konfirmasi), SELL di atas swing high M5 terakhir.
Jarak stop benda ke swing; bila <0.8*ATR_H1 stop dilebarkan ke
0.8*ATR_H1; bila >1.5*ATR_H1 setup ditolak (stop tidak boleh
ditarik ke dalam swing). Sesi London/New York saja. News
blackout 30 menit tidak dapat direplay historis (lihat laporan).
Satu posisi per simbol: sinyal dilewati selama jendela maksimum
8 jam (480 bar M1) setelah entry sampel.

Grid terpreregistrasi (semua dilaporkan, tanpa memilih pemenang):
- RR 1.5 / 2.0 / 3.0 x time stop 2 / 4 / 8 jam (SL tetap 1R,
  keluar di close horizon bila barrier belum kena).
- Varian trailing: setelah progress >= 1R pada close bar M1,
  SL trailing = progress_close_R - 2*ATR_H1/SL_dist (hanya maju),
  tanpa TP tetap, time stop luar 8 jam.
SL didahulukan bila SL dan (TP/trailing) sama-sama tersentuh
dalam bar M1 yang sama. Biaya = spread_pips/sl_pips dari kolom
spread bar M5 konfirmasi; EV biaya ganda = 2x biaya itu.
"""
from __future__ import annotations

import math
from collections import Counter
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from .indicators import adx as adx_fn
from .utils import pip_size, session_name
from .walkforward import _frame_arrays, add_causal_indicators

RR_TARGETS = (1.5, 2.0, 3.0)
TIME_STOPS_HOURS = (2, 4, 8)
MAX_HOLDING_MINUTES = 480
TRAILING_CELL = "TRAIL_ATR2_TS8h"


def h1_bias(close: float, ema20: float, ema50: float, adx: float,
            highs_20: np.ndarray, lows_20: np.ndarray) -> str | None:
    """Bias tren H1 sesuai preregistrasi di docstring modul."""
    if len(highs_20) < 20 or len(lows_20) < 20:
        return None
    h1h, h2h = highs_20[:10], highs_20[10:20]
    h1l, h2l = lows_20[:10], lows_20[10:20]
    hh_hl = float(np.max(h2h)) > float(np.max(h1h)) and float(np.min(h2l)) > float(np.min(h1l))
    lh_ll = float(np.max(h2h)) < float(np.max(h1h)) and float(np.min(h2l)) < float(np.min(h1l))
    adx_ok = float(adx or 0) > 20
    if close > ema50 and ema20 > ema50 and (hh_hl or adx_ok):
        return "BUY"
    if close < ema50 and ema20 < ema50 and (lh_ll or adx_ok):
        return "SELL"
    return None


def prepare_trend_frames(h1: pd.DataFrame, m5: pd.DataFrame, m1: pd.DataFrame) -> dict:
    """Frame H1 asli (bukan turunan) + M5/M1 dengan indikator kausal."""
    h1i = add_causal_indicators(h1.sort_index())
    h1i["adx"] = adx_fn(h1i, 14)
    m5i = add_causal_indicators(m5.sort_index())
    m1i = add_causal_indicators(m1.sort_index())
    return {"h1": _frame_arrays(h1i), "m5": _frame_arrays(m5i), "m1": _frame_arrays(m1i)}


def evaluate_trend_setups(
    prepared: dict,
    *,
    symbol: str,
    point: float,
) -> tuple[list[dict], Counter, dict]:
    """Setup pullback tren H1 pada kadence bar M5 tertutup.

    Mengembalikan (setups, rejections, stats). Setup dict kompatibel
    dengan simulasi grid di modul ini.
    """
    h1 = prepared["h1"]
    m5 = prepared["m5"]
    m1 = prepared["m1"]
    rejections: Counter = Counter()
    stats = {"m5_bars_scanned": 0, "warmup_skipped": 0, "overlap_skipped": 0, "pending_touches": 0}
    setups: list[dict] = []
    if not len(h1.get("times", [])) or not len(m5.get("times", [])) or not len(m1.get("times", [])):
        return setups, rejections, stats

    pip = pip_size(symbol)
    h1_done = h1["times"] + 3600
    m5_times = m5["times"]
    m1_times = m1["times"]
    prev_bias: str | None = None
    touched_pending = False
    blocked_until_entry = -1

    for j in range(len(m5_times)):
        stats["m5_bars_scanned"] += 1
        m5_close_epoch = int(m5_times[j]) + 300
        h1_idx = int(np.searchsorted(h1_done, m5_close_epoch, side="right") - 1)
        if h1_idx < 60 or j < 20:
            stats["warmup_skipped"] += 1
            continue
        bias = h1_bias(
            float(h1["close"][h1_idx]), float(h1["ema20"][h1_idx]),
            float(h1["ema50"][h1_idx]), float(h1["adx"][h1_idx]) if "adx" in h1 else 0.0,
            np.asarray(h1["high"][h1_idx - 19:h1_idx + 1], dtype=float),
            np.asarray(h1["low"][h1_idx - 19:h1_idx + 1], dtype=float),
        )
        if bias != prev_bias:
            touched_pending = False  # sentuh sebelumnya gugur bila bias berubah/hilang
            prev_bias = bias

        decision_dt = datetime.fromtimestamp(m5_close_epoch, tz=timezone.utc)
        session = session_name(decision_dt)
        o, hh, ll, cc = (float(m5["open"][j]), float(m5["high"][j]),
                         float(m5["low"][j]), float(m5["close"][j]))
        ema20_h1 = float(h1["ema20"][h1_idx])
        ema50_h1 = float(h1["ema50"][h1_idx])
        atr_h1 = float(h1["atr"][h1_idx])
        if atr_h1 <= 0 or not math.isfinite(atr_h1):
            continue

        is_session = session in ("london", "london_newyork", "newyork")

        # Konfirmasi M5 (hanya bila sentuhan lama masih pending)
        confirmed = False
        if touched_pending and bias is not None and is_session:
            if bias == "BUY" and cc > o and cc > float(m5["high"][j - 1]):
                confirmed = True
            elif bias == "SELL" and cc < o and cc < float(m5["low"][j - 1]):
                confirmed = True

        if confirmed:
            direction = bias
            entry_idx = int(np.searchsorted(m1_times, m5_close_epoch, side="left"))
            if entry_idx >= len(m1_times):
                touched_pending = False
                continue
            if entry_idx < blocked_until_entry:
                stats["overlap_skipped"] += 1
                touched_pending = False
                continue
            entry_price = float(m1["open"][entry_idx])
            if abs(entry_price - ema20_h1) > 1.5 * atr_h1:
                rejections["anti_chase"] += 1
                touched_pending = False
                continue
            if direction == "BUY":
                swing = float(np.min(np.asarray(m5["low"][j - 19:j + 1], dtype=float)))
                swing_dist = entry_price - swing
            else:
                swing = float(np.max(np.asarray(m5["high"][j - 19:j + 1], dtype=float)))
                swing_dist = swing - entry_price
            if swing_dist > 1.5 * atr_h1:
                rejections["stop_too_far"] += 1
                touched_pending = False
                continue
            sl_dist = max(float(swing_dist), 0.8 * atr_h1)
            if sl_dist <= 0 or pip <= 0:
                rejections["geometry_invalid"] += 1
                touched_pending = False
                continue
            sl_pips = sl_dist / pip
            spread_points_bar = float(m5["spread"][j]) if "spread" in m5 else 0.0
            spread_pips = (spread_points_bar * float(point) / pip) if (point and pip and spread_points_bar > 0) else 0.0
            setups.append({
                "symbol": symbol, "direction": direction, "pattern": "h1_pullback_m5_confirm",
                "grade": "", "score": None, "entry_idx": int(entry_idx),
                "entry_time": int(m1_times[entry_idx]), "decision_time": int(m5_close_epoch),
                "entry_price": float(entry_price), "sl_pips": float(sl_pips),
                "sl_dist_price": float(sl_dist), "spread_pips": float(spread_pips),
                "atr_h1_price": float(atr_h1), "atr_m5_price": float(m5["atr"][j]) if "atr" in m5 else 0.0,
                "session": session,
            })
            blocked_until_entry = entry_idx + MAX_HOLDING_MINUTES + 1
            touched_pending = False
            continue

        # Sentuhan zona pullback pada bar ini (menjadi pending untuk bar berikut)
        if bias is None or not is_session:
            continue
        touched = False
        if bias == "BUY" and ll <= ema20_h1 and ll >= ema50_h1 - 0.25 * atr_h1:
            touched = True
        elif bias == "SELL" and hh >= ema20_h1 and hh <= ema50_h1 + 0.25 * atr_h1:
            touched = True
        if touched:
            touched_pending = True
            stats["pending_touches"] += 1

    return setups, rejections, stats


def _forward_arrays(prepared: dict, cand: dict) -> dict:
    m1 = prepared["m1"]
    entry_idx = int(cand["entry_idx"])
    entry = float(cand["entry_price"])
    sl_dist = float(cand["sl_dist_price"])
    sign = 1.0 if cand["direction"] == "BUY" else -1.0
    end = min(len(m1["times"]), entry_idx + MAX_HOLDING_MINUTES)
    if end <= entry_idx or sl_dist <= 0:
        empty = np.array([], dtype=float)
        return {"fav": empty, "adv": empty, "close_r": empty, "available": 0, "sign": sign, "sl_dist": sl_dist, "entry": entry}
    highs = np.asarray(m1["high"][entry_idx:end], dtype=float)
    lows = np.asarray(m1["low"][entry_idx:end], dtype=float)
    closes = np.asarray(m1["close"][entry_idx:end], dtype=float)
    if sign > 0:
        fav = (highs - entry) / sl_dist
        adv = (entry - lows) / sl_dist
    else:
        fav = (entry - lows) / sl_dist
        adv = (highs - entry) / sl_dist
    return {"fav": fav, "adv": adv, "close_r": sign * (closes - entry) / sl_dist,
            "available": int(end - entry_idx), "sign": sign, "sl_dist": sl_dist, "entry": entry}


def _cost_r(cand: dict) -> float:
    return (float(cand["spread_pips"]) / float(cand["sl_pips"])) if float(cand.get("sl_pips") or 0) > 0 else 0.0


def trend_outcomes_for_candidate(prepared: dict, cand: dict) -> list[dict]:
    """Outcome semua sel grid untuk satu setup (RR x time-stop + trailing)."""
    arr = _forward_arrays(prepared, cand)
    cost = _cost_r(cand)
    out: list[dict] = []
    if arr["available"] == 0:
        return out
    fav, adv, close_r = arr["fav"], arr["adv"], arr["close_r"]

    # Sel RR tetap
    for rr in RR_TARGETS:
        for hours in TIME_STOPS_HOURS:
            horizon = int(hours * 60)
            if arr["available"] < horizon:
                continue
            barrier = "neither"
            minute = horizon
            exit_r = float(close_r[horizon - 1])
            for k in range(horizon):
                if adv[k] >= 1.0:
                    barrier, minute, exit_r = "sl", k + 1, -1.0
                    break
                if fav[k] >= float(rr):
                    barrier, minute, exit_r = "tp", k + 1, float(rr)
                    break
            out.append({
                "cell": f"RR{float(rr):g}_TS{hours}h", "symbol": cand["symbol"],
                "direction": cand["direction"], "entry_time": int(cand["entry_time"]),
                "barrier": barrier, "barrier_minute": int(minute),
                "exit_r_gross": round(float(exit_r), 6),
                "final_r": round(float(exit_r) - cost, 6),
                "final_r_double_cost": round(float(exit_r) - 2 * cost, 6),
                "cost_r": round(float(cost), 6),
            })

    # Varian trailing ATR 2x setelah 1R, time stop luar 8 jam
    horizon = MAX_HOLDING_MINUTES
    if arr["available"] >= horizon:
        atr_h1 = float(cand.get("atr_h1_price") or 0.0)
        sl_dist = float(cand["sl_dist_price"])
        trail_dist_r = (2.0 * atr_h1 / sl_dist) if sl_dist > 0 else 0.0
        sl_r = -1.0
        barrier = "neither"
        minute = horizon
        exit_r = float(close_r[horizon - 1])
        for k in range(horizon):
            # SL berjalan (awal -1R, lalu trailing) dalam satuan adv (positif = adverse)
            if adv[k] >= -sl_r:
                barrier = "sl" if sl_r <= -0.999 else "trailing_exit"
                minute = k + 1
                exit_r = float(sl_r)
                break
            prog_close = float(close_r[k])
            if prog_close >= 1.0 and trail_dist_r > 0:
                cand_sl = prog_close - trail_dist_r
                if cand_sl > sl_r:
                    sl_r = float(cand_sl)
        out.append({
            "cell": TRAILING_CELL, "symbol": cand["symbol"],
            "direction": cand["direction"], "entry_time": int(cand["entry_time"]),
            "barrier": barrier, "barrier_minute": int(minute),
            "exit_r_gross": round(float(exit_r), 6),
            "final_r": round(float(exit_r) - cost, 6),
            "final_r_double_cost": round(float(exit_r) - 2 * cost, 6),
            "cost_r": round(float(cost), 6),
        })
    return out


def cell_ids() -> list[str]:
    ids = [f"RR{float(rr):g}_TS{h}h" for rr in RR_TARGETS for h in TIME_STOPS_HOURS]
    ids.append(TRAILING_CELL)
    return ids


def summarize_cells(outcomes: list[dict]) -> dict:
    """Ringkasan per sel dari outcome datar (multi-simbol digabung kronologis)."""
    cells: dict[str, dict] = {}
    for cell_id in cell_ids():
        rows = sorted([o for o in outcomes if o.get("cell") == cell_id],
                      key=lambda o: (int(o.get("entry_time") or 0), str(o.get("symbol") or "")))
        n = len(rows)
        wins = sum(1 for o in rows if float(o["final_r"]) > 0)
        cum = peak = 0.0
        max_dd = 0.0
        for o in rows:
            cum += float(o["final_r"])
            peak = max(peak, cum)
            max_dd = max(max_dd, peak - cum)
        by_symbol: dict[str, dict] = {}
        for o in rows:
            by_symbol.setdefault(str(o["symbol"]), []).append(o)
        per_symbol = {
            sym: {
                "n": len(v),
                "win_rate": round(sum(1 for x in v if float(x["final_r"]) > 0) / len(v), 4) if v else 0.0,
                "ev_r": round(sum(float(x["final_r"]) for x in v) / len(v), 6) if v else 0.0,
                "total_r": round(sum(float(x["final_r"]) for x in v), 4),
            }
            for sym, v in sorted(by_symbol.items())
        }
        cells[cell_id] = {
            "n": n,
            "win_rate": round(wins / n, 4) if n else 0.0,
            "ev_r_after_cost": round(sum(float(o["final_r"]) for o in rows) / n, 6) if n else 0.0,
            "ev_r_double_cost": round(sum(float(o["final_r_double_cost"]) for o in rows) / n, 6) if n else 0.0,
            "ev_r_gross": round(sum(float(o["exit_r_gross"]) for o in rows) / n, 6) if n else 0.0,
            "max_drawdown_r": round(max_dd, 6),
            "total_r": round(sum(float(o["final_r"]) for o in rows), 4),
            "exit_reasons": dict(Counter(o["barrier"] for o in rows)),
            "per_symbol": per_symbol,
        }
    return cells
