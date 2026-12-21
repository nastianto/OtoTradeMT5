"""Audit ekskursi harga (MFE/MAE) untuk daya prediksi entry.

Definisi kohort dibekukan di sini SEBELUM hasil B/C dihitung:

- Kohort A ("setup penuh"): kandidat dari
  ``walkforward.evaluate_candidates`` -- tahap 1-5 lolos termasuk
  skor >= 60 dan geometri SL, dengan blocking overlap bawaannya.
- Kohort B ("trigger saja"): bar M1 berpola yang lolos tahap 1,
  tahap 4, dan geometri SL yang sama, TANPA filter tahap 2
  (arah H1), TANPA tahap 3 (konfirmasi M5), dan TANPA skor
  tahap 5. Arah = arah pola trigger. Blocking overlap sendiri.
- Kohort C ("arah bertentangan"): subset B yang arah polanya
  berlawanan dengan bias H1 (tahap 2 menghasilkan arah
  berlawanan) DAN konfirmasi M5 untuk arah H1 lolos tahap 3.
  Blocking overlap sendiri.

Ekskursi dihitung pada bar M1 mulai entry_idx (open bar itu
adalah entry) memakai jarak SL rencana yang sama persis dengan
harness walk-forward. Tidak ada parameter yang diubah; ini
analisis deskriptif, bukan pemilihan pemenang/config.
"""
from __future__ import annotations

import math
from collections import Counter
from datetime import datetime, timezone
from typing import Any

import numpy as np

from .scalping import evaluate_stage1, evaluate_stage2, evaluate_stage3, evaluate_stage4
from .utils import pip_size, session_name
from .walkforward import _candle

HORIZONS = (12, 30, 60)
INCONCLUSIVE_MIN_N = 50


def evaluate_trigger_cohorts(
    prepared: dict,
    *,
    symbol: str,
    max_spread_points: float,
    min_sl_pips: float,
    max_sl_pips: float,
    allowed_sessions: list[str],
    spread_points: float,
    point: float,
) -> tuple[list[dict], list[dict], dict]:
    """Sampel kohort B dan C dari frame terpreparasi yang sama.

    Mengembalikan (cohort_b, cohort_c, stats). Kriteria dan
    blocking per kohort independen; entry/geometri identik
    dengan harness walk-forward.
    """
    m5 = prepared["m5"]
    h1 = prepared["h1"]
    m1 = prepared["m1"]
    stats = {"pattern_bars": 0, "evaluated": 0, "warmup_skipped": 0}
    if len(m1.get("times", [])) == 0 or len(m5.get("times", [])) == 0 or len(h1.get("times", [])) == 0:
        return [], [], stats

    pip = pip_size(symbol)
    snapshot_spread_pips = (float(spread_points) * float(point) / pip) if (point and pip and spread_points) else (float(spread_points or 0) / 10.0)
    m1_times = m1["times"]
    h1_done_times = h1["times"] + 3600
    m5_done_times = m5["times"] + 300
    buy_pats: list[str] = m1["buy_pattern"]
    sell_pats: list[str] = m1["sell_pattern"]
    blocked_until = {"B": -1, "C": -1}
    cohort_b: list[dict] = []
    cohort_c: list[dict] = []

    for i in range(len(m1_times)):
        if buy_pats[i]:
            direction, pattern_name = "BUY", buy_pats[i]
        elif sell_pats[i]:
            direction, pattern_name = "SELL", sell_pats[i]
        else:
            continue
        stats["pattern_bars"] += 1
        entry_idx = i + 1
        if entry_idx >= len(m1_times):
            continue
        decision_epoch = int(m1_times[i]) + 60
        h1_idx = int(np.searchsorted(h1_done_times, decision_epoch, side="right") - 1)
        m5_idx = int(np.searchsorted(m5_done_times, decision_epoch, side="right") - 1)
        if h1_idx < 60 or m5_idx < 60 or i < 20:
            stats["warmup_skipped"] += 1
            continue
        stats["evaluated"] += 1

        decision_dt = datetime.fromtimestamp(decision_epoch, tz=timezone.utc)
        session = session_name(decision_dt)
        atr_ratio = None
        if m5["atr_sma20"][m5_idx] and float(m5["atr_sma20"][m5_idx]) > 0:
            atr_ratio = float(m5["atr"][m5_idx]) / float(m5["atr_sma20"][m5_idx])
        bar_spread_points = float(spread_points or 0.0)
        if "spread" in m5:
            _sv = float(m5["spread"][m5_idx])
            if _sv > 0:
                bar_spread_points = _sv
        spread_pips = (bar_spread_points * float(point) / pip) if (point and pip and bar_spread_points) else snapshot_spread_pips

        # Tahap 1 (ketat, tanpa provisional asian karena tanpa skor)
        ok1, _r1 = evaluate_stage1(
            {"connected": True, "paused": False, "kill_switch": False,
             "session": session, "spread_points": float(bar_spread_points),
             "max_spread_points": float(max_spread_points or 0.0),
             "news_blackout_active": False, "atr_ratio": atr_ratio,
             "now": decision_dt, "tick_age_seconds": None, "grade": ""},
            allowed_sessions=allowed_sessions,
        )
        if not ok1:
            continue

        atr_m5_price = float(m5["atr"][m5_idx])
        if atr_m5_price <= 0 or not math.isfinite(atr_m5_price):
            continue
        entry_price = float(m1["open"][entry_idx])
        structure_level = float(m5["low"][m5_idx - 1]) if direction == "BUY" else float(m5["high"][m5_idx - 1])

        # Tahap 4 (trigger) -- tanpa tahap 2/3 untuk kohort B
        m1_candles = [_candle(m1, j) for j in range(max(0, i - 5), i + 1)]
        m1_dict = {
            "price": float(m1["close"][i]), "close": float(m1["close"][i]),
            "ema9": float(m1["ema9"][i]), "vwap": float(m1["vwap"][i]),
            "volume_last": float(m1["tick_volume"][i]),
            "vol_sma20": float(m1["vol_sma20"][i]),
            "william_r": float(m1["william_r"][i]),
            "william_r_prev": float(m1["william_r"][i - 1]) if i >= 1 else float(m1["william_r"][i]),
            "patterns": [{"pattern": pattern_name, "direction": "bullish" if direction == "BUY" else "bearish"}],
            "last_candles": m1_candles,
        }
        ok4, _r4, _pat = evaluate_stage4(
            m1_dict, direction, entry_price=entry_price,
            structure_level=structure_level, atr_m5=atr_m5_price,
        )
        if not ok4:
            continue

        sl_pips = min(max(1.2 * atr_m5_price / pip, float(min_sl_pips)), float(max_sl_pips))
        if spread_pips > 0 and sl_pips < 2.2 * spread_pips:
            sl_pips = 2.2 * spread_pips
        if spread_pips > 0 and sl_pips > float(max_sl_pips):
            continue

        cand = {
            "symbol": symbol, "direction": direction, "pattern": pattern_name,
            "score": None, "grade": "", "components": {},
            "entry_idx": int(entry_idx), "entry_time": int(m1_times[entry_idx]),
            "decision_time": decision_epoch, "entry_price": entry_price,
            "sl_pips": float(sl_pips), "sl_dist_price": float(sl_pips * pip),
            "spread_pips": float(spread_pips), "atr_m5_price": float(atr_m5_price),
            "session": session,
        }

        # Kohort B: semua yang lolos di atas, blocking sendiri.
        if entry_idx >= blocked_until["B"]:
            cohort_b.append(dict(cand))
            blocked_until["B"] = entry_idx + 21

        # Kohort C: arah pola berlawanan H1, dan M5 mengonfirmasi H1.
        if entry_idx < blocked_until["C"]:
            continue
        h1_dict = {
            "price": float(h1["close"][h1_idx]), "close": float(h1["close"][h1_idx]),
            "ema20": float(h1["ema20"][h1_idx]), "ema50": float(h1["ema50"][h1_idx]),
            "rsi14": float(h1["rsi14"][h1_idx]),
        }
        bias_dir, _r2 = evaluate_stage2(h1_dict)
        if bias_dir is None or bias_dir == direction:
            continue
        m5_dict = {
            "price": float(m5["close"][m5_idx]), "close": float(m5["close"][m5_idx]),
            "ema20": float(m5["ema20"][m5_idx]), "rsi14": float(m5["rsi14"][m5_idx]),
            "atr": float(m5["atr"][m5_idx]),
            "last_candles": [_candle(m5, m5_idx - 1), _candle(m5, m5_idx)],
        }
        ok_opp, _r3 = evaluate_stage3(m5_dict, bias_dir)
        if not ok_opp:
            continue
        cohort_c.append(dict(cand))
        blocked_until["C"] = entry_idx + 21

    return cohort_b, cohort_c, stats


def excursion_for_candidate(prepared: dict, cand: dict) -> dict:
    """MFE/MAE/barrier pada horizon 12/30/60 bar M1 mulai entry_idx."""
    m1 = prepared["m1"]
    entry_idx = int(cand["entry_idx"])
    entry = float(cand["entry_price"])
    sl_dist = float(cand["sl_dist_price"])
    sign = 1.0 if cand["direction"] == "BUY" else -1.0
    atr_m5 = float(cand.get("atr_m5_price") or 0.0)
    cost_r = (float(cand["spread_pips"]) / float(cand["sl_pips"])) if float(cand.get("sl_pips") or 0) > 0 else 0.0
    highs = m1["high"]
    lows = m1["low"]
    closes = m1["close"]
    out: dict[str, Any] = {
        "symbol": cand["symbol"], "direction": cand["direction"],
        "grade": cand.get("grade", ""), "score": cand.get("score"),
        "pattern": cand.get("pattern", ""), "entry_time": int(cand["entry_time"]),
        "horizons": {},
    }
    for horizon in HORIZONS:
        end = entry_idx + int(horizon)
        if end > len(m1["times"]):
            out["horizons"][str(horizon)] = None
            continue
        hseg = np.asarray(highs[entry_idx:end], dtype=float)
        lseg = np.asarray(lows[entry_idx:end], dtype=float)
        if sign > 0:
            fav = (hseg - entry) / sl_dist
            adv = (entry - lseg) / sl_dist
        else:
            fav = (entry - lseg) / sl_dist
            adv = (hseg - entry) / sl_dist
        mfe_r = float(np.max(fav)) if len(fav) else 0.0
        mae_r = float(np.max(adv)) if len(adv) else 0.0
        t_mfe = int(np.argmax(fav)) + 1 if len(fav) else 0
        t_mae = int(np.argmax(adv)) + 1 if len(adv) else 0
        # Barrier 1R vs 1R: SL didahulukan bila keduanya kena di bar yang sama.
        barrier = "neither"
        barrier_minute = int(horizon)
        for k in range(int(horizon)):
            if adv[k] >= 1.0:
                barrier = "sl_first"
                barrier_minute = k + 1
                break
            if fav[k] >= 1.0:
                barrier = "tp_first"
                barrier_minute = k + 1
                break
        if barrier == "tp_first":
            exit_r = 1.0
        elif barrier == "sl_first":
            exit_r = -1.0
        else:
            exit_r = float(sign * (float(closes[end - 1]) - entry) / sl_dist)
        out["horizons"][str(horizon)] = {
            "mfe_r": round(mfe_r, 6),
            "mae_r": round(mae_r, 6),
            "mfe_atr": round((mfe_r * sl_dist / atr_m5) if atr_m5 > 0 else 0.0, 6),
            "mae_atr": round((mae_r * sl_dist / atr_m5) if atr_m5 > 0 else 0.0, 6),
            "time_to_mfe_min": t_mfe,
            "time_to_mae_min": t_mae,
            "barrier": barrier,
            "barrier_minute": barrier_minute,
            "barrier_exit_r_gross": round(float(exit_r), 6),
            "barrier_final_r": round(float(exit_r) - float(cost_r), 6),
        }
    return out


def _median(values: list[float]) -> float:
    return round(float(np.median(np.array(values, dtype=float))), 6) if values else 0.0


def _mean(values: list[float]) -> float:
    return round(float(np.mean(np.array(values, dtype=float))), 6) if values else 0.0


def summarize_cohort(samples: list[dict]) -> dict:
    """Agregat deskriptif per kohort dari output excursion_for_candidate."""
    result: dict[str, Any] = {"n_samples": len(samples), "horizons": {}}
    for horizon in HORIZONS:
        key = str(horizon)
        rows = [s["horizons"].get(key) for s in samples]
        rows = [r for r in rows if r is not None]
        n = len(rows)
        tp_first = sum(1 for r in rows if r["barrier"] == "tp_first")
        sl_first = sum(1 for r in rows if r["barrier"] == "sl_first")
        result["horizons"][key] = {
            "n": n,
            "p_tp_first": round(tp_first / n, 4) if n else 0.0,
            "p_sl_first": round(sl_first / n, 4) if n else 0.0,
            "p_neither": round((n - tp_first - sl_first) / n, 4) if n else 0.0,
            "mean_mfe_r": _mean([r["mfe_r"] for r in rows]),
            "mean_mae_r": _mean([r["mae_r"] for r in rows]),
            "median_mfe_r": _median([r["mfe_r"] for r in rows]),
            "median_mae_r": _median([r["mae_r"] for r in rows]),
            "median_mfe_atr": _median([r["mfe_atr"] for r in rows]),
            "median_mae_atr": _median([r["mae_atr"] for r in rows]),
            "median_time_to_mfe_min": _median([float(r["time_to_mfe_min"]) for r in rows]),
            "median_time_to_mae_min": _median([float(r["time_to_mae_min"]) for r in rows]),
            "mean_barrier_final_r": _mean([r["barrier_final_r"] for r in rows]),
            "ev_barrier_r_after_cost": _mean([r["barrier_final_r"] for r in rows]),
            "ev_barrier_r_gross": _mean([r["barrier_exit_r_gross"] for r in rows]),
        }
    result["n_60"] = result["horizons"]["60"]["n"]
    return result


def cohort_inconclusive(summaries: dict[str, dict]) -> bool:
    """True bila ada kohort ber-n60 < 50 (definisi tugas)."""
    return any(int((s or {}).get("n_60", 0) or 0) < INCONCLUSIVE_MIN_N for s in (summaries or {}).values())
