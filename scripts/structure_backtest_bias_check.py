r"""Uji bias "melihat masa depan" pada setup berbasis order stop (false break / inside bar).

Latar belakang: uji "entry di break" (structure_backtest_h1_long.py, bagian 6 dokumen analisis)
membuang sinyal yang bar breakout-nya juga menyentuh level SL. Order stop sungguhan akan terisi
lalu kena SL, jadi filter itu menyaring berdasarkan masa depan dan menggembungkan hasil
(false break tampak +0,06R; yang benar negatif).

Skrip ini membandingkan tiga perlakuan untuk sinyal tersebut ("both"):

  skip  perilaku lama (BIAS, batas optimis)
  sim   urutan intrabar diselesaikan di data halus: level SL tersentuh SEBELUM pemicu -> order
        batal (bisa dilakukan monitor live); sesudahnya -> terisi lalu kena SL. Ini yang benar.
  loss  semua kasus ambigu dihitung rugi -1R (batas pesimis)

dan memakai aturan strict di tf_signals: ATR saat order dipasang (bukan dari bar pemicu) dan
order batal bila level SL tersentuh sebelum terisi di bar mana pun.

Resolusi eksekusi: H1 (10 th), M15 (4 th), M5 (1,3 th), M1 (3,5 bln). Makin halus makin tepat;
di M1 aturan "bar yang sama" (sl/heur/tp) tidak lagi berpengaruh.

    .venv\Scripts\python.exe scripts\structure_backtest_bias_check.py ^
        --h1-cache h1.pkl --m15-cache m15.pkl --m5-cache m5.pkl --m1-cache m1.pkl [--shift 42]

--shift hanya untuk cache H1/M15/M5 lama yang bergeser 42 jam (diunduh saat pasar tutup).
Cache baru dari loader sekarang (cadangan GMT+2 bila tick basi) tidak perlu --shift.
"""
from __future__ import annotations

import argparse
import pickle
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from quick_scalp_backtest import SYMBOLS, load_m1  # noqa: E402
from structure_backtest import tf_signals  # noqa: E402
from structure_backtest_h1_long import SESSION, cached, fmt, simulate  # noqa: E402


def load_m1_cached(path: str | None, days: int) -> dict:
    if path and Path(path).exists():
        return pickle.load(open(path, "rb"))
    import MetaTrader5 as mt5

    if not mt5.initialize():
        raise SystemExit("MT5 tidak bisa diinisialisasi")
    data = {s: g for s in SYMBOLS if (g := load_m1(s, days * 1440))}
    mt5.shutdown()
    if path:
        pickle.dump(data, open(path, "wb"))
    return data


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--h1-cache")
    ap.add_argument("--m15-cache")
    ap.add_argument("--m5-cache")
    ap.add_argument("--m1-cache")
    ap.add_argument("--shift", type=int, default=0, help="jam yang dikurangkan dari indeks H1/M15/M5")
    ap.add_argument("--setups", default="fb,ib")
    ap.add_argument("--days", type=int, default=69, help="hari M1 bila cache M1 belum ada")
    args = ap.parse_args()

    h1 = cached(args.h1_cache, "H1")
    m15 = cached(args.m15_cache, "M15")
    m5 = cached(args.m5_cache, "M5")
    m1 = load_m1_cached(args.m1_cache, args.days)
    if args.shift:
        for d in (h1, m15, m5):
            for s, (df, pt) in list(d.items()):
                df = df.copy()
                df.index = df.index - pd.Timedelta(hours=args.shift)
                d[s] = (df, pt)

    typ = {}
    for s, (df, _) in m1.items():
        hrs = df.index.hour
        typ[s] = float(df["spread"][(hrs >= SESSION[0]) & (hrs < SESSION[1])].median())

    fine_sets = {"H1": h1, "M15": m15, "M5": m5, "M1": m1}
    starts = {k: min(df.index[0] for df, _ in v.values()) for k, v in fine_sets.items()}
    print("awal data halus:", {k: str(v)[:16] for k, v in starts.items()}, flush=True)

    def run(sigs, fine, both, same, start):
        out = []
        for s, (b, _) in h1.items():
            if s not in fine:
                continue
            for t in simulate(sigs[s], b, fine[s][0], fine[s][1], typ[s], "mm", 12, "stop", same,
                              SESSION, start, None, 0.0, both):
                t["symbol"] = s
                out.append(t)
        return out

    for setup in args.setups.split(","):
        print(f"\n===== setup {setup} =====", flush=True)
        sig_old = {s: tf_signals(df, setup, "", 0.25) for s, (df, _) in h1.items()}
        sig_new = {s: tf_signals(df, setup, "", 0.25, keep_both=True, strict=True) for s, (df, _) in h1.items()}
        nb = sum(1 for v in sig_new.values() for x in v if x.get("both"))
        nt = sum(len(v) for v in sig_new.values())
        print(f"sinyal strict={nt} (both={nb}, {nb / max(nt, 1) * 100:.1f}%); "
              f"sinyal lama={sum(len(v) for v in sig_old.values())}", flush=True)
        print(fmt("H1 10y  lama (skip, non-strict) heur", run(sig_old, h1, "skip", "heur", None)), flush=True)
        print(fmt("H1 10y  strict skip           heur", run(sig_new, h1, "skip", "heur", None)), flush=True)
        for same in ("sl", "heur", "tp"):
            print(fmt(f"H1 10y  strict SIM            {same}", run(sig_new, h1, "sim", same, None)), flush=True)
        for nm in ("M15", "M5", "M1"):
            st = starts[nm]
            print(f"--- periode sejak {str(st)[:10]} (resolusi eksekusi {nm}) ---", flush=True)
            print(fmt(f"{nm:3s} strict skip (bias)        heur", run(sig_new, fine_sets[nm], "skip", "heur", st)), flush=True)
            for same in ("sl", "heur", "tp"):
                print(fmt(f"{nm:3s} strict SIM               {same}", run(sig_new, fine_sets[nm], "sim", same, st)), flush=True)
            print(fmt(f"{nm:3s} strict LOSS (pesimis)     heur", run(sig_new, fine_sets[nm], "loss", "heur", st)), flush=True)


if __name__ == "__main__":
    main()
