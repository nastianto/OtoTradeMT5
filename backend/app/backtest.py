"""Replikasi backtest hipotetis untuk formula scalping 6 tahap.

Dua mode:
- ``simulate_hypothetical_trades``: 400 trade hipotetis dari random
  walk NOL-DRIFT (tidak ada keunggulan pasar yang diasumsikan).
  Trade diasumsikan sudah lolos tahap 1-5; outcome mengikuti
  manajemen posisi spec (BE 0.5R+buffer, partial 50% di 0.7R,
  trailing setelah 1R, time stop 12/20 menit) dan biaya spread
  0.10R. Karena drift nol, EV yang diharapkan adalah negatif
  sebesar biaya -- mode ini menguji kode manajemen dan menjadi
  baseline jujur, BUKAN bukti keunggulan strategi.
- ``replay_close_csv``: replay sederhana pada CSV OHLC bila ada
  di folder data/ (entry tiap 20 bar,_SL 1.2x ATR14 terakhir).
  Saat ini folder data/ tidak berisi CSV, sehingga mode ini
  tidak dipakai untuk laporan; fungsi tetap dites.

Jangan menyetel seed/biaya sampai hasil bagus: seed default
tetap 20261206 dan biaya tetap 0.10R.
"""
from __future__ import annotations

import csv
import math
import random
from collections import Counter
from pathlib import Path
from typing import Iterable

from .scalping import position_management_decision, size_position

DEFAULT_SEED = 20261206
DEFAULT_COST_R = 0.10
FINAL_TP_R = 1.4
BE_BUFFER_R = 0.0625  # 0.5 pip buffer pada SL 8 pip


def outcome_from_progress_path(
    progresses: Iterable[float],
    *,
    trail_distance_r: float = 0.4,
    cost_r: float = DEFAULT_COST_R,
) -> dict:
    """Terapkan manajemen posisi spec pada satu urutan progress_R per menit."""
    sl_r = -1.0
    be_done = False
    partial_done = False
    realized_r = 0.0
    remaining = 1.0
    exit_r = None
    reason = "hard_time_stop"
    exit_minute = 0
    for minute, progress in enumerate(progresses, start=1):
        exit_minute = minute
        if progress <= sl_r:
            exit_r = sl_r
            reason = "sl_or_be_exit"
            break
        if progress >= FINAL_TP_R:
            exit_r = FINAL_TP_R
            reason = "tp_final"
            break
        dec = position_management_decision(
            progress_r=float(progress),
            age_minutes=float(minute),
            current_sl_r=sl_r,
            breakeven_done=be_done,
            partial_done=partial_done,
            be_buffer_r=BE_BUFFER_R,
            trail_distance_r=float(trail_distance_r),
            time_stop_minutes=12,
            hard_time_stop_minutes=20,
        )
        actions = dec.get("actions") or []
        if "breakeven" in actions:
            be_done = True
            sl_r = max(sl_r, BE_BUFFER_R)
        if dec.get("take_partial"):
            realized_r += 0.5 * float(progress)
            remaining = 0.5
            partial_done = True
        if "trailing" in actions:
            sl_r = max(sl_r, float(dec.get("new_sl_r", sl_r)))
        if dec.get("close_reason") in ("time_stop", "hard_time_stop"):
            exit_r = float(progress)
            reason = str(dec["close_reason"])
            break
    if exit_r is None:
        # Path habis tanpa exit eksplisit: tutup di progress terakhir.
        progresses_list = list(progresses)
        exit_r = float(progresses_list[-1]) if progresses_list else 0.0
        reason = "hard_time_stop"
    gross_r = realized_r + remaining * float(exit_r)
    return {
        "final_r": round(gross_r - float(cost_r), 6),
        "gross_r": round(gross_r, 6),
        "exit_reason": reason,
        "exit_minute": int(exit_minute),
        "partial_done": bool(partial_done),
        "breakeven_done": bool(be_done),
    }


def _summarize(outcomes: list[dict], *, seed: int, cost_r: float, sizing_rejections: Counter, sizing_total: int) -> dict:
    rs = [float(o["final_r"]) for o in outcomes]
    gross = [float(o["gross_r"]) for o in outcomes]
    n = len(rs)
    wins = sum(1 for r in rs if r > 0)
    cum = 0.0
    peak = 0.0
    max_dd_r = 0.0
    peak_at = 0
    trough_at = 0
    for i, r in enumerate(rs, start=1):
        cum += r
        if cum > peak:
            peak = cum
            peak_at = i
        dd = peak - cum
        if dd > max_dd_r:
            max_dd_r = dd
            trough_at = i
    avg_r = (sum(rs) / n) if n else 0.0
    return {
        "n_trades": n,
        "seed": int(seed),
        "cost_r": float(cost_r),
        "win_rate": round(wins / n, 4) if n else 0.0,
        "wins": wins,
        "losses": n - wins,
        "avg_r_after_cost": round(avg_r, 6),
        "ev_r_after_cost": round(avg_r, 6),
        "avg_r_gross_before_cost": round((sum(gross) / n) if n else 0.0, 6),
        "total_r_after_cost": round(sum(rs), 4),
        "max_drawdown_r": round(max_dd_r, 4),
        # 1R pada grade B = 0.75% equity; DD% pendekatan fraksi tetap.
        "max_drawdown_pct_at_grade_b_risk": round(max_dd_r * 0.75, 4),
        "max_drawdown_peak_trade": peak_at,
        "max_drawdown_trough_trade": trough_at,
        "exit_reasons": dict(Counter(o["exit_reason"] for o in outcomes)),
        "partial_done_count": sum(1 for o in outcomes if o["partial_done"]),
        "breakeven_done_count": sum(1 for o in outcomes if o["breakeven_done"]),
        "sizing_rejections_at_tested_equity": dict(sizing_rejections),
        "sizing_checked": int(sizing_total),
    }


def simulate_hypothetical_trades(
    n_trades: int = 400,
    *,
    seed: int = DEFAULT_SEED,
    cost_r: float = DEFAULT_COST_R,
    step_std_r: float = 0.15,
    equity: float = 11.26,
    pip_value_per_lot: float = 10.0,
    sizing_scenarios: list[dict] | None = None,
) -> dict:
    """Simulasi hipotetis nol-drift. Deterministik untuk seed yang sama.

    Sizing dihitung untuk skenario akun yang dinyatakan eksplisit:
    standar USD (equity 11.26, pip value 10 USD/lot/pip) dan cent
    USC (equity 1126 USC ≈ 11.26 USD nyata, pip value 10 USC/lot/pip
    dari tick value 1 USC). Pada live, pip value tidak diasumsikan:
    diukur dari trade_tick_value/trade_tick_size broker.
    """
    rng = random.Random(int(seed))
    outcomes: list[dict] = []
    setups: list[tuple[str, float]] = []
    for _ in range(int(n_trades)):
        grade = "A" if rng.random() < 0.40 else "B"
        sl_pips = rng.uniform(5.0, 9.0)
        setups.append((grade, sl_pips))
        trail_distance_r = 1.1 * rng.uniform(0.25, 0.45)
        # Path 20 menit langkah Gaussian nol-drift dalam satuan R.
        progresses: list[float] = []
        p = 0.0
        for _m in range(20):
            p += rng.gauss(0.0, float(step_std_r))
            progresses.append(p)
        outcomes.append(outcome_from_progress_path(progresses, trail_distance_r=trail_distance_r, cost_r=cost_r))

    scenarios = sizing_scenarios or [
        {"name": "standard_usd", "account_kind": "standard", "currency": "USD",
         "equity": float(equity), "pip_value_per_lot": float(pip_value_per_lot)},
        {"name": "cent_usc", "account_kind": "cent", "currency": "USC",
         "equity": 1126.0, "pip_value_per_lot": 10.0},
    ]
    scenario_results: list[dict] = []
    legacy_rejections: Counter = Counter()
    for si, sc in enumerate(scenarios):
        rej: Counter = Counter()
        accepted = 0
        for grade, sl_pips in setups:
            sizing = size_position(
                equity=float(sc["equity"]),
                sl_pips=float(sl_pips),
                pip_value_per_lot=float(sc["pip_value_per_lot"]),
                volume_min=0.01,
                volume_step=0.01,
                grade=grade,
            )
            if sizing.accepted:
                accepted += 1
            else:
                rej[sizing.reason or "rejected"] += 1
        scenario_results.append({
            "name": sc.get("name", f"scenario_{si}"),
            "account_kind": sc.get("account_kind", ""),
            "currency": sc.get("currency", ""),
            "equity": float(sc["equity"]),
            "pip_value_per_lot": float(sc["pip_value_per_lot"]),
            "checked": int(n_trades),
            "accepted": int(accepted),
            "rejected_total": int(sum(rej.values())),
            "rejections": dict(rej),
        })
        if si == 0:
            legacy_rejections = rej
    sizing_rejections = legacy_rejections
    result = _summarize(outcomes, seed=seed, cost_r=cost_r, sizing_rejections=sizing_rejections, sizing_total=int(n_trades))
    result["sizing_scenarios"] = scenario_results
    result["pip_value_assumption"] = (
        "Skenario hipotetis menyatakan pip_value_per_lot eksplisit per skenario "
        "(standar 10 USD/lot/pip; cent 10 USC/lot/pip). Live sizing mengukur "
        "dari trade_tick_value/trade_tick_size broker dan fail-closed bila kosong."
    )
    result["mode"] = "hypothetical_zero_drift_random_walk"
    result["drift_r_per_minute"] = 0.0
    result["step_std_r"] = float(step_std_r)
    result["tested_equity_usd"] = float(equity)
    result["assumptions"] = (
        "Setup hipotetis diasumsikan sudah lolos tahap 1-5; path harga "
        "random walk nol-drift (tidak ada edge yang diasumsikan); "
        "manajemen BE/partial/trailing/time-stop sesuai spec; "
        "biaya spread 0.10R per trade; sizing dibandingkan pada "
        "skenario standar USD 11.26 vs cent USC 1126."
    )
    return result


def replay_close_csv(path: str | Path, *, max_trades: int = 400, cost_r: float = DEFAULT_COST_R) -> dict:
    """Replay sederhana pada CSV berisi kolom close (dan idealnya high/low).

    Entry tiap 20 bar tanpa tumpang tindih. Arah dari slope 60 bar
    terakhir. SL = 1.2 x ATR14 terakhir (atau 1.2 x stdev close bila
    high/low tidak ada). Dipakai hanya bila CSV tersedia di data/.
    """
    rows: list[dict] = []
    with Path(path).open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            try:
                rows.append({k.lower(): float(v) for k, v in row.items() if v not in (None, "")})
            except (TypeError, ValueError):
                continue
    closes = [float(r.get("close", 0.0)) for r in rows if float(r.get("close", 0.0) or 0.0) > 0]
    if len(closes) < 100:
        return {"mode": "csv_replay", "n_trades": 0, "error": "data_close_tidak_cukup", "source": str(path)}
    outcomes: list[dict] = []
    idx = 60
    while idx + 20 < len(closes) and len(outcomes) < int(max_trades):
        entry = closes[idx]
        direction = 1 if entry >= closes[idx - 60] else -1
        window = closes[idx - 20 : idx]
        diffs = [abs(window[i] - window[i - 1]) for i in range(1, len(window))]
        atr_like = (sum(diffs) / len(diffs)) if diffs else 0.0
        sl_dist = 1.2 * atr_like
        if sl_dist <= 0 or not math.isfinite(sl_dist):
            idx += 20
            continue
        progresses = [direction * (closes[idx + j] - entry) / sl_dist for j in range(1, 21)]
        trail_distance_r = 0.4
        outcomes.append(outcome_from_progress_path(progresses, trail_distance_r=trail_distance_r, cost_r=cost_r))
        idx += 20
    result = _summarize(outcomes, seed=DEFAULT_SEED, cost_r=cost_r, sizing_rejections=Counter(), sizing_total=0)
    result["mode"] = "csv_replay"
    result["source"] = str(path)
    return result


def find_data_csvs(data_dir: str | Path) -> list[Path]:
    base = Path(data_dir)
    if not base.exists():
        return []
    return sorted(base.glob("*.csv"))
