r"""Uji jujur trend-following HARIAN (D1) di 13 simbol broker.

HIPOTESIS TERPREREGISTRASI (dibekukan SEBELUM ada hasil yang dihitung; jangan diubah setelah melihat hasil.
Perubahan atau varian tambahan sesudahnya harus dilabeli "post-hoc, eksploratif" dan tidak boleh dipakai
untuk menyatakan ada edge):

Alasan: uji intraday (docs/analisis_trend_orb_long.md) menunjukkan hasil kotor ~0 dan biaya spread ~0,08R per
trade. Di timeframe harian jarak stop 10-20x lebih besar, sehingga biaya spread per trade ~0,01R. Pertanyaannya:
apakah aturan trend-following harian klasik punya ekspektasi positif setelah biaya?

Data  : bar D1 broker (hari server NY-close), bar hari berjalan dibuang. Periode PRIMER = 2010-01-01 sampai
        bar lengkap terakhir (era kuotasi elektronik; riwayat broker sebelum itu sebagian sintetis). Indikator
        dihangatkan dengan riwayat sebelum START. Periode DIPERLUAS (2000-01-01, simbol yang punya data) hanya
        kontrol ketahanan/rezim; kriteria edge di bawah dinilai pada periode PRIMER saja.
Bersih: bar Minggu mini digabung ke Senin dan bar datar volume<=5 dibuang (clean_d1), sebelum ada hasil.
Biaya : satu spread per trade (entry di Ask untuk long / exit di Ask untuk short; seri harga = Bid), memakai
        spread tipikal simbol (median 07-20 UTC pada M1 3 bulan terakhir; riwayat spread D1 tidak andal).
        Sensitivitas: biaya 2x. Swap/carry TIDAK dimodelkan (riwayat swap tidak tersedia); hanya estimasi
        stres memakai swap saat ini.
Satuan: 1R = 2 x ATR20(D1) pada hari sinyal (jarak stop).

Keluarga A, Donchian (breakout), long/short, satu posisi per simbol:
  * Sinyal pada CLOSE hari i: long bila close_i > max(high_{i-N..i-1}); short bila close_i < min(low_{i-N..i-1}).
  * Entry pada OPEN hari i+1.
  * Stop tetap 2 x ATR20 dari harga entry (aktif sejak hari entry; SL didahulukan; gap menembus stop diisi di open).
  * Exit kanal: long keluar di open berikutnya bila close < min(low 10/20/50 hari sebelumnya) (short sebaliknya).
  * Setelah exit, sinyal baru dievaluasi mulai close hari exit (tidak ada flip di open yang sama).
  * Sel (N, M): (20,10), (55,20), (100,50).
Keluarga B, momentum deret waktu (TSMOM), long/short, rebalance bulanan:
  * Pada close hari bursa terakhir bulan m: posisi = tanda dari (close / close_{L hari lalu} - 1).
  * Dipegang dari open hari bursa pertama bulan m+1 sampai open hari bursa pertama bulan m+2. Tanpa stop.
  * Sel L: 63, 126, 252 hari bursa.
Total 6 sel, SEMUA dilaporkan; tidak ada pemilihan pemenang.

Kriteria "edge ditemukan" (semua harus terpenuhi untuk SATU sel yang sama):
  1. Ekspektasi netto > 0 dengan t klaster-bulanan (per bulan entry, antar-simbol) >= 2,64 (Bonferroni 6 sel,
     dua sisi 5%) DAN t deret P&L portofolio bulanan (semua simbol dijumlah) >= 2,64.
  2. Positif di paruh pertama DAN paruh kedua periode (kronologis).
  3. Persentil >= 95 terhadap placebo (entri/tanda acak dengan campuran long/short per simbol yang sama,
     membandingkan hasil kotor) sehingga bukan sekadar drift pasar.
  4. Tetap positif pada biaya 2x.
  5. Tetap positif bila simbol terbaik dikeluarkan.
Bila tidak ada sel yang lolos semua: kesimpulan = "tidak ada edge yang terbukti".

    .venv\Scripts\python.exe scripts\daily_trend_backtest.py --daily daily13.pkl --long long13.pkl --start 2010-01-01
"""
from __future__ import annotations

import argparse
import math
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

STOP_ATR = 2.0
ATR_LEN = 20
DONCHIAN_CELLS = ((20, 10), (55, 20), (100, 50))
TSMOM_LOOKBACKS = (63, 126, 252)
MAX_HOLD = 750  # hari bursa; pengaman, jarang tercapai
T_BONF = 2.64   # Bonferroni 6 sel, dua sisi 5%


# --------------------------------------------------------------------------- data
def typical_spread_price(long_path: str | None, daily: dict) -> dict[str, float]:
    """Spread tipikal per simbol dalam satuan HARGA (median 07-20 UTC dari M1 pada long13.pkl)."""
    out: dict[str, float] = {}
    if long_path and Path(long_path).exists():
        lp = pickle.load(open(long_path, "rb"))
        for s, e in lp.items():
            m1 = e.get("M1")
            if m1 is None or not len(m1):
                continue
            h = m1.index.hour
            sel = m1["spread"][(h >= 7) & (h < 20)]
            pts = float(sel.median()) if len(sel) else float(m1["spread"].median())
            out[s] = pts * float(e["point"])
    for s, e in daily.items():  # cadangan: median spread D1 terakhir 250 bar
        if s not in out:
            out[s] = float(e["D1"]["spread"].tail(250).median()) * float(e["point"])
    return out


def clean_d1(d1: pd.DataFrame) -> pd.DataFrame:
    """Pembersihan data (diputuskan sebelum ada hasil): (1) broker sempat membuat bar Minggu mini (FX 2015-2016,
    indeks 2013-2018, volume 200-500 tick vs puluhan ribu pada Senin); digabung ke bar berikutnya (open Minggu,
    high/low gabungan, close hari berikutnya) supaya ATR dan kanal tidak terdistorsi. (2) bar datar O=H=L=C dengan
    volume <= 5 (hari libur/lubang data) dibuang."""
    d = d1.sort_index()
    d = d[~d.index.duplicated(keep="first")].copy()
    sun = np.flatnonzero(d.index.dayofweek == 6)
    drop = []
    for k in sun:
        if k + 1 >= len(d):
            drop.append(k)
            continue
        d.iloc[k + 1, d.columns.get_loc("open")] = d.iloc[k]["open"]
        d.iloc[k + 1, d.columns.get_loc("high")] = max(d.iloc[k]["high"], d.iloc[k + 1]["high"])
        d.iloc[k + 1, d.columns.get_loc("low")] = min(d.iloc[k]["low"], d.iloc[k + 1]["low"])
        d.iloc[k + 1, d.columns.get_loc("tick_volume")] = d.iloc[k]["tick_volume"] + d.iloc[k + 1]["tick_volume"]
        drop.append(k)
    d = d.drop(d.index[drop])
    flat = (d["open"] == d["high"]) & (d["high"] == d["low"]) & (d["low"] == d["close"]) & (d["tick_volume"] <= 5)
    return d[~flat]


def prep(d1: pd.DataFrame, start: str) -> dict:
    d = clean_d1(d1)
    d = d.iloc[:-1]  # bar hari berjalan belum lengkap
    d = d[(d["high"] > 0) & (d["low"] > 0) & (d["close"] > 0) & (d["open"] > 0)]
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    prev = np.concatenate([[C[0]], C[:-1]])
    tr = np.maximum.reduce([H - L, np.abs(H - prev), np.abs(L - prev)])
    atr = pd.Series(tr).ewm(alpha=1.0 / ATR_LEN, adjust=False).mean().to_numpy()
    dates = d.index.to_numpy().astype("datetime64[D]")
    start_idx = int(np.searchsorted(dates, np.datetime64(start)))
    return {"O": O, "H": H, "L": L, "C": C, "atr": atr, "dates": dates, "start_idx": start_idx, "n": len(C)}


def channels(a: dict, n: int, m: int):
    Hs, Ls = pd.Series(a["H"]), pd.Series(a["L"])
    return (Hs.rolling(n).max().shift(1).to_numpy(), Ls.rolling(n).min().shift(1).to_numpy(),
            Hs.rolling(m).max().shift(1).to_numpy(), Ls.rolling(m).min().shift(1).to_numpy())


# --------------------------------------------------------------------------- Donchian
def sim_trade(a: dict, ei: int, d: int, rdist: float, hh_m: np.ndarray, ll_m: np.ndarray, w: int = MAX_HOLD,
              sdist: float | None = None):
    """Simulasi satu trade dari entry di open bar ei. Return (indeks exit, harga exit, alasan).
    rdist = satuan R (2 ATR); sdist = jarak stop (default = rdist; np.inf = tanpa stop)."""
    O, H, L, C = a["O"], a["H"], a["L"], a["C"]
    n = a["n"]
    entry = O[ei]
    stop = entry - d * (rdist if sdist is None else sdist)
    end = min(n, ei + w)
    j0 = ei
    while j0 < end:
        j1 = min(end, j0 + 64)
        if d > 0:
            sh = L[j0:j1] <= stop
            ch = C[j0:j1] < ll_m[j0:j1]
        else:
            sh = H[j0:j1] >= stop
            ch = C[j0:j1] > hh_m[j0:j1]
        s_idx = int(sh.argmax()) if sh.any() else -1
        c_idx = int(ch.argmax()) if ch.any() else -1
        if s_idx >= 0 and (c_idx < 0 or s_idx <= c_idx):
            j = j0 + s_idx
            px = min(O[j], stop) if d > 0 else max(O[j], stop)
            return j, float(px), "stop"
        if c_idx >= 0:
            j = j0 + c_idx + 1
            if j >= n:
                return n - 1, float(C[n - 1]), "end"
            return j, float(O[j]), "channel"
        j0 = j1
    j = end - 1
    return j, float(C[j]), ("maxhold" if end - ei >= w else "end")


def trade_marks(a: dict, ei: int, xi: int, d: int, rdist: float, xpx: float) -> np.ndarray:
    """Nilai posisi (dalam R, sebelum biaya) pada akhir tiap hari ei..xi; hari xi = nilai saat exit."""
    entry = a["O"][ei]
    marks = d * (a["C"][ei:xi + 1] - entry) / rdist
    marks[-1] = d * (xpx - entry) / rdist
    return marks


def run_donchian(sym: str, a: dict, n_in: int, m_out: int, spread_px: float, with_pnl: bool = True,
                 stop_mult: float = STOP_ATR):
    hh_n, ll_n, hh_m, ll_m = channels(a, n_in, m_out)
    C, O, atr, n = a["C"], a["O"], a["atr"], a["n"]
    pnl = np.zeros(n)
    rows = []
    i = max(a["start_idx"] - 1, n_in + 2 * ATR_LEN)
    while i < n - 1:
        c = C[i]
        d = 1 if (np.isfinite(hh_n[i]) and c > hh_n[i]) else (-1 if (np.isfinite(ll_n[i]) and c < ll_n[i]) else 0)
        if d == 0 or not (atr[i] > 0):
            i += 1
            continue
        ei = i + 1
        rdist = STOP_ATR * atr[i]
        sdist = stop_mult * atr[i] if stop_mult > 0 else np.inf
        xi, xpx, why = sim_trade(a, ei, d, rdist, hh_m, ll_m, sdist=sdist)
        gross = d * (xpx - O[ei]) / rdist
        cost = spread_px / rdist
        rows.append((sym, a["dates"][ei], a["dates"][xi], d, gross, cost, xi - ei + 1, why, rdist, O[ei]))
        if with_pnl:
            mk = trade_marks(a, ei, xi, d, rdist, xpx)
            seg = np.diff(np.concatenate([[0.0], mk]))
            seg[0] -= cost
            pnl[ei:xi + 1] += seg
        i = xi
    cols = ["symbol", "entry", "exit", "dir", "gross", "cost", "bars", "why", "rdist", "entry_px"]
    return pd.DataFrame(rows, columns=cols), pnl


# --------------------------------------------------------------------------- TSMOM
def run_tsmom(sym: str, a: dict, lb: int, spread_px: float):
    dates, C, O, atr, n = a["dates"], a["C"], a["O"], a["atr"], a["n"]
    months = dates.astype("datetime64[M]")
    last = np.flatnonzero(months[1:] != months[:-1])  # indeks hari bursa terakhir tiap bulan
    rows = []
    prev = 0
    run_id = 0
    for k in range(len(last) - 1):
        i = last[k]
        if i < max(lb, 2 * ATR_LEN) or i + 1 < a["start_idx"]:
            continue
        s = int(np.sign(C[i] / C[i - lb] - 1.0))
        if s == 0:
            continue
        e, x = i + 1, last[k + 1] + 1
        if x >= n:
            break
        rdist = STOP_ATR * atr[i]
        if s != prev:
            run_id += 1
        cost = (spread_px / rdist) if s != prev else 0.0
        rows.append((sym, dates[e], dates[x], s, s * (O[x] - O[e]) / rdist, cost, int(x - e), "month", rdist, O[e], run_id))
        prev = s
    cols = ["symbol", "entry", "exit", "dir", "gross", "cost", "bars", "why", "rdist", "entry_px", "run"]
    return pd.DataFrame(rows, columns=cols)


# --------------------------------------------------------------------------- statistik
def cluster_t(r: np.ndarray, key: np.ndarray) -> float:
    r = np.asarray(r, float)
    n = len(r)
    if n < 3:
        return 0.0
    e = r - r.mean()
    s = pd.Series(e).groupby(np.asarray(key)).sum().to_numpy()
    se = math.sqrt(float((s ** 2).sum())) / n
    return float(r.mean() / se) if se > 0 else 0.0


def month_key(dates: pd.Series) -> np.ndarray:
    m = pd.to_datetime(dates).dt
    return (m.year * 12 + m.month).to_numpy()


def max_drawdown(cum: np.ndarray) -> float:
    peak = np.maximum.accumulate(cum)
    return float((peak - cum).max()) if len(cum) else 0.0


def monthly_series(daily: pd.Series) -> pd.Series:
    return daily.groupby([daily.index.year, daily.index.month]).sum()


def port_stats(daily: pd.Series) -> dict:
    mon = monthly_series(daily)
    sd = mon.std(ddof=1)
    sharpe = float(mon.mean() / sd * math.sqrt(12)) if sd > 0 else 0.0
    t = float(mon.mean() / (sd / math.sqrt(len(mon)))) if sd > 0 else 0.0
    yrs = len(daily) / 252.0
    return {"sharpe": sharpe, "t_month": t, "R_per_year": float(daily.sum() / yrs) if yrs else 0.0,
            "mdd": max_drawdown(daily.cumsum().to_numpy()), "months": int(len(mon))}


def build_daily(pnls: dict[str, np.ndarray], arrs: dict[str, dict], start: str) -> pd.Series:
    """Gabungkan P&L harian tiap simbol ke kalender global (hari bursa gabungan)."""
    parts = []
    for s, p in pnls.items():
        parts.append(pd.Series(p, index=pd.DatetimeIndex(arrs[s]["dates"])))
    df = pd.concat(parts, axis=1).fillna(0.0)
    out = df.sum(axis=1)
    return out[out.index >= pd.Timestamp(start)]


def table_row(label: str, tr: pd.DataFrame, ps: dict | None) -> str:
    net = (tr["gross"] - tr["cost"]).to_numpy()
    key = month_key(tr["entry"])
    half = tr["entry"].sort_values().iloc[len(tr) // 2]
    first = (tr["entry"] <= half).to_numpy()
    h1 = float(net[first].mean()) if first.any() else float("nan")
    h2 = float(net[~first].mean()) if (~first).any() else float("nan")
    s = (f"{label:14s} {len(tr):6d} {(net > 0).mean() * 100:5.1f} {tr['gross'].mean():+7.3f} {net.mean():+7.3f} "
         f"{(tr['gross'] - 2 * tr['cost']).mean():+7.3f} {cluster_t(net, key):+6.2f} {h1:+7.3f} {h2:+7.3f} "
         f"{tr['bars'].mean():6.1f}")
    if ps is not None:
        s += f" {ps['sharpe']:+6.2f} {ps['t_month']:+6.2f} {ps['R_per_year']:+7.1f} {ps['mdd']:7.1f}"
    return s


HEAD = (f"{'sel':14s} {'n':>6s} {'WR%':>5s} {'brutto':>7s} {'netto':>7s} {'2xbiaya':>7s} {'t-bln':>6s} "
        f"{'paruh1':>7s} {'paruh2':>7s} {'hari':>6s}")
HEAD_P = f" {'Sharpe':>6s} {'t-port':>6s} {'R/thn':>7s} {'MDD(R)':>7s}"


def breakdown(tr: pd.DataFrame) -> list[str]:
    net = tr["gross"] - tr["cost"]
    out = []
    side = tr.assign(net=net).groupby("dir")["net"].agg(["count", "mean"])
    out.append("  arah: " + ", ".join(f"{'long' if k > 0 else 'short'}:{int(v['count'])}x{v['mean']:+.3f}" for k, v in side.iterrows()))
    yr = tr.assign(net=net, y=pd.to_datetime(tr["entry"]).dt.year).groupby("y")["net"].agg(["count", "mean"])
    out.append("  tahun: " + " ".join(f"{int(y)}:{int(v['count'])}/{v['mean']:+.2f}" for y, v in yr.iterrows()))
    sy = tr.assign(net=net).groupby("symbol")["net"].agg(["count", "mean", "sum"]).sort_values("mean", ascending=False)
    out.append("  simbol: " + " ".join(f"{k}:{int(v['count'])}/{v['mean']:+.2f}" for k, v in sy.iterrows()))
    best = sy.index[0]
    rest = tr[tr["symbol"] != best]
    out.append(f"  tanpa simbol terbaik ({best}): netto {(rest['gross'] - rest['cost']).mean():+.3f} (n={len(rest)}, "
               f"t-bln {cluster_t((rest['gross'] - rest['cost']).to_numpy(), month_key(rest['entry'])):+.2f})")
    return out


# --------------------------------------------------------------------------- placebo
def placebo_donchian(arrs: dict, spreads: dict, tr: pd.DataFrame, n_in: int, m_out: int, reps: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    plan = []
    for s, g in tr.groupby("symbol"):
        a = arrs[s]
        _, _, hh_m, ll_m = channels(a, n_in, m_out)
        pool = np.arange(max(a["start_idx"] - 1, n_in + 2 * ATR_LEN), a["n"] - 2)
        dirs = np.concatenate([np.ones(int((g["dir"] > 0).sum())), -np.ones(int((g["dir"] < 0).sum()))]).astype(int)
        plan.append((a, hh_m, ll_m, pool, dirs))
    means = np.empty(reps)
    for b in range(reps):
        tot, cnt = 0.0, 0
        for a, hh_m, ll_m, pool, dirs in plan:
            pick = rng.choice(pool, size=len(dirs), replace=True)
            for i, d in zip(pick, dirs):
                rdist = STOP_ATR * a["atr"][i]
                if not (rdist > 0):
                    continue
                xi, xpx, _ = sim_trade(a, int(i) + 1, int(d), rdist, hh_m, ll_m)
                tot += d * (xpx - a["O"][i + 1]) / rdist
                cnt += 1
        means[b] = tot / max(cnt, 1)
    return means


def placebo_tsmom(tr: pd.DataFrame, reps: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    unit = (tr["gross"] * tr["dir"]).to_numpy()  # P&L posisi long per unit R (tanda dibalik kembali)
    f = tr.groupby("symbol")["dir"].transform(lambda x: (x > 0).mean()).to_numpy()
    signs = np.where(rng.random((reps, len(unit))) < f, 1.0, -1.0)
    return (signs * unit).mean(axis=1)


def pct(real: float, dist: np.ndarray) -> float:
    return float((dist < real).mean() * 100)


# --------------------------------------------------------------------------- swap (stres)
def swap_price_per_day(meta: dict, entry_px: float, d: int) -> float | None:
    """Swap per hari kalender dalam satuan harga (negatif = biaya) memakai nilai SAAT INI.
    Mode MT5: 0 nonaktif, 1 poin, 5/6 bunga tahunan (% dari harga, tahun 360 hari). Mode uang (2,3,4,7,8): tidak dihitung."""
    mode = meta["swap_mode"]
    sw = meta["swap_long"] if d > 0 else meta["swap_short"]
    if mode == 0 and sw == 0:
        return 0.0
    if mode in (0, 1):  # terminal ini melaporkan mode 0 walau nilai swap bukan nol: diasumsikan poin
        return sw * meta["point"]
    if mode in (5, 6):
        return entry_px * sw / 100.0 / 360.0
    return None


def swap_stress(tr: pd.DataFrame, meta: dict) -> tuple[float | None, int, int]:
    """Biaya swap rata-rata per trade (R); positif = biaya. Hanya untuk estimasi stres (swap historis tidak ada)."""
    tot, cnt, skipped = 0.0, 0, 0
    for s, g in tr.groupby("symbol"):
        m = meta.get(s)
        for d, e, x, rd, px in zip(g["dir"], g["entry"], g["exit"], g["rdist"], g["entry_px"]):
            per_day = swap_price_per_day(m, float(px), int(d)) if m else None
            if per_day is None:
                skipped += 1
                continue
            days = float((x - e).days)
            tot += -per_day * days / rd
            cnt += 1
    return (tot / cnt if cnt else None), cnt, skipped


# --------------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--daily", required=True)
    ap.add_argument("--long", default="", help="long13.pkl untuk spread tipikal")
    ap.add_argument("--start", required=True)
    ap.add_argument("--reps", type=int, default=300)
    ap.add_argument("--dump", default="")
    ap.add_argument("--symbols", default="")
    ap.add_argument("--stop-mult", type=float, default=STOP_ATR,
                    help="eksploratif: jarak stop Donchian dalam ATR (0 = tanpa stop); satuan R tetap 2 ATR. Default = terprareg.")
    ap.add_argument("--table-only", action="store_true", help="hanya tabel Donchian (tanpa TSMOM/placebo/rincian)")
    args = ap.parse_args()
    daily = pickle.load(open(args.daily, "rb"))
    if args.symbols:
        keep = set(args.symbols.split(","))
        daily = {k: v for k, v in daily.items() if k in keep}
    spreads = typical_spread_price(args.long or None, daily)
    arrs = {s: prep(e["D1"], args.start) for s, e in daily.items()}
    meta = {s: {k: v for k, v in e.items() if k != "D1"} for s, e in daily.items()}
    first = {s: str(arrs[s]["dates"][arrs[s]["start_idx"]])[:10] for s in arrs}
    print("simbol, awal data uji:", first)
    if args.stop_mult != STOP_ATR:
        print(f"!! EKSPLORATIF: jarak stop = {'tanpa stop' if args.stop_mult <= 0 else str(args.stop_mult) + ' ATR'} (terprareg: {STOP_ATR} ATR)")
    print("spread tipikal (harga):", {s: round(v, 6) for s, v in spreads.items()})
    results: dict[str, pd.DataFrame] = {}
    monthly: dict[str, pd.Series] = {}
    print("\n" + HEAD + HEAD_P)
    # --- Donchian
    for n_in, m_out in DONCHIAN_CELLS:
        label = f"DON{n_in}/{m_out}"
        trs, pn = [], {}
        for s, a in arrs.items():
            t, p = run_donchian(s, a, n_in, m_out, spreads[s], stop_mult=args.stop_mult)
            trs.append(t)
            pn[s] = p
        tr = pd.concat(trs, ignore_index=True)
        results[label] = tr
        dly = build_daily(pn, arrs, args.start)
        monthly[label] = dly.groupby(dly.index.to_period("M")).sum()
        ps = port_stats(dly)
        print(table_row(label, tr, ps), flush=True)
    if args.table_only:
        return
    # --- TSMOM
    for lb in TSMOM_LOOKBACKS:
        label = f"TSMOM{lb}"
        tr = pd.concat([run_tsmom(s, a, lb, spreads[s]) for s, a in arrs.items()], ignore_index=True)
        results[label] = tr
        # deret portofolio bulanan: jumlah P&L bersih semua simbol pada bulan pegangan
        net = (tr["gross"] - tr["cost"]).groupby(pd.to_datetime(tr["entry"]).dt.to_period("M")).sum()
        monthly[label] = net
        sd = net.std(ddof=1)
        ps = {"sharpe": float(net.mean() / sd * math.sqrt(12)) if sd > 0 else 0.0,
              "t_month": float(net.mean() / (sd / math.sqrt(len(net)))) if sd > 0 else 0.0,
              "R_per_year": float(net.sum() / (len(net) / 12.0)), "mdd": max_drawdown(net.cumsum().to_numpy())}
        print(table_row(label, tr, ps), flush=True)
    # --- agregat keluarga (deskriptif; ditambahkan setelah melihat hasil primer, memuat SEMUA sel berbobot sama)
    fam = pd.concat(monthly, axis=1).fillna(0.0)
    print("\n=== AGREGAT KELUARGA (rata-rata deret P&L bulanan portofolio; semua sel bobot sama)")
    for name, cols in (("semua 6 sel", list(fam.columns)), ("Donchian (3)", [c for c in fam.columns if c.startswith("DON")]),
                       ("TSMOM (3)", [c for c in fam.columns if c.startswith("TSMOM")])):
        ser = fam[cols].mean(axis=1)
        sd = ser.std(ddof=1)
        t = float(ser.mean() / (sd / math.sqrt(len(ser)))) if sd > 0 else 0.0
        sh = float(ser.mean() / sd * math.sqrt(12)) if sd > 0 else 0.0
        h = len(ser) // 2
        print(f"  {name:13s} bulan={len(ser)} rata2={ser.mean():+.3f}R/bln  Sharpe={sh:+.2f}  t={t:+.2f}  "
              f"paruh1={ser.iloc[:h].mean():+.3f} paruh2={ser.iloc[h:].mean():+.3f}  R/thn={ser.mean() * 12:+.1f}  MDD={max_drawdown(ser.cumsum().to_numpy()):.1f}R")
    corr = fam.corr().round(2)
    print("  korelasi antar-sel (deret bulanan):")
    print("   " + corr.to_string().replace("\n", "\n   "))
    # --- rincian + kontrol
    for label, tr in results.items():
        print(f"\n=== {label}")
        for line in breakdown(tr):
            print(line)
        real_g = float(tr["gross"].mean())
        if label.startswith("TSMOM"):
            print(f"  referensi selalu-long tanpa sinyal (risiko sama): {float((tr['gross'] * tr['dir']).mean()):+.3f}R per segmen bulanan")
        if label.startswith("DON"):
            n_in, m_out = (int(x) for x in label[3:].split("/"))
            dist = placebo_donchian(arrs, spreads, tr, n_in, m_out, args.reps, seed=7)
        else:
            dist = placebo_tsmom(tr, 5000, seed=7)
        print(f"  placebo (hasil kotor, campuran long/short sama): nyata {real_g:+.3f} | placebo rata2 {dist.mean():+.3f} "
              f"(5%-95%: {np.percentile(dist, 5):+.3f}..{np.percentile(dist, 95):+.3f}) | persentil {pct(real_g, dist):.0f}")
        sw, c, sk = swap_stress(tr, meta)
        modes = sorted({m["swap_mode"] for m in meta.values()})
        print(f"  stres swap saat ini: {'n/a' if sw is None else format(sw, '+.3f') + 'R per trade'} "
              f"(biaya positif; {c} trade dihitung, {sk} dilewati; mode swap terminal: {modes})")
    if args.dump:
        Path(args.dump).mkdir(parents=True, exist_ok=True)
        for label, tr in results.items():
            tr.to_pickle(str(Path(args.dump) / f"{label.replace('/', '_')}.pkl"))


if __name__ == "__main__":
    main()
