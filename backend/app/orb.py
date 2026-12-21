"""Riset terisolasi Opening Range Breakout (ORB) per sesi.

Definisi dibekukan sebelum dijalankan (jangan diubah setelah
melihat hasil):

- Sesi: London mulai 07:00 UTC (berakhir 16:00 UTC), New York
  mulai 13:00 UTC (berakhir 21:00 UTC) -- jam akhir sesi dari
  config sesi yang ada.
- Opening range (OR) per simbol per hari per lebar W dalam
  {15, 30, 60} menit: high tertinggi dan low terendah bar M1
  pada W menit pertama sesi. Hari/sesi dilewati bila range tidak
  lengkap (bar pertama bukan menit pertama sesi atau bar
  terakhir bukan menit terakhir OR).
- Filter lebar: lewati bila lebar OR > 1.5*ATR_H1 atau
  < 0.2*ATR_H1, ATR_H1 dari bar H1 terakhir selesai sebelum sesi.
- Entry: breakout pertama yang lolos pada sesi itu -- bar M5
  tertutup dengan close melewati batas OR ditambah buffer
  0.2*ATR_M5 (ATR bar M5 itu): BUY close > OR_high+buffer,
  SELL close < OR_low-buffer. Entry pada open bar M1 berikutnya.
  Breakout yang gagal batas stop tidak mengonsumsi slot;
  setup pertama yang lolos stop adalah satu-satunya trade
  simbol/sesi/hari itu (tidak ada entry ulang setelah stop).
- Stop: sisi berlawanan OR ditambah buffer yang sama
  (BUY: OR_low-buffer; SELL: OR_high+buffer). Jarak entry-stop
  harus dalam [0.5, 2.0] * ATR_M5; di luar itu lewati.
- Grid: lebar {15,30,60} x RR {1,2,3} x time stop {akhir sesi, 4 jam}.
  SL tetap 1R oleh konstruksi (jarak stop aktual), TP = RR x jarak itu.
  SL didahulukan bila SL dan TP sama-sama kena dalam satu bar M1.
- Biaya = spread_pips/sl_pips dari kolom spread historis bar M5
  breakout; uji ketahanan memakai biaya dua kali lipat.

Ini riset terisolasi: tidak terhubung ke jalur live.
"""
from __future__ import annotations

import math
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd

from .utils import pip_size
from .walkforward import _frame_arrays, add_causal_indicators

WIDTHS_MIN = (15, 30, 60)
RR_TARGETS = (1.0, 2.0, 3.0)
TIME_STOPS = ("session_end", "4h")
SESSION_DEFS = {
    "london": {"start": "07:00", "end": "16:00"},
    "new_york": {"start": "13:00", "end": "21:00"},
}


def _epoch_of(dt: datetime) -> int:
    return int(dt.replace(tzinfo=timezone.utc).timestamp())


def prepare_orb_frames(h1: pd.DataFrame, m5: pd.DataFrame, m1: pd.DataFrame) -> dict:
    h1i = add_causal_indicators(h1.sort_index())
    m5i = add_causal_indicators(m5.sort_index())
    return {"h1": _frame_arrays(h1i), "m5": _frame_arrays(m5i), "m1": _frame_arrays(m1.sort_index())}


def _first_passing_breakout(
    prepared: dict, *, symbol: str, session: str, day_start_epoch: int,
    or_high: float, or_low: float, or_end_epoch: int, session_end_epoch: int,
    atr_h1: float, point: float,
) -> tuple[dict | None, str]:
    """Scan bar M5 setelah OR; return (setup|None, reject_reason|'' )."""
    m5 = prepared["m5"]
    m1 = prepared["m1"]
    m5_times = m5["times"]
    pip = pip_size(symbol)
    j0 = int(np.searchsorted(m5_times, or_end_epoch, side="left"))
    j1 = int(np.searchsorted(m5_times, session_end_epoch, side="left"))
    for j in range(j0, j1):
        atr_m5 = float(m5["atr"][j]) if "atr" in m5 else 0.0
        if atr_m5 <= 0 or not math.isfinite(atr_m5):
            continue
        buffer = 0.2 * atr_m5
        close = float(m5["close"][j])
        if close > or_high + buffer:
            direction = "BUY"
        elif close < or_low - buffer:
            direction = "SELL"
        else:
            continue
        m5_close_epoch = int(m5_times[j]) + 300
        entry_idx = int(np.searchsorted(m1["times"], m5_close_epoch, side="left"))
        if entry_idx >= len(m1["times"]):
            return None, "no_entry_bar"
        entry_price = float(m1["open"][entry_idx])
        if direction == "BUY":
            stop_price = or_low - buffer
        else:
            stop_price = or_high + buffer
        sl_dist = abs(entry_price - stop_price)
        if sl_dist < 0.5 * atr_m5 or sl_dist > 2.0 * atr_m5:
            continue  # breakout ini dilewati; cari breakout lolos berikutnya pada sesi sama
        if sl_dist <= 0 or pip <= 0:
            continue
        spread_points = float(m5["spread"][j]) if "spread" in m5 else 0.0
        spread_pips = (spread_points * float(point) / pip) if (point and pip and spread_points > 0) else 0.0
        return {
            "symbol": symbol, "direction": direction, "session": session,
            "width_min": None,  # diisi pemanggil
            "entry_idx": int(entry_idx), "entry_time": int(m1["times"][entry_idx]),
            "decision_time": int(m5_close_epoch), "entry_price": float(entry_price),
            "stop_price": float(stop_price), "sl_dist_price": float(sl_dist),
            "sl_pips": float(sl_dist / pip), "spread_pips": float(spread_pips),
            "atr_m5_price": float(atr_m5), "atr_h1_price": float(atr_h1),
            "or_high": float(or_high), "or_low": float(or_low),
            "session_end_epoch": int(session_end_epoch),
            "pattern": "orb_breakout",
        }, ""
    return None, "no_breakout_passing_stop"


def find_orb_setups(
    prepared: dict,
    *,
    symbol: str,
    point: float,
) -> tuple[list[dict], Counter, dict]:
    """Semua setup ORB per lebar/sesi/hari dari frame terpreparasi."""
    h1 = prepared["h1"]
    m5 = prepared["m5"]
    m1 = prepared["m1"]
    rejections: Counter = Counter()
    stats = {"session_days": 0, "incomplete_range": 0, "warmup_skipped": 0, "breakouts_considered": 0}
    setups: list[dict] = []
    if not len(m1.get("times", [])) or not len(m5.get("times", [])) or not len(h1.get("times", [])):
        return setups, rejections, stats

    m1_times = m1["times"]
    h1_done = h1["times"] + 3600
    start_date = datetime.fromtimestamp(int(m1_times[0]), tz=timezone.utc).date()
    end_date = datetime.fromtimestamp(int(m1_times[-1]), tz=timezone.utc).date()
    day = start_date
    while day <= end_date:
        for session, sdef in SESSION_DEFS.items():
            sh, sm = map(int, sdef["start"].split(":"))
            eh, em = map(int, sdef["end"].split(":"))
            sess_start = _epoch_of(datetime(day.year, day.month, day.day, sh, sm))
            sess_end = _epoch_of(datetime(day.year, day.month, day.day, eh, em))
            h1_idx = int(np.searchsorted(h1_done, sess_start, side="right") - 1)
            if h1_idx < 20:
                stats["warmup_skipped"] += 1
                continue
            atr_h1 = float(h1["atr"][h1_idx]) if "atr" in h1 else 0.0
            if atr_h1 <= 0:
                continue
            stats["session_days"] += 1
            for width in WIDTHS_MIN:
                i0 = int(np.searchsorted(m1_times, sess_start, side="left"))
                i1 = int(np.searchsorted(m1_times, sess_start + width * 60, side="left"))
                if i1 - i0 < 1 or int(m1_times[i0]) != sess_start or int(m1_times[i1 - 1]) != sess_start + width * 60 - 60:
                    stats["incomplete_range"] += 1
                    rejections["incomplete_opening_range"] += 1
                    continue
                or_high = float(np.max(np.asarray(m1["high"][i0:i1], dtype=float)))
                or_low = float(np.min(np.asarray(m1["low"][i0:i1], dtype=float)))
                width_price = or_high - or_low
                if width_price > 1.5 * atr_h1 or width_price < 0.2 * atr_h1:
                    rejections["range_width_filter"] += 1
                    continue
                setup, reason = _first_passing_breakout(
                    prepared, symbol=symbol, session=session,
                    day_start_epoch=sess_start, or_high=or_high, or_low=or_low,
                    or_end_epoch=sess_start + width * 60,
                    session_end_epoch=sess_end, atr_h1=atr_h1, point=point,
                )
                if setup is not None:
                    setup["width_min"] = int(width)
                    setups.append(setup)
                else:
                    rejections[reason or "no_setup"] += 1
        day = day + timedelta(days=1)
    return setups, rejections, stats


def _deadline(cand: dict, time_stop: str) -> int:
    if time_stop == "4h":
        return int(cand["entry_time"]) + 4 * 3600
    return int(cand["session_end_epoch"])


def orb_outcomes_for_candidate(prepared: dict, cand: dict) -> list[dict]:
    """Outcome semua sel grid untuk satu setup ORB."""
    m1 = prepared["m1"]
    entry_idx = int(cand["entry_idx"])
    entry = float(cand["entry_price"])
    sl_dist = float(cand["sl_dist_price"])
    sign = 1.0 if cand["direction"] == "BUY" else -1.0
    cost_r = (float(cand["spread_pips"]) / float(cand["sl_pips"])) if float(cand.get("sl_pips") or 0) > 0 else 0.0
    out: list[dict] = []
    times = m1["times"]
    for rr in RR_TARGETS:
        for ts in TIME_STOPS:
            deadline = _deadline(cand, ts)
            j_end = int(np.searchsorted(times, deadline, side="left"))
            if j_end <= entry_idx or j_end > len(times):
                continue
            if j_end == len(times) and int(times[-1]) < deadline - 60:
                # Data berakhir sebelum deadline sesi/4jam tercapai dan
                # barrier belum tentu terevaluasi penuh di bar terakhir:
                # tetap abaikan sel ini (tidak cukup bar masa depan).
                # (Pengecualian: bila bar terakhir tepat sebelum deadline
                # sesi di hari perdagangan terakhir, j_end==len cukup.)
                if int(times[-1]) + 60 < deadline:
                    continue
            barrier = "neither"
            minute = 0
            exit_r = None
            for j in range(entry_idx, j_end):
                minute = j - entry_idx + 1
                hh = float(m1["high"][j]); ll = float(m1["low"][j])
                # SL dulu (konservatif bila keduanya kena dalam bar sama)
                sl_hit = (ll <= float(cand["stop_price"])) if sign > 0 else (hh >= float(cand["stop_price"]))
                if sl_hit:
                    fill = min(float(m1["open"][j]), float(cand["stop_price"])) if sign > 0 else max(float(m1["open"][j]), float(cand["stop_price"]))
                    barrier = "sl"
                    exit_r = float(sign * (fill - entry) / sl_dist)
                    break
                tp_price = entry + sign * float(rr) * sl_dist
                tp_hit = (hh >= tp_price) if sign > 0 else (ll <= tp_price)
                if tp_hit:
                    fill = max(tp_price, float(m1["open"][j])) if sign > 0 else min(tp_price, float(m1["open"][j]))
                    barrier = "tp"
                    exit_r = float(sign * (fill - entry) / sl_dist)
                    break
            if exit_r is None:
                last_j = j_end - 1
                exit_r = float(sign * (float(m1["close"][last_j]) - entry) / sl_dist)
                barrier = "time_exit"
                minute = int(last_j - entry_idx + 1)
            out.append({
                "cell": f"ORB{int(cand['width_min'])}_RR{float(rr):g}_{'SESS' if ts == 'session_end' else 'TS4h'}",
                "width_min": int(cand["width_min"]), "rr": float(rr), "time_stop": ts,
                "symbol": cand["symbol"], "direction": cand["direction"], "session": cand["session"],
                "entry_time": int(cand["entry_time"]), "barrier": barrier, "barrier_minute": int(minute),
                "exit_r_gross": round(float(exit_r), 6),
                "final_r": round(float(exit_r) - cost_r, 6),
                "final_r_double_cost": round(float(exit_r) - 2 * cost_r, 6),
                "cost_r": round(float(cost_r), 6),
            })
    return out


def cell_ids() -> list[str]:
    ids = []
    for w in WIDTHS_MIN:
        for rr in RR_TARGETS:
            for ts in TIME_STOPS:
                ids.append(f"ORB{int(w)}_RR{float(rr):g}_{'SESS' if ts == 'session_end' else 'TS4h'}")
    return ids


def summarize_orb_cells(outcomes: list[dict]) -> dict:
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
        by_symbol: dict[str, list[dict]] = {}
        for o in rows:
            by_symbol.setdefault(str(o["symbol"]), []).append(o)
        cells[cell_id] = {
            "n": n,
            "win_rate": round(wins / n, 4) if n else 0.0,
            "ev_r_after_cost": round(sum(float(o["final_r"]) for o in rows) / n, 6) if n else 0.0,
            "ev_r_double_cost": round(sum(float(o["final_r_double_cost"]) for o in rows) / n, 6) if n else 0.0,
            "ev_r_gross": round(sum(float(o["exit_r_gross"]) for o in rows) / n, 6) if n else 0.0,
            "max_drawdown_r": round(max_dd, 6),
            "total_r": round(sum(float(o["final_r"]) for o in rows), 4),
            "exit_reasons": dict(Counter(o["barrier"] for o in rows)),
            "per_symbol": {
                sym: {"n": len(v),
                      "win_rate": round(sum(1 for x in v if float(x["final_r"]) > 0) / len(v), 4) if v else 0.0,
                      "ev_r": round(sum(float(x["final_r"]) for x in v) / len(v), 6) if v else 0.0,
                      "total_r": round(sum(float(x["final_r"]) for x in v), 4)}
                for sym, v in sorted(by_symbol.items())
            },
        }
    return cells
