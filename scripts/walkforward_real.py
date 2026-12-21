"""Walk-forward replay pada DATA NYATA terminal MT5 (read-only).

Menarik M5/M1 lewat MT5Client.rates (= copy_rates_from_pos),
mengevaluasi gate asli tahap 1-5 (modul scalping/indicators),
entry di open bar M1 berikutnya, manajemen M1 per varian
terpreregistrasi di app.walkforward.VARIANTS. Tidak ada
order_send: hanya membaca rates + symbol_spec.

Jalankan:
  .\\.venv\\Scripts\\python.exe scripts\\walkforward_real.py --m5-bars 50000 --m1-bars 50000
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import get_symbols_config, target_symbols  # noqa: E402
from app.mt5_client import MT5Client  # noqa: E402
from app.walkforward import (  # noqa: E402
    VARIANTS,
    evaluate_candidates,
    prepare_symbol_frames,
    simulate_variant_outcome,
    summarize_outcomes,
    threshold_counts,
    trades_per_symbol_month,
)

import pandas as pd  # noqa: E402


def _coverage_rows(symbol: str, tf: str, requested: int, df) -> dict:
    if df is None or len(df) == 0:
        return {"symbol": symbol, "tf": tf, "requested": requested, "actual": 0,
                "first": "-", "last": "-"}
    return {
        "symbol": symbol, "tf": tf, "requested": int(requested), "actual": int(len(df)),
        "first": df.index[0].isoformat(), "last": df.index[-1].isoformat(),
    }


def _pull_staged(client, symbol: str, tf: str, bars: int):
    """Tarik sampai ``bars`` bar; bila panggilan besar terpotong/kosong,
    lanjutkan bertahap dengan start_pos agar tidak melebihi batas
    praktis terminal (~50k bar per panggilan)."""
    bars = int(bars)
    first = client.rates(symbol, tf, bars)  # copy_rates_from_pos(..., 0, bars)
    n0 = 0 if first is None else len(first)
    if n0 >= bars * 0.98:
        return first.tail(bars) if n0 > bars else first
    frames = [first] if n0 else []
    offset = n0
    chunk = 25000
    while offset < bars:
        part = client.rates(symbol, tf, chunk, start_pos=offset)
        if part is None or len(part) == 0:
            break
        frames.append(part)
        offset += len(part)
        if len(part) < chunk:
            break
    if not frames:
        return first
    merged = pd.concat(frames).sort_index()
    merged = merged[~merged.index.duplicated(keep="first")].sort_index()
    return merged.tail(bars)


def _load_or_pull(client, symbol: str, tf: str, bars: int, cache_dir: Path, refresh: bool):
    cache = cache_dir / f"{symbol}_{tf}_{int(bars)}.pkl"
    if cache.exists() and not refresh:
        try:
            with cache.open("rb") as fh:
                return pickle.load(fh)
        except Exception:
            pass
    df = _pull_staged(client, symbol, tf, int(bars))
    cache_dir.mkdir(parents=True, exist_ok=True)
    with cache.open("wb") as fh:
        pickle.dump(df, fh, protocol=4)
    return df


def main() -> int:
    ap = argparse.ArgumentParser(description="Walk-forward replay data nyata MT5")
    ap.add_argument("--m5-bars", type=int, default=50000)
    ap.add_argument("--m1-bars", type=int, default=50000)
    ap.add_argument("--output", default="docs/BACKTEST_REAL_DATA.md")
    ap.add_argument("--cache-dir", default="data/walkforward_cache")
    ap.add_argument("--refresh-cache", action="store_true")
    args = ap.parse_args()

    cfg = get_symbols_config()
    symbols = target_symbols()
    client = MT5Client()
    if not client.connect(retries=2):
        print("ERROR: MT5 connect gagal", file=sys.stderr)
        return 1
    acct = client.account_snapshot()
    print(f"Account: login={acct.login} server={acct.server} currency={acct.currency} "
          f"kind={acct.account_kind} trade_mode={acct.trade_mode} equity={acct.equity}", flush=True)

    coverage: list[dict] = []
    spec_rows: list[dict] = []
    rejections: Counter = Counter()
    eval_stats: Counter = Counter()
    candidates_by_symbol: dict[str, list[dict]] = {}
    near_by_symbol: dict[str, list[dict]] = {}
    stage5_scores: list[dict] = []
    prepared_by_symbol: dict[str, dict] = {}
    try:
        for symbol in symbols:
            scfg = cfg.symbols[symbol]
            spec = client.symbol_spec(symbol)
            if spec is None:
                print(f"{symbol}: spec tidak ditemukan, dilewati", flush=True)
                coverage.append({"symbol": symbol, "tf": "M5", "requested": args.m5_bars, "actual": 0, "first": "-", "last": "-"})
                coverage.append({"symbol": symbol, "tf": "M1", "requested": args.m1_bars, "actual": 0, "first": "-", "last": "-"})
                continue
            spread_points = float(spec.spread or 0)
            spec_rows.append({"symbol": symbol, "spread_points_snapshot": spread_points,
                              "point": spec.point, "tick_value": spec.tick_value,
                              "tick_size": spec.tick_size, "volume_min": spec.volume_min})
            print(f"{symbol}: pulling M5 {args.m5_bars} + M1 {args.m1_bars} ...", flush=True)
            m5 = _load_or_pull(client, symbol, "M5", args.m5_bars, Path(args.cache_dir), args.refresh_cache)
            m1 = _load_or_pull(client, symbol, "M1", args.m1_bars, Path(args.cache_dir), args.refresh_cache)
            coverage.append(_coverage_rows(symbol, "M5", args.m5_bars, m5))
            coverage.append(_coverage_rows(symbol, "M1", args.m1_bars, m1))
            print(f"{symbol}: M5={0 if m5 is None else len(m5)} M1={0 if m1 is None else len(m1)}", flush=True)
            if m5 is None or m1 is None or len(m5) < 200 or len(m1) < 200:
                continue
            prepared = prepare_symbol_frames(m5, m1)
            prepared_by_symbol[symbol] = prepared
            cands, near, scores5, rej, stats = evaluate_candidates(
                prepared, symbol=symbol,
                max_spread_points=float(scfg.max_spread_points),
                min_sl_pips=float(scfg.min_sl_pips or 5),
                max_sl_pips=float(scfg.max_sl_pips or 9),
                min_rr=float(scfg.min_rr),
                allowed_sessions=list(scfg.sessions),
                spread_points=spread_points, point=float(spec.point or 0.0),
            )
            candidates_by_symbol[symbol] = cands
            near_by_symbol[symbol] = near
            stage5_scores.extend(scores5)
            rejections.update(rej)
            for k, v in stats.items():
                eval_stats[k] += int(v)
            print(f"{symbol}: candidates={len(cands)} near_miss={len(near)} rejections={dict(rej)} stats={stats}", flush=True)
    finally:
        client.shutdown()

    variant_results: dict[str, dict] = {}
    variant_filtered: dict[str, int] = {}
    outcomes_by_variant: dict[str, list[dict]] = {}
    for vname, variant in VARIANTS.items():
        outcomes: list[dict] = []
        filtered = 0
        for symbol, cands in candidates_by_symbol.items():
            prepared = prepared_by_symbol[symbol]
            for cand in cands:
                if float(cand["score"]) < float(variant["min_score"]):
                    filtered += 1
                    continue
                outcomes.append(simulate_variant_outcome(prepared, cand, variant))
        variant_filtered[vname] = filtered
        outcomes_by_variant[vname] = outcomes
        variant_results[vname] = summarize_outcomes(outcomes)

    # --- Eksplorasi (label jelas, BUKAN pemilihan pemenang/config) ---
    thr_counts = threshold_counts(stage5_scores)
    near_outcomes: list[dict] = []
    for symbol, nears in near_by_symbol.items():
        prepared = prepared_by_symbol.get(symbol)
        if prepared is None:
            continue
        for cand in nears:
            near_outcomes.append(simulate_variant_outcome(prepared, cand, VARIANTS["A_baseline"]))
    near_summary = summarize_outcomes(near_outcomes)
    per_symbol_month = trades_per_symbol_month(outcomes_by_variant.get("A_baseline", []))
    exploration = {
        "threshold_counts_stage5_passers": thr_counts,
        "stage5_passer_count": len(stage5_scores),
        "near_miss_only_score_stage": near_summary,
        "trades_per_symbol_month_baseline": per_symbol_month,
    }

    baseline_n = int(variant_results["A_baseline"]["n_trades"])
    inconclusive = baseline_n < 100
    md = _render_report(symbols, coverage, spec_rows, rejections, eval_stats,
                        variant_results, variant_filtered, inconclusive, acct, exploration)
    out = ROOT / args.output
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    summary = {
        "symbols": symbols,
        "account": {"login": acct.login, "server": acct.server, "currency": acct.currency,
                    "kind": acct.account_kind, "trade_mode": acct.trade_mode},
        "eval_stats": dict(eval_stats),
        "rejections": dict(rejections),
        "variants": variant_results,
        "variant_score_filtered": variant_filtered,
        "exploration": exploration,
        "inconclusive_baseline_lt_100": inconclusive,
    }
    print(json.dumps(summary, indent=2, sort_keys=True, default=str))
    print(f"Report written: {out}")
    return 0


def _render_report(symbols, coverage, spec_rows, rejections, eval_stats,
                   variant_results, variant_filtered, inconclusive, acct, exploration=None) -> str:
    exploration = exploration or {}
    run_at = datetime.now(timezone.utc).isoformat()
    lines: list[str] = []
    lines.append("# Backtest Walk-Forward Data Nyata MT5 — OtoTrade MT5")
    lines.append("")
    lines.append(f"Run: {run_at} | Akun terhubung saat pull: login {acct.login} @ {acct.server}, "
                 f"currency {acct.currency} ({acct.account_kind}), trade_mode {acct.trade_mode}.")
    lines.append("")
    if inconclusive:
        lines.append("> **TIDAK KONKLUSIF:** trade varian baseline A kurang dari 100 "
                     "(`n` lihat tabel). Angka di bawah dilaporkan apa adanya; "
                     "**jangan mengklaim edge apa pun** dari hasil ini.")
        lines.append("")
    lines.append("## Preregistrasi varian (dibekukan sebelum run penuh)")
    lines.append("")
    lines.append("| Varian | TP1 | TP2 | Time stop | Hard stop | Skor min | Keterangan |")
    lines.append("|---|---|---|---|---|---|---|")
    for name, v in VARIANTS.items():
        lines.append(f"| {name} | {v['tp1_r']}R (50%) | {v['tp2_r']}R | {v['time_stop_minutes']}m | "
                     f"{v['hard_time_stop_minutes']}m | {v['min_score']} | {v['description']} |")
    lines.append("")
    lines.append("Parameter tidak diubah setelah melihat hasil. BE 0.5R+buffer 0.5pip, trailing "
                 "setelah 1.0R dengan 1.1×ATR M5 (hanya maju), dan hard stop 20 menit sama di "
                 "ketiga varian kecuali yang tertulis di tabel.")
    lines.append("")
    lines.append("## Metodologi (kausal, tanpa look-ahead)")
    lines.append("")
    lines.append("- Data: `copy_rates_from_pos` via `MT5Client.rates` (M5 dan M1) per simbol aktif di config, "
                 "diminta 50000 bar per TF; bila panggilan besar terpotong/kosong, dilanjutkan bertahap dengan "
                 "`start_pos` (chunk 25000) tanpa melebihi batas praktis terminal, lalu digabung dan dideduplikasi.")
    lines.append(f"- Simbol aktif di `config/symbols.yaml`: **{len(symbols)}** ({', '.join(symbols)}). "
                 "Catatan: brief tugas menyebut 14 simbol, tetapi config aktif berisi 13 — yang ditarik adalah 13 ini.")
    lines.append("- Kadence: setiap bar M1 **tertutup** berpola trigger (morning/evening star, engulfing).")
    lines.append("- Tahap 1–5 dievaluasi dengan fungsi `scalping` yang sama seperti live, hanya dari bar "
                 "tertutup (H1 terakhir selesai diturunkan dari M5; M5 terakhir selesai; M1 sampai bar trigger). "
                 "Indikator trailing dari modul `indicators`. Memory dinetralkan (sampel 0 → 5) untuk walk-forward murni.")
    lines.append("- Entry pada **open bar M1 berikutnya**. SL = 1.2×ATR M5 di-clamp rentang config simbol dan "
                 "≥2.2×spread. Satu posisi per simbol (sinyal selama jendela 20 bar dilewati).")
    lines.append("- Manajemen per bar M1: SL/TP intrabar (SL dulu, konservatif), partial di TP1 intrabar, "
                 "BE/trailing pada close bar, time/hard stop pada close bar. Biaya = spread_pips/sl_pips.")
    lines.append("- Spread per keputusan: kolom `spread` per bar dari `copy_rates` yang sama pada bar M5 terakhir "
                 "selesai (fallback: snapshot `symbol_info`). Koreksi kualitas data: snapshot `symbol_info` yang "
                 "ditarik hari Minggu (pasar tutup) terbukti membeku lebar dan tidak representatif historis "
                 "(mis. GBPJPY snapshot 204 poin vs median historis per bar 14 poin; GBPUSD 38 vs 6), sehingga "
                 "snapshot hanya ditabelkan sebagai referensi dan kolom historis dipakai untuk gate/biaya. "
                 "Ini koreksi sumber data, bukan perubahan parameter varian.")
    lines.append("- Sizing lot **tidak** disimulasikan: akun terhubung USD standar sehingga sizing live tetap "
                 "menolak min-lot pada equity kecil. Hasil di sini adalah R per trade, bukan simulasi saldo.")
    lines.append("")
    lines.append("## Cakupan data")
    lines.append("")
    lines.append("| Simbol | TF | Diminta | Aktual | Bar pertama | Bar terakhir |")
    lines.append("|---|---|---|---|---|---|")
    for c in coverage:
        lines.append(f"| {c['symbol']} | {c['tf']} | {c['requested']} | {c['actual']} | {c['first']} | {c['last']} |")
    lines.append("")
    lines.append("Spread snapshot `symbol_info` saat pull (referensi saja; gate/biaya memakai kolom spread historis per bar):")
    lines.append("")
    lines.append("| Simbol | Spread poin | Point | Tick value | Tick size | Vol min |")
    lines.append("|---|---|---|---|---|---|")
    for s in spec_rows:
        lines.append(f"| {s['symbol']} | {s['spread_points_snapshot']} | {s['point']} | {s['tick_value']} | {s['tick_size']} | {s['volume_min']} |")
    lines.append("")
    lines.append("## Hasil per varian")
    lines.append("")
    lines.append("| Varian | Trade | Win rate | Avg R | EV setelah biaya | Total R | Max DD (R) | Skor terfilter |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for name, r in variant_results.items():
        lines.append(f"| {name} | {r['n_trades']} | {r['win_rate'] * 100:.1f}% ({r['wins']}/{r['losses']}) | "
                     f"{r['avg_r']} | {r['ev_r_after_cost']} | {r['total_r']} | {r['max_drawdown_r']} | {variant_filtered.get(name, 0)} |")
    lines.append("")
    for name, r in variant_results.items():
        lines.append(f"### {name}")
        lines.append("")
        lines.append(f"- Avg gross sebelum biaya: {r['avg_gross_r']}R | Partial tercapai: {r['partial_done_count']} | "
                     f"BE tercapai: {r['breakeven_done_count']}")
        lines.append(f"- Alasan keluar: {json.dumps(r['exit_reasons'], sort_keys=True)}")
        lines.append("")
        lines.append("Per simbol:")
        lines.append("")
        lines.append("| Simbol | n | Win rate | Avg R | Total R |")
        lines.append("|---|---|---|---|---|")
        for sym, v in r["per_symbol"].items():
            lines.append(f"| {sym} | {v['n']} | {v['win_rate'] * 100:.1f}% | {v['avg_r']} | {v['total_r']} |")
        lines.append("")
        lines.append("Per grade:")
        lines.append("")
        lines.append("| Grade | n | Win rate | Avg R | Total R |")
        lines.append("|---|---|---|---|---|")
        for g, v in r["per_grade"].items():
            lines.append(f"| {g} | {v['n']} | {v['win_rate'] * 100:.1f}% | {v['avg_r']} | {v['total_r']} |")
        lines.append("")
    lines.append("## Eksplorasi — BUKAN pemilihan pemenang, BUKAN sinyal mengubah config live")
    lines.append("")
    lines.append("Bagian ini hanya deskriptif pada data yang sama. Ambang/varian di bawah tidak dipilih, "
                 "tidak dibandingkan sebagai kandidat config, dan tidak mengubah config live apa pun.")
    lines.append("")
    _thr = exploration.get("threshold_counts_stage5_passers", {})
    _n5 = int(exploration.get("stage5_passer_count", 0))
    lines.append(f"### Frekuensi versus ambang skor (populasi: setup yang mencapai tahap 5, n={_n5})")
    lines.append("")
    lines.append("| Ambang skor | Jumlah setup ≥ ambang |")
    lines.append("|---|---|")
    for _t in (55, 60, 65, 70):
        lines.append(f"| {_t} | {_thr.get(str(_t), 0)} |")
    lines.append("")
    _near = exploration.get("near_miss_only_score_stage", {})
    lines.append("### Near-miss: gagal hanya di tahap skor (<60)")
    lines.append("")
    lines.append(f"Jumlah near-miss (lolos tahap 1–4 + geometri, skor <60): {_near.get('n_trades', 0)}. "
                 "Hasil hipotetis berikut mensimulasikan near-miss itu dengan parameter baseline A "
                 "seolah-olah mereka diperdagangkan — hanya untuk melihat apa yang terlewat, bukan rekomendasi melonggarkan ambang.")
    lines.append("")
    if int(_near.get("n_trades", 0) or 0) > 0:
        lines.append(f"- Win rate hipotetis: {_near.get('win_rate', 0) * 100:.1f}% | Avg R / EV setelah biaya: "
                     f"{_near.get('ev_r_after_cost')}R | Total: {_near.get('total_r')}R | Max DD: {_near.get('max_drawdown_r')}R")
        lines.append(f"- Alasan keluar hipotetis: {json.dumps(_near.get('exit_reasons', {}), sort_keys=True)}")
    else:
        lines.append("- Tidak ada near-miss pada run ini (semua setup yang mencapai tahap 5 lolos skor, atau tertahan lebih awal).")
    lines.append("")
    lines.append("### Trade per simbol per bulan (baseline A)")
    lines.append("")
    _psm = exploration.get("trades_per_symbol_month_baseline", {}) or {}
    _months = sorted({m for _v in _psm.values() for m in _v})
    if _months:
        lines.append("| Simbol | " + " | ".join(_months) + " | Total |")
        lines.append("|" + "---|" * (len(_months) + 2))
        for _sym in symbols:
            _row = _psm.get(_sym, {})
            _cells = [str(int(_row.get(_m, 0))) for _m in _months]
            lines.append(f"| {_sym} | " + " | ".join(_cells) + f" | {sum(int(_row.get(_m, 0)) for _m in _months)} |")
    else:
        lines.append("Tidak ada trade baseline pada run ini.")
    lines.append("")
    lines.append("## Funnel gate & penolakan")
    lines.append("")
    lines.append(f"Bar M1 berpola: {eval_stats.get('pattern_bars', 0)} | Dievaluasi gate: {eval_stats.get('evaluated', 0)} | "
                 f"Warmup dilewati: {eval_stats.get('warmup_skipped', 0)} | Overlap posisi dilewati: {eval_stats.get('overlap_skipped', 0)} | "
                 f"Spread historis per bar dipakai pada: {eval_stats.get('spread_historical_evaluated', 0)} evaluasi")
    lines.append("")
    lines.append("| Alasan | Jumlah |")
    lines.append("|---|---|")
    for k, v in sorted(rejections.items(), key=lambda kv: -kv[1]):
        lines.append(f"| {k} | {v} |")
    lines.append("")
    lines.append("## Caveat (jujur)")
    lines.append("")
    lines.append("- Satu jendela data terakhir (M1 sampai 50k bar; M5 sampai 50k bar tumpang tindih dengan jendela "
                 "M1 di ujung akhir). Ini replay kausal satu jendela, bukan bukti stabilitas lintas rezim.")
    lines.append("- Spread historis memakai kolom spread per bar M5 `copy_rates` (nilai pada bar terakhir selesai), "
                 "bukan tick spread intrabar; saat berita spread nyata intrabar bisa jauh lebih lebar daripada nilai bar.")
    lines.append("- Blackout berita historis tidak direplay (dinyatakan lolos pada tahap 1) dan tick age tidak tersedia "
                 "historis — gate 1 pada replay lebih longgar daripada live pada dua poin ini.")
    lines.append("- H1 diturunkan dari M5 yang sama; sesi memakai waktu UTC bar setelah konversi offset server oleh klien MT5.")
    lines.append("- Fill intrabar disederhanakan: SL didahulukan (konservatif), partial mengisi tepat di TP1, tanpa slippage "
                 "selain biaya spread di atas. Urutan intrabar asli tidak diketahui dari OHLC.")
    lines.append("- Kapasitas portofolio global (maks 2 posisi) tidak ditegakkan antar-simbol; tiap simbol disimulasikan "
                 "independen dengan maks 1 posisi.")
    lines.append("- Sizing uang tidak disimulasikan (akun USD standar saat pull; R saja yang dilaporkan).")
    lines.append("- Konfigurasi simbol (spread/SL) adalah config saat ini, bukan config historis pada tanggal bar.")
    lines.append("")
    lines.append("## Kesimpulan")
    lines.append("")
    base = variant_results.get("A_baseline", {})
    if inconclusive:
        lines.append(f"Baseline A hanya {base.get('n_trades', 0)} trade (<100): **hasil tidak konklusif, tidak ada "
                     "klaim edge.** Bot tetap paused/paper; jangan mengaktifkan trading berdasarkan laporan ini.")
    elif float(base.get("ev_r_after_cost", 0.0)) <= 0:
        lines.append(f"Baseline A EV setelah biaya {base.get('ev_r_after_cost')}R (tidak positif): **tidak ada edge "
                     "yang ditunjukkan.** Bot tetap paused/paper.")
    else:
        lines.append(f"Baseline A EV setelah biaya {base.get('ev_r_after_cost')}R pada satu jendela ini. Satu jendela "
                     "bukan bukti edge yang dapat digeneralisasi; bot tetap paused/paper menunggu sampel forward.")
    lines.append("")
    lines.append("## JSON mentah")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps({
        "symbols": symbols, "coverage": coverage, "spec_snapshot": spec_rows,
        "eval_stats": dict(eval_stats), "rejections": dict(rejections),
        "variants": variant_results, "variant_score_filtered": variant_filtered,
        "exploration": exploration,
        "inconclusive_baseline_lt_100": inconclusive,
    }, indent=2, sort_keys=True, default=str))
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
