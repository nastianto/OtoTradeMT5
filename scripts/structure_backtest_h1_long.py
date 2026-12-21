r"""Uji ulang setup struktur (inside bar / false break / pullback) di data panjang.

Sinyal dihitung di bar H1 (tf_signals dari structure_backtest.py). Eksekusi
disimulasikan di data "halus" (H1, M15, M5 atau M1) dengan dua pilihan yang
sebelumnya terlalu pesimis dan kini bisa dibandingkan:

  entry  next  = open bar halus pertama setelah bar sinyal H1 tutup (versi lama:
                 bisa terlambat hingga 59 menit dari saat level ditembus)
         stop  = seperti ajaran video: entry saat level (mother candle / candle
                 false break) ditembus, harga isi = level (atau open bila gap).
                 Setup tanpa level pemicu (pb) tetap memakai 'next'.
  same   sl    = bila SL & TP tersentuh di bar halus yang sama -> SL (pesimis)
         tp    = -> TP (optimis)
         heur  = urutan intrabar ditebak dari arah candle (bullish: low dulu,
                 bearish: high dulu)

Bila sl dan tp memberi tanda sama (keduanya negatif) kesimpulannya kokoh. Bila
keduanya berbeda tanda, hasil sebenarnya tidak bisa ditentukan di resolusi itu
dan harus dilihat di resolusi lebih halus (M15/M5/M1).

Biaya: spread = max(spread bar, spread tipikal sesi dari data M1 terbaru).
SL di struktur; TP 'mm' = max(kaki terakhir, 1R) atau kelipatan R tetap.

    .venv\Scripts\python.exe scripts\structure_backtest_h1_long.py ^
        --h1-cache h1.pkl --m15-cache m15.pkl --m5-cache m5.pkl --m1-cache m1.pkl
"""
from __future__ import annotations

import argparse
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from quick_scalp_backtest import SYMBOLS, summarize  # noqa: E402
from structure_backtest import tf_signals, tstat  # noqa: E402

SESSION = (7, 20)
TF_MIN = 60  # timeframe sinyal


def load_rates(tf_name: str) -> dict:
    import MetaTrader5 as mt5
    if not mt5.initialize():
        raise SystemExit("MT5 tidak bisa diinisialisasi")
    tf = getattr(mt5, "TIMEFRAME_" + tf_name)
    out = {}
    for s in SYMBOLS:
        info = mt5.symbol_info(s)
        if info is None:
            continue
        mt5.symbol_select(s, True)
        r = None
        for n in (100000, 99999, 80000, 60000, 40000):
            r = mt5.copy_rates_from_pos(s, tf, 0, n)
            if r is not None and len(r):
                break
        if r is None or not len(r):
            continue
        tick = mt5.symbol_info_tick(s)
        raw = (tick.time if tick else time.time()) - time.time()
        offset = round(raw / 3600) * 3600
        if abs(raw) > 15 * 3600:  # tick basi (pasar tutup/akhir pekan) -> offset salah; pakai GMT+2
            print(f"  ! {s}: tick basi, offset broker diasumsikan GMT+2 (cek --shift bila perlu)")
            offset = 7200
        df = pd.DataFrame(r)
        df["time"] = pd.to_datetime(df["time"] - offset, unit="s")
        out[s] = (df.set_index("time")[["open", "high", "low", "close", "spread"]], float(info.point))
    mt5.shutdown()
    return out


def cached(path: str | None, tf_name: str) -> dict:
    if path and Path(path).exists():
        return pickle.load(open(path, "rb"))
    data = load_rates(tf_name)
    if path:
        pickle.dump(data, open(path, "wb"))
    return data


def simulate(sigs: list[dict], b: pd.DataFrame, fine: pd.DataFrame, point: float, typ_pts: float,
             tp_mode: str = "mm", hold: int = 12, entry: str = "next", same: str = "sl",
             session=SESSION, start=None, end=None, slip: float = 0.0, both: str = "skip") -> list[dict]:
    """slip = slippage merugikan pada entry stop, sebagai pecahan dari spread tipikal simbol.

    both: sinyal yang bar breakout-nya juga menyentuh SL (flag "both"). 'skip' = diabaikan
    (batas optimis; BIAS look-ahead karena menyaring berdasar masa depan); 'loss' = dihitung rugi
    -1R (batas pesimis); 'sim' = diurutkan di data halus: level SL tersentuh sebelum pemicu ->
    order batal, sesudahnya -> terisi lalu kena SL (mode realistis, dipakai untuk keputusan)."""
    o, h, l, c = (fine[k].to_numpy() for k in ("open", "high", "low", "close"))
    spr = np.maximum(fine["spread"].to_numpy(), typ_pts) * point
    ft, bt = fine.index.to_numpy(), b.index.to_numpy()
    tfd = np.timedelta64(TF_MIN, "m")
    trades, busy = [], -1
    for s in sigs:
        if s.get("both") and (both == "skip" or entry != "stop"):
            continue
        st = bt[s["k"]]
        buy = s["dir"] == "BUY"
        if entry == "stop" and "trig" in s:
            a0, a1 = int(np.searchsorted(ft, st)), int(np.searchsorted(ft, st + tfd))
            f0 = -1
            for f in range(a0, a1):
                th = (buy and h[f] > s["trig"]) or (not buy and l[f] < s["trig"])
                if both == "sim":
                    # Urutkan di data halus: level SL tersentuh SEBELUM pemicu -> order batal.
                    sl_touch = (buy and l[f] <= s["sl"]) or (not buy and h[f] >= s["sl"])
                    if sl_touch:
                        if not th:
                            break
                        # bar halus yang sama menyentuh pemicu & level SL: urutan tak diketahui
                        if same == "tp":
                            break
                        if same == "heur" and not ((c[f] <= o[f]) if buy else (c[f] >= o[f])):
                            break
                if th:
                    f0 = f
                    break
            if f0 < 0:
                continue
            base = max(s["trig"], o[f0]) if buy else min(s["trig"], o[f0])
        else:
            f0 = int(np.searchsorted(ft, st + tfd))
            if f0 >= len(o):
                continue
            base = o[f0]
        if f0 <= busy:
            continue
        t = fine.index[f0]
        if (start is not None and t < start) or (end is not None and t >= end):
            continue
        if session and not (session[0] <= t.hour < session[1]):
            continue
        entry_px = base + (spr[f0] if buy else 0.0)
        if entry == "stop" and "trig" in s:
            extra = slip * typ_pts * point
            entry_px += extra if buy else -extra
        sl = s["sl"] if buy else s["sl"] + spr[f0]
        sl_d = (entry_px - sl) if buy else (sl - entry_px)
        if sl_d <= 3 * spr[f0]:
            continue
        if s.get("both") and both == "loss":
            trades.append({"time": t, "dir": s["dir"], "r": -1.0, "reason": "sl_both", "tp_r": 0.0})
            busy = f0
            continue
        tp_d = max(s["mm"], sl_d) if tp_mode == "mm" else float(tp_mode) * sl_d
        tpp = entry_px + tp_d if buy else entry_px - tp_d
        last = int(np.searchsorted(ft, st + tfd * (1 + hold))) - 1
        last = min(max(last, f0), len(o) - 1)
        exit_px, reason, k = None, "", f0
        for k in range(f0, last + 1):
            hi = h[k] + (0 if buy else spr[k])
            lo = l[k] + (0 if buy else spr[k])
            sl_hit = (lo <= sl) if buy else (hi >= sl)
            tp_hit = (hi >= tpp) if buy else (lo <= tpp)
            if sl_hit and tp_hit:
                if same == "sl":
                    res = "sl"
                elif same == "tp":
                    res = "tp"
                else:  # heur: bullish O-L-H-C, bearish O-H-L-C
                    bull = c[k] > o[k]
                    res = ("sl" if (bull or c[k] == o[k]) else "tp") if buy else ("tp" if bull else "sl")
            elif sl_hit:
                res = "sl"
            elif tp_hit:
                res = "tp"
            else:
                continue
            exit_px, reason = (sl, "sl") if res == "sl" else (tpp, "tp")
            break
        if exit_px is None:
            exit_px, reason = c[k] + (0 if buy else spr[k]), "time"
        r = ((exit_px - entry_px) if buy else (entry_px - exit_px)) / sl_d
        trades.append({"time": t, "dir": s["dir"], "r": r, "reason": reason, "tp_r": tp_d / sl_d})
        busy = k
    return trades


def fmt(name: str, tr: list[dict]) -> str:
    s = summarize(tr)
    return (f"{name:44s} n={s['n']:5d} WR={s['wr']:5.1f}% exp={s['exp']:+.3f}R PF={s['pf']:.2f} "
            f"sum={s['sum']:+7.1f}R t={tstat(tr):+.2f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--h1-cache")
    ap.add_argument("--m15-cache")
    ap.add_argument("--m5-cache")
    ap.add_argument("--m1-cache")
    ap.add_argument("--shift", type=float, default=0.0,
                    help="jam yang dikurangkan dari indeks waktu cache H1/M15/M5 (koreksi offset broker "
                         "yang salah saat unduh di akhir pekan; hasil align_check: 42)")
    args = ap.parse_args()

    h1 = cached(args.h1_cache, "H1")
    m15 = cached(args.m15_cache, "M15")
    m5 = cached(args.m5_cache, "M5")
    if args.shift:
        for d in (h1, m15, m5):
            for s, (df, pt) in list(d.items()):
                df = df.copy()
                df.index = df.index - pd.Timedelta(hours=args.shift)
                d[s] = (df, pt)
    m1 = pickle.load(open(args.m1_cache, "rb")) if args.m1_cache else {}
    typ = {}
    for s, (df, _) in (m1 or h1).items():
        hrs = df.index.hour
        typ[s] = float(df["spread"][(hrs >= SESSION[0]) & (hrs < SESSION[1])].median())
    print("Spread tipikal (poin):", {s: round(v, 1) for s, v in typ.items()})
    for nm, d in (("H1", h1), ("M15", m15), ("M5", m5), ("M1", m1)):
        if d:
            a = min(df.index[0] for df, _ in d.values())
            z = max(df.index[-1] for df, _ in d.values())
            print(f"  {nm:3s}: {a:%Y-%m-%d} s/d {z:%Y-%m-%d}, {len(d)} simbol")
    ye = h1["EURUSD"][0]["spread"].groupby(h1["EURUSD"][0].index.year).median()
    yx = h1["XAUUSD"][0]["spread"].groupby(h1["XAUUSD"][0].index.year).median()
    print("Median spread bar H1 per tahun EURUSD:", ye.astype(int).to_dict())
    print("Median spread bar H1 per tahun XAUUSD:", yx.astype(int).to_dict())

    sigs = {st: {s: tf_signals(df, st, "", 0.25) for s, (df, _) in h1.items()} for st in ("ib", "fb", "pb")}

    def run(setup, fine, entry, same, tp="mm", hold=12, session=SESSION, start=None, end=None, syms=None,
            slip=0.0):
        tr = []
        for s, (b, _) in h1.items():
            if s not in fine or (syms and s not in syms):
                continue
            for t in simulate(sigs[setup][s], b, fine[s][0], fine[s][1], typ.get(s, 0.0), tp, hold, entry, same,
                              session, start, end, slip):
                t["symbol"] = s
                tr.append(t)
        return tr

    print("\n=== A. Kalibrasi resolusi eksekusi: periode M1 (4 Sep - 16 Des 2026) ===")
    t0, t1 = pd.Timestamp("2026-09-04"), pd.Timestamp("2026-12-17")
    for setup in ("ib", "fb"):
        for nm, fine in (("M1", m1), ("M5", m5), ("M15", m15), ("H1", h1)):
            if not fine:
                continue
            for entry in ("next", "stop"):
                for same in ("sl", "tp"):
                    print(fmt(f"{nm:3s} {setup} entry={entry:4s} same={same}",
                              run(setup, fine, entry, same, start=t0, end=t1)))

    print("\n=== B. H1 ~10 tahun (resolusi H1): batas pesimis / heuristik / optimis ===")
    for setup in ("ib", "fb", "pb"):
        for entry in ("next", "stop"):
            if setup == "pb" and entry == "stop":
                continue
            for same in ("sl", "heur", "tp"):
                print(fmt(f"H1 {setup} mm entry={entry:4s} same={same}", run(setup, h1, entry, same)))

    print("\n=== C. M15 (~4 tahun), eksekusi resolusi 15 menit ===")
    for setup in ("ib", "fb", "pb"):
        for entry in ("next", "stop"):
            if setup == "pb" and entry == "stop":
                continue
            for same in ("sl", "heur", "tp"):
                print(fmt(f"M15 {setup} mm entry={entry:4s} same={same}", run(setup, m15, entry, same)))

    print("\n=== D. M5 (~1,3 tahun), eksekusi resolusi 5 menit ===")
    for setup in ("ib", "fb", "pb"):
        for entry in ("next", "stop"):
            if setup == "pb" and entry == "stop":
                continue
            for same in ("sl", "heur", "tp"):
                print(fmt(f"M5  {setup} mm entry={entry:4s} same={same}", run(setup, m5, entry, same)))

    def breakdown(title, tr):
        print(f"\n--- {title} ---")
        df = pd.DataFrame(tr)
        print(df.groupby(df.time.dt.year).r.agg(["count", "mean", "sum"]).round(3).to_string())
        print(df.groupby("symbol").r.agg(["count", "mean", "sum"]).round(3).to_string())
        print(df.reason.value_counts().to_dict(), "| median tp_r", round(df.tp_r.median(), 2))
        k = max(1, int(len(df) * 0.02))
        print(f"2% trade terbesar = {df.r.nlargest(k).sum():.1f}R dari {df.r.sum():.1f}R; "
              f"exp tanpa mereka {df.r.drop(df.r.nlargest(k).index).mean():+.3f}R")
        m = df.groupby(df.time.dt.to_period("Q")).r.mean()
        print(f"kuartal positif: {(m > 0).sum()} dari {len(m)}")

    print("\n=== E. Rincian konfigurasi entry-di-break (heur) ===")
    breakdown("ib mm, M15 (~4 th)", run("ib", m15, "stop", "heur"))
    breakdown("fb mm, M15 (~4 th)", run("fb", m15, "stop", "heur"))
    breakdown("fb mm, H1 (~10 th)", run("fb", h1, "stop", "heur"))

    print("\n=== F. Sensitivitas slippage entry stop (pecahan dari spread tipikal) ===")
    for setup in ("fb", "ib"):
        for nm, fine in (("H1 ", h1), ("M15", m15)):
            for sl_ in (0.0, 0.25, 0.5, 1.0):
                print(fmt(f"{nm} {setup} stop heur slip={sl_:.2f}xspread", run(setup, fine, "stop", "heur", slip=sl_)))

    print("\n=== G. Sensitivitas lain, fb dan ib di M15 (entry stop, heur) ===")
    for setup in ("fb", "ib"):
        for tp in ("1.0", "1.5", "2"):
            print(fmt(f"M15 {setup} TP={tp}R", run(setup, m15, "stop", "heur", tp=tp)))
        for hold in (6, 24):
            print(fmt(f"M15 {setup} mm hold={hold}", run(setup, m15, "stop", "heur", hold=hold)))
        print(fmt(f"M15 {setup} mm semua jam", run(setup, m15, "stop", "heur", session=None)))
        print(fmt(f"M15 {setup} mm XAUUSD saja", run(setup, m15, "stop", "heur", syms={"XAUUSD"})))
        print(fmt(f"M15 {setup} mm tanpa XAUUSD", run(setup, m15, "stop", "heur", syms=set(h1) - {"XAUUSD"})))


if __name__ == "__main__":
    main()
