"""Tes ORB: breakout pertama lolos stop, outcome TP/SL/time, ringkasan sel."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.orb import _first_passing_breakout, orb_outcomes_for_candidate, summarize_orb_cells  # noqa: E402


def _ep(y, m, d, hh, mm=0):
    return int(datetime(y, m, d, hh, mm, tzinfo=timezone.utc).timestamp())


def _prepared_breakout():
    base = _ep(2026, 10, 15, 7, 0)
    # Bar M5 setelah OR 15m (07:15): pertama menyentuh buffer (close 100.6 > 100+0.2)
    m5_times = np.array([base + 900, base + 1200], dtype="int64")
    m1_times = np.array([base + 1200, base + 1260, base + 1320], dtype="int64")
    return {
        "m5": {"times": m5_times, "close": np.array([100.6, 100.7]),
               "atr": np.array([1.0, 1.0]), "spread": np.array([5.0, 5.0])},
        "m1": {"times": m1_times, "open": np.array([100.65, 100.8, 101.0]),
               "high": np.array([101.0, 101.2, 101.2]), "low": np.array([100.5, 100.7, 100.9]),
               "close": np.array([100.8, 101.0, 101.1])},
    }, base


def test_first_breakout_buy_within_stop_bounds():
    prepared, base = _prepared_breakout()
    setup, reason = _first_passing_breakout(
        prepared, symbol="EURUSD", session="london", day_start_epoch=base,
        or_high=100.0, or_low=99.0, or_end_epoch=base + 900,
        session_end_epoch=base + 9 * 3600, atr_h1=5.0, point=0.00001,
    )
    assert reason == ""
    assert setup is not None and setup["direction"] == "BUY"
    # stop = OR_low - 0.2*ATR_M5 = 99 - 0.2 = 98.8 ; entry 100.65 ; dist 1.85 (dalam 0.5..2.0 x ATR_M5=1)
    assert setup["stop_price"] == pytest.approx(98.8)
    assert setup["sl_dist_price"] == pytest.approx(1.85)


def test_first_breakout_rejected_when_stop_too_far():
    base = _ep(2026, 10, 15, 7, 0)
    prepared = {
        "m5": {"times": np.array([base + 900], dtype="int64"), "close": np.array([110.0]),
               "atr": np.array([1.0]), "spread": np.array([5.0])},
        "m1": {"times": np.array([base + 1200], dtype="int64"), "open": np.array([110.0]),
               "high": np.array([110.1]), "low": np.array([109.9]), "close": np.array([110.0])},
    }
    setup, reason = _first_passing_breakout(
        prepared, symbol="EURUSD", session="london", day_start_epoch=base,
        or_high=100.0, or_low=99.0, or_end_epoch=base + 900,
        session_end_epoch=base + 9 * 3600, atr_h1=5.0, point=0.00001,
    )
    assert setup is None and reason == "no_breakout_passing_stop"


def _prep_rows(rows):
    arr = np.array(rows, dtype=float)
    t0 = _ep(2026, 10, 15, 7, 15)
    return {"m1": {"times": t0 + np.arange(len(rows), dtype="int64") * 60,
                   "open": arr[:, 0], "high": arr[:, 1], "low": arr[:, 2], "close": arr[:, 3]}}


def _cand(**over):
    base = {"symbol": "EURUSD", "direction": "BUY", "session": "london", "width_min": 15,
            "entry_idx": 0, "entry_time": _ep(2026, 10, 15, 7, 15), "entry_price": 100.65,
            "stop_price": 99.65, "sl_dist_price": 1.0, "sl_pips": 10000.0,
            "spread_pips": 5.0, "session_end_epoch": _ep(2026, 10, 15, 16, 0)}
    base.update(over)
    return base


def test_orb_outcome_tp_and_time_exit():
    rows = [(100.65, 101.7, 100.5, 101.6)] + [(101.6, 101.7, 101.5, 101.6)] * 599
    outs = orb_outcomes_for_candidate(_prep_rows(rows), _cand())
    by_cell = {o["cell"]: o for o in outs}
    # RR1: TP +1R = 101.65 tersentuh bar pertama; biaya 5/10000 ~ 0
    assert by_cell["ORB15_RR1_SESS"]["barrier"] == "tp"
    # RR3: TP 103.65 tidak kena -> keluar di akhir sesi (data hanya 301 bar, sesi penuh tersedia)
    assert by_cell["ORB15_RR3_SESS"]["barrier"] == "time_exit"


def test_summarize_orb_cells_counts():
    outs = [
        {"cell": "ORB15_RR1_SESS", "final_r": 0.9, "final_r_double_cost": 0.8, "exit_r_gross": 1.0,
         "barrier": "tp", "symbol": "EURUSD", "entry_time": 0},
        {"cell": "ORB15_RR1_SESS", "final_r": -1.1, "final_r_double_cost": -1.2, "exit_r_gross": -1.0,
         "barrier": "sl", "symbol": "EURUSD", "entry_time": 60},
    ]
    cells = summarize_orb_cells(outs)
    c = cells["ORB15_RR1_SESS"]
    assert c["n"] == 2 and c["win_rate"] == pytest.approx(0.5)
    assert c["ev_r_after_cost"] == pytest.approx(-0.1)
    assert c["max_drawdown_r"] == pytest.approx(1.1)
