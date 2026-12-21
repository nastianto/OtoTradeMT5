"""Harness replay walk-forward pada data harga nyata MT5.

PREREGISTRATION (dibekukan sebelum run penuh pertama; lihat juga
docs/BACKTEST_REAL_DATA.md):
- Varian A (baseline terpasang): TP1 0.7R/50%, TP2 1.4R, BE 0.5R,
  trailing setelah 1.0R (1.1x ATR M5), time stop 12 menit,
  hard stop 20 menit, skor minimal 60 (grade A/B).
- Varian B: TP1 0.5R/50%, TP2 1.1R, time stop 15 menit;
  BE/trailing/hard stop sama dengan A. Skor minimal 60.
- Varian C: hanya grade A (skor >= 75); parameter A selain itu.
Tidak ada parameter yang diubah setelah melihat hasil.
Perbaikan bug harness diperbolehkan, perubahan parameter tidak.

Metodologi kausal (tanpa look-ahead):
- Kadence evaluasi = bar M1 tertutup yang memiliki pola trigger
  (morning/evening star atau engulfing, definisi sama dengan
  indicators.candle_patterns).
- Pada saat itu hanya memakai bar tertutup: H1 terakhir selesai,
  M5 terakhir selesai, M1 sampai bar trigger. Indikator adalah
  trailing (EMA/RSI/ATR/Williams dari modul indicators).
- Gerbang 1-5 memakai fungsi scalping yang sama dengan live
  (evaluate_stage1..4 + quality_score); memory dinetralkan
  (sampel 0 -> komponen netral 5) agar tidak ada kebocoran
  sampel masa depan.
- Entry pada OPEN bar M1 berikutnya. Satu posisi per simbol:
  sinyal berikutnya dilewati sampai jendela hard-stop 20 bar
  lewat (sinyal sama dipakai semua varian).
- Manajemen: SL/TP intrabar (SL dicek dulu secara konservatif),
  partial di TP1 intrabar, BE/trailing keputusan pada CLOSE bar,
  time/hard stop pada close bar. Biaya = spread_pips/sl_pips.
- Spread: kolom spread per bar dari copy_rates yang sama (nilai
  broker per bar M5 terakhir selesai), dengan snapshot
  symbol_info sebagai fallback bila kolom itu kosong. Koreksi
  kualitas data: snapshot symbol_info yang ditarik pada hari
  Minggu (pasar tutup) terbukti membeku lebar tidak
  representatif (mis. GBPJPY 204 poin vs median historis 14),
  sehingga snapshot hanya ditabelkan sebagai referensi.
"""
from __future__ import annotations

import math
from collections import Counter
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from .indicators import atr as atr_fn
from .indicators import ema, rsi, sma, williams_r
from .scalping import (
    evaluate_stage1,
    evaluate_stage2,
    evaluate_stage3,
    evaluate_stage4,
    position_management_decision,
    quality_score,
)
from .utils import pip_size, session_name

VARIANTS: dict[str, dict[str, Any]] = {
    "A_baseline": {
        "tp1_r": 0.7, "tp2_r": 1.4, "time_stop_minutes": 12,
        "hard_time_stop_minutes": 20, "min_score": 60,
        "description": "Baseline terpasang: TP1 0.7R/50%, TP2 1.4R, time stop 12m.",
    },
    "B_tp05_11_ts15": {
        "tp1_r": 0.5, "tp2_r": 1.1, "time_stop_minutes": 15,
        "hard_time_stop_minutes": 20, "min_score": 60,
        "description": "TP1 0.5R/50%, TP2 1.1R, time stop 15m (hard 20m); sisanya baseline.",
    },
    "C_gradeA_only": {
        "tp1_r": 0.7, "tp2_r": 1.4, "time_stop_minutes": 12,
        "hard_time_stop_minutes": 20, "min_score": 75,
        "description": "Hanya grade A (skor >=75); parameter baseline A selain itu.",
    },
}

BASELINE_RR = 1.4


def _epoch_seconds(index) -> np.ndarray:
    idx = pd.DatetimeIndex(index)
    if idx.tz is not None:
        idx = idx.tz_convert("UTC").tz_localize(None)
    return idx.astype("datetime64[s]").astype("int64").to_numpy(dtype="int64")


def add_causal_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Tambahkan indikator TRAILING memakai fungsi modul indicators."""
    out = df.copy()
    close = out["close"].astype(float)
    out["ema9"] = ema(close, 9)
    out["ema20"] = ema(close, 20)
    out["ema50"] = ema(close, 50)
    out["rsi14"] = rsi(close, 14)
    atr_s = atr_fn(out, 14)
    out["atr"] = atr_s
    out["atr_sma20"] = sma(atr_s, 20)
    out["vol_sma20"] = sma(out["tick_volume"].astype(float), 20)
    out["william_r"] = williams_r(out, 14)
    vol = out["tick_volume"].astype(float)
    typical = (out["high"].astype(float) + out["low"].astype(float) + close) / 3.0
    out["vwap"] = (typical * vol).cumsum() / vol.cumsum().replace(0, np.nan)
    out["vwap"] = out["vwap"].fillna(typical)
    return out


def build_h1_from_m5(m5: pd.DataFrame) -> pd.DataFrame:
    """Bar H1 diturunkan dari bar M5 tertutup (tidak menarik TF lain)."""
    agg = {
        "open": "first", "high": "max", "low": "min", "close": "last",
        "tick_volume": "sum",
    }
    h1 = m5.resample("1h").agg(agg).dropna(subset=["open", "close"])
    return h1


def m1_pattern_arrays(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Pola kausal per bar M1; definisi mengikuti indicators.candle_patterns."""
    o = df["open"].to_numpy(dtype=float)
    h = df["high"].to_numpy(dtype=float)
    lo = df["low"].to_numpy(dtype=float)
    c = df["close"].to_numpy(dtype=float)
    n = len(df)
    buy = [""] * n
    sell = [""] * n
    for i in range(2, n):
        # Engulfing bar i terhadap i-1
        if c[i - 1] < o[i - 1] and c[i] > o[i] and o[i] <= c[i - 1] and c[i] > o[i - 1]:
            buy[i] = "bullish_engulfing"
        elif c[i - 1] > o[i - 1] and c[i] < o[i] and o[i] >= c[i - 1] and c[i] < o[i - 1]:
            sell[i] = "bearish_engulfing"
        # Morning/evening star bar i-2, i-1, i
        p2o, p2c = o[i - 2], c[i - 2]
        p1o, p1c = o[i - 1], c[i - 1]
        rng2 = max(h[i - 2] - lo[i - 2], 1e-12)
        rng1 = max(h[i - 1] - lo[i - 1], 1e-12)
        if (
            p2c < p2o and abs(p2c - p2o) > rng2 * 0.5
            and abs(p1c - p1o) < rng1 * 0.4
            and c[i] > o[i] and c[i] > (p2o + p2c) / 2.0
        ):
            buy[i] = "morning_star"
        elif (
            p2c > p2o and abs(p2c - p2o) > rng2 * 0.5
            and abs(p1c - p1o) < rng1 * 0.4
            and c[i] < o[i] and c[i] < (p2o + p2c) / 2.0
        ):
            sell[i] = "evening_star"
    return buy, sell


def _frame_arrays(df: pd.DataFrame) -> dict[str, np.ndarray]:
    out = {"times": _epoch_seconds(df.index)}
    for col in ("open", "high", "low", "close", "ema9", "ema20", "ema50",
                "rsi14", "atr", "atr_sma20", "vol_sma20", "william_r", "vwap", "tick_volume", "spread", "adx"):
        if col in df.columns:
            out[col] = df[col].to_numpy(dtype=float)
    return out


def prepare_symbol_frames(m5: pd.DataFrame, m1: pd.DataFrame) -> dict[str, Any]:
    """Siapkan array kausal M5/H1(turunan)/M1 untuk satu simbol."""
    m5i = add_causal_indicators(m5.sort_index())
    h1_raw = build_h1_from_m5(m5.sort_index())
    h1i = add_causal_indicators(h1_raw) if len(h1_raw) else h1_raw
    m1i = add_causal_indicators(m1.sort_index())
    buy_pat, sell_pat = m1_pattern_arrays(m1i)
    m1a = _frame_arrays(m1i)
    m1a["buy_pattern"] = buy_pat
    m1a["sell_pattern"] = sell_pat
    return {
        "m5": _frame_arrays(m5i),
        "h1": _frame_arrays(h1i) if len(h1i) else {"times": np.array([], dtype="int64")},
        "m1": m1a,
    }


def _candle(df_arrays: dict, idx: int) -> dict:
    return {
        "open": float(df_arrays["open"][idx]), "high": float(df_arrays["high"][idx]),
        "low": float(df_arrays["low"][idx]), "close": float(df_arrays["close"][idx]),
    }


def evaluate_candidates(
    prepared: dict,
    *,
    symbol: str,
    max_spread_points: float,
    min_sl_pips: float,
    max_sl_pips: float,
    min_rr: float,
    allowed_sessions: list[str],
    spread_points: float,
    point: float,
) -> tuple[list[dict], list[dict], list[dict], Counter, dict]:
    """Evaluasi gate 1-5 pada setiap bar M1 tertutup berpola.

    Mengembalikan (candidates, near_misses, stage5_scores,
    rejections Counter, stats). ``near_misses`` adalah setup yang
    lolos tahap 1-4+geometri tetapi gagal hanya di skor tahap 5
    (<60) -- untuk statistik eksplorasi, bukan untuk mengubah
    ambang. ``stage5_scores`` mencatat skor semua setup yang
    mencapai tahap 5.
    """
    m5 = prepared["m5"]
    h1 = prepared["h1"]
    m1 = prepared["m1"]
    rejections: Counter = Counter()
    stats = {"pattern_bars": 0, "evaluated": 0, "warmup_skipped": 0, "overlap_skipped": 0}
    candidates: list[dict] = []
    near_misses: list[dict] = []
    stage5_scores: list[dict] = []
    if len(m1.get("times", [])) == 0 or len(m5.get("times", [])) == 0 or len(h1.get("times", [])) == 0:
        return candidates, near_misses, stage5_scores, rejections, stats

    pip = pip_size(symbol)
    snapshot_spread_pips = (float(spread_points) * float(point) / pip) if (point and pip and spread_points) else (float(spread_points or 0) / 10.0)
    baseline_rr = max(float(min_rr or 1.4), BASELINE_RR)

    m1_times = m1["times"]
    h1_done_times = h1["times"] + 3600
    m5_done_times = m5["times"] + 300
    blocked_until_entry = -1

    buy_pats: list[str] = m1["buy_pattern"]
    sell_pats: list[str] = m1["sell_pattern"]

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
        if entry_idx < blocked_until_entry:
            stats["overlap_skipped"] += 1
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

        # Spread historis per bar (kolom spread copy_rates pada bar
        # M5 terakhir selesai); fallback snapshot symbol_info.
        bar_spread_points = float(spread_points or 0.0)
        if "spread" in m5:
            _sv = float(m5["spread"][m5_idx])
            if _sv > 0:
                bar_spread_points = _sv
                stats["spread_historical_evaluated"] = stats.get("spread_historical_evaluated", 0) + 1
        spread_pips = (bar_spread_points * float(point) / pip) if (point and pip and bar_spread_points) else snapshot_spread_pips

        # --- Tahap 1 ---
        env = {
            "connected": True, "paused": False, "kill_switch": False,
            "session": session, "spread_points": float(bar_spread_points),
            "max_spread_points": float(max_spread_points or 0.0),
            "news_blackout_active": False,
            "atr_ratio": atr_ratio, "now": decision_dt,
            "tick_age_seconds": None, "grade": "",
        }
        ok1, reason1 = evaluate_stage1(env, allowed_sessions=allowed_sessions)
        asian_provisional = False
        if not ok1:
            if reason1 == "outside_session" and session == "asian":
                asian_provisional = True
            else:
                rejections[f"stage1_{reason1}"] += 1
                continue

        # --- Tahap 2 ---
        h1_dict = {
            "price": float(h1["close"][h1_idx]), "close": float(h1["close"][h1_idx]),
            "ema20": float(h1["ema20"][h1_idx]), "ema50": float(h1["ema50"][h1_idx]),
            "rsi14": float(h1["rsi14"][h1_idx]),
        }
        bias_dir, reason2 = evaluate_stage2(h1_dict)
        if bias_dir is None:
            rejections[f"stage2_{reason2}"] += 1
            continue
        if bias_dir != direction:
            rejections["stage2_pattern_direction_conflict"] += 1
            continue

        # --- Tahap 3 ---
        m5_candles = [_candle(m5, m5_idx - 1), _candle(m5, m5_idx)]
        m5_dict = {
            "price": float(m5["close"][m5_idx]), "close": float(m5["close"][m5_idx]),
            "ema20": float(m5["ema20"][m5_idx]), "rsi14": float(m5["rsi14"][m5_idx]),
            "atr": float(m5["atr"][m5_idx]),
            "last_candles": m5_candles,
        }
        ok3, reason3 = evaluate_stage3(m5_dict, direction)
        if not ok3:
            rejections[f"stage3_{reason3}"] += 1
            continue

        # Geometri awal (dipakai tahap 4/5): SL 1.2x ATR M5, clamp.
        atr_m5_price = float(m5["atr"][m5_idx])
        if atr_m5_price <= 0 or not math.isfinite(atr_m5_price):
            rejections["geometry_atr_unavailable"] += 1
            continue
        entry_price = float(m1["open"][entry_idx])
        structure_level = float(m5["low"][m5_idx - 1]) if direction == "BUY" else float(m5["high"][m5_idx - 1])

        # --- Tahap 4 ---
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
        ok4, reason4, _pat = evaluate_stage4(
            m1_dict, direction, entry_price=entry_price,
            structure_level=structure_level, atr_m5=atr_m5_price,
        )
        if not ok4:
            rejections[f"stage4_{reason4}"] += 1
            continue

        # Geometri SL terhadap spread (aturan Hunter): >=2.2x spread.
        sl_pips = min(max(1.2 * atr_m5_price / pip, float(min_sl_pips)), float(max_sl_pips))
        if spread_pips > 0 and sl_pips < 2.2 * spread_pips:
            sl_pips = 2.2 * spread_pips
        if spread_pips > 0 and sl_pips > float(max_sl_pips):
            rejections["geometry_sl_spread_exceeds_max"] += 1
            continue

        # --- Tahap 5 ---
        h1_ext = dict(h1_dict)
        h1_ext["ema_separation_pips"] = abs(h1_dict["ema20"] - h1_dict["ema50"]) / pip if pip else 0.0
        q = quality_score(
            direction=direction, h1=h1_ext, m5=m5_dict, m1=m1_dict,
            env={"session": session, "session_ok": bool(asian_provisional) or session in allowed_sessions,
                 "entry_price": entry_price, "structure_level": structure_level,
                 "atr_m5": atr_m5_price, "atr_ratio": atr_ratio,
                 "news_blackout_active": False},
            spread_pips=float(spread_pips), sl_pips=float(sl_pips),
            tp_pips=float(baseline_rr * sl_pips),
            atr_h1_pips=(float(h1["atr"][h1_idx]) / pip if pip and h1["atr"][h1_idx] else 0.0),
            memory={},
        )
        score = float(q["score"])
        grade = str(q["grade"])
        stage5_scores.append({
            "symbol": symbol, "direction": direction, "pattern": pattern_name,
            "score": score, "grade": grade, "entry_time": int(m1_times[entry_idx]),
        })
        cand = {
            "symbol": symbol, "direction": direction, "pattern": pattern_name,
            "score": score, "grade": grade, "components": q.get("components") or {},
            "entry_idx": int(entry_idx), "entry_time": int(m1_times[entry_idx]),
            "decision_time": decision_epoch,
            "entry_price": entry_price,
            "sl_pips": float(sl_pips), "sl_dist_price": float(sl_pips * pip),
            "spread_pips": float(spread_pips),
            "atr_m5_price": float(atr_m5_price),
            "session": session,
        }
        if asian_provisional and grade != "A":
            rejections["stage1_asian_requires_grade_a"] += 1
            continue
        if score < 60 or grade == "C":
            rejections["stage5_score_below_60"] += 1
            near_misses.append(cand)
            continue

        candidates.append(cand)
        blocked_until_entry = entry_idx + 21

    return candidates, near_misses, stage5_scores, rejections, stats


def simulate_variant_outcome(prepared: dict, cand: dict, variant: dict) -> dict:
    """Simulasi satu trade pada bar M1 mulai entry_idx (open bar itu)."""
    m1 = prepared["m1"]
    entry_idx = int(cand["entry_idx"])
    entry = float(cand["entry_price"])
    sl_dist = float(cand["sl_dist_price"])
    sign = 1.0 if cand["direction"] == "BUY" else -1.0
    tp1_r = float(variant["tp1_r"])
    tp2_r = float(variant["tp2_r"])
    hard = int(variant["hard_time_stop_minutes"])
    time_stop = float(variant["time_stop_minutes"])
    trail_distance_r = 1.1 * (float(cand["atr_m5_price"]) / sl_dist) if sl_dist > 0 else 0.4
    be_buffer_r = (0.5 / float(cand["sl_pips"])) if float(cand["sl_pips"] or 0) > 0 else 0.0625
    cost_r = (float(cand["spread_pips"]) / float(cand["sl_pips"])) if float(cand["sl_pips"] or 0) > 0 else 0.10

    def price_at_r(r: float) -> float:
        return entry + sign * float(r) * sl_dist

    sl_r = -1.0
    be_done = False
    partial_done = False
    realized_r = 0.0
    remaining = 1.0
    exit_r: float | None = None
    reason = "hard_time_stop"
    exit_idx = entry_idx
    ages = 0

    last_idx = min(len(m1["times"]), entry_idx + hard)
    for j in range(entry_idx, last_idx):
        ages = j - entry_idx + 1
        exit_idx = j
        o = float(m1["open"][j]); hh = float(m1["high"][j]); ll = float(m1["low"][j]); cc = float(m1["close"][j])
        sl_price = price_at_r(sl_r)
        # 1) SL intrabar dulu (konservatif)
        if sign > 0 and ll <= sl_price:
            fill = min(o, sl_price)
            exit_r = sign * (fill - entry) / sl_dist
            reason = "sl" if sl_r <= -0.999 else ("be_exit" if sl_r <= be_buffer_r + 1e-9 else "trailing_exit")
            break
        if sign < 0 and hh >= sl_price:
            fill = max(o, sl_price)
            exit_r = sign * (fill - entry) / sl_dist
            reason = "sl" if sl_r <= -0.999 else ("be_exit" if sl_r <= be_buffer_r + 1e-9 else "trailing_exit")
            break
        # 2) Partial TP1 intrabar
        if not partial_done:
            tp1_price = price_at_r(tp1_r)
            hit = (hh >= tp1_price) if sign > 0 else (ll <= tp1_price)
            if hit:
                fill = max(tp1_price, o) if sign > 0 else min(tp1_price, o)
                fill_r = sign * (fill - entry) / sl_dist
                realized_r += 0.5 * fill_r
                remaining = 0.5
                partial_done = True
        # 3) TP final intrabar
        tp2_price = price_at_r(tp2_r)
        if (sign > 0 and hh >= tp2_price) or (sign < 0 and ll <= tp2_price):
            fill = max(tp2_price, o) if sign > 0 else min(tp2_price, o)
            exit_r = sign * (fill - entry) / sl_dist
            reason = "tp_final"
            break
        # 4) Keputusan pada close bar: BE / partial(close) / trailing / time stop
        progress_close = sign * (cc - entry) / sl_dist
        dec = position_management_decision(
            progress_r=progress_close, age_minutes=float(ages),
            current_sl_r=sl_r, breakeven_done=be_done, partial_done=partial_done,
            be_buffer_r=be_buffer_r, partial_at_r=tp1_r, trail_after_r=1.0,
            trail_distance_r=trail_distance_r,
            time_stop_minutes=time_stop, hard_time_stop_minutes=hard,
        )
        acts = dec.get("actions") or []
        if "breakeven" in acts:
            be_done = True
            sl_r = max(sl_r, be_buffer_r)
        if dec.get("take_partial") and not partial_done:
            realized_r += 0.5 * progress_close
            remaining = 0.5
            partial_done = True
        if "trailing" in acts:
            sl_r = max(sl_r, float(dec.get("new_sl_r", sl_r)))
        if dec.get("close_reason") in ("time_stop", "hard_time_stop"):
            exit_r = progress_close
            reason = str(dec["close_reason"])
            break
    if exit_r is None:
        last_close = float(m1["close"][exit_idx]) if len(m1["times"]) else entry
        exit_r = sign * (last_close - entry) / sl_dist
        reason = "hard_time_stop"
    gross_r = realized_r + remaining * float(exit_r)
    return {
        "symbol": cand["symbol"], "direction": cand["direction"], "grade": cand["grade"],
        "score": cand["score"], "pattern": cand["pattern"], "session": cand.get("session", ""),
        "entry_time": int(cand["entry_time"]),
        "exit_time": int(m1["times"][exit_idx]) if len(m1["times"]) else int(cand["entry_time"]),
        "entry_price": entry, "sl_pips": float(cand["sl_pips"]),
        "final_r": round(gross_r - float(cost_r), 6),
        "gross_r": round(gross_r, 6), "cost_r": round(float(cost_r), 6),
        "exit_reason": reason, "minutes_held": int(ages),
        "partial_done": bool(partial_done), "breakeven_done": bool(be_done),
    }


def _metrics(outcomes: list[dict]) -> dict:
    ordered = sorted(outcomes, key=lambda o: (o["entry_time"], o["symbol"]))
    rs = [float(o["final_r"]) for o in ordered]
    n = len(rs)
    wins = sum(1 for r in rs if r > 0)
    cum = peak = 0.0
    max_dd = 0.0
    for r in rs:
        cum += r
        peak = max(peak, cum)
        max_dd = max(max_dd, peak - cum)
    def by(key_name: str) -> dict:
        groups: dict[str, list[dict]] = {}
        for o in ordered:
            groups.setdefault(str(o.get(key_name, "")), []).append(o)
        return {
            k: {
                "n": len(v),
                "win_rate": round(sum(1 for x in v if float(x["final_r"]) > 0) / len(v), 4) if v else 0.0,
                "avg_r": round(sum(float(x["final_r"]) for x in v) / len(v), 6) if v else 0.0,
                "total_r": round(sum(float(x["final_r"]) for x in v), 4),
            }
            for k, v in sorted(groups.items())
        }
    avg_r = (sum(rs) / n) if n else 0.0
    return {
        "n_trades": n,
        "wins": wins, "losses": n - wins,
        "win_rate": round(wins / n, 4) if n else 0.0,
        "avg_r": round(avg_r, 6),
        "ev_r_after_cost": round(avg_r, 6),
        "avg_gross_r": round((sum(float(o["gross_r"]) for o in ordered) / n) if n else 0.0, 6),
        "total_r": round(sum(rs), 4),
        "max_drawdown_r": round(max_dd, 4),
        "exit_reasons": dict(Counter(o["exit_reason"] for o in ordered)),
        "partial_done_count": sum(1 for o in ordered if o["partial_done"]),
        "breakeven_done_count": sum(1 for o in ordered if o["breakeven_done"]),
        "per_symbol": by("symbol"),
        "per_grade": by("grade"),
    }


summarize_outcomes = _metrics


def threshold_counts(stage5_scores: list[dict], thresholds=(55, 60, 65, 70)) -> dict:
    """Frekuensi setup tahap-5 per ambang skor (eksplorasi saja)."""
    scores = [float(s.get("score") or 0) for s in (stage5_scores or [])]
    return {
        str(int(t)): int(sum(1 for s in scores if s >= float(t)))
        for t in thresholds
    }


def trades_per_symbol_month(outcomes: list[dict]) -> dict:
    """Hitungan trade per simbol per bulan dari outcomes (entry_time epoch UTC)."""
    out: dict[str, dict[str, int]] = {}
    for o in outcomes or []:
        month = datetime.fromtimestamp(int(o.get("entry_time") or 0), tz=timezone.utc).strftime("%Y-%m")
        sym = str(o.get("symbol") or "")
        out.setdefault(sym, {})
        out[sym][month] = out[sym].get(month, 0) + 1
    return out
