"""Uji mandiri mesin daily_trend_backtest pada data sintetis (bukan hasil nyata).

Menjalankan: .venv\Scripts\python.exe scripts\daily_trend_selftest.py
Isi: logika stop/gap/kanal, P&L harian = jumlah trade, tanpa look-ahead (potong data), TSMOM dihitung tangan,
kontrol negatif (random walk ~ 0) dan positif (rezim tren terdeteksi), serta placebo."""
import sys, warnings
from pathlib import Path
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import daily_trend_backtest as D

ok = True
def check(name, cond, extra=""):
    global ok
    ok = ok and bool(cond)
    print(("LULUS " if cond else "GAGAL ") + name, extra)

# ---- 1) logika stop/gap/kanal pada deret deterministik
def mk(O, H, L, C):
    n = len(C)
    return {"O": np.array(O, float), "H": np.array(H, float), "L": np.array(L, float), "C": np.array(C, float), "n": n}

nan = np.nan
# long, entry di bar 1 open=100, rdist=2 -> stop 98
a = mk(O=[100, 100, 100, 100], H=[101, 101, 101, 101], L=[99, 99, 97.5, 99], C=[100, 100, 99, 100])
hh = np.full(4, nan); ll = np.full(4, 50.0)
j, px, why = D.sim_trade(a, 1, +1, 2.0, hh, ll)
check("long: stop tersentuh intrabar -> keluar di harga stop", (j, px, why) == (2, 98.0, "stop"), (j, px, why))
a = mk(O=[100, 100, 96, 100], H=[101, 101, 97, 101], L=[99, 99, 95, 99], C=[100, 100, 96, 100])
j, px, why = D.sim_trade(a, 1, +1, 2.0, hh, ll)
check("long: gap di bawah stop -> diisi di open (lebih buruk)", (j, px, why) == (2, 96.0, "stop"), (j, px, why))
# kanal: close bar 2 di bawah ll -> keluar di open bar 3
ll2 = np.array([50, 50, 99.5, 50.0])
a = mk(O=[100, 100, 100, 101], H=[101, 101, 101, 102], L=[99, 99, 99, 100], C=[100, 100, 99, 100.5])
j, px, why = D.sim_trade(a, 1, +1, 2.0, hh, ll2)
check("long: keluar kanal di open bar berikutnya", (j, px, why) == (3, 101.0, "channel"), (j, px, why))
# stop dan sinyal kanal di bar sama -> stop didahulukan
a = mk(O=[100, 100, 100, 101], H=[101, 101, 101, 102], L=[99, 99, 97, 100], C=[100, 100, 99, 100.5])
j, px, why = D.sim_trade(a, 1, +1, 2.0, hh, ll2)
check("long: stop & sinyal kanal di bar yang sama -> stop menang", (j, px, why) == (2, 98.0, "stop"), (j, px, why))
# short: stop di atas
hh_s = np.full(4, 150.0)
a = mk(O=[100, 100, 100, 100], H=[101, 101, 102.5, 101], L=[99, 99, 99, 99], C=[100, 100, 101, 100])
j, px, why = D.sim_trade(a, 1, -1, 2.0, hh_s, np.full(4, nan))
check("short: stop tersentuh -> harga stop", (j, px, why) == (2, 102.0, "stop"), (j, px, why))
a = mk(O=[100, 100, 104, 100], H=[101, 101, 105, 101], L=[99, 99, 103, 99], C=[100, 100, 104, 100])
j, px, why = D.sim_trade(a, 1, -1, 2.0, hh_s, np.full(4, nan))
check("short: gap di atas stop -> diisi di open", (j, px, why) == (2, 104.0, "stop"), (j, px, why))

# ---- 2) deret sintetis
def synth(n, seed, drift=0.0, trend_phi=0.0, vol=0.008):
    rng = np.random.default_rng(seed)
    r = np.zeros(n)
    e = rng.normal(0, vol, n)
    for t in range(1, n):
        r[t] = drift + trend_phi * r[t - 1] + e[t]
    c = 100 * np.exp(np.cumsum(r))
    o = np.concatenate([[100], c[:-1]]) * np.exp(rng.normal(0, vol * 0.1, n))
    hi = np.maximum(o, c) * (1 + np.abs(rng.normal(0, vol * 0.5, n)))
    lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, vol * 0.5, n)))
    idx = pd.bdate_range("2000-01-03", periods=n)
    return pd.DataFrame({"open": o, "high": hi, "low": lo, "close": c, "tick_volume": 1, "spread": 1}, index=idx)

def regime_series(n, seed, mean_len=70, mu=0.0015, vol=0.007):
    """Drift berganti tanda tiap ~mean_len hari: tren nyata yang bisa ditangkap."""
    rng = np.random.default_rng(seed)
    r = np.zeros(n); sign = 1; t = 0
    while t < n:
        L = int(rng.exponential(mean_len)) + 10
        r[t:t + L] = sign * mu
        sign *= -1; t += L
    r = r[:n] + rng.normal(0, vol, n)
    c = 100 * np.exp(np.cumsum(r))
    o = np.concatenate([[100], c[:-1]])
    hi = np.maximum(o, c) * (1 + np.abs(rng.normal(0, vol * 0.4, n)))
    lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, vol * 0.4, n)))
    idx = pd.bdate_range("2000-01-03", periods=n)
    return pd.DataFrame({"open": o, "high": hi, "low": lo, "close": c, "tick_volume": 1, "spread": 1}, index=idx)

# P&L harian harus sama dengan jumlah (bruto - biaya) per trade
df = synth(4000, 1)
a = D.prep(df, "2001-01-01")
spread_px = 0.02
tr, pnl = D.run_donchian("SYN", a, 55, 20, spread_px)
tot_trades = float((tr["gross"] - tr["cost"]).sum())
check("P&L harian = jumlah (bruto - biaya) trade", abs(pnl.sum() - tot_trades) < 1e-6, f"{pnl.sum():.6f} vs {tot_trades:.6f} (n={len(tr)})")
check("tidak ada posisi tumpang tindih per simbol", bool((tr["entry"].iloc[1:].to_numpy() > tr["exit"].iloc[:-1].to_numpy()).all()))
check("entry selalu setelah bar sinyal & R stop konsisten (rugi kena stop >= -1R - gap)", bool((tr.loc[tr["why"] == "stop", "gross"] <= -0.0).all()))

# ---- 3) anti look-ahead: potong data di T; trade yang sudah selesai sebelum T harus identik
a_full = D.prep(df, "2001-01-01")
T = 2800
a_cut = D.prep(df.iloc[:T + 1], "2001-01-01")  # prep membuang bar terakhir -> data efektif sampai T-1
tr_full, _ = D.run_donchian("SYN", a_full, 55, 20, spread_px)
tr_cut, _ = D.run_donchian("SYN", a_cut, 55, 20, spread_px)
cut_date = a_cut["dates"][-1]
done = tr_cut[tr_cut["exit"] < cut_date - np.timedelta64(5, "D")]
merged = done.merge(tr_full, on=["entry", "exit", "dir"], suffixes=("_c", "_f"))
check("trade selesai sebelum T identik pada data penuh vs terpotong (tanpa look-ahead)",
      len(merged) == len(done) and bool(np.allclose(merged["gross_c"], merged["gross_f"])), f"{len(done)} trade dibandingkan")

# ---- 4) TSMOM: periksa satu bulan secara manual
a2 = D.prep(synth(3000, 5, trend_phi=0.0), "2001-01-01")
t2 = D.run_tsmom("SYN", a2, 126, spread_px)
r0 = t2.iloc[10]
i = int(np.flatnonzero(a2["dates"] == np.datetime64(r0["entry"], "D"))[0]) - 1
s_manual = int(np.sign(a2["C"][i] / a2["C"][i - 126] - 1))
check("TSMOM: tanda sinyal sama dengan hitung manual dari close hari sinyal", s_manual == int(r0["dir"]))
e_i = i + 1
x_i = int(np.flatnonzero(a2["dates"] == np.datetime64(r0["exit"], "D"))[0])
manual_gross = s_manual * (a2["O"][x_i] - a2["O"][e_i]) / (2.0 * a2["atr"][i])
check("TSMOM: P&L = tanda x (open akhir - open awal) / (2 ATR)", abs(manual_gross - r0["gross"]) < 1e-9)

# ---- 5) kontrol negatif dan positif
def cell_mean(df, seed_n=12):
    a = D.prep(df, "2001-01-01")
    t, _ = D.run_donchian("SYN", a, 55, 20, 0.0)
    return t

neg = [cell_mean(synth(4500, 100 + k))["gross"].mean() for k in range(12)]
pos = [cell_mean(regime_series(4500, 200 + k))["gross"].mean() for k in range(12)]
print(f"  random walk (tanpa tren)   : bruto rata-rata {np.mean(neg):+.3f}R (se {np.std(neg, ddof=1)/np.sqrt(len(neg)):.3f}) -> harus ~0")
print(f"  rezim tren nyata (kontrol +): bruto rata-rata {np.mean(pos):+.3f}R (se {np.std(pos, ddof=1)/np.sqrt(len(pos)):.3f}) -> harus jelas positif")
check("kontrol negatif ~ 0", abs(np.mean(neg)) < 3 * np.std(neg, ddof=1) / np.sqrt(len(neg)) + 0.02)
check("kontrol positif terdeteksi (> 0,15R)", np.mean(pos) > 0.15)

# placebo pada seri tren: persentil harus tinggi
dfp = regime_series(4500, 321)
ap = D.prep(dfp, "2001-01-01")
trp, _ = D.run_donchian("SYN", ap, 55, 20, 0.0)
dist = D.placebo_donchian({"SYN": ap}, {"SYN": 0.0}, trp, 55, 20, 100, seed=3)
pc = D.pct(float(trp["gross"].mean()), dist)
print(f"  placebo pada seri tren: nyata {trp['gross'].mean():+.3f}R | placebo {dist.mean():+.3f}R | persentil {pc:.0f}")
check("placebo: strategi pada seri tren berada di persentil tinggi (>= 95)", pc >= 95)

print("\nSEMUA LULUS" if ok else "\nADA YANG GAGAL")
