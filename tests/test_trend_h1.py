"""Tes riset tren H1: bias, outcome grid RR/trailing, ringkasan sel."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.trend_h1 import h1_bias, summarize_cells, trend_outcomes_for_candidate  # noqa: E402


def _arrays(first_highs, second_highs, first_lows, second_lows):
    return (np.array(first_highs + second_highs, dtype=float),
            np.array(first_lows + second_lows, dtype=float))


def test_h1_bias_structure_and_adx_branches():
    highs, lows = _arrays([10] * 10, [11] * 10, [8] * 10, [8.5] * 10)  # HH+HL
    assert h1_bias(105, 102, 100, 10, highs, lows) == "BUY"
    # Tanpa struktur (range sama) tetapi ADX>20 -> tetap BUY bila EMA selaras
    flat_h, flat_l = _arrays([10] * 10, [10] * 10, [9] * 10, [9] * 10)
    assert h1_bias(105, 102, 100, 25, flat_h, flat_l) == "BUY"
    # ADX tanpa keselarasan EMA tidak menentukan arah
    assert h1_bias(99, 102, 100, 25, flat_h, flat_l) is None
    # SELL: LH+LL
    sh, sl_ = _arrays([11] * 10, [10] * 10, [8.5] * 10, [8] * 10)
    assert h1_bias(95, 98, 100, 10, sh, sl_) == "SELL"


def _prep(rows):
    arr = np.array(rows, dtype=float)
    return {"m1": {
        "times": np.arange(len(rows), dtype="int64") * 60,
        "open": arr[:, 0], "high": arr[:, 1], "low": arr[:, 2], "close": arr[:, 3],
    }}


def _cand(**over):
    base = {"symbol": "EURUSD", "direction": "BUY", "entry_idx": 0, "entry_time": 0,
            "entry_price": 100.0, "sl_pips": 10.0, "sl_dist_price": 1.0,
            "spread_pips": 1.0, "atr_h1_price": 1.0, "atr_m5_price": 1.0}
    base.update(over)
    return base


def _cell(outcomes, cell):
    return next(o for o in outcomes if o["cell"] == cell)


def test_trend_grid_rr_and_trailing():
    # Naik ke +1.6R lalu turun menembus trailing (SL dist 1, ATR_H1 0.5 -> trail 1R)
    rows = ([(100.0, 101.6, 100.0, 101.5)] +
            [(101.5, 101.6, 100.4, 100.6)] +
            [(100.6, 100.7, 100.5, 100.6)] * 478)
    outs = trend_outcomes_for_candidate(_prep(rows), _cand(atr_h1_price=0.5))
    rr15 = _cell(outs, "RR1.5_TS2h")
    assert rr15["barrier"] == "tp" and rr15["exit_r_gross"] == pytest.approx(1.5)
    trail = _cell(outs, "TRAIL_ATR2_TS8h")
    # Setelah close 101.5 trailing SL = 1.5-1.0=0.5R -> bar berikut low 100.4 menembus 100.5
    assert trail["barrier"] == "trailing_exit"
    assert trail["exit_r_gross"] == pytest.approx(0.5)
    # biaya = 1/10 = 0.1R
    assert trail["final_r"] == pytest.approx(0.4)


def test_trend_time_exit_and_summary():
    rows = [(100.0, 100.2, 99.9, 100.1)] * 480
    outs = trend_outcomes_for_candidate(_prep(rows), _cand())
    c = _cell(outs, "RR2_TS2h")
    assert c["barrier"] == "neither" and c["barrier_minute"] == 120
    cells = summarize_cells(outs)
    assert cells["RR2_TS2h"]["n"] == 1
    assert cells["RR2_TS2h"]["win_rate"] == pytest.approx(0.0)  # gross +0.1 - biaya 0.1 = 0 -> bukan win
    assert cells["TRAIL_ATR2_TS8h"]["n"] == 1
