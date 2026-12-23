r"""Turnamen indikator populer: indikator mana yang paling banyak untung SETELAH biaya? (baca-saja, offline)

Pertanyaan pengguna: "pilih indikator yang paling banyak untung berdasarkan riset dan media daring".
Media daring tidak punya backtest yang bisa dipercaya (lihat docs/target_harian_dan_indikator.md), jadi
daftar kandidat diambil dari indikator yang paling sering disebut media, lalu diuji di data broker sendiri.

HIPOTESIS DAN GRID DIBEKUKAN SEBELUM DIJALANKAN (25 konfigurasi, tidak ditambah setelah melihat hasil):
  tren     : EMA 9/21, 20/50, 50/200 | MACD 12-26-9 (silang sinyal; filter garis nol) | Supertrend 10x3, 10x2,
             14x3, 7x3 | Parabolic SAR 0.02/0.2, 0.01/0.1 | ADX/DI 14 (>25, >20) | Ichimoku 9-26-52 |
             Donchian 20, 55 | Heikin-Ashi + EMA50
  balik    : RSI14 30/70, RSI14 20/80 | RSI2 10/90 + EMA200 | Bollinger 20x2 fade | Stochastic 14-3-3
  gabungan : bollinger breakout 20x2 | tren EMA20/50 + pullback RSI14 | tren + sentuh Bollinger + RSI (resep "scalping" media)

ATURAN UJI (sama untuk semua):
  * Sinyal dihitung dari bar yang SUDAH tutup (tanpa mengintip); posisi dibuka di OPEN bar berikutnya.
  * Biaya = 1 spread bolak-balik per trade (spread kolom bar historis; spread 0 diganti median jam itu).
  * Posisi per konfigurasi: state (+1/0/-1). Keluar saat kondisi sinyal berakhir/berbalik; mean-reversion
    punya batas tahan 24 bar. Swap TIDAK dimodelkan (pesimis untuk yang ditahan lama: lihat pemisahan long/short).
  * H1: data 2011 -> 2026, 24 jam. M15 dan M5: hanya jam 07-20 UTC (sesi bot), tanpa bawa posisi semalam.
  * Satuan hasil: ATR14 pada bar sinyal ("ATR per trade"). Deret mingguan portofolio = jumlah hasil trade yang
    ditutup minggu itu / 13 simbol. t-stat dari deret mingguan.
  * Koreksi multiple testing: White Reality Check (bootstrap stasioner, blok rata-rata 8 minggu) per time frame,
    plus Bonferroni x3 antar time frame. Penemuan = paruh awal, validasi = paruh akhir (60/40 menurut waktu).
  * Semua simbol dinilai pada jendela waktu yang sama (irisan data semua simbol); statistik per trade dan t-stat memakai
    trade yang ditutup di jendela itu.

CATATAN KEJUJURAN: pengujian khusus XAUUSD (25 konfigurasi pada satu simbol) adalah analisis tambahan, bukan bagian dari
grid beku. Aturan "RC kedua hanya untuk konfigurasi >= 50 trade" (MIN_TRADES_RC) ditambahkan SETELAH hasil pertama terlihat,
karena satu konfigurasi dengan 11 trade menguasai statistik maksimum; kedua p-value dilaporkan. Kolom MDE (keunggulan bersih
per trade yang terdeteksi dengan daya 80%) dan pemotongan jendela juga ditambahkan setelah putaran pertama; tidak ada
konfigurasi yang ditambah, dibuang, atau diubah parameternya.

    .venv\Scripts\python.exe scripts\indicator_tournament.py --data <long13.pkl> [--tfs H1,M15,M5]
    .venv\Scripts\python.exe scripts\indicator_tournament.py --selftest
"""
from __future__ import annotations

import argparse
import ctypes
import os
import pickle
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SYMBOLS13 = ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD", "AUDUSD", "USDCAD", "NZDUSD",
             "EURJPY", "GBPJPY", "XAGUSD", "US500", "US30", "DE40"]
H1_START = pd.Timestamp("2011-01-01")
SESSION = (7, 20)          # jam UTC untuk M15/M5 (sesi quick_scalp)
WARM = 300                 # bar pemanasan indikator
MAX_HOLD = 24              # batas tahan (bar) untuk strategi balik arah
TF_ORDER = ["H1", "M15", "M5"]


def lower_priority() -> None:
    try:
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:  # noqa: BLE001
        pass


# ----------------------------------------------------------------------------- indikator
def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def rma(x, n):
    return pd.Series(x).ewm(alpha=1.0 / n, adjust=False).mean().to_numpy()


def sma(x, n):
    return pd.Series(x).rolling(n).mean().to_numpy()


def rmax(x, n):
    return pd.Series(x).rolling(n).max().to_numpy()


def rmin(x, n):
    return pd.Series(x).rolling(n).min().to_numpy()


def true_range(h, l, c):
    pc = np.r_[c[0], c[:-1]]
    return np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))


def rsi_calc(c, n):
    d = np.diff(c, prepend=c[0])
    up, dn = rma(np.maximum(d, 0.0), n), rma(np.maximum(-d, 0.0), n)
    return np.where(dn > 0, 100.0 - 100.0 / (1.0 + up / np.where(dn > 0, dn, 1.0)), 100.0)


def adx_di(h, l, c, n=14):
    up = h - np.r_[h[0], h[:-1]]
    dn = np.r_[l[0], l[:-1]] - l
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    a = np.maximum(rma(true_range(h, l, c), n), 1e-12)
    pdi, mdi = 100.0 * rma(pdm, n) / a, 100.0 * rma(mdm, n) / a
    dx = 100.0 * np.abs(pdi - mdi) / np.maximum(pdi + mdi, 1e-12)
    return pdi, mdi, rma(dx, n)


def supertrend_dir(h, l, c, n, m):
    a = rma(true_range(h, l, c), n)
    hl2 = (h + l) / 2.0
    upper, lower = (hl2 + m * a).tolist(), (hl2 - m * a).tolist()
    cl = c.tolist()
    size = len(cl)
    fu, fl = upper[:], lower[:]
    d = [1.0] * size
    for i in range(1, size):
        fu[i] = upper[i] if (upper[i] < fu[i - 1] or cl[i - 1] > fu[i - 1]) else fu[i - 1]
        fl[i] = lower[i] if (lower[i] > fl[i - 1] or cl[i - 1] < fl[i - 1]) else fl[i - 1]
        if d[i - 1] < 0:
            d[i] = 1.0 if cl[i] > fu[i] else -1.0
        else:
            d[i] = -1.0 if cl[i] < fl[i] else 1.0
    return np.array(d)


def psar_dir(h, l, af0, afmax):
    hh, ll = h.tolist(), l.tolist()
    size = len(hh)
    long_ = size > 1 and hh[1] >= hh[0]
    sar = ll[0] if long_ else hh[0]
    ep = hh[0] if long_ else ll[0]
    af = af0
    out = [1.0 if long_ else -1.0] * size
    for i in range(1, size):
        sar = sar + af * (ep - sar)
        if long_:
            sar = min(sar, ll[i - 1], ll[i - 2] if i >= 2 else ll[i - 1])
            if ll[i] < sar:
                long_, sar, ep, af = False, ep, ll[i], af0
            elif hh[i] > ep:
                ep, af = hh[i], min(af + af0, afmax)
        else:
            sar = max(sar, hh[i - 1], hh[i - 2] if i >= 2 else hh[i - 1])
            if hh[i] > sar:
                long_, sar, ep, af = True, ep, hh[i], af0
            elif ll[i] < ep:
                ep, af = ll[i], min(af + af0, afmax)
        out[i] = 1.0 if long_ else -1.0
    return np.array(out)


class Ind:
    """Indikator dengan memo per (simbol, time frame)."""

    def __init__(self, o, h, l, c):
        self.o, self.h, self.l, self.c = o, h, l, c
        self._m: dict = {}

    def memo(self, key, fn):
        if key not in self._m:
            self._m[key] = fn()
        return self._m[key]

    def ema(self, n):
        return self.memo(("ema", n), lambda: ema(self.c, n))

    def rsi(self, n):
        return self.memo(("rsi", n), lambda: rsi_calc(self.c, n))

    def atr(self, n=14):
        return self.memo(("atr", n), lambda: rma(true_range(self.h, self.l, self.c), n))

    def bb(self, n=20, k=2.0):
        def f():
            mid = sma(self.c, n)
            sd = pd.Series(self.c).rolling(n).std(ddof=0).to_numpy()
            return mid, mid + k * sd, mid - k * sd
        return self.memo(("bb", n, k), f)


# ----------------------------------------------------------------------------- posisi dari sinyal
def _state(on, off):
    s = np.where(on, 1.0, np.where(off, 0.0, np.nan))
    return pd.Series(s).ffill().fillna(0.0).to_numpy()


def cap_hold(pos, n):
    chg = np.r_[True, pos[1:] != pos[:-1]]
    idx = np.arange(len(pos))
    start = np.maximum.accumulate(np.where(chg, idx, 0))
    return np.where(idx - start < n, pos, 0.0)


def events_pos(lon, loff, son, soff, hold=MAX_HOLD):
    lg, sh = _state(lon, loff), _state(son, soff)
    pos = lg - sh
    pos[(lg == 1) & (sh == 1)] = 0.0
    return cap_hold(pos, hold) if hold else pos


def f_ema(f, s):
    return lambda I: np.sign(I.ema(f) - I.ema(s))


def f_macd(zero):
    def fn(I):
        m = I.ema(12) - I.ema(26)
        sg = ema(m, 9)
        if not zero:
            return np.sign(m - sg)
        return np.where((m > 0) & (m > sg), 1.0, np.where((m < 0) & (m < sg), -1.0, 0.0))
    return fn


def f_adx(thr):
    def fn(I):
        pdi, mdi, adx = adx_di(I.h, I.l, I.c, 14)
        return np.where((adx > thr) & (pdi > mdi), 1.0, np.where((adx > thr) & (mdi > pdi), -1.0, 0.0))
    return fn


def f_ichi(I):
    h, l, c = I.h, I.l, I.c
    ten = (rmax(h, 9) + rmin(l, 9)) / 2.0
    kij = (rmax(h, 26) + rmin(l, 26)) / 2.0
    sa = pd.Series((ten + kij) / 2.0).shift(26).to_numpy()
    sb = pd.Series((rmax(h, 52) + rmin(l, 52)) / 2.0).shift(26).to_numpy()
    top, bot = np.fmax(sa, sb), np.fmin(sa, sb)
    return np.where((c > top) & (ten > kij), 1.0, np.where((c < bot) & (ten < kij), -1.0, 0.0))


def f_donchian(n):
    def fn(I):
        hh = pd.Series(rmax(I.h, n)).shift(1).to_numpy()
        ll = pd.Series(rmin(I.l, n)).shift(1).to_numpy()
        s = np.where(I.c > hh, 1.0, np.where(I.c < ll, -1.0, np.nan))
        return pd.Series(s).ffill().fillna(0.0).to_numpy()
    return fn


def f_ha(I):
    hac = (I.o + I.h + I.l + I.c) / 4.0
    hao = pd.Series(hac).shift(1).ewm(alpha=0.5, adjust=False).mean().to_numpy()
    e = I.ema(50)
    return np.where((hac > hao) & (I.c > e), 1.0, np.where((hac < hao) & (I.c < e), -1.0, 0.0))


def f_rsi_mr(lo, hi):
    def fn(I):
        r = I.rsi(14)
        return events_pos(r < lo, r > 50, r > hi, r < 50)
    return fn


def f_rsi2(I):
    r, e = I.rsi(2), I.ema(200)
    return events_pos((r < 10) & (I.c > e), r > 60, (r > 90) & (I.c < e), r < 40)


def f_bb(fade):
    def fn(I):
        mid, up, lo = I.bb(20, 2.0)
        c = I.c
        if fade:
            return events_pos(c < lo, c > mid, c > up, c < mid)
        return events_pos(c > up, c < mid, c < lo, c > mid, hold=0)
    return fn


def f_stoch(I):
    hh, ll = rmax(I.h, 14), rmin(I.l, 14)
    raw = 100.0 * (I.c - ll) / np.maximum(hh - ll, 1e-12)
    k = sma(raw, 3)
    d = sma(k, 3)
    kp, dp = np.r_[np.nan, k[:-1]], np.r_[np.nan, d[:-1]]
    return events_pos((k > d) & (kp <= dp) & (k < 20), k > 80, (k < d) & (kp >= dp) & (k > 80), k < 20)


def f_combo_rsi(I):
    r = I.rsi(14)
    e20, e50 = I.ema(20), I.ema(50)
    up, dn = (e20 > e50) & (I.c > e50), (e20 < e50) & (I.c < e50)
    return events_pos(up & (r < 40), (r > 60) | ~(e20 > e50), dn & (r > 60), (r < 40) | ~(e20 < e50))


def f_combo_bb(I):
    r = I.rsi(14)
    mid, up_b, lo_b = I.bb(20, 2.0)
    e20, e50 = I.ema(20), I.ema(50)
    return events_pos((e20 > e50) & (I.c < lo_b) & (r < 35), I.c > mid, (e20 < e50) & (I.c > up_b) & (r > 65), I.c < mid)


CONFIGS = [
    ("EMA 9/21", "EMA silang", f_ema(9, 21)),
    ("EMA 20/50", "EMA silang", f_ema(20, 50)),
    ("EMA 50/200", "EMA silang", f_ema(50, 200)),
    ("MACD 12-26-9", "MACD", f_macd(False)),
    ("MACD + filter nol", "MACD", f_macd(True)),
    ("Supertrend 10x3", "Supertrend", lambda I: supertrend_dir(I.h, I.l, I.c, 10, 3.0)),
    ("Supertrend 10x2", "Supertrend", lambda I: supertrend_dir(I.h, I.l, I.c, 10, 2.0)),
    ("Supertrend 14x3", "Supertrend", lambda I: supertrend_dir(I.h, I.l, I.c, 14, 3.0)),
    ("Supertrend 7x3", "Supertrend", lambda I: supertrend_dir(I.h, I.l, I.c, 7, 3.0)),
    ("Parabolic SAR 0.02/0.2", "Parabolic SAR", lambda I: psar_dir(I.h, I.l, 0.02, 0.2)),
    ("Parabolic SAR 0.01/0.1", "Parabolic SAR", lambda I: psar_dir(I.h, I.l, 0.01, 0.1)),
    ("ADX/DI 14 >25", "ADX/DI", f_adx(25)),
    ("ADX/DI 14 >20", "ADX/DI", f_adx(20)),
    ("Ichimoku 9-26-52", "Ichimoku", f_ichi),
    ("Donchian 20", "Donchian", f_donchian(20)),
    ("Donchian 55", "Donchian", f_donchian(55)),
    ("Heikin-Ashi + EMA50", "Heikin-Ashi", f_ha),
    ("RSI14 balik 30/70", "RSI balik arah", f_rsi_mr(30, 70)),
    ("RSI14 balik 20/80", "RSI balik arah", f_rsi_mr(20, 80)),
    ("RSI2 10/90 + EMA200", "RSI balik arah", f_rsi2),
    ("Bollinger 20x2 fade", "Bollinger", f_bb(True)),
    ("Bollinger 20x2 breakout", "Bollinger", f_bb(False)),
    ("Stochastic 14-3-3", "Stochastic", f_stoch),
    ("Tren EMA + pullback RSI", "Gabungan media", f_combo_rsi),
    ("Tren + Bollinger + RSI", "Gabungan media", f_combo_bb),
]


# ----------------------------------------------------------------------------- trade, statistik
def extract_trades(pos, o, spr, atrv, ts_ns, warm=WARM):
    """Run posisi tak-nol -> trade. Posisi diputuskan di close bar t, aktif di open t+1; keluar di open bar setelah
    run berakhir. Hasil dalam satuan ATR bar sinyal."""
    n = len(pos)
    chg = np.flatnonzero(pos[1:] != pos[:-1]) + 1
    starts, ends = np.r_[0, chg], np.r_[chg, n]
    side = pos[starts]
    keep = (side != 0) & (ends + 1 < n) & (starts >= warm)
    s, e, sd = starts[keep], ends[keep], side[keep]
    a = np.maximum(atrv[s], 1e-12)
    gross = sd * (o[e + 1] - o[s + 1]) / a
    # harga historis MT5 = harga BID: beli dieksekusi di ask (bid + spread saat masuk), jual-pendek ditutup di ask
    # (bid + spread saat keluar); sisi lainnya di bid. Jadi biaya satu spread: yang masuk (long) atau yang keluar (short).
    cost = np.where(sd > 0, spr[s + 1], spr[e + 1]) / a
    ok = np.isfinite(gross) & np.isfinite(cost)
    return {"gross": gross[ok], "cost": cost[ok], "side": sd[ok], "ts": ts_ns[e + 1][ok]}


def weekly(tr_list, start, end, nsym):
    weeks = pd.date_range(start.normalize(), end.normalize() + pd.Timedelta(days=7), freq="W")
    ts = np.concatenate([t["ts"] for t in tr_list]) if tr_list else np.array([], dtype="int64")
    r = np.concatenate([t["gross"] - t["cost"] for t in tr_list]) if tr_list else np.array([])
    if len(ts) == 0:
        return pd.Series(0.0, index=weeks)
    s = pd.Series(r, index=pd.to_datetime(ts)).sort_index()
    s = s[(s.index >= start) & (s.index <= end)]
    w = s.groupby(pd.Grouper(freq="W")).sum() / nsym
    return w.reindex(weeks.union(w.index)).fillna(0.0).loc[lambda x: (x.index >= weeks[0]) & (x.index <= weeks[-1])]


def tstat(x):
    x = np.asarray(x, float)
    if len(x) < 5 or x.std(ddof=1) == 0:
        return float("nan")
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x))))


def reality_check(X, B=2000, block=8, seed=7):
    """White RC: p-value untuk max t-stat dari K konfigurasi (kolom X) di bawah H0 'semua rata-rata nol'."""
    T, K = X.shape
    rng = np.random.default_rng(seed)
    mu, sd = X.mean(0), X.std(0, ddof=1)
    sd = np.where(sd > 0, sd, np.nan)
    obs = np.nanmax(mu / (sd / np.sqrt(T)))
    Xc = X - mu
    pj, ar = 1.0 / block, np.arange(T)
    cnt, stats = 0, np.empty(B)
    for b in range(B):
        brk = rng.random(T) < pj
        brk[0] = True
        starts = rng.integers(0, T, size=T)
        last = np.maximum.accumulate(np.where(brk, ar, 0))
        idx = (starts[last] + (ar - last)) % T
        xb = Xc[idx]
        sb = xb.std(0, ddof=1)
        sb = np.where(sb > 0, sb, np.nan)
        stats[b] = np.nanmax(xb.mean(0) / (sb / np.sqrt(T)))
    return float(obs), float((stats >= obs).mean())


def prepare(df, point, tf):
    df = df[~df.index.duplicated(keep="first")].sort_index()
    if tf == "H1":
        df = df[df.index >= H1_START]
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    sp = df["spread"].to_numpy(float) * point
    hr = df.index.hour.to_numpy()
    fill = np.full(24, np.nan)
    for k in range(24):
        v = sp[(hr == k) & (sp > 0)]
        if len(v):
            fill[k] = np.median(v)
    allmed = np.nanmedian(sp[sp > 0]) if (sp > 0).any() else 0.0
    sp = np.where(sp > 0, sp, np.where(np.isfinite(fill[hr]), fill[hr], allmed))
    ts_ns = df.index.to_numpy("datetime64[ns]").astype("int64")
    mask = None
    if tf != "H1":
        nxt = np.r_[hr[1:], -1]
        mask = ((nxt >= SESSION[0]) & (nxt < SESSION[1])).astype(float)
    ind = Ind(o, h, l, c)
    return {"ind": ind, "o": o, "spr": sp, "atr": ind.atr(14), "ts": ts_ns, "mask": mask,
            "start": df.index[WARM] if len(df) > WARM else df.index[0], "end": df.index[-1]}


def run_tf(data, symbols, tf, log=print):
    """-> dict config -> {symbol: trades}, (start, end) jendela evaluasi bersama."""
    out = {name: {} for name, _, _ in CONFIGS}
    starts, ends = [], []
    for s in symbols:
        ent = data.get(s)
        if not ent or tf not in ent:
            continue
        t0 = time.time()
        P = prepare(ent[tf], float(ent.get("point", 1.0)), tf)
        starts.append(P["start"])
        ends.append(P["end"])
        for name, _, fn in CONFIGS:
            pos = np.nan_to_num(np.asarray(fn(P["ind"]), float), nan=0.0)
            pos[:WARM] = 0.0
            if P["mask"] is not None:
                pos = pos * P["mask"]
            out[name][s] = extract_trades(pos, P["o"], P["spr"], P["atr"], P["ts"])
        log(f"  {tf} {s:7s} {len(P['o']):6d} bar  {time.time() - t0:5.1f}s")
    if not starts:
        return out, None
    return out, (max(starts), min(ends))


def clip_trades(t, start, end):
    """Pertahankan hanya trade yang ditutup di dalam jendela evaluasi bersama (semua simbol dinilai pada rentang yang sama)."""
    ts = pd.to_datetime(t["ts"])
    m = np.asarray((ts >= start) & (ts <= end))
    return {k: v[m] for k, v in t.items()}


def summarize(trs, nsym, start, end, split, name="", fam=""):
    """Satu baris ringkasan untuk satu konfigurasi: statistik per trade + t-stat dari deret mingguan."""
    full = weekly(trs, start, end, nsym)
    disc = weekly(trs, start, split, nsym)
    val = weekly(trs, split + pd.Timedelta(seconds=1), end, nsym)
    g = np.concatenate([t["gross"] for t in trs]) if trs else np.array([])
    cst = np.concatenate([t["cost"] for t in trs]) if trs else np.array([])
    sd = np.concatenate([t["side"] for t in trs]) if trs else np.array([])
    net = g - cst
    n = len(net)
    T = len(full)
    tpw = n / T if T else 0.0
    se = float(full.std(ddof=1) / np.sqrt(T)) if T > 2 else float("nan")
    mde = 2.8 * se * nsym / tpw if tpw > 0 else float("nan")  # keunggulan bersih/trade yang terdeteksi dgn daya 80% (alfa 5%)
    row = {
        "config": name, "family": fam, "trades": n,
        "win%": float((net > 0).mean() * 100) if n else float("nan"),
        "gross": float(g.mean()) if n else float("nan"), "cost": float(cst.mean()) if n else float("nan"),
        "net": float(net.mean()) if n else float("nan"),
        "net_long": float(net[sd > 0].mean()) if (sd > 0).any() else float("nan"),
        "net_short": float(net[sd < 0].mean()) if (sd < 0).any() else float("nan"),
        "wk_mean": float(full.mean()), "t": tstat(full.to_numpy()), "mde": mde,
        "t_disc": tstat(disc.to_numpy()), "net_val_wk": float(val.mean()), "t_val": tstat(val.to_numpy()),
    }
    return row, full


def analyse_tf(res, window, nsym, split_frac=0.6, B=2000):
    start, end = window
    split = start + (end - start) * split_frac
    rows, series = [], {}
    for name, fam, _ in CONFIGS:
        trs = [clip_trades(t, start, end) for t in res[name].values()]
        row, full = summarize(trs, nsym, start, end, split, name, fam)
        series[name] = full
        rows.append(row)
    df = pd.DataFrame(rows)
    X = np.column_stack([series[n].to_numpy() for n, _, _ in CONFIGS])
    obs, p = reality_check(X, B=B)
    return df, {"rc_stat": obs, "rc_p": p, "weeks": X.shape[0], "start": start, "end": end, "split": split}


def run_all(data, symbols, tfs, B=2000, log=print):
    results = {}
    for tf in tfs:
        log(f"== {tf}")
        res, window = run_tf(data, symbols, tf, log)
        if window is None:
            continue
        df, rc = analyse_tf(res, window, len(symbols), B=B)
        results[tf] = {"df": df, "rc": rc, "raw": res}
    return results


# ----------------------------------------------------------------------------- laporan
def fmt(x, d=3):
    return "-" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{d}f}"


def md_table(df, cols, heads):
    lines = ["| " + " | ".join(heads) + " |", "|" + "|".join(["---"] * len(heads)) + "|"]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            cells.append(v if isinstance(v, str) else (f"{int(v)}" if c == "trades" else fmt(float(v), 2 if c in ("win%", "t", "t_disc", "t_val") else 3)))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def build_report(results, xau_tables, run_at):
    L = ["# Turnamen indikator populer (data broker sendiri, setelah biaya)", ""]
    L += [f"Dijalankan: {run_at} | skrip `scripts/indicator_tournament.py` | hipotesis dan grid dibekukan di docstring skrip.", ""]
    L += ["**Satuan:** hasil dalam ATR14 per trade (1 ATR kira-kira 0,83 R pada geometri SL 1,2 ATR bot). \"Net\" = setelah 1 spread "
          "(entry long atau exit short, karena harga historis = bid). t-stat dari deret mingguan portofolio 13 simbol, semua simbol "
          "dinilai pada jendela waktu yang sama. Swap tidak dimodelkan (menguntungkan strategi yang menahan lama, jadi hasil tren H1 "
          "justru terlalu bagus). RC = White Reality Check (koreksi 25 percobaan per time frame). **MDE** = keunggulan bersih per "
          "trade yang akan terdeteksi dengan daya 80% pada alfa 5% (seberapa kecil keunggulan yang masih bisa dilihat uji ini).", ""]
    for tf in TF_ORDER:
        if tf not in results:
            continue
        df, rc = results[tf]["df"], results[tf]["rc"]
        d0, d1 = rc["start"].strftime("%Y-%m-%d"), rc["end"].strftime("%Y-%m-%d")
        best = df.sort_values("t", ascending=False).iloc[0]
        L += [f"## {tf}: {d0} sampai {d1} ({rc['weeks']} minggu)", ""]
        L += [f"Konfigurasi terbaik menurut t-stat: **{best['config']}** ({int(best['trades'])} trade, net {fmt(best['net'])} ATR/trade, "
              f"t = {fmt(best['t'], 2)}). Reality Check: statistik maks {fmt(rc['rc_stat'], 2)}, **p = {fmt(rc['rc_p'], 3)}** (dengan "
              f"Bonferroni x3 antar time frame: p = {fmt(min(1.0, rc['rc_p'] * 3), 3)}). Konfigurasi dengan net > 0: "
              f"{int((df['net'] > 0).sum())} dari {len(df)}. Median MDE: {fmt(float(df['mde'].median()))} ATR/trade "
              f"(rata-rata biaya per trade: {fmt(float(df['cost'].mean()))}).", ""]
        top = df.sort_values("net", ascending=False)
        cols = ["config", "trades", "win%", "gross", "cost", "net", "net_long", "net_short", "t", "t_disc", "t_val", "mde"]
        heads = ["Konfigurasi", "Trade", "Win%", "Gross", "Biaya", "Net", "Net long", "Net short", "t penuh", "t penemuan", "t validasi", "MDE"]
        L += ["Urut menurut net per trade (semua 25):", "", md_table(top, cols, heads), ""]
        fam = df.groupby("family").agg(net=("net", "mean"), gross=("gross", "mean"), cost=("cost", "mean"),
                                       trades=("trades", "sum")).sort_values("net", ascending=False).reset_index()
        L += ["Rata-rata per keluarga indikator:", "", md_table(fam, ["family", "trades", "gross", "cost", "net"],
                                                                 ["Keluarga", "Trade", "Gross", "Biaya", "Net"]), ""]
        top3 = df.sort_values("t_disc", ascending=False).head(3)
        L += ["Pemilihan jujur: tiga teratas di paruh awal (penemuan), lalu dilihat di paruh akhir (validasi):", "",
              md_table(top3, ["config", "t_disc", "net_val_wk", "t_val"], ["Konfigurasi", "t penemuan", "Net mingguan validasi", "t validasi"]), ""]
    if xau_tables:
        L += ["## Khusus XAUUSD (simbol utama bot; satu-satunya yang lolos gerbang biaya)", ""]
        L += ["Dinilai sendirian (1 simbol), jendela waktu sama dengan di atas. Konfigurasi dengan kurang dari 50 trade ditandai `*` "
              "(terlalu sedikit untuk disimpulkan; aturan 50 trade pada p-value kedua ditambahkan setelah hasil pertama terlihat, "
              "karena satu konfigurasi dengan 11 trade bisa menguasai statistik maksimum). Net long jauh di atas net short berarti "
              "untung berasal dari tren naik emas (drift), bukan dari ketepatan sinyal.", ""]
        for tf in TF_ORDER:
            if tf not in xau_tables:
                continue
            xt = xau_tables[tf]
            tdf, p, p50 = xt["df"].copy(), xt["rc_p"], xt["rc_p50"]
            tdf["config"] = [c + (" *" if n < MIN_TRADES_RC else "") for c, n in zip(tdf["config"], tdf["trades"])]
            L += [f"### {tf} (Reality Check pada XAUUSD saja: p = {fmt(p, 3)} untuk semua konfigurasi; p = {fmt(p50, 3)} hanya untuk "
                  f"{xt['n50']} konfigurasi dengan >= {MIN_TRADES_RC} trade; net > 0: {int((tdf['net'] > 0).sum())} dari {len(tdf)})", "",
                  md_table(tdf.sort_values("net", ascending=False).head(8),
                           ["config", "trades", "win%", "gross", "cost", "net", "net_long", "net_short", "t", "t_val"],
                           ["Konfigurasi", "Trade", "Win%", "Gross", "Biaya", "Net", "Net long", "Net short", "t penuh", "t validasi"]), ""]
    return "\n".join(L) + "\n"


MIN_TRADES_RC = 50  # ditambahkan SETELAH hasil pertama: t-stat dari <50 trade tidak mendekati normal, RC-nya tidak valid


def xau_only(results, symbol="XAUUSD", B=2000):
    """Pengujian terpisah untuk satu simbol (emas = simbol utama bot): 25 konfigurasi, Reality Check pada simbol itu saja.
    Dua p-value: semua konfigurasi, dan hanya yang punya >= MIN_TRADES_RC trade (yang pertama bisa dikuasai satu konfigurasi
    dengan segelintir trade)."""
    out = {}
    for tf, rr in results.items():
        raw, rc = rr["raw"], rr["rc"]
        start, end, split = rc["start"], rc["end"], rc["split"]
        rows, cols, keep = [], [], []
        for name, fam, _ in CONFIGS:
            t = raw[name].get(symbol)
            if t is None:
                continue
            row, full = summarize([clip_trades(t, start, end)], 1, start, end, split, name, fam)
            cols.append(full.to_numpy())
            keep.append(row["trades"] >= MIN_TRADES_RC)
            if row["trades"]:
                rows.append(row)
        if rows:
            X, k = np.column_stack(cols), np.array(keep)
            obs, p = reality_check(X, B=B)
            p50 = reality_check(X[:, k], B=B)[1] if k.sum() >= 2 else float("nan")
            out[tf] = {"df": pd.DataFrame(rows), "rc_stat": obs, "rc_p": p, "rc_p50": p50, "n50": int(k.sum())}
    return out


# ----------------------------------------------------------------------------- uji mandiri (data sintetis)
def _ohlc(close, rng, spread_atr):
    n = len(close)
    op = np.r_[close[0], close[:-1]]
    noise = np.abs(rng.normal(0, 0.0004, n))
    hi, lo = np.maximum(op, close) + noise, np.minimum(op, close) - noise
    idx = pd.date_range("2012-01-02", periods=n, freq="h")
    spread_pts = max(1, int(round(spread_atr * 0.0011 / 1e-5)))
    return pd.DataFrame({"open": op, "high": hi, "low": lo, "close": close, "tick_volume": 100, "spread": spread_pts}, index=idx)


def synth(seed, n=40000, phi=0.0, spread_atr=0.05):
    """Return AR(1) dengan koefisien phi (0 = jalan acak murni; >0 momentum; <0 balik arah jangka sangat pendek)."""
    rng = np.random.default_rng(seed)
    eps = rng.normal(0, 0.001, n)
    r = np.zeros(n)
    for i in range(1, n):
        r[i] = phi * r[i - 1] + eps[i]
    return _ohlc(1.0 * np.exp(np.cumsum(r)), rng, spread_atr)


def synth_ou(seed, n=30000, phi=0.93, sd_f=0.0006, sd_e=0.0009, spread_atr=0.02):
    """Harga = nilai wajar jalan-acak + simpangan Ornstein-Uhlenbeck (waktu paruh ~10 bar): balik arah multi-bar sungguhan."""
    rng = np.random.default_rng(seed)
    f = np.cumsum(rng.normal(0, sd_f, n))
    e = rng.normal(0, sd_e, n)
    d = np.zeros(n)
    for i in range(1, n):
        d[i] = phi * d[i - 1] + e[i]
    return _ohlc(np.exp(f + d), rng, spread_atr)


def selftest():
    ok = True

    def check(name, cond, extra=""):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if extra else ""))
        ok &= bool(cond)

    # 1) extract_trades pada contoh tangan
    o = np.array([10, 11, 12, 13, 14, 13, 12, 11, 10.0, 9, 8, 7])
    pos = np.array([0, 1, 1, 0, 0, -1, -1, 0, 0, 0, 0, 0.0])
    spr = np.full(len(o), 0.2)
    at = np.full(len(o), 1.0)
    ts = np.arange(len(o), dtype="int64")
    t = extract_trades(pos, o, spr, at, ts, warm=0)
    # long: s=1,e=3 -> entry open[2]=12, exit open[4]=14 -> gross 2 ; short: s=5,e=7 -> entry open[6]=12, exit open[8]=10 -> gross 2
    check("extract_trades: dua trade, gross benar", len(t["gross"]) == 2 and np.allclose(t["gross"], [2.0, 2.0]), str(t["gross"]))
    check("extract_trades: biaya = satu spread", np.allclose(t["cost"], 0.2), str(t["cost"]))
    pos2 = np.array([0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1.0])
    check("extract_trades: run yang belum selesai dibuang", len(extract_trades(pos2, o, spr, at, ts, warm=0)["gross"]) == 0)

    # 2) tanpa keunggulan: tidak boleh 'menemukan' pemenang (8 seed, toleransi 2 dari 8 lewat p<0.05)
    rej, bestnets = 0, []
    for sd in range(8):
        data = {f"S{k}": {"H1": synth(100 * sd + k, n=20000), "point": 1e-5} for k in range(3)}
        res = run_all(data, list(data), ["H1"], B=400, log=lambda *_: None)
        rej += res["H1"]["rc"]["rc_p"] < 0.05
        bestnets.append(float(res["H1"]["df"]["net"].mean()))
    check("acak murni: Reality Check menolak H0 <= 2 dari 8 seed", rej <= 2, f"menolak {rej}/8")
    check("acak murni: net rata-rata semua konfigurasi negatif (biaya)", np.mean(bestnets) < 0, f"{np.mean(bestnets):.4f}")

    # 3) keunggulan tertanam harus terdeteksi: momentum (AR1 +0.25), balik-arah AR1 (-0.25, lemah untuk indikator
    #    multi-bar sehingga hanya diperiksa arah keluarganya), dan balik-arah multi-bar OU (kuat; harus lolos Reality Check)
    cases = (("momentum AR1", lambda k: synth(900 + k, n=30000, phi=0.25, spread_atr=0.02), True,
              ("EMA silang", "Supertrend", "Donchian", "MACD")),
             ("balik-arah AR1 (lemah)", lambda k: synth(900 + k, n=30000, phi=-0.25, spread_atr=0.02), False,
              ("RSI balik arah", "Bollinger", "Stochastic")),
             ("balik-arah OU (multi-bar)", lambda k: synth_ou(950 + k), True,
              ("RSI balik arah", "Bollinger", "Stochastic")))
    for kind, mk, must_detect, want in cases:
        data = {f"S{k}": {"H1": mk(k), "point": 1e-5} for k in range(3)}
        res = run_all(data, list(data), ["H1"], B=400, log=lambda *_: None)
        df, rc = res["H1"]["df"], res["H1"]["rc"]
        if must_detect:
            check(f"{kind} tertanam terdeteksi (RC p < 0.05)", rc["rc_p"] < 0.05,
                  f"p={rc['rc_p']:.3f}, terbaik={df.sort_values('t').iloc[-1]['config']}")
        fam = df.groupby("family")["net"].mean()
        check(f"{kind}: keluarga yang cocok positif", any(fam.get(f, -1) > 0 for f in want),
              str({k: round(v, 3) for k, v in fam.items() if k in want}))

    # 4) tanpa mengintip: menggeser sinyal satu bar ke depan (mengintip) harus meledak di data momentum
    d = synth(5, n=20000, phi=0.25, spread_atr=0.02)
    P = prepare(d, 1e-5, "H1")
    pos = np.sign(P["ind"].ema(9) - P["ind"].ema(21))
    pos[:WARM] = 0
    honest = extract_trades(pos, P["o"], P["spr"], P["atr"], P["ts"])
    cheat_pos = np.r_[pos[1:], 0.0]
    cheat = extract_trades(cheat_pos, P["o"], P["spr"], P["atr"], P["ts"])
    gh, gc = float(honest["gross"].mean()), float(cheat["gross"].mean())
    check("mengintip satu bar lebih baik dari jujur (bukti tidak ada kebocoran di jalur jujur)", gc > gh, f"jujur {gh:.3f} vs mengintip {gc:.3f}")
    print("SELFTEST", "LULUS" if ok else "GAGAL")
    return 0 if ok else 1


def main():
    lower_priority()
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="")
    ap.add_argument("--tfs", default="H1,M15,M5")
    ap.add_argument("--symbols", default="")
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--out", default=str(ROOT / "docs" / "turnamen_indikator.md"))
    ap.add_argument("--csv", default=str(ROOT / "docs" / "hasil_turnamen" / "ringkasan.csv"))
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.data:
        raise SystemExit("--data <long13.pkl> wajib (dibuat oleh scripts/long_data.py)")
    data = pickle.load(open(a.data, "rb"))
    tfs = [t for t in a.tfs.split(",") if t]
    for ent in data.values():  # buang time frame yang tidak dipakai (hemat RAM)
        for tf in [k for k in ent if k in ("H1", "M15", "M5", "M1") and k not in tfs]:
            del ent[tf]
    symbols = [s for s in (a.symbols.split(",") if a.symbols else SYMBOLS13) if s in data]
    t0 = time.time()
    results = run_all(data, symbols, tfs, B=a.boot)
    del data
    xt = xau_only(results)
    run_at = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M UTC")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(build_report(results, xt, run_at), encoding="utf-8")
    Path(a.csv).parent.mkdir(parents=True, exist_ok=True)
    pd.concat([r["df"].assign(tf=tf) for tf, r in results.items()]).to_csv(a.csv, index=False, float_format="%.5f")
    for tf, r in results.items():
        df, rc = r["df"], r["rc"]
        b = df.sort_values("t", ascending=False).iloc[0]
        print(f"[{tf}] terbaik t: {b['config']} net={b['net']:+.3f} t={b['t']:+.2f} | RC p={rc['rc_p']:.3f} | net>0: {(df['net'] > 0).sum()}/{len(df)} | "
              f"gross rata2 {df['gross'].mean():+.3f} biaya {df['cost'].mean():.3f}")
    print(f"selesai {time.time() - t0:.0f}s -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
