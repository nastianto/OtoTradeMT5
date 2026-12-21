"""Tes audit ekskursi: barrier race, SL-first same bar, horizon kurang data."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.entry_audit import cohort_inconclusive, excursion_for_candidate, summarize_cohort  # noqa: E402


def _prep(rows):
    arr = np.array(rows, dtype=float)
    return {"m1": {
        "times": np.arange(len(rows), dtype="int64") * 60,
        "open": arr[:, 0], "high": arr[:, 1], "low": arr[:, 2], "close": arr[:, 3],
    }}


def _cand(**over):
    base = {"symbol": "EURUSD", "direction": "BUY", "grade": "A", "score": 80,
            "pattern": "morning_star", "entry_idx": 0, "entry_time": 0,
            "entry_price": 100.0, "sl_pips": 10.0, "sl_dist_price": 1.0,
            "spread_pips": 1.0, "atr_m5_price": 2.0}
    base.update(over)
    return base


def test_excursion_tp_first_and_mfe_mae():
    rows = [(100.0, 100.5, 99.8, 100.4), (100.4, 101.2, 100.2, 101.1)] + [(101.1, 101.3, 100.9, 101.1)] * 58
    out = excursion_for_candidate(_prep(rows), _cand())
    h12 = out["horizons"]["12"]
    assert h12["barrier"] == "tp_first"
    assert h12["barrier_minute"] == 2
    assert h12["mfe_r"] == pytest.approx(1.3)
    assert h12["mae_r"] == pytest.approx(0.2)
    assert h12["mfe_atr"] == pytest.approx(0.65)  # 1.3R * SL1.0 / ATR2.0
    # biaya = spread/sl = 0.1R
    assert h12["barrier_final_r"] == pytest.approx(0.9)


def test_excursion_sl_first_when_both_same_bar():
    rows = [(100.0, 101.5, 98.5, 100.0)] + [(100.0, 100.2, 99.9, 100.0)] * 59
    out = excursion_for_candidate(_prep(rows), _cand())
    assert out["horizons"]["12"]["barrier"] == "sl_first"
    assert out["horizons"]["12"]["barrier_final_r"] == pytest.approx(-1.1)


def test_excursion_neither_exit_close_and_short_data():
    rows = [(100.0, 100.3, 99.8, 100.2)] * 20
    out = excursion_for_candidate(_prep(rows), _cand())
    h12 = out["horizons"]["12"]
    assert h12["barrier"] == "neither"
    assert h12["barrier_exit_r_gross"] == pytest.approx(0.2)
    assert out["horizons"]["60"] is None  # data masa depan tidak cukup


def test_summarize_and_inconclusive_flag():
    rows = [(100.0, 101.5, 100.0, 101.4)] + [(101.4, 101.6, 101.2, 101.4)] * 59
    samples = [excursion_for_candidate(_prep(rows), _cand()) for _ in range(3)]
    s = summarize_cohort(samples)
    assert s["n_60"] == 3
    assert s["horizons"]["12"]["p_tp_first"] == pytest.approx(1.0)
    assert cohort_inconclusive({"A": s}) is True  # n=3 < 50
    big = {"n_60": 60}
    assert cohort_inconclusive({"A": big, "B": {"n_60": 80}}) is False
