"""Tes harness walk-forward: pola kausal dan simulasi manajemen."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.mt5_client import MT5Client  # noqa: E402
from app.walkforward import (  # noqa: E402
    VARIANTS,
    m1_pattern_arrays,
    prepare_symbol_frames,
    simulate_variant_outcome,
    threshold_counts,
    trades_per_symbol_month,
)


def _prep(rows):
    # rows: list of (open, high, low, close)
    arr = np.array(rows, dtype=float)
    return {"m1": {
        "times": np.arange(len(rows), dtype="int64") * 60,
        "open": arr[:, 0], "high": arr[:, 1], "low": arr[:, 2], "close": arr[:, 3],
    }}


def _cand(entry_price=100.0):
    return {"symbol": "EURUSD", "direction": "BUY", "grade": "A", "score": 80,
            "pattern": "morning_star", "session": "london", "entry_idx": 0,
            "entry_time": 0, "entry_price": entry_price, "sl_pips": 8.0,
            "sl_dist_price": 1.0, "spread_pips": 0.0, "atr_m5_price": 1.0}


def test_morning_star_pattern_causal():
    df = pd.DataFrame({
        # bearish besar, doji kecil, bullish melewati midpoint bar-2
        "open": [101.0, 100.2, 100.1], "high": [101.1, 100.3, 100.9],
        "low": [100.1, 100.0, 100.0], "close": [100.2, 100.15, 100.8],
        "tick_volume": [100, 100, 100],
    })
    buy, sell = m1_pattern_arrays(df)
    assert buy[2] == "morning_star"
    assert sell[2] == ""


def test_simulate_be_exit_after_buffer():
    prep = _prep([
        (100.0, 100.6, 99.9, 100.6),   # close +0.6R -> BE aktif di close
        (100.6, 100.7, 100.0, 100.4),  # low menembus SL BE 100.0625
    ])
    out = simulate_variant_outcome(prep, _cand(), VARIANTS["A_baseline"])
    assert out["exit_reason"] == "be_exit"
    assert out["breakeven_done"] is True
    assert out["final_r"] == pytest.approx(0.0625)


def test_simulate_tp_final_with_partial():
    prep = _prep([(100.0, 101.5, 99.9, 101.4)])  # high melewati TP1 0.7R dan TP2 1.4R
    out = simulate_variant_outcome(prep, _cand(), VARIANTS["A_baseline"])
    assert out["exit_reason"] == "tp_final"
    # partial 50% @0.7R + sisa 50% @1.4R = 1.05R gross; biaya 0
    assert out["gross_r"] == pytest.approx(1.05)
    assert out["final_r"] == pytest.approx(1.05)


def test_threshold_counts_and_per_symbol_month():
    scores = [{"score": 54}, {"score": 58}, {"score": 63}, {"score": 72}, {"score": 90}]
    counts = threshold_counts(scores)
    assert counts == {"55": 4, "60": 3, "65": 2, "70": 2}

    from datetime import datetime, timezone

    def _ts(y, m, d):
        return int(datetime(y, m, d, 12, 0, tzinfo=timezone.utc).timestamp())

    outcomes = [
        {"symbol": "EURUSD", "entry_time": _ts(2026, 10, 15)},
        {"symbol": "EURUSD", "entry_time": _ts(2026, 10, 20)},
        {"symbol": "XAUUSD", "entry_time": _ts(2026, 11, 3)},
    ]
    grouped = trades_per_symbol_month(outcomes)
    assert grouped["EURUSD"]["2026-10"] == 2
    assert grouped["XAUUSD"]["2026-11"] == 1


def test_rates_supports_start_pos_for_staged_pulls():
    import inspect

    sig = inspect.signature(MT5Client.rates)
    assert "start_pos" in sig.parameters
    assert sig.parameters["start_pos"].default == 0


def test_prepare_preserves_historical_spread_column():
    idx = pd.date_range("2026-01-01", periods=80, freq="5min", tz="UTC")
    base = pd.DataFrame({
        "open": 1.1, "high": 1.1005, "low": 1.0995, "close": 1.1,
        "tick_volume": 100, "spread": 7,
    }, index=idx)
    m1_idx = pd.date_range("2026-01-01", periods=80, freq="1min", tz="UTC")
    m1 = pd.DataFrame({
        "open": 1.1, "high": 1.1005, "low": 1.0995, "close": 1.1,
        "tick_volume": 100, "spread": 9,
    }, index=m1_idx)
    prep = prepare_symbol_frames(base, m1)
    assert "spread" in prep["m5"]
    assert prep["m5"]["spread"][0] == pytest.approx(7.0)
    assert prep["m1"]["spread"][0] == pytest.approx(9.0)


def test_simulate_time_stop():
    rows = [(100.0, 100.2, 99.95, 100.1)] * 20
    out = simulate_variant_outcome(_prep(rows), _cand(), VARIANTS["A_baseline"])
    assert out["exit_reason"] == "time_stop"
    assert out["minutes_held"] == 12
    assert out["final_r"] == pytest.approx(0.1)


def test_no_lookahead_entry_next_bar_convention():
    # Outcome hanya memakai bar mulai entry_idx; mengubah
    # bar SEBELUM entry tidak mengubah hasil sama sekali.
    rows = [(99.0, 99.1, 98.9, 99.0), (100.0, 100.6, 100.0, 100.6), (100.6, 100.7, 100.0, 100.4)]
    cand = _cand(); cand["entry_idx"] = 1; cand["entry_time"] = 60
    out1 = simulate_variant_outcome(_prep(rows), cand, VARIANTS["A_baseline"])
    rows2 = [(50.0, 200.0, 1.0, 150.0)] + rows[1:]  # bar sebelum entry diubah total
    out2 = simulate_variant_outcome(_prep(rows2), cand, VARIANTS["A_baseline"])
    assert out1["final_r"] == out2["final_r"]
    assert out1["exit_reason"] == out2["exit_reason"]
