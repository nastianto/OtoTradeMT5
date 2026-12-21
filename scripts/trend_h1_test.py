"""Riset terisolasi strategi tren H1 pada data nyata (read-only).

Tidak terhubung ke jalur trading live dan tidak mengubah
config live apa pun. Hipotesis/grid terpreregistrasi di
app.trend_h1. Hanya membaca rates/symbol_spec dari MT5.
"""
from __future__ import annotations

import json
import pickle
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import pandas as pd  # noqa: E402

from app.config import get_symbols_config, target_symbols  # noqa: E402
from app.mt5_client import MT5Client  # noqa: E402
from app.trend_h1 import (  # noqa: E402
    evaluate_trend_setups,
    prepare_trend_frames,
    summarize_cells,
    trend_outcomes_for_candidate,
)

CACHE_DIR = ROOT / "data" / "walkforward_cache"
TF_BARS = {"H1": 20000, "M5": 50000, "M1": 50000}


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


def _load_frame(client, symbol: str, tf: str, bars: int):
    cache = CACHE_DIR / f"{symbol}_{tf}_{int(bars)}.pkl"
    if cache.exists():
        with cache.open("rb") as fh:
            return pickle.load(fh), "cache"
    df = _pull_staged(client, symbol, tf, int(bars))
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with cache.open("wb") as fh:
        pickle.dump(df, fh, protocol=4)
    return df, "pulled"


def main() -> int:
    cfg = get_symbols_config()
    symbols = target_symbols()
    client = MT5Client()
    if not client.connect(retries=2):
        print("ERROR: MT5 connect gagal", file=sys.stderr)
        return 1
    coverage: list[dict] = []
    rejections: Counter = Counter()
    funnel: Counter = Counter()
    outcomes: list[dict] = []
    total_setups = 0
    try:
        for symbol in symbols:
            spec = client.symbol_spec(symbol)
            if spec is None:
                continue
            frames = {}
            for tf, bars in TF_BARS.items():
                df, src = _load_frame(client, symbol, tf, bars)
                frames[tf] = df
                coverage.append({
                    "symbol": symbol, "tf": tf, "requested": int(bars),
                    "actual": 0 if df is None else int(len(df)),
                    "first": "-" if df is None or len(df) == 0 else df.index[0].isoformat(),
                    "last": "-" if df is None or len(df) == 0 else df.index[-1].isoformat(),
                    "source": src,
                })
            if any(frames[tf] is None or len(frames[tf]) < 200 for tf in TF_BARS):
                continue
            prepared = prepare_trend_frames(frames["H1"], frames["M5"], frames["M1"])
            setups, rej, stats = evaluate_trend_setups(
                prepared, symbol=symbol, point=float(spec.point or 0.0))
            total_setups += len(setups)
            rejections.update(rej)
            for k, v in stats.items():
                funnel[k] += int(v)
            for cand in setups:
                outcomes.extend(trend_outcomes_for_candidate(prepared, cand))
            print(f"{symbol}: setups={len(setups)} rejections={dict(rej)} stats={stats}", flush=True)
    finally:
        client.shutdown()

    cells = summarize_cells(outcomes)
    inconclusive = total_setups < 100
    md = _render(symbols, coverage, rejections, funnel, total_setups, cells, inconclusive)
    out = ROOT / "docs" / "TREND_H1_TEST.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(json.dumps({"total_setups": total_setups, "inconclusive_lt100": inconclusive,
                      "cells": cells, "rejections": dict(rejections)}, indent=2, sort_keys=True, default=str))
    print(f"Report written: {out}")
    return 0


def _render(symbols, coverage, rejections, funnel, total_setups, cells, inconclusive) -> str:
    run_at = datetime.now(timezone.utc).isoformat()
    lines: list[str] = []
    lines.append("# Uji Riset Terisolasi: Strategi Tren H1 (Pullback EMA)")
    lines.append("")
    lines.append(f"Run: {run_at} | Data: H1 {TF_BARS['H1']} + M5/M1 {TF_BARS['M5']} bar per simbol aktif "
                 f"({len(symbols)} simbol: {', '.join(symbols)}).")
    lines.append("")
    lines.append("> **PERINGATAN MULTIPLE TESTING:** grid ini menguji 10 sel (RR 1.5/2.0/3.0 × time stop "
                 "2/4/8 jam + trailing). Sel terbaik apa pun hanya **hipotesis untuk uji forward**, bukan bukti. "
                 "Tidak ada pemenang yang dipilih dan config live tidak diubah berdasarkan laporan ini.")
    lines.append("")
    if inconclusive:
        lines.append(f"> **TIDAK KONKLUSIF:** total setup unik hanya {total_setups} (<100). "
                     "Angka sel tetap dilaporkan apa adanya tanpa klaim edge.")
        lines.append("")
    lines.append("## Hipotesis terpreregistrasi (dibekukan sebelum dijalankan)")
    lines.append("")
    lines.append("- Bias H1 BUY: close > EMA50 H1 dan EMA20 > EMA50 dan (struktur HH+HL 20 bar H1 terakhir "
                 "atau ADX H1 > 20); SELL kebalikannya. Struktur halves: high/low separuh kedua vs separuh pertama.")
    lines.append("- Pullback: bar M5 menyentuh zona EMA20–EMA50 H1 (BUY: low ≤ EMA20 dan ≥ EMA50−0.25·ATR_H1; "
                 "SELL cermin), lalu bar M5 berikutnya/se-lanjut close searah tren dan menembus high/low bar sebelumnya.")
    lines.append("- Anti-chase: |entry − EMA20 H1| ≤ 1.5·ATR H1. Entry pada open bar M1 berikutnya.")
    lines.append("- Stop: di balik swing ekstrem M5 20 bar terakhir (low BUY / high SELL), jarak minimal "
                 "0.8·ATR H1 (dilebarkan) dan maksimal 1.5·ATR H1 (di luar itu setup ditolak).")
    lines.append("- Sesi London/New York saja; spread dari kolom spread historis bar M5; tanpa averaging "
                 "(satu sampel per simbol selama jendela 8 jam). News blackout 30 menit **tidak dapat direplay "
                 "historis** dari sumber yang tersedia — diperlakukan lolos, sehingga jumlah trade adalah batas atas.")
    lines.append("- Grid: RR 1.5/2.0/3.0 × time stop 2/4/8 jam (SL tetap 1R, keluar close horizon) plus trailing "
                 "ATR 2× setelah 1R (tanpa TP tetap, time stop luar 8 jam). SL didahulukan bila sama-sama kena dalam satu bar M1.")
    lines.append("- Biaya = spread_pips/sl_pips; uji ketahanan memakai biaya dua kali lipat.")
    lines.append("")
    lines.append("## Cakupan data")
    lines.append("")
    lines.append("| Simbol | TF | Diminta | Aktual | Pertama | Terakhir | Sumber |")
    lines.append("|---|---|---|---|---|---|---|")
    for c in coverage:
        lines.append(f"| {c['symbol']} | {c['tf']} | {c['requested']} | {c['actual']} | {c['first']} | {c['last']} | {c['source']} |")
    lines.append("")
    lines.append(f"Total setup unik: **{total_setups}** | Bar M5 dipindai: {funnel.get('m5_bars_scanned', 0)} | "
                 f"Warmup dilewati: {funnel.get('warmup_skipped', 0)} | Sentuhan pending: {funnel.get('pending_touches', 0)} | "
                 f"Overlap dilewati: {funnel.get('overlap_skipped', 0)}")
    lines.append("")
    lines.append("| Penolakan | Jumlah |")
    lines.append("|---|---|")
    for k, v in sorted(rejections.items(), key=lambda kv: -kv[1]):
        lines.append(f"| {k} | {v} |")
    lines.append("")
    lines.append("## Hasil per sel")
    lines.append("")
    lines.append("| Sel | n | Win rate | EV setelah biaya | EV biaya 2× | Max DD (R) | Total R | Alasan keluar |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for cell_id, c in cells.items():
        lines.append(f"| {cell_id} | {c['n']} | {c['win_rate'] * 100:.1f}% | {c['ev_r_after_cost']} | "
                     f"{c['ev_r_double_cost']} | {c['max_drawdown_r']} | {c['total_r']} | "
                     f"{json.dumps(c['exit_reasons'], sort_keys=True)} |")
    lines.append("")
    lines.append("## Breakdown per simbol (per sel)")
    lines.append("")
    for cell_id, c in cells.items():
        lines.append(f"### {cell_id}")
        lines.append("")
        lines.append("| Simbol | n | Win rate | EV (R/trade) | Total R |")
        lines.append("|---|---|---|---|---|")
        for sym in symbols:
            v = c["per_symbol"].get(sym)
            if v:
                lines.append(f"| {sym} | {v['n']} | {v['win_rate'] * 100:.1f}% | {v['ev_r']} | {v['total_r']} |")
            else:
                lines.append(f"| {sym} | 0 | - | - | 0 |")
        lines.append("")
    lines.append("## Rekomendasi berbasis angka")
    lines.append("")
    evs = [float(c["ev_r_after_cost"]) for c in cells.values()]
    if inconclusive:
        lines.append(f"Total setup {total_setups} (<100): **tidak konklusif.** Tidak ada rekomendasi trading dari "
                     "hasil ini; jangan mengubah config live. Grid tetap dilaporkan penuh di atas.")
    elif evs and all(e < 0 for e in evs):
        lines.append("Seluruh sel grid memiliki EV negatif setelah biaya: **secara angka, strategi tren H1 "
                     "sebagaimana dirumuskan tidak layak dilanjutkan apa adanya.** Tidak ada config live yang diubah; "
                     "bot tetap paused/paper dan keputusan berhenti/arah-baru ada pada owner.")
    elif evs and max(evs) > 0:
        lines.append("Ada sel positif secara deskriptif, tetapi dengan 10 sel yang diuji, sel terbaik hanya hipotesis "
                     "untuk uji forward — bukan bukti dan bukan dasar memilih pemenang atau mengubah config live. "
                     "Bot tetap paused/paper.")
    else:
        lines.append("EV sel-sel grid tidak positif: tidak ada dasar angka untuk melanjutkan strategi ini apa adanya. "
                     "Bot tetap paused/paper.")
    lines.append("")
    lines.append("## Caveat")
    lines.append("")
    lines.append("- News blackout 30 menit tidak direplay (tidak ada kalender historis); frekuensi dan hasil adalah batas atas optimistis pada dimensi itu.")
    lines.append("- Definisi swing memakai ekstrem 20 bar M5 (interpretasi tertulis di hipotesis); swing H1 akan menghasilkan sampel berbeda.")
    lines.append("- Varian trailing diasumsikan tanpa TP tetap dan time stop luar 8 jam (hipotesis asli tidak menentukan TP/time-stop-nya).")
    lines.append("- Urutan intrabar SL/TP dalam satu bar M1 tidak diketahui: dipakai SL-dulu yang konservatif.")
    lines.append("- Satu jendela data; regime lain bisa berbeda. Sampel antar-sel tumpang tindih penuh (setup yang sama).")
    lines.append("")
    lines.append("## JSON mentah")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps({"total_setups": total_setups, "inconclusive_lt100": inconclusive,
                             "coverage": coverage, "funnel": dict(funnel),
                             "rejections": dict(rejections), "cells": cells}, indent=2, sort_keys=True, default=str))
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
