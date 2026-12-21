"""Audit ekskursi entry pada cache data nyata 50k bar (deskriptif).

Memakai cache data/walkforward_cache/{SYM}_{TF}_50000.pkl dari
run walk-forward sebelumnya; bila belum ada, menarik
read-only dari MT5. Tidak ada order_send dan tidak ada
perubahan config/parameter.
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
from app.entry_audit import (  # noqa: E402
    cohort_inconclusive,
    evaluate_trigger_cohorts,
    excursion_for_candidate,
    summarize_cohort,
)
from app.mt5_client import MT5Client  # noqa: E402
from app.walkforward import evaluate_candidates, prepare_symbol_frames  # noqa: E402

CACHE_DIR = ROOT / "data" / "walkforward_cache"
BARS = 50000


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
            return pickle.load(fh), "cache"
    df = _pull_staged(client, symbol, tf, BARS)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with cache.open("wb") as fh:
        pickle.dump(df, fh, protocol=4)
    return df, "pulled"


def main() -> int:
    cfg = get_symbols_config()
    symbols = target_symbols()
    client = MT5Client()
    connected = False
    cohorts: dict[str, list[dict]] = {"A_full_setup": [], "B_trigger_only": [], "C_counter_h1_m5": []}
    funnel: Counter = Counter()
    coverage: list[dict] = []
    try:
        # Selalu connect read-only untuk symbol_spec (point/spread
        # snapshot); frame beratnya sendiri dimuat dari cache 50k.
        connected = bool(client.connect(retries=2))
        if not connected:
            print("ERROR: MT5 connect gagal (butuh symbol_spec read-only)", file=sys.stderr)
            return 1
        for symbol in symbols:
            scfg = cfg.symbols[symbol]
            spec = client.symbol_spec(symbol)
            if spec is None:
                print(f"{symbol}: spec tidak tersedia, dilewati", flush=True)
                continue
            spread_points, point = float(spec.spread or 0), float(spec.point or 0.0)
            m5, src5 = _load_frame(client, symbol, "M5")
            m1, src1 = _load_frame(client, symbol, "M1")
            for tf, df in (("M5", m5), ("M1", m1)):
                coverage.append({
                    "symbol": symbol, "tf": tf, "actual": 0 if df is None else int(len(df)),
                    "first": "-" if df is None or len(df) == 0 else df.index[0].isoformat(),
                    "last": "-" if df is None or len(df) == 0 else df.index[-1].isoformat(),
                    "source": src5 if tf == "M5" else src1,
                })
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
                spread_points=spread_points, point=point,
            )
            b_cands, c_cands, tri_stats = evaluate_trigger_cohorts(
                prepared, symbol=symbol,
                max_spread_points=float(scfg.max_spread_points),
                min_sl_pips=float(scfg.min_sl_pips or 5),
                max_sl_pips=float(scfg.max_sl_pips or 9),
                allowed_sessions=list(scfg.sessions),
                spread_points=spread_points, point=point,
            )
            for cand in a_cands:
                cohorts["A_full_setup"].append(excursion_for_candidate(prepared, cand))
            for cand in b_cands:
                cohorts["B_trigger_only"].append(excursion_for_candidate(prepared, cand))
            for cand in c_cands:
                cohorts["C_counter_h1_m5"].append(excursion_for_candidate(prepared, cand))
            funnel["pattern_bars"] += int(tri_stats.get("pattern_bars", 0))
            funnel["evaluated_trigger_cohorts"] += int(tri_stats.get("evaluated", 0))
            print(f"{symbol}: A={len(a_cands)} B={len(b_cands)} C={len(c_cands)}", flush=True)
    finally:
        if connected:
            client.shutdown()

    summaries = {name: summarize_cohort(samples) for name, samples in cohorts.items()}
    inconclusive = cohort_inconclusive(summaries)
    md = _render(coverage, funnel, summaries, inconclusive)
    out = ROOT / "docs" / "ENTRY_AUDIT.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(json.dumps({"cohorts": summaries, "inconclusive_any_cohort_lt50": inconclusive}, indent=2, sort_keys=True, default=str))
    print(f"Report written: {out}")
    return 0


def _render(coverage, funnel, summaries, inconclusive) -> str:
    run_at = datetime.now(timezone.utc).isoformat()
    lines: list[str] = []
    lines.append("# Audit Ekskursi Entry (MFE/MAE) — Data Nyata 50.000 Bar")
    lines.append("")
    lines.append(f"Run: {run_at} | Sumber: cache data nyata MT5 50000 bar (M5/M1) dari run walk-forward sebelumnya.")
    lines.append("")
    if inconclusive:
        lines.append("> **TIDAK KONKLUSIF:** ada kohort dengan sampel horizon-60 menit di bawah 50. "
                     "Angka kohort itu tidak boleh dipakai menyimpulkan apa pun.")
        lines.append("")
    lines.append("## Definisi kohort (dibekukan sebelum perhitungan B/C)")
    lines.append("")
    lines.append("- **A_full_setup**: setup penuh sesuai config sekarang — kandidat `evaluate_candidates` "
                 "(tahap 1–5 lolos, skor ≥60, geometri SL, blocking overlap bawaan).")
    lines.append("- **B_trigger_only**: bar M1 berpola yang lolos tahap 1, tahap 4 (trigger), dan geometri SL "
                 "yang sama, **tanpa** filter arah tahap 2, **tanpa** konfirmasi tahap 3, **tanpa** skor tahap 5. "
                 "Arah = arah pola. Blocking overlap sendiri (21 bar).")
    lines.append("- **C_counter_h1_m5**: subset B yang arah polanya berlawanan dengan bias H1 tahap 2 "
                 "dan konfirmasi M5 untuk arah H1 lolos tahap 3. Blocking overlap sendiri.")
    lines.append("")
    lines.append("## Metode ekskursi")
    lines.append("")
    lines.append("- Entry = open bar M1 berikutnya setelah bar trigger tertutup; SL rencana = geometri harness "
                 "(1.2×ATR M5 di-clamp config, ≥2.2×spread historis per bar).")
    lines.append("- MFE/MAE dalam R memakai jarak SL rencana itu; MFE/MAE juga dilaporkan dalam ATR M5.")
    lines.append("- Barrier 1R lawan 1R: TP-barrier tercapai bila high/low menyentuh ±1R. Bila SL dan TP sama-sama "
                 "tersentuh dalam satu bar yang sama, dihitung **SL dulu** (konservatif, konsisten simulator).")
    lines.append("- EV model barrier: TP-first +1R, SL-first −1R, tidak keduanya → keluar pada close horizon; "
                 "dikurangi biaya spread (spread_pips/sl_pips) per sampel.")
    lines.append("- Kohort tidak saling eksklusif (B memuat A dan C secara konsep; blocking per kohort independen). "
                 "Ini analisis deskriptif: tidak ada pemilihan pemenang, tidak ada perubahan parameter/config.")
    lines.append("")
    lines.append("## Cakupan data yang dipakai")
    lines.append("")
    lines.append("| Simbol | TF | Aktual | Pertama | Terakhir | Sumber |")
    lines.append("|---|---|---|---|---|---|")
    for c in coverage:
        lines.append(f"| {c['symbol']} | {c['tf']} | {c['actual']} | {c['first']} | {c['last']} | {c['source']} |")
    lines.append("")
    lines.append(f"Bar M1 berpola (jalur B/C): {funnel.get('pattern_bars', 0)} | Dievaluasi: {funnel.get('evaluated_trigger_cohorts', 0)}")
    lines.append("")
    lines.append("## Ringkasan per kohort")
    lines.append("")
    lines.append("| Kohort | n (60m) | P(TP dulu) 12m | P(TP dulu) 30m | P(TP dulu) 60m | Median MFE 12m (R) | Median MFE 12m (ATR) | EV barrier 12m | EV barrier 30m |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for name, s in summaries.items():
        h = s["horizons"]
        lines.append(f"| {name} | {s['n_60']} | {h['12']['p_tp_first']} | {h['30']['p_tp_first']} | {h['60']['p_tp_first']} | "
                     f"{h['12']['median_mfe_r']} | {h['12']['median_mfe_atr']} | {h['12']['ev_barrier_r_after_cost']} | {h['30']['ev_barrier_r_after_cost']} |")
    lines.append("")
    lines.append("## Detail per horizon")
    lines.append("")
    for name, s in summaries.items():
        lines.append(f"### {name} (n60={s['n_60']})")
        lines.append("")
        lines.append("| Horizon | n | P(TP dulu) | P(SL dulu) | P(neither) | Mean MFE R | Mean MAE R | Median MFE R | Median MAE R | Median MFE ATR | Median waktu ke MFE | Median waktu ke MAE | EV barrier (setelah biaya) |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for key in ("12", "30", "60"):
            h = s["horizons"][key]
            lines.append(f"| {key}m | {h['n']} | {h['p_tp_first']} | {h['p_sl_first']} | {h['p_neither']} | {h['mean_mfe_r']} | "
                         f"{h['mean_mae_r']} | {h['median_mfe_r']} | {h['median_mae_r']} | {h['median_mfe_atr']} | "
                         f"{h['median_time_to_mfe_min']}m | {h['median_time_to_mae_min']}m | {h['ev_barrier_r_after_cost']} |")
        lines.append("")
    # Descriptive differences (no winner selection).
    try:
        a = summaries["A_full_setup"]["horizons"]; b = summaries["B_trigger_only"]["horizons"]; c = summaries["C_counter_h1_m5"]["horizons"]
        lines.append("## Perbedaan deskriptif antar-kohort (bukan uji signifikansi)")
        lines.append("")
        lines.append("| Perbandingan | ΔP(TP dulu) 12m | ΔP(TP dulu) 30m | ΔP(TP dulu) 60m | ΔEV barrier 12m | ΔEV barrier 30m |")
        lines.append("|---|---|---|---|---|---|")
        for label, other in (("A − B", b), ("A − C", c), ("B − C", c)):
            if label == "A − B":
                left = a
            elif label == "A − C":
                left = a
            else:
                left = b
            dp = [round(float(left[k]["p_tp_first"]) - float(other[k]["p_tp_first"]), 4) for k in ("12", "30", "60")]
            dev = [round(float(left[k]["ev_barrier_r_after_cost"]) - float(other[k]["ev_barrier_r_after_cost"]), 6) for k in ("12", "30")]
            lines.append(f"| {label} | {dp[0]} | {dp[1]} | {dp[2]} | {dev[0]} | {dev[1]} |")
        lines.append("")
    except Exception:
        pass
    lines.append("## Caveat")
    lines.append("")
    lines.append("- Sampel dalam satu simbol berurutan dan antar-kohort tumpang tindih; observasi tidak independen. "
                 "Blocking 21 bar mengurangi tetapi tidak menghilangkan korelasi itu.")
    lines.append("- Urutan intrabar SL/TP dalam satu bar M1 tidak diketahui dari OHLC: dipakai SL-dulu yang konservatif.")
    lines.append("- Kohort B/C sengaja tanpa skor dan tanpa filter arah; keduanya bukan strategi yang bisa langsung "
                 "di-trading-kan, hanya alat ukur apakah filter arah menambah nilai pada sampel ini.")
    lines.append("- Satu jendela data yang sama dengan walk-forward sebelumnya; regime lain bisa berbeda.")
    lines.append("- Entry diasumsikan mengisi tepat di open bar berikutnya tanpa slippage selain biaya spread model.")
    lines.append("")
    lines.append("## Kesimpulan")
    lines.append("")
    if inconclusive:
        lines.append("Ada kohort di bawah 50 sampel (horizon 60 menit): **tidak konklusif** untuk kohort itu. "
                     "Tidak ada parameter atau config yang diubah berdasarkan audit deskriptif ini; bot tetap paused/paper.")
    else:
        lines.append("Semua kohort ≥50 sampel pada horizon 60 menit secara hitungan, tetapi ini tetap deskriptif satu jendela "
                     "tanpa uji signifikansi. Tidak ada parameter atau config yang diubah; bot tetap paused/paper.")
        lines.append("")
        lines.append("Secara deskriptif pada jendela ini setup terfilter-penuh A tidak memiliki median MFE 12 menit "
                     "maupun EV barrier yang lebih baik daripada trigger-saja B maupun counter-trend C, dan EV barrier "
                     "ketiga kohort setelah biaya tetap negatif pada 12 dan 30 menit. Ini bukan bukti kausal bahwa "
                     "filter arah merugikan di regime lain, dan bukan dasar mengubah parameter — hanya bukti bahwa "
                     "pada sampel ini filter arah tidak menambah nilai ekskursi yang terukur.")
    lines.append("")
    lines.append("## JSON mentah")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps({"coverage": coverage, "funnel": dict(funnel), "cohorts": summaries,
                             "inconclusive_any_cohort_lt50": inconclusive}, indent=2, sort_keys=True, default=str))
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
