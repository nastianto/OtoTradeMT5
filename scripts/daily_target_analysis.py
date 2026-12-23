r"""Analisis "target harian": seberapa sering bot mencapai +$10 per hari, dan apa yang terjadi bila target itu DIPAKSA.

Baca-saja. DB disalin dulu (API backup SQLite) ke folder sementara, jadi server yang sedang berjalan tidak terganggu.
Hari = hari UTC (sama dengan backend/app/stats.py). PnL trade = profit + commission + swap.

Skema yang disimulasikan (bootstrap dari trade nyata, trade dianggap bebas satu sama lain):
  alami              : bot seperti sekarang, jumlah trade per hari diambil dari riwayat
  kunci              : aturan bot: berhenti saat +target, maks 2 kalah, maks 10 trade
  wajib              : "trade terus sampai +target" dengan batas rugi harian (default 3% saldo, sama dengan risk.yaml)
  wajib_tanpa_batas  : sama, tanpa batas rugi (hanya plafon 600 trade)
  martingale         : lot x2 setelah tiap kalah (maks 64x), sampai +target atau batas rugi

    .venv\Scripts\python.exe scripts\daily_target_analysis.py [--db data\ototrade.db] [--strategy quick_scalp]
"""
from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCHEMES = (("alami", "alami (seperti bot sekarang)"), ("kunci", "kunci laba +target (aturan bot)"),
           ("wajib", "WAJIB +target (dgn batas rugi)"), ("wajib_tanpa_batas", "WAJIB +target tanpa batas rugi"),
           ("martingale", "martingale x2 (dgn batas rugi)"))


def load_trades(db: str, strategy: str | None):
    tmp = tempfile.mkdtemp(prefix="daily_target_")
    dst_path = os.path.join(tmp, "copy.db")
    try:
        src = sqlite3.connect(f"file:{Path(db).resolve().as_posix()}?mode=ro", uri=True)
        dst = sqlite3.connect(dst_path)
        src.backup(dst)
        src.close()
        dst.close()
    except sqlite3.Error:  # cadangan: salin berkas apa adanya
        for ext in ("", "-wal", "-shm"):
            if os.path.exists(db + ext):
                shutil.copy2(db + ext, dst_path + ext)
    con = sqlite3.connect(dst_path)
    q = ("select symbol, volume, profit, commission, swap, risk_amount, close_reason, strategy_mode, closed_at "
         "from trades where status='closed' and closed_at is not null")
    args: list = []
    if strategy is not None:
        q += " and strategy_mode = ?"
        args.append("" if strategy == "lama" else strategy)
    rows = con.execute(q + " order by closed_at", args).fetchall()
    con.close()
    shutil.rmtree(tmp, ignore_errors=True)
    return rows


def net(r) -> float:
    return float(r[2] or 0) + float(r[3] or 0) + float(r[4] or 0)


def describe(rows, target: float):
    byday: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        byday[r[8][:10]].append(net(r))
    days = sorted(byday)
    print("hari UTC   | trade | menang | kalah |   net$")
    for d in days:
        v = np.array(byday[d])
        print(f"  {d} | {len(v):4d}  | {int((v > 0).sum()):4d}   | {int((v < 0).sum()):4d}  | {v.sum():8.2f}")
    daily = np.array([sum(byday[d]) for d in days])
    pn = np.array([net(r) for r in rows])
    n = len(pn)
    w, l = pn[pn > 0], pn[pn < 0]
    se = pn.std(ddof=1) / np.sqrt(n) if n > 1 else float("nan")
    print(f"\nhari bertransaksi: {len(days)} | rata-rata/hari ${daily.mean():.2f} | SD/hari ${daily.std(ddof=1) if len(daily) > 1 else float('nan'):.2f} | "
          f"hari >= +${target:.0f}: {int((daily >= target).sum())} | hari rugi: {int((daily < 0).sum())} | "
          f"terbaik ${daily.max():.2f} | terburuk ${daily.min():.2f}")
    print(f"per trade: rata-rata ${pn.mean():+.3f} (SE {se:.3f}, t={pn.mean() / se:+.2f}; CI95 ${pn.mean() - 1.96 * se:+.2f}..${pn.mean() + 1.96 * se:+.2f}) | "
          f"menang {len(w)} ({len(w) / n * 100:.0f}%) rata ${w.mean() if len(w) else 0:.2f} | kalah {len(l)} rata ${l.mean() if len(l) else 0:.2f}")
    if len(w) and len(l):
        print(f"win-rate impas dari ukuran rata-rata: {abs(l.mean()) / (w.mean() + abs(l.mean())) * 100:.0f}% (aktual {len(w) / n * 100:.0f}%)")
    return pn, daily, [len(byday[d]) for d in days]


def sim_days(rng, pool, scheme, counts, n_days, target, loss_cap):
    out, ntr, mmax = np.zeros(n_days), np.zeros(n_days), np.ones(n_days)
    big = {"kunci": 10, "wajib": 200, "wajib_tanpa_batas": 600, "martingale": 200}
    for i in range(n_days):
        pnl, t, losses, mult, mm = 0.0, 0, 0, 1.0, 1.0
        if scheme == "alami":
            t = int(rng.choice(counts))
            pnl = float(pool[rng.integers(0, len(pool), size=t)].sum())
        else:
            cap = big[scheme]
            lcap = float("inf") if scheme == "wajib_tanpa_batas" else loss_cap
            draws = pool[rng.integers(0, len(pool), size=cap)]
            for x in draws:
                x = float(x)
                if scheme == "martingale":
                    pnl += x * mult
                    mm = max(mm, mult)
                    mult = min(mult * 2.0, 64.0) if x < 0 else 1.0
                else:
                    pnl += x
                t += 1
                losses += x < 0
                if pnl >= target or pnl <= -lcap or (scheme == "kunci" and losses >= 2):
                    break
        out[i], ntr[i], mmax[i] = pnl, t, mm
    return out, ntr, mmax


def drawdown_risk(rng, daily, dd_limit, years=2000, days=250):
    idx = rng.integers(0, len(daily), size=(years, days))
    paths = np.cumsum(daily[idx], axis=1)
    peak = np.maximum.accumulate(np.concatenate([np.zeros((years, 1)), paths], axis=1), axis=1)[:, 1:]
    return float(((peak - paths).max(axis=1) >= dd_limit).mean())


def report(rng, label, pool, counts, target, loss_cap, dd_limit, n_days):
    print(f"\n##### Simulasi dari sampel '{label}' (n={len(pool)} trade, rata-rata ${pool.mean():+.3f}/trade) #####")
    print("skema                           | P(hari>=target) | rata2/hari | P(hari<=-50) | P(hari<=-100) | terburuk | trade/hari | lot maks | P(DD>=batas dlm 250 hari)")
    for scheme, name in SCHEMES:
        o, nt, mm = sim_days(rng, pool, scheme, counts, n_days, target, loss_cap)
        print(f"{name:32s}| {np.mean(o >= target) * 100:12.1f}%   | {o.mean():+9.2f}  | {np.mean(o <= -50) * 100:9.1f}%   | {np.mean(o <= -100) * 100:10.1f}%    | "
              f"{o.min():8.0f} | {nt.mean():9.1f}  | {mm.max():6.0f}x | {drawdown_risk(rng, o, dd_limit) * 100:7.1f}%")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "ototrade.db"))
    ap.add_argument("--strategy", default="quick_scalp", help="quick_scalp | lama (formula lama = strategy_mode kosong) | semua")
    ap.add_argument("--target", type=float, default=10.0)
    ap.add_argument("--balance", type=float, default=5000.0, help="dipakai untuk batas rugi harian 3%% dan batas drawdown 10%%")
    ap.add_argument("--days", type=int, default=10000, help="jumlah hari simulasi per skema")
    ap.add_argument("--seed", type=int, default=20261222)
    a = ap.parse_args()
    rows = load_trades(a.db, None if a.strategy == "semua" else a.strategy)
    if len(rows) < 5:
        raise SystemExit(f"hanya {len(rows)} trade tertutup untuk strategi '{a.strategy}': terlalu sedikit")
    print(f"=== {a.strategy}: {len(rows)} trade tertutup ===")
    pn, daily, counts = describe(rows, a.target)
    rng = np.random.default_rng(a.seed)
    report(rng, a.strategy, pn, [max(1, c) for c in counts], a.target, 0.03 * a.balance, 0.10 * a.balance, a.days)
    if daily.mean() <= 0:
        print(f"\nrata-rata harian ${daily.mean():.2f} (tidak positif): memperbesar ukuran tidak bisa membuat rata-rata menjadi +${a.target:.0f}/hari")
    else:
        k = a.target / daily.mean()
        print(f"\nrata-rata harian ${daily.mean():.2f}: butuh ukuran x{k:.2f} untuk rata-rata ${a.target:.0f}/hari (SD harian ikut x{k:.2f}: ${daily.std(ddof=1) * k:.2f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
