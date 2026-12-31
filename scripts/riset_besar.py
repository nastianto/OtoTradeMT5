"""Riset besar sinyal trading/scalping OtoTrade (Desember 2026). PRE-REGISTRASI: ditulis SEBELUM satu pun hasil dihitung.

TUJUAN: menilai semua indikator, metode scalping, dan cara menentukan buy/sell di skill (ditambah metode lama/baru yang diklaim
sangat untung) pada data historis akun ini, lalu mencari kombinasi/model yang memaksimalkan keuntungan SETELAH biaya, tanpa
tertipu kebetulan.

DATA (cache lokal; MT5 tidak dinyalakan): M1 data/lab/bars (Sep-Des 2026); M5 data/lab/bars_m5 (Jul 2025-Des 2026); M15 =
gabungan 3 bar M5; H1 data/walkforward_cache/*_H1_20000.pkl (Jul 2023-Des 2026; waktu server NY+7 dikonversi ke UTC). 13 simbol.
Biaya = spread akun per jam; H1 memakai median spread M5 per jam NY per simbol (kolom spread H1 lama tidak andal).

EKSEKUSI: keputusan saat bar i tutup, masuk di open bar i+1; BUY bayar ask (open + spread), SELL di bid; BUY keluar di bid, SELL
di ask. SL dan TP tersentuh di bar yang sama = dianggap SL (konservatif; batas optimistis ikut dilaporkan). Bar yang dibuka sudah
melewati SL atau TP = diisi di harga buka (MT5: harga pasar). Catatan: versi pertama hanya mengisi celah SL; uji sintetis (jalan
acak bercelah akhir pekan) menunjukkan bias -0.016 R, jadi diubah simetris SEBELUM ada hasil data asli. Satu posisi per simbol
per konfigurasi; setelah rugi jeda maks(15 menit, 1 bar).
GERBANG (semua konfigurasi): spread bar masuk <= 0.10 x ATR; bar masuk paling lambat 3 bar setelah bar sinyal; tidak ada entri
20:45-23:15 UTC (rollover). ATR = ATR14 time frame sinyal; khusus M1 memakai ATR14 M5 (konvensi bot).

SEMESTA per time frame (M1, M5, M15, H1):
 - sinyal: semua di scripts/riset_sinyal.py + 30 aturan lab/skill (scalp_lab.build_rules; tren TF-atas sesuai pemetaan)
 - arah: "ikut" sinyal atau "balik" (lawan) sinyal
 - filter: semua jam | tren (searah tren TF lebih tinggi: M1->M5, M5->H1, M15->H4, H1->D1, definisi tren bot) |
   sesi (07:00-20:00 UTC) | bot (sesi + rasio ATR 0.8-1.6, rasio = ATR / rata-rata 20 ATR)
 - keluar (kelipatan ATR): E1 bot (TP 0.35, SL 1.2, kunci 60% -> +10% TP, time stop 10/15 bar) | E2 (0.6/0.6, 15/20) |
   E3 (TP 1.0 / SL 0.5, 20/30) | E4 (TP 2.0 / SL 1.0, maks 96 bar) | E5 (SL 1.5 + trailing 2.0, maks 96 bar) |
   E6 (SL 3.0, keluar setelah 12 bar)

PEMBAGIAN WAKTU (hari trading entri, batas hari 17:00 New York):
 M1      : IS 2026-09-11..10-31 | VALIDASI 11-01..11-30 | HOLDOUT 12-01..akhir data
 M5, M15 : IS 2025-08-01..2026-05-31 | VALIDASI 2026-06-01..08-31 | HOLDOUT 2026-09-01..akhir data
 H1      : IS 2023-10-01..2025-06-30 | VALIDASI 2025-07-01..2026-02-28 | HOLDOUT 2026-03-01..akhir data

PENILAIAN (diputuskan sekarang):
 1. Gabungan 13 simbol, hasil per trade dalam R (jarak SL). t-stat dengan klaster per hari trading.
    IS: n >= n_min (M1 150, M5 200, M15 150, H1 150), net > 0, t >= 2.0. Finalis = 40 teratas menurut t (duplikat dibuang).
 2. VALIDASI: net > 0 dan n >= n_min/4.
 3. HOLDOUT (dilihat sekali): net > 0 dan t >= 1.65, lalu Benjamini-Hochberg q <= 0.10 atas semua yang lolos validasi.
 4. Penjaga uji berulang: (a) White Reality Check langkah-tunggal (bootstrap blok hari, blok rata-rata 5, B = 1000) atas semua
    konfigurasi ber-n >= n_min pada IS; (b) PEMBANDING DATA ACAK: arah tiap bar dibalik acak (volatilitas, spread, jam tetap),
    seluruh penyaringan diulang 3 kali (benih 101, 102, 103). "Lolos uji berulang" = p RC terkoreksi < 0.05 ATAU t IS di atas
    t terbaik dari ketiga data acak.
 "TERBUKTI" = lolos 1+2+3+4. "KANDIDAT UJI MAJU" = lolos 1+2+3 saja. Selain itu: tidak terbukti.
 Sekunder, per simbol: aturan sama dengan n_min/2; p RC per simbol dikali 13 (Bonferroni).

TAMBAHAN (aturan juga dibekukan):
 - Seleksi berjalan bulanan: pilih 10 konfigurasi dengan t tertinggi pada 3 bulan terakhir (H1: 12 bulan; min 60 trade),
   jalankan bulan berikutnya. Menjawab "apakah memakai indikator terbaik terbaru berguna".
 - Suara bersama: entri bila >= 2 dari 10 finalis IS (sinyal dasar berbeda) menunjuk arah sama dalam 3 bar terakhir; keluar E2
   dan E4; dinilai di VALIDASI dan HOLDOUT.
 - Model belajar mesin (logistik dan pohon boosting buatan sendiri) walk-forward bulanan: scripts/riset_ml.py.
 - Pola jam/musiman (fix FX, jam lokal mata uang, momentum intraday, noise area): scripts/riset_musiman.py.
 - Martingale/grid hanya disimulasikan untuk menunjukkan risiko bangkrut; tidak pernah dipasang.

KEJUJURAN: riset lama proyek ini sudah melihat sebagian data ini (turnamen indikator, studi pola, lab). Jadi HOLDOUT bukan data
yang benar-benar perawan; satu-satunya bukti bersih adalah data SESUDAH 2026-12-24 (uji maju/demo).

    python scripts/riset_besar.py --selftest
    python scripts/riset_besar.py --screen M5,M15,H1,M1
    python scripts/riset_besar.py --screen M5 --noise 101
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import bisect  # noqa: E402
import pickle  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import indicator_tournament as IT  # noqa: E402
import long_data as LD  # noqa: E402
import riset_sinyal as RS  # noqa: E402
import scalp_lab as SL  # noqa: E402

CACHE = ROOT / "data" / "lab" / "riset"
SYMBOLS = list(SL.SYMBOLS13)
INDEX_US = {"US500", "US30"}
TFS = ("M1", "M5", "M15", "H1")
TF_MIN = {"M1": 1, "M5": 5, "M15": 15, "H1": 60}
NMIN = {"M1": 150, "M5": 200, "M15": 150, "H1": 150}
SPLITS = {"M1": ("2026-09-11", "2026-11-01", "2026-12-01"),
          "M5": ("2025-08-01", "2026-06-01", "2026-09-01"),
          "M15": ("2025-08-01", "2026-06-01", "2026-09-01"),
          "H1": ("2023-10-01", "2025-07-01", "2026-03-01")}
HTF = {"M1": ("5min", "1h"), "M5": ("1h", "4h"), "M15": ("4h", "D"), "H1": ("D", "D")}
EXITS = [
    ("E1", dict(tp=0.35, sl=1.2, lock=0.6, buf=0.1, trail=None, t_stop=10, t_hard=15, prog=0.35)),
    ("E2", dict(tp=0.6, sl=0.6, lock=None, buf=0.0, trail=None, t_stop=15, t_hard=20, prog=0.30)),
    ("E3", dict(tp=1.0, sl=0.5, lock=None, buf=0.0, trail=None, t_stop=20, t_hard=30, prog=0.30)),
    ("E4", dict(tp=2.0, sl=1.0, lock=None, buf=0.0, trail=None, t_stop=None, t_hard=96, prog=0.0)),
    ("E5", dict(tp=None, sl=1.5, lock=None, buf=0.0, trail=2.0, t_stop=None, t_hard=96, prog=0.0)),
    ("E6", dict(tp=None, sl=3.0, lock=None, buf=0.0, trail=None, t_stop=None, t_hard=12, prog=0.0)),
]
FILTERS = ("semua", "tren", "sesi", "bot")
MODES = ("ikut", "balik")
GATE = 0.10
WARM = 300
CHUNK = 8000
NE = len(EXITS)


def lower_priority() -> None:
    SL.lower_priority()


# ----------------------------------------------------------------------------- data
def _utc(df: pd.DataFrame) -> pd.DataFrame:
    idx = pd.DatetimeIndex(df.index)
    if idx.tz is not None:
        idx = idx.tz_convert("UTC").tz_localize(None)
    out = df.copy()
    out.index = idx.as_unit("ns")
    return out[~out.index.duplicated(keep="first")].sort_index()


def _fill_spread(df: pd.DataFrame) -> pd.DataFrame:
    sp = df["spread"].to_numpy(float).copy()
    hrs = df.index.hour.to_numpy()
    pos = sp > 0
    if pos.any() and not pos.all():
        med = pd.Series(sp[pos]).groupby(hrs[pos]).median()
        overall = float(np.median(sp[pos]))
        fill = np.array([med.get(h, overall) for h in range(24)])
        sp = np.where(pos, sp, fill[hrs])
    df["spread"] = sp
    return df


def _ny_hour(idx: pd.DatetimeIndex) -> np.ndarray:
    return idx.tz_localize("UTC").tz_convert("America/New_York").hour.to_numpy()


def load_bars(sym: str, tf: str) -> tuple[pd.DataFrame, float]:
    if tf == "M1":
        with open(ROOT / "data" / "lab" / "bars" / f"{sym}.pkl", "rb") as f:
            d = pickle.load(f)
        return _fill_spread(_utc(d["M1"])), float(d["point"])
    with open(ROOT / "data" / "lab" / "bars_m5" / f"{sym}.pkl", "rb") as f:
        d = pickle.load(f)
    m5, point = _fill_spread(_utc(d["M5"])), float(d["point"])
    if tf == "M5":
        return m5, point
    if tf == "M15":
        g = m5.resample("15min", label="left", closed="left")
        df = g.agg({"open": "first", "high": "max", "low": "min", "close": "last", "tick_volume": "sum", "spread": "first"})
        return df.dropna(subset=["open"]), point
    with open(ROOT / "data" / "walkforward_cache" / f"{sym}_H1_20000.pkl", "rb") as f:
        raw = pickle.load(f)
    server = pd.DatetimeIndex(raw.index).tz_localize(None)          # berlabel +00:00 padahal waktu server
    df = raw[["open", "high", "low", "close", "tick_volume"]].copy()
    df.index = LD.server_to_utc(server.as_unit("s").asi8)
    df = df[~df.index.isna()]
    df = _utc(df)
    med = pd.Series(m5["spread"].to_numpy(float)).groupby(_ny_hour(m5.index)).median()
    overall = float(m5["spread"].median())
    fill = np.array([med.get(h, overall) for h in range(24)])
    df["spread"] = fill[_ny_hour(df.index)]
    return df, point


def randomize(df: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Data acak: tiap bar (dan celah sebelumnya) dicerminkan dengan peluang 1/2 di ruang log. Ukuran bar, spread, jam, dan
    volatilitas tetap; arah tidak bisa lagi ditebak. Benih sama untuk semua simbol per timestamp (korelasi antarsimbol terjaga)."""
    s = np.where(SL.hash_uniform(df.index.asi8 // 1_000_000_000, seed) < 0.5, -1.0, 1.0)
    o, h, l, c = (np.log(df[k].to_numpy(float)) for k in ("open", "high", "low", "close"))
    gap = o - np.r_[o[0], c[:-1]]
    body, up, dn = c - o, h - o, o - l
    close = o[0] + np.cumsum(s * (gap + body))
    op = close - s * body
    out = df.copy()
    out["open"] = np.exp(op)
    out["high"] = np.exp(op + np.where(s > 0, up, dn))
    out["low"] = np.exp(op - np.where(s > 0, dn, up))
    out["close"] = np.exp(close)
    return out


# ----------------------------------------------------------------------------- fitur
def htf_features(df: pd.DataFrame, rule: str, tf_min: int, tday: np.ndarray) -> dict:
    """Fitur time frame atas, disejajarkan ke bar dasar memakai hanya bar HTF yang SUDAH tutup saat bar dasar tutup."""
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    if rule == "D":
        g = df[["open", "high", "low", "close"]].groupby(tday).agg(agg)
    else:
        g = df[["open", "high", "low", "close"]].resample(rule, label="left", closed="left").agg(agg).dropna(subset=["open"])
    h, l, c = (g[k].to_numpy(float) for k in ("high", "low", "close"))
    e20, e50 = IT.ema(c, 20), IT.ema(c, 50)
    s3 = e20 - RS.prev(e20, 3)
    e50s = e50 - RS.prev(e50, 3)
    atr = pd.Series(IT.true_range(h, l, c)).rolling(14).mean().to_numpy()
    F = {"close": c, "e20": e20, "e50": e50, "slope3": s3, "atr": atr,
         "atr_ratio": atr / pd.Series(atr).rolling(20).mean().to_numpy(),
         "adx": IT.adx_di(h, l, c, 14)[2], "st": IT.supertrend_dir(h, l, c, 10, 3.0), "sar": IT.psar_dir(h, l, 0.02, 0.2),
         "up": ((e20 > e50) & (c > e20) & (s3 > 0)).astype(float), "dn": ((e20 < e50) & (c < e20) & (s3 < 0)).astype(float),
         "up_s": ((c > e50) & (e50s > 0)).astype(float), "dn_s": ((c < e50) & (e50s < 0)).astype(float)}
    if rule == "D":
        pos = np.searchsorted(g.index.to_numpy(), tday, side="left") - 1           # hari trading sebelumnya
    else:
        avail = (g.index + pd.Timedelta(rule)).as_unit("ns").asi8
        pos = np.searchsorted(avail, df.index.asi8 + tf_min * 60 * 1_000_000_000, side="right") - 1
    return {k: np.where(pos >= 0, np.asarray(v, float)[np.maximum(pos, 0)], np.nan) for k, v in F.items()}


def lab_arrays(P) -> dict:
    """Array masukan untuk scalp_lab.build_rules; "m5_*" = TF atas pertama, "h1_*" = TF atas kedua (identik dengan lab di M1)."""
    o, h, l, c = P.o, P.h, P.l, P.c
    e9, e20, e21 = IT.ema(c, 9), IT.ema(c, 20), IT.ema(c, 21)
    ll, hh = pd.Series(l).rolling(14).min().to_numpy(), pd.Series(h).rolling(14).max().to_numpy()
    raw_k = 100.0 * (c - ll) / np.where(hh - ll > 0, hh - ll, np.nan)
    k = pd.Series(raw_k).rolling(3).mean().to_numpy()
    macd = IT.ema(c, 12) - IT.ema(c, 26)
    mid = IT.sma(c, 20)
    sd = pd.Series(c).rolling(20).std(ddof=0).to_numpy()
    bbw = 4 * sd / np.where(mid != 0, mid, np.nan)
    F1, F2 = P.F1, P.F2
    return dict(o=o, h=h, l=l, c=c, e9=e9, e20=e20, e21=e21, rsi7=IT.rsi_calc(c, 7), stk=k,
                std=pd.Series(k).rolling(3).mean().to_numpy(), macd_h=macd - IT.ema(macd, 9),
                bb_up=mid + 2 * sd, bb_lo=mid - 2 * sd, bbw=bbw, bbw_med=pd.Series(bbw).rolling(100).median().to_numpy(),
                don_hi=pd.Series(h).rolling(20).max().shift(1).to_numpy(), don_lo=pd.Series(l).rolling(20).min().shift(1).to_numpy(),
                body=np.abs(c - o), rng=h - l, up_wick=h - np.maximum(o, c), lo_wick=np.minimum(o, c) - l,
                touch_up=pd.Series((l <= e20).astype(int)).rolling(3).max().to_numpy() > 0,
                touch_dn=pd.Series((h >= e20).astype(int)).rolling(3).max().to_numpy() > 0,
                m5_close=F1["close"], m5_e20=F1["e20"], m5_e50=F1["e50"], m5_slope3=F1["slope3"], m5_adx=F1["adx"],
                m5_st=F1["st"], m5_sar=F1["sar"], h1_up=F2["up_s"] > 0.5, h1_dn=F2["dn_s"] > 0.5,
                hour=P.T["utc_hour"], ts=P.ts)


class Frame:
    """Bar + gerbang + filter untuk satu (simbol, time frame)."""

    def __init__(self, sym: str, tf: str, df: pd.DataFrame, point: float):
        self.sym, self.tf, self.point, self.index = sym, tf, point, df.index
        self.o, self.h, self.l, self.c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.v = df["tick_volume"].to_numpy(float)
        self.spr = df["spread"].to_numpy(float) * point
        self.ts = df.index.asi8 // 1_000_000_000
        self.T = RS.time_ctx(self.ts)
        h1, h2 = HTF[tf]
        self.F1 = htf_features(df, h1, TF_MIN[tf], self.T["tday"])
        self.F2 = self.F1 if h2 == h1 else htf_features(df, h2, TF_MIN[tf], self.T["tday"])
        n = len(self.c)
        if tf == "M1":
            self.atr, ratio = self.F1["atr"], self.F1["atr_ratio"]
        else:
            self.atr = pd.Series(IT.true_range(self.h, self.l, self.c)).rolling(14).mean().to_numpy()
            ratio = self.atr / pd.Series(self.atr).rolling(20).mean().to_numpy()
        tfs = TF_MIN[tf] * 60
        ent = np.zeros(n, bool)
        ent[:-1] = (self.ts[1:] - self.ts[:-1]) <= 3 * tfs
        nxt_min = np.r_[(self.ts[1:] % 86400) // 60, 0]
        roll = (nxt_min >= 1245) & (nxt_min < 1395)
        spr_next = np.r_[self.spr[1:], np.inf]
        with np.errstate(invalid="ignore"):
            self.gate = (ent & np.isfinite(self.atr) & (self.atr > 0) & (spr_next <= GATE * self.atr) & ~roll
                         & (np.arange(n) >= WARM))
            hour = nxt_min // 60
            sess = (hour >= 7) & (hour < 20)
            bot = sess & (ratio >= 0.8) & (ratio <= 1.6)
        self.up, self.dn = self.F1["up"] > 0.5, self.F1["dn"] > 0.5
        self._sess, self._bot = sess, bot

    def masks(self) -> tuple[list, list]:
        g = self.gate
        return ([g, g & self.up, g & self._sess, g & self._bot], [g, g & self.dn, g & self._sess, g & self._bot])


def prepare(sym: str, tf: str, noise: int | None = None) -> Frame:
    df, point = load_bars(sym, tf)
    if noise is not None:
        df = randomize(df, noise)
    return Frame(sym, tf, df, point)


def signals(P: Frame, heavy: bool = True) -> tuple[dict, dict]:
    S, M = RS.build(P.o, P.h, P.l, P.c, P.v, P.ts, TF_MIN[P.tf], heavy=heavy, T=P.T,
                    ny_open_min=570 if P.sym in INDEX_US else 480)
    for name, (b, s) in SL.build_rules(lab_arrays(P), seed=0).items():
        S[name] = (np.asarray(b, bool), np.asarray(s, bool))
        grp, desc = SL.RULE_INFO[name]
        M[name] = (f"skill/lab: {grp}", desc)
    return S, M


# ----------------------------------------------------------------------------- hasil per bar (semua entri sekaligus)
def outcomes(P: Frame, ex: dict, buy: bool, idx: np.ndarray, sscale: float = 1.0, gap_fill: bool = True):
    """Untuk tiap bar sinyal di idx (masuk di open bar berikutnya): (r, r_optimistis, indeks bar keluar; -1 bila data habis)."""
    n = len(P.c)
    T = ex["t_hard"]
    res = np.full(len(idx), np.nan)
    opt = np.full(len(idx), np.nan)
    xi = np.full(len(idx), -1, np.int64)
    age = np.arange(1, T + 1)
    for a0 in range(0, len(idx), CHUNK):
        ib = idx[a0:a0 + CHUNK]
        m = len(ib)
        j = ib + 1
        K = j[:, None] + np.arange(T)[None, :]
        valid = K < n
        K = np.minimum(K, n - 1)
        atr = P.atr[ib]
        sl_d = ex["sl"] * atr
        s = P.spr * sscale
        if buy:
            e = P.o[j] + s[j]
            E = e[:, None]
            fav = P.h[K] - E
            adv = E - P.l[K]
            advo = E - P.o[K]
            clm = P.c[K] - E
        else:
            e = P.o[j]
            E = e[:, None]
            sk = s[K]
            fav = E - (P.l[K] + sk)
            adv = (P.h[K] + sk) - E
            advo = (P.o[K] + sk) - E
            clm = E - (P.c[K] + sk)
        stop = np.broadcast_to(sl_d[:, None], K.shape)            # jarak rugi yang memicu stop (negatif = stop di zona laba)
        if ex["lock"] is not None:
            tp_d = ex["tp"] * atr
            reached = fav >= (ex["lock"] * tp_d)[:, None]
            before = np.zeros(K.shape, bool)
            before[:, 1:] = np.logical_or.accumulate(reached, axis=1)[:, :-1]
            stop = np.where(before, -(ex["buf"] * tp_d)[:, None], stop)
        if ex["trail"] is not None:
            best = np.zeros(K.shape)
            best[:, 1:] = np.maximum.accumulate(np.maximum(fav, 0.0), axis=1)[:, :-1]
            stop = np.minimum(stop, (ex["trail"] * atr)[:, None] - best)
        hsl = adv >= stop
        htp = (fav >= (ex["tp"] * atr)[:, None]) if ex["tp"] else np.zeros(K.shape, bool)
        prog = clm / sl_d[:, None]
        ht = np.broadcast_to(age >= T, K.shape)
        if ex["t_stop"]:
            ht = ht | ((age >= ex["t_stop"]) & (prog < ex["prog"]))
        ev = (hsl | htp | ht) & valid
        has = ev.any(1)
        k = ev.argmax(1)
        r_ = np.arange(m)
        sl_k, tp_k = hsl[r_, k], htp[r_, k]
        st_k, ao_k = stop[r_, k], advo[r_, k]
        tpr = (ex["tp"] / ex["sl"]) if ex["tp"] else 0.0
        val = np.where(sl_k, -st_k / sl_d, np.where(tp_k, tpr, prog[r_, k]))
        vopt = np.where(sl_k & tp_k, tpr, val)
        if gap_fill:                                   # harga buka sudah melewati SL/TP: terisi di harga buka (MT5: harga pasar)
            g_sl = (ao_k >= st_k) & (k > 0) & (sl_k | tp_k)
            g_tp = ((-ao_k >= ex["tp"] * atr) & (k > 0) & ~g_sl) if ex["tp"] else np.zeros(m, bool)
            gap = g_sl | g_tp
            val = np.where(gap, -ao_k / sl_d, val)
            vopt = np.where(gap, -ao_k / sl_d, vopt)
        res[a0:a0 + m] = np.where(has, val, np.nan)
        opt[a0:a0 + m] = np.where(has, vopt, np.nan)
        xi[a0:a0 + m] = np.where(has, j + k, -1)
    return res, opt, xi


def outcome_tables(P: Frame) -> list:
    """[exit][0=buy,1=sell] -> (r_net, r_gross, r_opt, idx_keluar) sepanjang n bar (hanya bar yang lolos gerbang)."""
    idx = np.flatnonzero(P.gate)
    n = len(P.c)
    tabs = []
    for _, ex in EXITS:
        per_side = []
        for buy in (True, False):
            rn, ro, xi = outcomes(P, ex, buy, idx, 1.0)
            rg, _, _ = outcomes(P, ex, buy, idx, 0.0)
            full = []
            for v, fill, dt in ((rn, np.nan, np.float32), (rg, np.nan, np.float32), (ro, np.nan, np.float32), (xi, -1, np.int64)):
                a = np.full(n, fill, dt)
                a[idx] = v
                full.append(a)
            per_side.append(tuple(full))
        tabs.append(per_side)
    return tabs


def greedy(cl: list, xl: list, rl: list, ts: list, cd: int) -> list:
    """Satu posisi sekaligus: sinyal ke-p dipakai bila bar-nya >= bar keluar trade sebelumnya (+ jeda setelah rugi)."""
    out, p, m = [], 0, len(cl)
    while p < m:
        e = xl[p]
        if e < 0:
            p += 1
            continue
        out.append(p)
        nxt = e
        if rl[p] < 0:
            nxt = bisect.bisect_left(ts, ts[e] + cd, e)
        p = bisect.bisect_left(cl, nxt, p + 1)
    return out


# ----------------------------------------------------------------------------- penyaringan
def day_code(s: str) -> int:
    return int(s.replace("-", ""))


def calendar(tf: str, symbols: list[str]) -> np.ndarray:
    first = day_code(SPLITS[tf][0])
    codes: set = set()
    for s in symbols:
        df, _ = load_bars(s, tf)
        td = RS.time_ctx(df.index.asi8 // 1_000_000_000)["tday"]
        codes.update(np.unique(td[td >= first]).tolist())
    return np.array(sorted(codes), np.int64)


def config_names(sig_names: list[str]) -> list[tuple]:
    return [(s, m, f, e) for s in sig_names for m in MODES for f in FILTERS for e, _ in EXITS]


def entry_day(P: Frame, days: np.ndarray) -> np.ndarray:
    td = np.r_[P.T["tday"][1:], 0]
    pos = np.clip(np.searchsorted(days, td), 0, len(days) - 1)
    return np.where(days[pos] == td, pos, -1)


def run_configs(P: Frame, S: dict, names: list[str], eday: np.ndarray, D: int, bounds: list, sym_i: int, acc: dict) -> None:
    tabs = outcome_tables(P)
    ts = P.ts.tolist()
    cd = max(900, TF_MIN[P.tf] * 60)
    mL, mS = P.masks()
    split_of = np.zeros(D, np.int64)
    split_of[bounds[1][0]:] = 1
    split_of[bounds[2][0]:] = 2
    for k_sig, name in enumerate(names):
        b, s = S[name]
        for mi, mode in enumerate(MODES):
            lb, ls = (b, s) if mode == "ikut" else (s, b)
            for fi in range(len(FILTERS)):
                lm = lb & mL[fi]
                sm = ls & mS[fi]
                both = lm & sm
                if both.any():
                    lm, sm = lm & ~both, sm & ~both
                idx = np.flatnonzero(lm | sm)
                if not len(idx):
                    continue
                isl = lm[idx]
                cl = idx.tolist()
                for ei in range(NE):
                    tb, ts_ = tabs[ei]
                    xl_ = np.where(isl, tb[3][idx], ts_[3][idx])
                    rn = np.where(isl, tb[0][idx], ts_[0][idx])
                    sel = greedy(cl, xl_.tolist(), rn.tolist(), ts, cd)
                    if not sel:
                        continue
                    sel = np.asarray(sel)
                    bars, side, r = idx[sel], isl[sel], rn[sel].astype(float)
                    d = eday[bars]
                    rg = np.nan_to_num(np.where(side, tb[1][bars], ts_[1][bars]).astype(float))
                    ro = np.nan_to_num(np.where(side, tb[2][bars], ts_[2][bars]).astype(float))
                    cfg = ((k_sig * len(MODES) + mi) * len(FILTERS) + fi) * NE + ei
                    n_d = np.bincount(d, minlength=D)
                    s_d = np.bincount(d, weights=r, minlength=D)
                    acc["N"][cfg] += n_d.astype(np.int32)
                    acc["S"][cfg] += s_d
                    acc["W"][cfg] += np.bincount(d, weights=(r > 0).astype(float), minlength=D)
                    acc["GP"][cfg] += np.bincount(d, weights=np.maximum(r, 0.0), minlength=D)
                    acc["G"][cfg] += np.bincount(d, weights=rg, minlength=D)
                    acc["O"][cfg] += np.bincount(d, weights=ro, minlength=D)
                    acc["sS"][sym_i, cfg] = s_d
                    acc["sN"][sym_i, cfg] = n_d
                    sp = split_of[d]
                    for q, w in enumerate(((r > 0).astype(float), np.maximum(r, 0.0), rg)):
                        acc["st"][sym_i, cfg, :, q] = np.bincount(sp, weights=w, minlength=3)


def screen(tf: str, noise: int | None = None, symbols: list[str] | None = None, log=print, heavy: bool = True) -> Path:
    lower_priority()
    symbols = symbols or SYMBOLS
    t0 = time.time()
    days = calendar(tf, symbols)
    D = len(days)
    b_val, b_hold = (int(np.searchsorted(days, day_code(x))) for x in SPLITS[tf][1:])
    bounds = [(0, b_val), (b_val, b_hold), (b_hold, D)]
    names, meta, acc = None, None, None
    info = {}
    for si, sym in enumerate(symbols):
        P = prepare(sym, tf, noise)
        eday = entry_day(P, days)
        P.gate = P.gate & (eday >= 0)
        S, M = signals(P, heavy=heavy)
        if names is None:
            names, meta = list(S), M
            C = len(names) * len(MODES) * len(FILTERS) * NE
            acc = {k: np.zeros((C, D), np.float32) for k in ("S", "W", "GP", "G", "O")}
            acc["N"] = np.zeros((C, D), np.int32)
            acc["sS"] = np.zeros((len(symbols), C, D), np.float32)
            acc["sN"] = np.zeros((len(symbols), C, D), np.uint16)
            acc["st"] = np.zeros((len(symbols), C, 3, 3), np.float32)
        elif list(S) != names:
            raise RuntimeError(f"daftar sinyal {sym} berbeda")
        run_configs(P, S, names, eday, D, bounds, si, acc)
        info[sym] = dict(bars=len(P.c), gate=int(P.gate.sum()), first=str(P.index[0])[:10], last=str(P.index[-1])[:10])
        log(f"  {tf} {sym:7s} bar {len(P.c):6d}  lolos gerbang {P.gate.sum():6d}  ({time.time() - t0:.0f}s)", flush=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    tag = "" if noise is None else f"_acak{noise}"
    out = CACHE / f"{tf}{tag}.npz"
    meta_blob = dict(tf=tf, noise=noise, symbols=symbols, names=names, meta=meta, days=days, bounds=bounds, info=info)
    arrays = {k: v for k, v in acc.items() if not (noise is not None and k in ("sS", "sN", "st"))}
    np.savez_compressed(out, **arrays, blob=np.frombuffer(pickle.dumps(meta_blob), dtype=np.uint8))
    log(f"{tf}{tag}: {len(names)} sinyal, {acc['S'].shape[0]} konfigurasi, {D} hari -> {out} ({time.time() - t0:.0f}s)")
    return out


def load_screen(path: Path) -> dict:
    with np.load(path) as z:
        res = pickle.loads(z["blob"].tobytes())
        for k in z.files:
            if k != "blob":
                res[k] = z[k]
    res["cfgs"] = config_names(res["names"])
    return res


# ----------------------------------------------------------------------------- statistik
def split_stats(S: np.ndarray, N: np.ndarray, lo: int, hi: int, extra: dict | None = None) -> pd.DataFrame:
    """Statistik per konfigurasi pada hari [lo, hi): n, net/trade, t klaster hari, total R, drawdown; opsional W/GP/G/O."""
    s = S[:, lo:hi].astype(np.float64)
    n = N[:, lo:hi].astype(np.float64)
    nt = n.sum(1)
    tot = s.sum(1)
    mean = np.divide(tot, nt, out=np.full_like(tot, np.nan), where=nt > 0)
    res = s - n * np.nan_to_num(mean)[:, None]
    gd = (n > 0).sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        se = np.sqrt(np.where(gd > 1, gd / np.maximum(gd - 1, 1), np.nan) * (res ** 2).sum(1)) / nt
        t = mean / se
    cum = np.cumsum(s, axis=1)
    peak = np.maximum.accumulate(np.maximum(cum, 0.0), axis=1)
    out = pd.DataFrame({"n": nt.astype(int), "net": mean, "t": t, "total": tot, "dd": (peak - cum).max(1) if hi > lo else 0.0,
                        "hari": gd.astype(int)})
    if extra:
        W = extra["W"][:, lo:hi].astype(np.float64).sum(1)
        GP = extra["GP"][:, lo:hi].astype(np.float64).sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            out["win"] = W / nt
            out["pf"] = GP / (GP - tot)
            out["gross"] = extra["G"][:, lo:hi].astype(np.float64).sum(1) / nt
            out["opt"] = extra["O"][:, lo:hi].astype(np.float64).sum(1) / nt
    return out


def reality_check(X: np.ndarray, B: int = 1000, block: int = 5, seed: int = 7) -> tuple[np.ndarray, np.ndarray]:
    """X = (hari x K) hasil harian. -> (statistik tiap kolom, distribusi bootstrap dari maksimum) dengan bootstrap stasioner."""
    D, K = X.shape
    X = X.astype(np.float64)
    mu = X.mean(0)
    sd = X.std(0, ddof=1)
    ok = sd > 0
    stat = np.where(ok, np.sqrt(D) * mu / np.where(ok, sd, 1.0), -np.inf)
    rng = np.random.default_rng(seed)
    W = np.zeros((B, D))
    for b in range(B):
        i = rng.integers(D)
        u = rng.random(D)
        jumps = rng.integers(D, size=D)
        idx = np.empty(D, np.int64)
        for t in range(D):
            i = jumps[t] if (t == 0 or u[t] < 1.0 / block) else (i + 1) % D
            idx[t] = i
        W[b] = np.bincount(idx, minlength=D)
    Z = (X - mu)[:, ok] / sd[ok]
    boot = np.empty(B)
    for c0 in range(0, B, 100):
        boot[c0:c0 + 100] = (W[c0:c0 + 100] @ Z / np.sqrt(D)).max(1)
    return stat, boot


def one_sided_p(t: np.ndarray) -> np.ndarray:
    from math import erfc, sqrt
    return np.array([0.5 * erfc(x / sqrt(2)) if np.isfinite(x) else 1.0 for x in np.atleast_1d(t)])


def bh_q(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, float)
    m = len(p)
    if not m:
        return p
    order = np.argsort(p)
    q = p[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(q, 1.0)
    return out


# ----------------------------------------------------------------------------- uji mandiri
def _synth_frame(seed: int, n: int, phi: float = 0.0, spread_pts: float = 2.0, tf: str = "M5") -> Frame:
    raw = SL._synth_m1(seed, n * TF_MIN[tf], phi=phi, spread_pts=spread_pts, start="2025-07-01 00:00")
    raw.index = pd.DatetimeIndex(raw.index).as_unit("ns")
    if "tick_volume" not in raw:
        raw["tick_volume"] = 100.0
    df = raw.resample(f"{TF_MIN[tf]}min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "tick_volume": "sum", "spread": "first"}).dropna()
    return Frame("SINTETIS", tf, df, 0.00001)


def _synth_trend(seed: int, n: int, k: float = 0.15, rho: float = 0.98, spread_pts: float = 2.0) -> Frame:
    """M5 sintetis dengan drift yang berubah lambat (waktu paruh ~34 bar): tren sungguhan yang harus bisa dideteksi."""
    rng = np.random.default_rng(seed)
    sd = 0.0006
    z = rng.normal(0, k * sd * np.sqrt(1 - rho ** 2), n)
    mu = np.zeros(n)
    for i in range(1, n):
        mu[i] = rho * mu[i - 1] + z[i]
    logp = np.cumsum(mu + rng.normal(0, sd, n))
    prev = np.r_[0.0, logp[:-1]]
    b = logp - prev
    mx = (b + np.sqrt(b * b - 2.0 * sd * sd * np.log(1.0 - rng.random(n)))) / 2.0
    mn = (-b + np.sqrt(b * b - 2.0 * sd * sd * np.log(1.0 - rng.random(n)))) / 2.0
    base = 1.1
    df = pd.DataFrame({"open": base * np.exp(prev), "high": base * np.exp(prev + mx), "low": base * np.exp(prev - mn),
                       "close": base * np.exp(logp), "tick_volume": 100.0, "spread": spread_pts},
                      index=pd.date_range("2025-07-01", periods=n, freq="5min").as_unit("ns"))
    return Frame("SINTETIS", "M5", df, 0.00001)


def selftest() -> bool:
    ok = True

    def check(name, cond, extra=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"  [{'OK' if cond else 'GAGAL'}] {name} {extra}")

    # 1. mesin hasil per bar sama dengan simulator lab (tanpa pengisian celah), M1 XAUUSD
    df, point = load_bars("XAUUSD", "M1")
    df = df.iloc[:40000]
    P = Frame("XAUUSD", "M1", df, point)
    L = {"o": P.o.tolist(), "h": P.h.tolist(), "l": P.l.tolist(), "c": P.c.tolist(), "spr": P.spr.tolist(), "atr": P.atr.tolist()}
    rng = np.random.default_rng(1)
    pool = np.flatnonzero(P.gate)
    pool = pool[pool < len(P.c) - 100]
    idx = np.sort(rng.choice(pool, size=min(1500, len(pool)), replace=False))
    for name, ex in EXITS[:3]:
        for buy in (True, False):
            r, ro, xi = outcomes(P, ex, buy, idx, 1.0, gap_fill=False)
            ref = [SL.sim_one(L, int(i), buy, ex, len(P.c)) for i in idx]
            rr = np.array([x[0] if x else np.nan for x in ref])
            kk = np.array([x[2] if x else -1 for x in ref])
            oo = np.array([x[6] if x else np.nan for x in ref])
            same = np.allclose(r, rr, equal_nan=True, atol=1e-9) and (xi == kk).all() and np.allclose(ro, oo, equal_nan=True, atol=1e-9)
            check(f"paritas {name} {'buy' if buy else 'sell'} vs scalp_lab.sim_one ({len(idx)} entri)", same)
    # 2. fitur TF atas sama dengan scalp_lab.build_features (M1)
    F = SL.build_features(df, point)
    A = lab_arrays(P)
    for k in ("m5_close", "m5_e20", "m5_e50", "m5_slope3", "m5_adx", "m5_st", "m5_sar", "stk", "std", "macd_h", "bbw_med",
              "don_hi"):
        a, b = np.asarray(A[k], float), F[k].to_numpy(float)
        check(f"paritas fitur {k}", np.allclose(a[500:], b[500:], equal_nan=True, rtol=1e-9, atol=1e-12))
    check("paritas h1_up/h1_dn", (A["h1_up"][500:] == F["h1_up"].to_numpy()[500:]).all()
          and (A["h1_dn"][500:] == F["h1_dn"].to_numpy()[500:]).all())
    Rl, Rm = SL.build_rules({c: F[c].to_numpy() for c in F.columns}), SL.build_rules(A)
    diff = [k for k in Rl if not ((Rl[k][0][500:] == Rm[k][0][500:]).all() and (Rl[k][1][500:] == Rm[k][1][500:]).all())]
    check("paritas 30 aturan lab (M1)", not diff, str(diff))
    # 3. kausalitas: memotong data tidak mengubah sinyal sebelum titik potong
    for tf, sym, n_full, cut in (("M5", "XAUUSD", 20000, 13001), ("M1", "EURUSD", 16000, 11003), ("H1", "US30", 8000, 6001)):
        full, pt = load_bars(sym, tf)
        full = full.iloc[-n_full:]
        a = Frame(sym, tf, full, pt)
        b = Frame(sym, tf, full.iloc[:cut], pt)
        Sa, _ = signals(a)
        Sb, _ = signals(b)
        leak = [k for k in Sa if not (np.array_equal(Sa[k][0][:cut], Sb[k][0]) and np.array_equal(Sa[k][1][:cut], Sb[k][1]))]
        check(f"kausalitas {len(Sa)} sinyal {sym} {tf}", not leak, str(leak[:12]))
        ma, sa = a.masks()
        mb, sb = b.masks()
        masks_ok = all(np.array_equal(x[:cut - 1], y[:cut - 1]) for x, y in zip(ma + sa, mb + sb))
        check(f"kausalitas filter {sym} {tf}", masks_ok)
    # 4. pemilihan satu-posisi sama dengan cara biasa
    cl = sorted(rng.choice(5000, 700, replace=False).tolist())
    xl = [c + int(rng.integers(1, 30)) for c in cl]
    rl = rng.normal(0, 1, len(cl)).tolist()
    ts = list(range(0, 6000 * 60, 60))
    slow, busy, cool = [], -1, -1
    for p, i in enumerate(cl):
        if i < busy or ts[i] < cool:
            continue
        slow.append(p)
        busy = xl[p]
        if rl[p] < 0:
            cool = ts[xl[p]] + 900
    check("greedy = simulasi berurutan", greedy(cl, xl, rl, ts, 900) == slow)
    # 5. data acak: ukuran bar tetap, arah diacak
    d5, _ = load_bars("EURUSD", "M5")
    nz = randomize(d5, 101)
    check("data acak mempertahankan rentang bar", np.allclose(np.log(nz["high"] / nz["low"]), np.log(d5["high"] / d5["low"])))
    check("data acak OHLC sah", ((nz["high"] >= nz[["open", "close"]].max(axis=1) - 1e-12)
                                 & (nz["low"] <= nz[["open", "close"]].min(axis=1) + 1e-12)).all())
    r0, r1 = np.diff(np.log(d5["close"].to_numpy())), np.diff(np.log(nz["close"].to_numpy()))
    lim = 4 * np.sqrt((r0 ** 4).sum()) / (r0 ** 2).sum()           # 4 x simpangan teori korelasi (return berekor tebal)
    flips = np.where(SL.hash_uniform(d5.index.asi8 // 1_000_000_000, 101) < 0.5, -1.0, 1.0)
    check("arah acak tidak berkorelasi dengan asli", abs(np.corrcoef(r0, r1)[0, 1]) < lim and abs(flips.mean()) < 0.02,
          f"(corr {np.corrcoef(r0, r1)[0, 1]:+.3f}, batas {lim:.3f})")
    # 6. sintetis bercelah akhir pekan: entri acak di jalan acak -> titik tengah kotor (kons, opt) ~0 di semua model keluar.
    #    Banyak benih, karena entri yang tumpang-tindih membuat satu jalur terlalu berderau.
    mids = {name: [] for name, _ in EXITS}
    for seed in range(100, 124):
        Q = _synth_frame(seed, 30000)
        ridx = np.sort(rng.choice(np.flatnonzero(Q.gate), 8000, replace=False))
        rside = rng.random(len(ridx)) < 0.5
        for name, ex in EXITS:
            a = [outcomes(Q, ex, bb, ridx, 0.0) for bb in (True, False)]
            mids[name].append((np.nanmean(np.where(rside, a[0][0], a[1][0])) + np.nanmean(np.where(rside, a[0][1], a[1][1]))) / 2)
    for name, v in mids.items():
        v = np.array(v)
        se = v.std(ddof=1) / np.sqrt(len(v))
        check(f"entri acak netral {name}", abs(v.mean()) < max(3 * se, 0.005), f"({v.mean():+.4f} +- {se:.4f} R, 24 benih)")
    # 7. tren tanam (drift lambat) harus terdeteksi oleh sinyal tren
    Q = _synth_trend(9, 60000)
    S, _ = signals(Q, heavy=False)
    tabs = outcome_tables(Q)
    vals = []
    for name in ("EMA_9_21", "DONCHIAN_20", "SUPERTREND_10_3"):
        b, s = S[name]
        lm, sm = b & Q.gate, s & Q.gate
        idx = np.flatnonzero(lm | sm)
        vals.append(np.nanmean(np.where(lm[idx], tabs[3][0][1][idx], tabs[3][1][1][idx])))       # E4
    check("tren tanam terdeteksi (E4)", np.mean(vals) > 0.05, f"({np.mean(vals):+.4f} R; {np.round(vals, 3).tolist()})")
    print("UJI MANDIRI:", "LULUS" if ok else "ADA YANG GAGAL")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--screen", default="", help="daftar TF dipisah koma: M1,M5,M15,H1")
    ap.add_argument("--noise", type=int, default=None, help="benih data acak (101/102/103)")
    ap.add_argument("--symbols", default="")
    a = ap.parse_args()
    lower_priority()
    if a.selftest:
        return 0 if selftest() else 1
    if a.screen:
        syms = [s.strip() for s in a.symbols.split(",") if s.strip()] or None
        for tf in a.screen.split(","):
            screen(tf.strip(), noise=a.noise, symbols=syms)
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
