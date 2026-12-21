"""Grid keluar deskriptif pada kohort beku audit ekskursi (read-only).

Memakai cache 50000 bar yang sama dan definisi kohort yang sama
persis dengan scripts/entry_audit.py. Grid target/time-stop
dibekukan di app.exit_grid. Tidak ada order_send, tidak ada
pemilihan pemenang, tidak ada perubahan config.
"""
from __future__ import annotations

import json
import pickle
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import pandas as pd  # noqa: E402

from app.config import get_symbols_config, target_symbols  # noqa: E402
from app.entry_audit import evaluate_trigger_cohorts  # noqa: E402
from app.exit_grid import (  # noqa: E402
    SL_R,
    TARGETS_R,
    TIME_STOPS_MIN,
    any_positive_cell,
    grid_outcomes_for_candidate,
    summarize_grid_cells,
)
from app.mt5_client import MT5Client  # noqa: E402
from app.walkforward import evaluate_candidates, prepare_symbol_frames  # noqa: E402

CACHE_DIR = ROOT / "data" / "walkforward_cache"
BARS = 50000
COHORTS = ("A_full_setup", "B_trigger_only", "C_counter_h1_m5")


def _pull_staged(client, symbol: str, tf: str, bars: int):
    first = client.rates(symbol, tf, int(bars))
    n0 = 0 if first is None else len(first)
    if n0 >= bars * 0.98:
        return first.tail(bars) if n0 > bars else first
    frames = [first] if n0 else []
    offset = n0
    while offset < bars:
        part = client.rates(symbol, tf, 25000, start_pos=offset)
        if part is None or len(part) == 0:
            break
        frames.append(part)
        offset += len(part)
        if len(part) < 25000:
            break
    if not frames:
        return first
    merged = pd.concat(frames).sort_index()
    merged = merged[~merged.index.duplicated(keep="first")].sort_index()
    return merged.tail(bars)


def _load_frame(client, symbol: str, tf: str):
    cache = CACHE_DIR / f"{symbol}_{tf}_{BARS}.pkl"
    if cache.exists():
        with cache.open("rb") as fh:
            return pickle.load(fh)
    df = _pull_staged(client, symbol, tf, BARS)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with cache.open("wb") as fh:
        pickle.dump(df, fh, protocol=4)
    return df


def main() -> int:
    cfg = get_symbols_config()
    symbols = target_symbols()
    client = MT5Client()
    if not client.connect(retries=2):
        print("ERROR: MT5 connect gagal", file=sys.stderr)
        return 1
    outcomes: dict[str, list[dict]] = {name: [] for name in COHORTS}
    cohort_counts: dict[str, int] = {name: 0 for name in COHORTS}
    try:
        for symbol in symbols:
            scfg = cfg.symbols[symbol]
            spec = client.symbol_spec(symbol)
            if spec is None:
                continue
            m5 = _load_frame(client, symbol, "M5")
            m1 = _load_frame(client, symbol, "M1")
            if m5 is None or m1 is None or len(m5) < 200 or len(m1) < 200:
                continue
            prepared = prepare_symbol_frames(m5, m1)
            a_cands, _near, _scores, _rej, _stats = evaluate_candidates(
                prepared, symbol=symbol,
                max_spread_points=float(scfg.max_spread_points),
                min_sl_pips=float(scfg.min_sl_pips or 5),
                max_sl_pips=float(scfg.max_sl_pips or 9),
                min_rr=float(scfg.min_rr),
                allowed_sessions=list(scfg.sessions),
                spread_points=float(spec.spread or 0), point=float(spec.point or 0.0),
            )
            b_cands, c_cands, _tri = evaluate_trigger_cohorts(
                prepared, symbol=symbol,
                max_spread_points=float(scfg.max_spread_points),
                min_sl_pips=float(scfg.min_sl_pips or 5),
                max_sl_pips=float(scfg.max_sl_pips or 9),
                allowed_sessions=list(scfg.sessions),
                spread_points=float(spec.spread or 0), point=float(spec.point or 0.0),
            )
            for name, cands in (("A_full_setup", a_cands), ("B_trigger_only", b_cands), ("C_counter_h1_m5", c_cands)):
                cohort_counts[name] += len(cands)
                for cand in cands:
                    outcomes[name].extend(grid_outcomes_for_candidate(prepared, cand))
            print(f"{symbol}: A={len(a_cands)} B={len(b_cands)} C={len(c_cands)}", flush=True)
    finally:
        client.shutdown()

    cells_by_cohort = {name: summarize_grid_cells(outcomes[name]) for name in COHORTS}
    all_negative = not any_positive_cell(cells_by_cohort)
    md = _render(cohort_counts, cells_by_cohort, all_negative)
    out = ROOT / "docs" / "EXIT_GRID.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(json.dumps({"cohort_counts": cohort_counts, "cells": cells_by_cohort,
                      "all_grid_negative": all_negative}, indent=2, sort_keys=True, default=str))
    print(f"Report written: {out}")
    return 0


def _matrix(cells: dict, field: str) -> list[str]:
    lines = ["| Target \\ Horizon | " + " | ".join(f"{h}m" for h in TIME_STOPS_MIN) + " |",
             "|" + "---|" * (len(TIME_STOPS_MIN) + 1)]
    for t in TARGETS_R:
        vals = []
        for h in TIME_STOPS_MIN:
            cell = cells.get(f"{float(t):g}R@{int(h)}m", {})
            vals.append(str(cell.get(field, 0)))
        lines.append(f"| {float(t):g}R | " + " | ".join(vals) + " |")
    return lines


def _render(cohort_counts, cells_by_cohort, all_negative) -> str:
    run_at = datetime.now(timezone.utc).isoformat()
    lines: list[str] = []
    lines.append("# Grid Keluar (Exit Grid) — Deskriptif, Bukan Pemilihan Pemenang")
    lines.append("")
    lines.append(f"Run: {run_at} | Cache data nyata 50000 bar (M5/M1), kohort sama persis dengan `docs/ENTRY_AUDIT.md`.")
    lines.append("")
    lines.append("> **PERINGATAN MULTIPLE-TESTING:** grid ini menguji 16 sel target×horizon pada 3 kohort "
                 "(sel-selnya tidak independen). Sel positif mana pun — bila ada — hanya **hipotesis untuk uji "
                 "forward**, bukan bukti edge. Laporan ini **tidak memilih pemenang** dan **tidak mengubah config live**.")
    lines.append("")
    if all_negative:
        lines.append("> **SELURUH GRID NEGATIF setelah biaya pada ketiga kohort.** Pernyataan tegasnya: "
                     "**trigger ini tidak layak dilanjutkan apa adanya.**")
        lines.append("")
    lines.append("## Definisi beku (tidak diubah setelah melihat hasil)")
    lines.append("")
    lines.append("- Kohort A: setup penuh config sekarang (gate 1–5, skor ≥60).")
    lines.append("- Kohort B (sampel utama): trigger M1 saja tanpa filter arah H1/M5 dan tanpa skor (tahap 1+4+geometri).")
    lines.append("- Kohort C: trigger berlawanan arah H1 dengan M5 searah H1 (pembanding kecil).")
    lines.append(f"- Sampel kohort: A={cohort_counts.get('A_full_setup', 0)}, B={cohort_counts.get('B_trigger_only', 0)}, "
                 f"C={cohort_counts.get('C_counter_h1_m5', 0)}.")
    lines.append(f"- Grid: target {', '.join(f'{t:g}R' for t in TARGETS_R)} dengan SL tetap {SL_R:g}R, "
                 f"dikali time stop {', '.join(f'{h}m' for h in TIME_STOPS_MIN)}; keluar pada close horizon bila "
                 "barrier belum kena. SL didahulukan bila SL dan TP sama-sama kena dalam satu bar M1 yang sama.")
    lines.append("- Seri simetris 1R lawan 1R pada tiap horizon adalah sel target 1.0R itu sendiri "
                 "(SL 1R, TP 1R, keluar pada horizon bila belum kena) — ditampilkan sebagai baris referensi eksplisit di bawah.")
    lines.append("- Biaya normal per sampel = spread_pips/sl_pips; uji ketahanan memakai biaya dua kali lipat.")
    lines.append("")
    for name in COHORTS:
        cells = cells_by_cohort.get(name, {})
        lines.append(f"## {name} (n kohort={cohort_counts.get(name, 0)})")
        lines.append("")
        lines.append("EV setelah biaya (R per trade):")
        lines.append("")
        lines.extend(_matrix(cells, "ev_r_after_cost"))
        lines.append("")
        lines.append("Peluang TP kena lebih dulu:")
        lines.append("")
        lines.extend(_matrix(cells, "p_tp_first"))
        lines.append("")
        lines.append("EV pada biaya dua kali lipat (uji ketahanan):")
        lines.append("")
        lines.extend(_matrix(cells, "ev_r_double_cost"))
        lines.append("")
        lines.append("Jumlah trade per sel (n berkurang pada horizon panjang di dekat akhir data):")
        lines.append("")
        lines.extend(_matrix(cells, "n"))
        lines.append("")
    lines.append("## Seri simetris 1R lawan 1R (referensi = sel target 1.0R)")
    lines.append("")
    lines.append("| Kohort | Horizon | n | P(TP dulu) | EV setelah biaya | EV biaya 2× |")
    lines.append("|---|---|---|---|---|---|")
    for name in COHORTS:
        cells = cells_by_cohort.get(name, {})
        for h in TIME_STOPS_MIN:
            cell = cells.get(f"1R@{int(h)}m", {})
            lines.append(f"| {name} | {h}m | {cell.get('n', 0)} | {cell.get('p_tp_first', 0)} | "
                         f"{cell.get('ev_r_after_cost', 0)} | {cell.get('ev_r_double_cost', 0)} |")
    lines.append("")
    lines.append("## Kesimpulan")
    lines.append("")
    if all_negative:
        lines.append("Seluruh sel grid (semua target, semua horizon, ketiga kohort) memiliki EV negatif setelah biaya. "
                     "**Trigger ini tidak layak dilanjutkan apa adanya.** Ini pernyataan deskriptif atas grid yang "
                     "dibekukan; tidak ada config yang diubah dan bot tetap paused/paper.")
    else:
        lines.append("Ada sel positif secara deskriptif, tetapi dengan 16 sel × 3 kohort yang diuji dan sampel yang "
                     "tumpang tindih, sel positif mana pun hanya hipotesis untuk uji forward — bukan bukti dan bukan "
                     "dasar memilih pemenang atau mengubah config. Bot tetap paused/paper.")
    lines.append("")
    lines.append("## Caveat")
    lines.append("")
    lines.append("- Sel-sel grid dan ketiga kohort saling tumpang tindih; hitungan 'sel positif' tidak boleh dibaca sebagai bukti statistik.")
    lines.append("- Kohort B adalah sampel utama sesuai definisi beku audit sebelumnya; A referensi dan C pembanding kecil.")
    lines.append("- Urutan intrabar SL/TP dalam satu bar M1 tidak diketahui: dipakai SL-dulu yang konservatif.")
    lines.append("- Biaya dua kali lipat adalah stres mekanis (2× spread/sl_pips), bukan taksiran biaya nyata.")
    lines.append("- Satu jendela data yang sama dengan audit ekskursi; regime lain bisa berbeda.")
    lines.append("")
    lines.append("## JSON mentah")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps({"cohort_counts": cohort_counts, "cells": cells_by_cohort,
                             "all_grid_negative": all_negative}, indent=2, sort_keys=True, default=str))
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
