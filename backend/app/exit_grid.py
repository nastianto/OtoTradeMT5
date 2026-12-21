"""Grid keluar deskriptif di atas kohort audit ekskursi yang beku.

Definisi kohort TIDAK diubah dari entry_audit:
- A_full_setup: kandidat evaluate_candidates (gate 1-5, skor>=60)
- B_trigger_only: lolos tahap 1+4+geometri, tanpa arah/skor
- C_counter_h1_m5: subset B berlawanan H1 dengan M5 searah H1

Grid (dibekukan sebelum hasil dihitung):
- Target TP: 0.5R, 1.0R, 1.5R, 2.0R dengan SL tetap 1R.
- Time stop: 12, 30, 60, 120 menit (keluar pada close bar horizon
  bila barrier belum kena).
- Seri simetris 1R lawan 1R pada tiap horizon adalah sel target
  1.0R itu sendiri, dilaporkan sebagai baris referensi eksplisit.

Aturan bar yang sama dengan simulator sebelumnya: dalam satu bar
M1, SL didahulukan bila SL dan TP sama-sama tersentuh. Biaya
normal = spread_pips/sl_pips per sampel; kolom biaya dua kali
lipat memakai 2x biaya itu sebagai uji ketahanan.

PERINGATAN: grid ini hanya deskriptif. Banyak sel yang diuji
berarti sel positif mana pun hanya hipotesis untuk uji forward,
bukan bukti dan bukan dasar memilih pemenang/config.
"""
from __future__ import annotations

from typing import Any

import numpy as np

TARGETS_R = (0.5, 1.0, 1.5, 2.0)
TIME_STOPS_MIN = (12, 30, 60, 120)
SL_R = 1.0
MAX_HORIZON = 120


def forward_arrays(prepared: dict, cand: dict, max_horizon: int = MAX_HORIZON) -> dict:
    """Array fav/adv/close-progress (R) mulai entry bar, maks max_horizon bar."""
    m1 = prepared["m1"]
    entry_idx = int(cand["entry_idx"])
    entry = float(cand["entry_price"])
    sl_dist = float(cand["sl_dist_price"])
    sign = 1.0 if cand["direction"] == "BUY" else -1.0
    end = min(len(m1["times"]), entry_idx + int(max_horizon))
    if end <= entry_idx or sl_dist <= 0:
        empty = np.array([], dtype=float)
        return {"fav": empty, "adv": empty, "close_r": empty, "available": 0}
    highs = np.asarray(m1["high"][entry_idx:end], dtype=float)
    lows = np.asarray(m1["low"][entry_idx:end], dtype=float)
    closes = np.asarray(m1["close"][entry_idx:end], dtype=float)
    if sign > 0:
        fav = (highs - entry) / sl_dist
        adv = (entry - lows) / sl_dist
    else:
        fav = (entry - lows) / sl_dist
        adv = (highs - entry) / sl_dist
    close_r = sign * (closes - entry) / sl_dist
    return {"fav": fav, "adv": adv, "close_r": close_r, "available": int(end - entry_idx)}


def grid_outcome_from_arrays(arrays: dict, cand: dict, target_r: float, horizon_min: int) -> dict | None:
    """Satu sel grid. None bila data maju kurang dari horizon."""
    horizon = int(horizon_min)
    if arrays.get("available", 0) < horizon:
        return None
    fav = arrays["fav"]
    adv = arrays["adv"]
    cost_r = (float(cand["spread_pips"]) / float(cand["sl_pips"])) if float(cand.get("sl_pips") or 0) > 0 else 0.0
    barrier = "neither"
    barrier_minute = horizon
    exit_r = float(arrays["close_r"][horizon - 1])
    for k in range(horizon):
        if adv[k] >= SL_R:  # SL dulu bila keduanya kena dalam bar sama
            barrier = "sl_first"
            barrier_minute = k + 1
            exit_r = -SL_R
            break
        if fav[k] >= float(target_r):
            barrier = "tp_first"
            barrier_minute = k + 1
            exit_r = float(target_r)
            break
    return {
        "target_r": float(target_r),
        "horizon_min": horizon,
        "barrier": barrier,
        "barrier_minute": int(barrier_minute),
        "exit_r_gross": round(float(exit_r), 6),
        "cost_r": round(float(cost_r), 6),
        "final_r": round(float(exit_r) - float(cost_r), 6),
        "final_r_double_cost": round(float(exit_r) - 2.0 * float(cost_r), 6),
    }


def grid_outcomes_for_candidate(prepared: dict, cand: dict) -> list[dict]:
    """Semua sel grid untuk satu sampel (sel tanpa data dilewati)."""
    arrays = forward_arrays(prepared, cand)
    out: list[dict] = []
    for target in TARGETS_R:
        for horizon in TIME_STOPS_MIN:
            cell = grid_outcome_from_arrays(arrays, cand, float(target), int(horizon))
            if cell is not None:
                out.append({**cell, "symbol": cand["symbol"], "direction": cand["direction"],
                            "grade": cand.get("grade", ""), "entry_time": int(cand["entry_time"])})
    return out


def summarize_grid_cells(outcomes: list[dict]) -> dict:
    """Ringkasan per sel (target x horizon) dari outcome datar satu kohort."""
    cells: dict[str, dict] = {}
    for target in TARGETS_R:
        for horizon in TIME_STOPS_MIN:
            rows = [o for o in outcomes if float(o["target_r"]) == float(target) and int(o["horizon_min"]) == int(horizon)]
            n = len(rows)
            tp = sum(1 for o in rows if o["barrier"] == "tp_first")
            cells[f"{float(target):g}R@{int(horizon)}m"] = {
                "target_r": float(target), "horizon_min": int(horizon), "n": n,
                "p_tp_first": round(tp / n, 4) if n else 0.0,
                "ev_r_after_cost": round(sum(float(o["final_r"]) for o in rows) / n, 6) if n else 0.0,
                "ev_r_double_cost": round(sum(float(o["final_r_double_cost"]) for o in rows) / n, 6) if n else 0.0,
                "ev_r_gross": round(sum(float(o["exit_r_gross"]) for o in rows) / n, 6) if n else 0.0,
            }
    return cells


def any_positive_cell(cells_by_cohort: dict[str, dict]) -> bool:
    return any(
        float(cell.get("ev_r_after_cost", 0.0)) > 0
        for cells in (cells_by_cohort or {}).values()
        for cell in cells.values()
    )
