"""Tes grid keluar: target barrier, SL-first same bar, biaya ganda, ringkasan sel."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.exit_grid import any_positive_cell, grid_outcomes_for_candidate, summarize_grid_cells  # noqa: E402


def _prep(rows):
    arr = np.array(rows, dtype=float)
    return {"m1": {
        "times": np.arange(len(rows), dtype="int64") * 60,
        "open": arr[:, 0], "high": arr[:, 1], "low": arr[:, 2], "close": arr[:, 3],
    }}


def _cand(**over):
    base = {"symbol": "EURUSD", "direction": "BUY", "grade": "", "score": None,
            "pattern": "morning_star", "entry_idx": 0, "entry_time": 0,
            "entry_price": 100.0, "sl_pips": 10.0, "sl_dist_price": 1.0,
            "spread_pips": 2.0, "atr_m5_price": 2.0}
    base.update(over)
    return base


def _cell(outcomes, target, horizon):
    return next(o for o in outcomes if o["target_r"] == target and o["horizon_min"] == horizon)


def test_grid_target_half_r_hits_before_sl():
    rows = [(100.0, 100.6, 99.9, 100.5)] + [(100.5, 100.6, 100.4, 100.5)] * 119
    outs = grid_outcomes_for_candidate(_prep(rows), _cand())
    cell = _cell(outs, 0.5, 12)
    assert cell["barrier"] == "tp_first" and cell["barrier_minute"] == 1
    # biaya = 2/10 = 0.2R ; gross 0.5 -> final 0.3 ; biaya ganda -> 0.1
    assert cell["final_r"] == pytest.approx(0.3)
    assert cell["final_r_double_cost"] == pytest.approx(0.1)


def test_grid_sl_first_when_both_touch_same_bar():
    rows = [(100.0, 102.5, 98.0, 100.0)] + [(100.0, 100.1, 99.9, 100.0)] * 119
    outs = grid_outcomes_for_candidate(_prep(rows), _cand())
    cell = _cell(outs, 2.0, 12)
    assert cell["barrier"] == "sl_first"
    assert cell["final_r"] == pytest.approx(-1.2)


def test_grid_time_exit_and_insufficient_data():
    rows = [(100.0, 100.2, 99.9, 100.1)] * 20
    outs = grid_outcomes_for_candidate(_prep(rows), _cand())
    cell = _cell(outs, 1.0, 12)
    assert cell["barrier"] == "neither"
    assert cell["exit_r_gross"] == pytest.approx(0.1)
    # horizon 60/120 tidak tersedia dari 20 bar -> sel absen
    assert all(o["horizon_min"] <= 20 or o["horizon_min"] in (12,) for o in outs)
    assert not any(o["horizon_min"] == 60 for o in outs)


def test_summarize_grid_cells_and_positive_flag():
    outcomes = [
        {"target_r": 0.5, "horizon_min": 12, "barrier": "tp_first", "exit_r_gross": 0.5,
         "final_r": 0.4, "final_r_double_cost": 0.3},
        {"target_r": 0.5, "horizon_min": 12, "barrier": "sl_first", "exit_r_gross": -1.0,
         "final_r": -1.1, "final_r_double_cost": -1.2},
    ]
    cells = summarize_grid_cells(outcomes)
    c = cells["0.5R@12m"]
    assert c["n"] == 2 and c["p_tp_first"] == pytest.approx(0.5)
    assert c["ev_r_after_cost"] == pytest.approx(-0.35)
    assert c["ev_r_double_cost"] == pytest.approx(-0.45)
    assert any_positive_cell({"B": cells}) is False
    pos = {"B": {"1R@12m": {"ev_r_after_cost": 0.01}}}
    assert any_positive_cell(pos) is True
