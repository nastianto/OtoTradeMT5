r"""Studi pola pergerakan harga di data historis broker (13 simbol): KAPAN harga bergerak cukup besar
dibanding biaya, SEBERAPA BESAR ruang geraknya, dan adakah pola yang memberi BIAS ARAH di atas biaya.

HIPOTESIS & ATURAN TERPREREGISTRASI (dibekukan SEBELUM ada hasil yang dihitung; perubahan sesudah melihat hasil
harus dilabeli "post-hoc, eksploratif" dan tidak boleh dipakai untuk menyatakan ada pola yang terbukti):

Latar: uji-uji sebelumnya (setup video, trend_h1, ORB, trend harian, quick scalp) tidak menemukan keunggulan.
Studi ini bertanya lebih luas: kalau yang dicari bukan "strategi" tetapi "bahan pertimbangan open posisi",
apa dari pola harga historis yang benar-benar didukung data?

Data  : long13.pkl (scripts/long_data.py): waktu sudah UTC sadar-DST. H1 mulai 2011-01-01 (indeks mulai 2013-06),
        M5 sekitar 17 bulan (28 Jul 2025 - 20 Des 2026). Bar terakhir (belum tentu tutup) dibuang, 250 bar awal
        tiap seri dibuang (pemanasan indikator). Jam sesi = jam New York (NY); hari/pekan = hari server (NY+7).
Biaya : satu spread per round-trip = median spread M5 per simbol per jam NY (riwayat 17 bulan; spread H1 lama
        tidak andal) x point. Memakai spread jam bar entry. Ini biaya SEKARANG di akun demo ini.
Satuan: semua hasil dalam ATR14 Wilder bar SEBELUM sinyal (a = ATR[t-1]).
Entry : sinyal pada CLOSE bar t, entry di OPEN bar t+1, exit di CLOSE bar t+h. h (bar): H1 {1, 4, 12}, M5 {3, 6, 12}.
        Jendela yang melintasi celah waktu > 1 bar (akhir pekan/libur) dibuang.
Ekses : hasil bertanda dikurangi rata-rata tanpa-syarat (semua bar, simbol & horizon yang sama, per periode)
        sehingga drift jangka panjang (emas/indeks naik) tidak dihitung sebagai "pola".
Statistik: rata-rata ekses; t dengan galat baku KLASTER per pekan (sandwich), sel gabungan 13 simbol
        diklaster per pekan lintas simbol. MDE (efek minimum yang terdeteksi, daya 80%) = 2,8 x galat baku.
Periode: temuan (discovery) vs validasi (hold-out): H1 sebelum/sesudah 2020-01-01; M5 sebelum/sesudah 2026-04-01.

KELUARGA POLA (parameter beku; arah klasik di kurung; uji dua sisi, jadi kebalikannya ikut terdeteksi):
  F1 bar besar      : |close-open| >= k x ATR, k in {1.0, 1.5, 2.0} (lanjut searah bar).
  F2 breakout kanal : close menembus high/low N bar sebelumnya (pertama kali), N: H1 {24, 72}, M5 {48, 144} (lanjut).
  F3 pullback tren  : EMA20>EMA50, close>EMA20, EMA20 naik 3 bar, low 3 bar terakhir menyentuh EMA20, bar tutup
                      bullish di atas EMA9 (mirror untuk sell) = aturan quick scalp pada satu timeframe (lanjut).
  F4 jauh dari EMA  : |close-EMA20| >= k x ATR, k in {2, 3} (pertama kali) (balik ke rata-rata).
  F5 RSI14 ekstrem  : RSI <= 30/20 atau >= 70/80 (pertama kali) (balik).
  F6 candle klasik  : engulfing (badan >= 0,5 ATR) dan pin bar (sumbu >= 2x badan & >= 60% range, range >= 0,8 ATR) (balik).
  F7 level          : sentuhan pertama high/low hari sebelumnya (PD), high/low pekan sebelumnya (PW), dan angka bulat
                      (RN: FX 0,0050; JPY 0,50; XAU 10; XAG 0,5; US500 50; US30 500; DE40 100) (pantul).
  F8 jam NY         : return bar per jam NY, ekses terhadap rata-rata semua jam (H1; 13 simbol x ~23 jam).
  F9 hari server    : return harian per hari-dalam-pekan (H1; 13 simbol x 5 hari).
  F10 momentum hari : arah K bar pertama hari server memprediksi M bar berikutnya, (K,M) in {(6,6), (12,6)} (H1).
  F11 celah pekan   : |gap buka pekan| >= 0,5 ATR, jual-isi-celah (fade) (H1; h bar sejak open).
  Kelas F1-F7 diuji di H1 DAN M5 (M5 = skala waktu yang dipakai bot); F8-F11 hanya H1. Sel per simbol (13) dan
  gabungan; semua sel dilaporkan (tidak ada pemilihan pemenang). Total sekitar 1.700 sel.

KRITERIA (semua dari data, tanpa disetel setelah melihat hasil):
  Sel "kandidat"       : |t temuan| >= 3,29 (dua sisi 0,1%) DAN tanda validasi sama dengan tanda temuan dengan
                         |t validasi| >= 2,0 DAN ekses-netto validasi (searah temuan, setelah spread) > 0 DAN
                         n >= 100 di tiap periode.
  Sel "kandidat-kuat"  : kandidat + |t seluruh periode| >= 4,18 (Bonferroni ~1.700 sel, dua sisi 5%).
  Kesimpulan arah      : bila tidak ada kandidat-kuat -> "tidak ada pola harga yang terbukti memberi bias arah
                         di atas biaya"; kandidat lemah hanya bahan pengamatan, bukan dasar open posisi.
  Kalibrasi mesin uji  : seluruh pemindaian diulang dengan hasil-ke-depan digeser acak (placebo, kelipatan pekan);
                         jumlah kandidat placebo harus ~0 dan fraksi |t|>1,96 harus wajar (<= ~8%).

BAGIAN NON-ARAH (deskriptif; tidak butuh kriteria edge):
  A peta waktu & biaya: per simbol per jam NY: ATR M5, spread, porsi bar yang lolos gerbang bot
    (TP 0,35 ATR >= 5 x spread dan spread <= max_spread_points), range H1, dan kestabilan profil jam (korelasi
    Spearman paruh awal vs akhir; stabil bila >= 0,8).
  B ruang gerak: seberapa baik ATR + jam memprediksi range 1 jam ke depan (R2 di luar sampel), dan efek kompresi->ekspansi.

    .venv\Scripts\python.exe scripts\pattern_study.py --long long13.pkl --part A,B,C --out hasil_pola
"""
from __future__ import annotations

import os

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "2")

import argparse
import json
import math
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

# --------------------------------------------------------------------------- parameter beku
ATR_LEN = 14
WARMUP = 250
BAR_SEC = {"H1": 3600, "M5": 300}
HORIZONS = {"H1": (1, 4, 12), "M5": (3, 6, 12)}
PERIOD_START = {"H1": "2011-01-01", "M5": "2000-01-01"}
SPLIT = {"H1": "2020-01-01", "M5": "2026-04-01"}
T_DISC, T_VAL, T_BONF = 3.29, 2.0, 4.18
MIN_N = 100
WEEK_SEC = 7 * 24 * 3600
ROUND_STEP = {"EURUSD": 0.005, "GBPUSD": 0.005, "AUDUSD": 0.005, "NZDUSD": 0.005, "USDCAD": 0.005,
              "USDJPY": 0.5, "EURJPY": 0.5, "GBPJPY": 0.5, "XAUUSD": 10.0, "XAGUSD": 0.5,
              "US500": 50.0, "US30": 500.0, "DE40": 100.0}
CALENDAR_H1 = ((6, 6), (12, 6))
GAP_ATR = 0.5
MIN_DAY_BARS = 18
SHIFT_RANGE = {"H1": (20, 300), "M5": (6, 36)}  # pekan; harus jauh di bawah rentang data (H1 ~830 pekan, M5 ~74 pekan)


def lower_priority() -> bool:
    """Turunkan prioritas proses ini (Windows) supaya bot yang sedang berjalan tidak terganggu. True bila berhasil.
    Tipe argumen ctypes harus eksplisit: tanpa itu HANDLE semu 64-bit terpotong dan panggilan gagal diam-diam."""
    try:
        import ctypes

        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        k32.SetPriorityClass.restype = ctypes.c_int
        return bool(k32.SetPriorityClass(k32.GetCurrentProcess(), 0x00004000))  # BELOW_NORMAL_PRIORITY_CLASS
    except Exception:  # noqa: BLE001
        return False


# --------------------------------------------------------------------------- waktu & indikator
def clock(index) -> dict:
    """Indeks UTC-naif -> jam NY, hari-dalam-pekan server, id hari/pekan server (server = NY wall-clock + 7 jam)."""
    idx = pd.DatetimeIndex(index)
    ny = idx.tz_localize("UTC").tz_convert("America/New_York")
    srv = ny.tz_localize(None) + pd.Timedelta(hours=7)
    day = np.asarray((srv.normalize() - pd.Timestamp("2000-01-03")).days, dtype="int64")
    return {
        "t": idx.values.astype("datetime64[s]").astype("int64"),
        "nyh": np.asarray(ny.hour, dtype="int64"),
        "dow": np.asarray(srv.day_of_week, dtype="int64"),
        "day": day,
        "week": day // 7,
    }


def wilder_atr(H, L, C, n: int = ATR_LEN):
    prev = np.concatenate(([C[0]], C[:-1]))
    tr = np.maximum.reduce([H - L, np.abs(H - prev), np.abs(L - prev)])
    return pd.Series(tr).ewm(alpha=1.0 / n, adjust=False).mean().to_numpy(), tr


def ema_arr(x, span: int):
    return pd.Series(x).ewm(span=span, adjust=False).mean().to_numpy()


def rsi_wilder(C, n: int = 14):
    d = np.diff(C, prepend=C[0])
    up, dn = np.where(d > 0, d, 0.0), np.where(d < 0, -d, 0.0)
    au = pd.Series(up).ewm(alpha=1.0 / n, adjust=False).mean().to_numpy()
    ad = pd.Series(dn).ewm(alpha=1.0 / n, adjust=False).mean().to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        rs = au / ad
    return np.where(ad == 0, 100.0, 100.0 - 100.0 / (1.0 + rs))


def shift1(x, k: int = 1):
    out = np.empty(len(x), dtype=float)
    out[:k] = np.nan
    out[k:] = x[:-k]
    return out


class Bars:
    """Satu simbol, satu timeframe: harga, jam NY, penanda hari/pekan, ATR, indikator (dihitung sekali, kausal)."""

    def __init__(self, df: pd.DataFrame, tf: str, sym: str = "", start: str | None = None):
        d = df[~df.index.duplicated(keep="first")].sort_index()
        d = d.iloc[:-1]  # bar terakhir belum tentu tutup
        d = d[(d["open"] > 0) & (d["high"] > 0) & (d["low"] > 0) & (d["close"] > 0)]
        self.sym, self.tf, self.bar = sym, tf, BAR_SEC[tf]
        self.index = d.index
        self.n = len(d)
        self.O, self.H, self.L, self.C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.tickvol = d["tick_volume"].to_numpy(float) if "tick_volume" in d else np.zeros(self.n)
        ck = clock(d.index)
        self.t, self.nyh, self.dow, self.day, self.week = ck["t"], ck["nyh"], ck["dow"], ck["day"], ck["week"]
        self.atr, _tr = wilder_atr(self.H, self.L, self.C)
        a = shift1(self.atr)  # ATR yang sudah diketahui sebelum bar t
        self.a = np.where(a > 0, a, np.nan)  # ATR nol (data beku) -> NaN supaya bar itu tersisih tanpa pembagian-nol
        start_ts = pd.Timestamp(start or PERIOD_START[tf])
        self.inrange = ((np.arange(self.n) >= WARMUP) & np.asarray(d.index >= start_ts)
                        & np.isfinite(self.a) & (self.a > 0))
        self._c: dict = {}

    def ema(self, span: int):
        if ("ema", span) not in self._c:
            self._c[("ema", span)] = ema_arr(self.C, span)
        return self._c[("ema", span)]

    def rsi(self):
        if "rsi" not in self._c:
            self._c["rsi"] = rsi_wilder(self.C)
        return self._c["rsi"]

    def fwd(self, h: int, entry_offset: int = 1):
        """Return harga (exit close - entry open) untuk tiap bar sinyal i: entry di open bar i+entry_offset,
        exit di close bar i+entry_offset+h-1. ok = jendela tidak melintasi celah waktu > 1 bar."""
        key = ("fwd", h, entry_offset)
        if key in self._c:
            return self._c[key]
        n = self.n
        i = np.arange(n)
        x = i + entry_offset + h - 1
        valid = x < n
        iv, xv = i[valid], x[valid]
        ret = np.full(n, np.nan)
        ok = np.zeros(n, bool)
        ret[iv] = self.C[xv] - self.O[iv + entry_offset]
        ok[iv] = (self.t[xv] - self.t[iv]) <= (xv - iv + 1) * self.bar
        self._c[key] = (ret, ok)
        return ret, ok


# --------------------------------------------------------------------------- statistik
def mean_t(x, cl) -> dict:
    """Rata-rata dan t dengan galat baku klaster (sandwich, koreksi g/(g-1))."""
    x = np.asarray(x, float)
    n = x.size
    out = {"n": n, "g": 0, "mean": float("nan"), "se": float("nan"), "t": float("nan")}
    if n < 2:
        return out
    m = float(x.mean())
    u, inv = np.unique(np.asarray(cl), return_inverse=True)
    g = u.size
    out.update(g=g, mean=m)
    if g < 5:
        return out
    s = np.bincount(inv, weights=x - m)
    se = math.sqrt(g / (g - 1) * float((s * s).sum())) / n
    out["se"] = se
    if se > 0:
        out["t"] = m / se
    return out


def classify(c: dict) -> str:
    if not (c["d_n"] >= MIN_N and c["v_n"] >= MIN_N):
        return "n-kurang"
    d_t, v_t = c["d_t"], c["v_t"]
    if not (np.isfinite(d_t) and np.isfinite(v_t)):
        return "n-kurang"
    dirn = np.sign(c["d_mean"])
    ok = (abs(d_t) >= T_DISC and np.sign(c["v_mean"]) == dirn and abs(v_t) >= T_VAL
          and np.isfinite(c["v_net"]) and c["v_net"] > 0)
    if not ok:
        return "-"
    return "kandidat-kuat" if abs(c["t"]) >= T_BONF else "kandidat"


def make_cell(meta: dict, xe, cost, wk, isv) -> dict:
    """Satu sel hasil: xe = ekses bertanda (ATR), cost = spread/ATR, wk = id pekan, isv = penanda periode validasi."""
    xe, cost, wk, isv = (np.asarray(v) for v in (xe, cost, wk, isv))
    full = mean_t(xe, wk)
    d = mean_t(xe[~isv], wk[~isv])
    v = mean_t(xe[isv], wk[isv])
    dirn = float(np.sign(d["mean"])) if np.isfinite(d["mean"]) else 0.0
    cost_v = float(np.mean(cost[isv])) if isv.any() else float("nan")
    v_net = dirn * v["mean"] - cost_v if np.isfinite(v["mean"]) else float("nan")
    row = dict(meta, n=full["n"], g=full["g"], mean=full["mean"], t=full["t"],
               cost=float(np.mean(cost)) if len(cost) else float("nan"),
               mde=2.8 * full["se"] if np.isfinite(full["se"]) else float("nan"),
               d_n=d["n"], d_mean=d["mean"], d_t=d["t"], v_n=v["n"], v_mean=v["mean"], v_t=v["t"],
               dir=dirn, v_net=v_net)
    row["cls"] = classify(row)
    return row


# --------------------------------------------------------------------------- keluarga pola (sinyal pada close bar t)
def _fresh(cond):
    prev = np.concatenate(([False], cond[:-1]))
    return cond & ~prev


def _sign(buy, sell):
    return np.where(buy, 1.0, np.where(sell, -1.0, 0.0))


def ev_bigbar(b: Bars, k):
    body = b.C - b.O
    cond = np.abs(body) >= k * b.a
    sg = np.sign(body)
    return cond & (sg != 0), sg


def ev_breakout(b: Bars, N):
    hh = pd.Series(b.H).rolling(N).max().shift(1).to_numpy()
    ll = pd.Series(b.L).rolling(N).min().shift(1).to_numpy()
    fu, fd = _fresh(b.C > hh), _fresh(b.C < ll)
    return fu | fd, _sign(fu, fd)


def ev_pullback(b: Bars, _prm=None):
    e9, e20, e50 = b.ema(9), b.ema(20), b.ema(50)
    slope = e20 - shift1(e20, 3)
    up = (e20 > e50) & (b.C > e20) & (slope > 0)
    dn = (e20 < e50) & (b.C < e20) & (slope < 0)
    touch_up = pd.Series(b.L).rolling(3).min().to_numpy() <= e20
    touch_dn = pd.Series(b.H).rolling(3).max().to_numpy() >= e20
    buy = up & touch_up & (b.C > b.O) & (b.C > e9)
    sell = dn & touch_dn & (b.C < b.O) & (b.C < e9)
    return buy | sell, _sign(buy, sell)


def ev_fade(b: Bars, k):
    z = (b.C - b.ema(20)) / b.a
    fu, fd = _fresh(z >= k), _fresh(z <= -k)
    return fu | fd, _sign(fd, fu)  # terlalu tinggi -> jual, terlalu rendah -> beli


def ev_rsi(b: Bars, prm):
    lo, hi = prm
    r = b.rsi()
    fl, fh = _fresh(r <= lo), _fresh(r >= hi)
    return fl | fh, _sign(fl, fh)


def ev_candle(b: Bars, kind):
    O, H, L, C, a = b.O, b.H, b.L, b.C, b.a
    body, rng = np.abs(C - O), H - L
    top, bot = np.maximum(O, C), np.minimum(O, C)
    uw, lw = H - top, bot - L
    if kind == "engulf":
        pO, pC = shift1(O), shift1(C)
        bull = (C > O) & (pC < pO) & (O <= pC) & (C >= pO) & (body >= 0.5 * a)
        bear = (C < O) & (pC > pO) & (O >= pC) & (C <= pO) & (body >= 0.5 * a)
    else:
        ok = (rng >= 0.8 * a) & (rng > 0)
        bull = ok & (lw >= 2 * body) & (lw >= 0.6 * rng) & (uw <= 0.2 * rng)
        bear = ok & (uw >= 2 * body) & (uw >= 0.6 * rng) & (lw <= 0.2 * rng)
    return bull | bear, _sign(bull, bear)


def _prev_period_levels(key, H, L):
    df = pd.DataFrame({"k": key, "H": H, "L": L})
    g = df.groupby("k").agg(H=("H", "max"), L=("L", "min"))
    return g["H"].shift(1).reindex(key).to_numpy(), g["L"].shift(1).reindex(key).to_numpy()


def _prior_cum(key, x, fn: str):
    s = pd.Series(x)
    cm = (s.groupby(key).cummax() if fn == "max" else s.groupby(key).cummin()).to_numpy()
    prev = np.concatenate(([np.nan], cm[:-1]))
    first = np.concatenate(([True], key[1:] != key[:-1]))
    prev[first] = np.nan
    return prev


def ev_level(b: Bars, kind):
    pc = shift1(b.C)
    if kind in ("PD", "PW"):
        key = b.day if kind == "PD" else b.week
        lh, ll = _prev_period_levels(key, b.H, b.L)
        hi_t = (b.H >= lh) & (lh > pc) & ~(_prior_cum(key, b.H, "max") >= lh)
        lo_t = (b.L <= ll) & (ll < pc) & ~(_prior_cum(key, b.L, "min") <= ll)
    else:
        step = ROUND_STEP.get(b.sym)
        if not step:
            return np.zeros(b.n, bool), np.zeros(b.n)
        with np.errstate(invalid="ignore"):
            up_lvl = (np.floor(pc / step) + 1) * step
            dn_lvl = (np.ceil(pc / step) - 1) * step
        hi_t, lo_t = b.H >= up_lvl, b.L <= dn_lvl
    both = hi_t & lo_t
    hi_t, lo_t = hi_t & ~both, lo_t & ~both
    return hi_t | lo_t, _sign(lo_t, hi_t)  # sentuh dari bawah -> jual (pantul), dari atas -> beli


def registry(tf: str):
    """(nama keluarga, daftar parameter, fungsi)."""
    brk = (24, 72) if tf == "H1" else (48, 144)
    return [
        ("F1_barbesar", (1.0, 1.5, 2.0), ev_bigbar),
        ("F2_breakout", brk, ev_breakout),
        ("F3_pullback", (None,), ev_pullback),
        ("F4_jauhEMA", (2.0, 3.0), ev_fade),
        ("F5_RSI", ((30, 70), (20, 80)), ev_rsi),
        ("F6_candle", ("engulf", "pin"), ev_candle),
        ("F7_level", ("PD", "PW", "RN"), ev_level),
    ]


# --------------------------------------------------------------------------- biaya & pergeseran placebo
def spread_table(data: dict) -> dict[str, np.ndarray]:
    """Median spread M5 (poin) per simbol per jam NY (24 elemen)."""
    out = {}
    for s, e in data.items():
        m5 = e.get("M5")
        if m5 is None or not len(m5):
            continue
        ny = m5.index.tz_localize("UTC").tz_convert("America/New_York")
        med = m5["spread"].groupby(np.asarray(ny.hour)).median()
        arr = np.full(24, float(m5["spread"].median()))
        for h, v in med.items():
            arr[int(h)] = float(v)
        out[s] = arr
    return out


def cost_array(b: Bars, spr_pts: np.ndarray, point: float):
    """Biaya (harga) bila entry di bar i+1: spread jam NY bar i+1."""
    c = np.full(b.n, np.nan)
    c[:-1] = spr_pts[b.nyh[1:]] * point
    return c


def shift_map(t: np.ndarray, k_weeks: int) -> np.ndarray:
    """Indeks bar pada waktu t_i + k pekan, melingkar pada rentang data (waktu yang melewati ujung dilipat ke awal).
    Dipakai untuk menggeser hasil-ke-depan terhadap sinyal (placebo). k harus jauh lebih kecil dari rentang data."""
    span = int(t[-1] - t[0]) + 1
    ts = t[0] + (t + int(k_weeks) * WEEK_SEC - t[0]) % span
    return np.minimum(np.searchsorted(t, ts), len(t) - 1)


def epoch_s(ts: str) -> int:
    """Detik sejak epoch (UTC-naif) dari string tanggal."""
    return int(pd.Timestamp(ts).to_datetime64().astype("datetime64[s]").astype("int64"))


def placebo_roll(x, shift_k, periods=(5,)):
    """Geser melingkar deret hasil dengan offset acak (deterministik dari shift_k) yang bukan kelipatan periode
    kalender (jam/hari) supaya pola kalender SUNGGUHAN pun terputus dari penanda waktunya."""
    if not shift_k or len(x) < 20:
        return x
    n = len(x)
    off = (int(shift_k) * 7919 + 13) % n
    for _ in range(100):
        if off != 0 and all(off % p != 0 for p in periods):
            break
        off = (off + 1) % n
    return np.roll(x, off)


# --------------------------------------------------------------------------- bagian C: pemindaian pola
def mu_by_hour(x, base, isv, entry_hour):
    """Rata-rata tanpa-syarat per (periode, jam NY entri): kontrol atas drift jam-dalam-hari (mis. rollover)."""
    mu = np.zeros(len(x))
    for v in (False, True):
        pv = isv == v
        for hr in range(24):
            m = base & pv & (entry_hour == hr)
            if m.any():
                mu[pv & (entry_hour == hr)] = float(x[m].mean())
    return mu


def _prep_symbol(b: Bars, tf: str, split_epoch: int, shift_k: int | None, control: str = "global"):
    """Per horizon: x = return/ATR, basis valid, penanda validasi, rata-rata tanpa-syarat (global per periode,
    atau per periode x jam NY entri bila control='hour' -- uji ketahanan pasca-hoc)."""
    pre = {}
    isv = b.t >= split_epoch
    smap = shift_map(b.t, shift_k) if shift_k else None
    eh = np.roll(b.nyh, -1)  # jam NY bar entri (bar t+1)
    for h in HORIZONS[tf]:
        ret, ok = b.fwd(h)
        with np.errstate(divide="ignore", invalid="ignore"):
            x = ret / b.a
        if smap is not None:
            x, ok = x[smap], ok[smap]
        base = b.inrange & ok & np.isfinite(x)
        if control == "hour":
            mu = mu_by_hour(x, base, isv, eh)
        else:
            mu_d = float(x[base & ~isv].mean()) if (base & ~isv).any() else 0.0
            mu_v = float(x[base & isv].mean()) if (base & isv).any() else 0.0
            mu = np.where(isv, mu_v, mu_d)
        pre[h] = {"x": x, "base": base, "mu": mu}
    return pre, isv


def run_scan(data: dict, tf: str, shift_k: int | None = None, only: list[str] | None = None,
             log=print, control: str = "global") -> pd.DataFrame:
    spr = spread_table(data)
    split_epoch = epoch_s(SPLIT[tf])
    syms = [s for s in data if (only is None or s in only) and tf in data[s]]
    bars = {s: Bars(data[s][tf], tf, sym=s) for s in syms}
    costs = {s: cost_array(bars[s], spr.get(s, np.full(24, np.nan)), data[s]["point"]) for s in syms}
    pre, isvs = {}, {}
    for s in syms:
        pre[s], isvs[s] = _prep_symbol(bars[s], tf, split_epoch, shift_k, control)
    rows: list[dict] = []
    t0 = time.time()
    for fam, prms, fn in registry(tf):
        for prm in prms:
            evs = {s: fn(bars[s], prm) for s in syms}
            for h in HORIZONS[tf]:
                parts = []
                for s in syms:
                    b, (mask, sg) = bars[s], evs[s]
                    sel = mask & pre[s][h]["base"] & np.isfinite(costs[s])
                    idx = np.flatnonzero(sel)
                    if idx.size == 0:
                        continue
                    sgi = sg[idx]
                    x = sgi * pre[s][h]["x"][idx]
                    xe = x - sgi * pre[s][h]["mu"][idx]
                    parts.append((s, xe, costs[s][idx] / b.a[idx], b.week[idx], isvs[s][idx]))
                if not parts:
                    continue
                meta = {"tf": tf, "fam": fam, "prm": str(prm), "h": h}
                for s, xe, cs, wk, iv in parts:
                    rows.append(make_cell(dict(meta, sym=s), xe, cs, wk, iv))
                rows.append(make_cell(dict(meta, sym="ALL"), *(np.concatenate([p[k] for p in parts]) for k in (1, 2, 3, 4))))
        log(f"  [{tf}] {fam} selesai ({time.time() - t0:.1f}s)")
    if tf == "H1":
        rows += calendar_cells(bars, costs, data, split_epoch, shift_k)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- keluarga kalender (H1)
def _day_slices(day):
    starts = np.flatnonzero(np.concatenate(([True], day[1:] != day[:-1])))
    ends = np.concatenate((starts[1:], [len(day)]))
    return starts, ends


def calendar_cells(bars: dict, costs: dict, data: dict, split_epoch: int, shift_k: int | None) -> list[dict]:
    rows: list[dict] = []
    pool: dict[tuple, list] = {}
    spr = spread_table(data)

    def add(meta, xe, cost, wk, isv):
        """Satu sel per simbol + kumpulkan bahan sel gabungan 13 simbol (diklaster per pekan lintas simbol)."""
        rows.append(make_cell(meta, xe, cost, wk, isv))
        pool.setdefault((meta["fam"], meta["prm"], meta["h"]), []).append((xe, cost, wk, isv))

    for s, b in bars.items():
        point = data[s]["point"]
        isv_bar = b.t >= split_epoch
        # F8: return bar per jam NY (open->close bar itu), ekses terhadap rata-rata semua jam
        x = placebo_roll((b.C - b.O) / b.a, shift_k, (23, 24))
        cost = (spr[s][b.nyh] * point) / b.a
        base = b.inrange & np.isfinite(x) & np.isfinite(cost)
        mu = np.where(isv_bar, x[base & isv_bar].mean() if (base & isv_bar).any() else 0.0,
                      x[base & ~isv_bar].mean() if (base & ~isv_bar).any() else 0.0)
        for hr in range(24):
            sel = base & (b.nyh == hr)
            if sel.sum() < 50:
                continue
            add({"tf": "H1", "fam": "F8_jamNY", "prm": f"NY{hr:02d}", "h": 1, "sym": s},
                                  (x - mu)[sel], cost[sel], b.week[sel], isv_bar[sel])
        # hari server
        starts, ends = _day_slices(b.day)
        cnt = ends - starts
        good = (cnt >= MIN_DAY_BARS) & b.inrange[starts]
        st, en, cn = starts[good], ends[good], cnt[good]
        if st.size == 0:
            continue
        norm = b.a[st] * np.sqrt(cn)
        r_day = (b.C[en - 1] - b.O[st]) / norm
        r_day = placebo_roll(r_day, shift_k, (5,))
        cst = (spr[s][b.nyh[st]] * point) / norm
        isv_d = b.t[st] >= split_epoch
        mu_d = np.where(isv_d, r_day[isv_d].mean() if isv_d.any() else 0.0, r_day[~isv_d].mean() if (~isv_d).any() else 0.0)
        dow = b.dow[st]
        for d in range(5):
            sel = (dow == d) & np.isfinite(r_day)
            if sel.sum() < 50:
                continue
            add({"tf": "H1", "fam": "F9_hari", "prm": f"dow{d}", "h": 24, "sym": s},
                                  (r_day - mu_d)[sel], cst[sel], b.week[st][sel], isv_d[sel])
        # F10: momentum intra-hari (K bar pertama -> M bar berikutnya)
        for K, M in CALENDAR_H1:
            ok = (cn >= K + M)
            if ok.sum() < 50:
                continue
            s0, ik = st[ok], st[ok] + K
            r1 = b.C[ik - 1] - b.O[s0]
            r2 = (b.C[ik + M - 1] - b.O[ik]) / (b.a[s0] * np.sqrt(M))
            r2 = placebo_roll(r2, shift_k, (5,))
            sg = np.sign(r1)
            isv_m = b.t[s0] >= split_epoch
            mu_m = np.where(isv_m, r2[isv_m].mean() if isv_m.any() else 0.0, r2[~isv_m].mean() if (~isv_m).any() else 0.0)
            cst = (spr[s][b.nyh[ik]] * point) / (b.a[s0] * np.sqrt(M))
            sel = sg != 0
            add({"tf": "H1", "fam": "F10_momHari", "prm": f"K{K}M{M}", "h": M, "sym": s},
                                  (sg * (r2 - mu_m))[sel], cst[sel], b.week[s0][sel], isv_m[sel])
        # F11: celah pembukaan pekan -> fade
        gi = np.flatnonzero((b.t[1:] - b.t[:-1]) > 24 * 3600) + 1
        gi = gi[b.inrange[gi]]
        if gi.size >= 30:
            gap = b.O[gi] - b.C[gi - 1]
            big = np.abs(gap) >= GAP_ATR * b.a[gi]
            for h in HORIZONS["H1"]:
                ret, ok = b.fwd(h, entry_offset=0)
                r = placebo_roll(ret[gi] / b.a[gi], shift_k, (1,))
                okg = ok[gi] & np.isfinite(r)
                isv_g = b.t[gi] >= split_epoch
                mu_g = np.where(isv_g, r[okg & isv_g].mean() if (okg & isv_g).any() else 0.0,
                                r[okg & ~isv_g].mean() if (okg & ~isv_g).any() else 0.0)
                sg = -np.sign(gap)
                sel = big & okg & (sg != 0)
                if sel.sum() < 20:
                    continue
                cst = (spr[s][b.nyh[gi]] * point) / b.a[gi]
                add({"tf": "H1", "fam": "F11_celah", "prm": "gap>=0.5ATR", "h": h, "sym": s},
                                      (sg * (r - mu_g))[sel], cst[sel], b.week[gi][sel], isv_g[sel])
    for (fam, prm, h), parts in pool.items():
        rows.append(make_cell({"tf": "H1", "fam": fam, "prm": prm, "h": h, "sym": "ALL"},
                              *(np.concatenate([q[k] for q in parts]) for k in range(4))))
    return rows


# --------------------------------------------------------------------------- bagian A: peta waktu & biaya
def time_cost_map(data: dict, max_spread: dict[str, float], log=print) -> pd.DataFrame:
    """Per simbol per jam NY: ATR M5, spread, porsi gerbang bot, range H1, dan kestabilan profil jam."""
    rows = []
    for s, e in data.items():
        m5, h1, point = e.get("M5"), e.get("H1"), e["point"]
        if m5 is None or h1 is None:
            continue
        m5 = m5[~m5.index.duplicated(keep="first")].sort_index().iloc[:-1]
        ny5 = np.asarray(m5.index.tz_localize("UTC").tz_convert("America/New_York").hour)
        prev = np.concatenate(([m5["close"].iloc[0]], m5["close"].to_numpy()[:-1]))
        tr = np.maximum.reduce([(m5["high"] - m5["low"]).to_numpy(), np.abs(m5["high"].to_numpy() - prev),
                                np.abs(m5["low"].to_numpy() - prev)])
        atr14 = pd.Series(tr).rolling(14).mean().to_numpy()
        spr_pts = m5["spread"].to_numpy(float)
        gate_tp = 0.35 * atr14 >= 5.0 * spr_pts * point
        gate_sp = spr_pts <= float(max_spread.get(s, 1e9))
        valid = np.isfinite(atr14)
        # H1: range per jam NY; stabilitas paruh awal vs akhir
        hh = h1[~h1.index.duplicated(keep="first")].sort_index().iloc[:-1]
        hh = hh[hh.index >= pd.Timestamp(PERIOD_START["H1"])]
        nyh1 = np.asarray(hh.index.tz_localize("UTC").tz_convert("America/New_York").hour)
        rng1 = ((hh["high"] - hh["low"]) / point).to_numpy()
        split = pd.Timestamp(SPLIT["H1"])
        early, late = (hh.index < split), (hh.index >= split)
        recent = hh.index >= (hh.index[-1] - pd.Timedelta(days=3 * 365))

        def prof(mask):
            return pd.Series(rng1[mask]).groupby(nyh1[mask]).mean().reindex(range(24))

        pe, pl = prof(early), prof(late)
        rho = float(pe.rank().corr(pl.rank())) if pe.notna().sum() > 5 else float("nan")
        pr = prof(recent)
        tv = pd.Series(m5["tick_volume"].to_numpy(float)).groupby(ny5).sum().reindex(range(24)).fillna(0.0)
        tv = tv / tv.sum() if tv.sum() > 0 else tv
        for hr in range(24):
            sel = valid & (ny5 == hr)
            if sel.sum() < 100:
                continue
            rows.append({
                "sym": s, "nyh": hr, "wib_winter": (hr + 12) % 24, "wib_summer": (hr + 11) % 24,
                "atr_m5_pts": float(np.mean(atr14[sel]) / point), "spread_pts": float(np.median(spr_pts[sel])),
                "gate_share": float(np.mean((gate_tp & gate_sp)[sel])),
                "gate_tp_share": float(np.mean(gate_tp[sel])), "gate_sp_share": float(np.mean(gate_sp[sel])),
                "h1_range_pts_recent": float(pr.get(hr, np.nan)), "h1_range_pts_early": float(pe.get(hr, np.nan)),
                "h1_range_pts_late": float(pl.get(hr, np.nan)), "vol_share": float(tv.get(hr, 0.0)),
                "stab_rho": rho, "max_spread_pts": float(max_spread.get(s, np.nan)),
            })
        log(f"  [A] {s}: rho profil jam H1 (paruh awal vs akhir) = {rho:.2f}")
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- bagian B: ruang gerak
def r2(y, yhat):
    ss = float(((y - y.mean()) ** 2).sum())
    return float("nan") if ss == 0 else 1.0 - float(((y - yhat) ** 2).sum()) / ss


def ols_fit(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def vol_room(data: dict, log=print) -> tuple[pd.DataFrame, pd.DataFrame]:
    """R2 di luar sampel untuk memprediksi log(range 1 jam ke depan) dari ATR dan jam, serta efek kompresi."""
    rows, comp_rows = [], []
    for s, e in data.items():
        m5 = e.get("M5")
        if m5 is None:
            continue
        b = Bars(m5, "M5", sym=s)
        n, H12 = b.n, 12
        hmax = pd.Series(b.H[::-1]).rolling(H12).max().to_numpy()[::-1]
        lmin = pd.Series(b.L[::-1]).rolling(H12).min().to_numpy()[::-1]
        nxt = np.full(n, np.nan)
        nxt[:-1] = (shift_left(hmax) - shift_left(lmin))[:-1]   # range bar i+1..i+12
        okspan = np.zeros(n, bool)
        idx = np.arange(n - H12)
        okspan[idx] = (b.t[idx + H12] - b.t[idx]) <= (H12 + 1) * b.bar
        atr14 = pd.Series(np.maximum.reduce([b.H - b.L, np.abs(b.H - shift1(b.C)), np.abs(b.L - shift1(b.C))])).rolling(14).mean().to_numpy()
        ratio = atr14 / pd.Series(atr14).rolling(288).mean().to_numpy()
        ok = b.inrange & okspan & np.isfinite(nxt) & (nxt > 0) & np.isfinite(atr14) & (atr14 > 0) & np.isfinite(ratio)
        isv = b.t >= epoch_s(SPLIT["M5"])
        y = np.log(nxt)
        x1 = np.log(atr14)
        hrs = np.eye(24)[b.nyh]
        X0 = np.column_stack([np.ones(n), x1])
        X1 = np.column_stack([np.ones(n), x1, hrs[:, 1:]])
        X2 = np.column_stack([np.ones(n), x1, hrs[:, 1:], np.log(ratio)])
        tr_m, te_m = ok & ~isv, ok & isv
        if tr_m.sum() < 2000 or te_m.sum() < 2000:
            continue
        res = {"sym": s, "n_train": int(tr_m.sum()), "n_test": int(te_m.sum())}
        for nm, X in (("R2_atr", X0), ("R2_atr_jam", X1), ("R2_atr_jam_rasio", X2)):
            beta = ols_fit(X[tr_m], y[tr_m])
            res[nm] = r2(y[te_m], X[te_m] @ beta)
        rows.append(res)
        # kompresi -> ekspansi: range 1 jam ke depan / ATR14 menurut kuintil rasio ATR (batas dari data latih)
        q = np.quantile(ratio[tr_m], [0.2, 0.4, 0.6, 0.8])
        qi = np.searchsorted(q, ratio)
        rel = nxt / atr14
        for k in range(5):
            sel = te_m & (qi == k)
            if sel.sum() >= 200:
                comp_rows.append({"sym": s, "kuintil_rasio_atr": k + 1, "n": int(sel.sum()),
                                  "range1j_per_ATR": float(np.mean(rel[sel])),
                                  "rasio_atr_rata2": float(np.mean(ratio[sel]))})
        log(f"  [B] {s}: R2 ATR={res['R2_atr']:.3f} +jam={res['R2_atr_jam']:.3f} +rasio={res['R2_atr_jam_rasio']:.3f}")
    return pd.DataFrame(rows), pd.DataFrame(comp_rows)


def shift_left(x):
    out = np.empty(len(x), dtype=float)
    out[:-1] = x[1:]
    out[-1] = np.nan
    return out


# --------------------------------------------------------------------------- ringkasan
def summarize_scan(df: pd.DataFrame, title: str = "") -> str:
    lines = [f"=== Ringkasan pemindaian {title}".rstrip() + " ===", f"sel total: {len(df)}"]
    ok = df[df["cls"] != "n-kurang"]
    lines.append(f"sel dengan n cukup: {len(ok)} | kandidat: {(df['cls'] == 'kandidat').sum()} | "
                 f"kandidat-kuat: {(df['cls'] == 'kandidat-kuat').sum()}")
    tt = df["t"].dropna()
    if len(tt):
        lines.append(f"fraksi |t|>1,96: {(tt.abs() > 1.96).mean():.3f} (nol: ~0,05) | |t|>3,29: {(tt.abs() > 3.29).mean():.4f} "
                     f"| |t|>4,18: {(tt.abs() > 4.18).mean():.4f}")
    for (tf, fam), g in df.groupby(["tf", "fam"]):
        gg = g[g["sym"] != "ALL"]
        tg = gg["t"].dropna()
        pool = g[g["sym"] == "ALL"]
        lines.append(f"  {tf} {fam:12s} sel={len(g):4d}  |t|>1,96: {(tg.abs() > 1.96).mean() if len(tg) else float('nan'):.3f}  "
                     f"pooled maks|t|={pool['t'].abs().max() if len(pool) else float('nan'):.2f}  "
                     f"kandidat={(g['cls'].isin(['kandidat', 'kandidat-kuat'])).sum()}")
    top = df.reindex(df["t"].abs().sort_values(ascending=False).index).head(12)
    lines.append("12 sel dengan |t| terbesar (ekses dalam ATR; biaya = spread/ATR):")
    for _, r in top.iterrows():
        lines.append(f"  {r['tf']} {r['fam']:12s} {str(r['prm']):10s} h={int(r['h']):2d} {r['sym']:6s} n={int(r['n']):6d} "
                     f"ekses={r['mean']:+.4f} t={r['t']:+.2f} | temuan t={r['d_t']:+.2f} validasi t={r['v_t']:+.2f} "
                     f"| biaya={r['cost']:.3f} v_net={r['v_net']:+.3f} | {r['cls']}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- CLI
def load_max_spread() -> dict[str, float]:
    import yaml

    cfg = yaml.safe_load((ROOT / "config" / "symbols.yaml").read_text(encoding="utf-8"))["symbols"]
    return {s: float(v.get("max_spread_points", 1e9)) for s, v in cfg.items()}


def load_long(path: str) -> dict:
    """Muat pickle data panjang; buang M1/M15 (tidak dipakai studi ini) supaya hemat RAM (bot sedang berjalan)."""
    with open(path, "rb") as fh:
        data = pickle.load(fh)
    for e in data.values():
        for k in [k for k in e if k not in ("point", "H1", "M5")]:
            e.pop(k)
    return data


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--long", required=True, help="pickle data panjang (scripts/long_data.py)")
    ap.add_argument("--part", default="A,B,C")
    ap.add_argument("--tf", default="H1,M5")
    ap.add_argument("--out", default="hasil_pola")
    ap.add_argument("--placebo", type=int, default=0, help="jumlah ulangan placebo (hasil digeser acak)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--control", default="global", choices=("global", "hour"),
                    help="global = pra-registrasi; hour = ekses terhadap rata-rata jam-NY entri (uji ketahanan pasca-hoc)")
    args = ap.parse_args()
    lower_priority()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    data = load_long(args.long)
    parts = set(args.part.upper().split(","))
    if "A" in parts:
        print("== A: peta waktu & biaya")
        a = time_cost_map(data, load_max_spread())
        a.to_csv(out / "A_jam_biaya.csv", index=False)
    if "B" in parts:
        print("== B: ruang gerak")
        b, c = vol_room(data)
        b.to_csv(out / "B_r2.csv", index=False)
        c.to_csv(out / "B_kompresi.csv", index=False)
    if "C" in parts:
        rng = np.random.default_rng(args.seed)
        suffix = "" if args.control == "global" else "_jam"
        for tf in args.tf.split(","):
            print(f"== C: pemindaian pola {tf} (kontrol={args.control})")
            df = run_scan(data, tf, control=args.control)
            df.to_csv(out / f"C_sel_{tf}{suffix}.csv", index=False)
            print(summarize_scan(df, f"{tf} kontrol={args.control}"))
            for k in range(args.placebo):
                lo_k, hi_k = SHIFT_RANGE[tf]
                shift = int(rng.integers(lo_k, hi_k))
                dfp = run_scan(data, tf, shift_k=shift, log=lambda *_: None, control=args.control)
                dfp.to_csv(out / f"C_placebo_{tf}{suffix}_{k}.csv", index=False)
                print(summarize_scan(dfp, f"{tf} PLACEBO geser {shift} pekan kontrol={args.control}").split("\n12 sel")[0])


if __name__ == "__main__":
    main()
