r"""Laboratorium scalping: uji MAJU (forward) terkendali untuk indikator tunggal dan gabungan.

TUJUAN (permintaan pengguna 2026-12-23): bot trading harian di demo untuk menguji strategi yang ada, lalu mencari
formulasi indikator yang paling menguntungkan dan belajar dari setiap transaksi. Bot hanya menghasilkan ~7 trade per
hari (SD hasil ~ $3 per trade): jumlah itu TIDAK cukup untuk membedakan puluhan indikator. Laboratorium ini
memecahkannya dengan "trade bayangan": semua aturan di bawah dievaluasi pada SETIAP bar M1 semua simbol bot, dengan
biaya spread nyata dan aturan keluar yang sama dengan bot, tanpa mengirim satu pun order (baca-saja ke MT5).

DESAIN PRA-REGISTRASI (dibekukan sebelum ada data maju; jangan diubah setelah melihat hasil):
  * 30 aturan masuk (11 indikator tunggal, 1 dasar = aturan bot sekarang, 7 tunggal+filter tren M5, 11 gabungan)
    x 3 model keluar (X1 = bot: TP kecil/SL besar; X2 = seimbang; X3 = TP besar/SL kecil) = 90 varian,
    ditambah 1 kontrol "entri acak" per model keluar (bukan hipotesis; tidak ikut koreksi).
  * Sinyal dari bar M1 yang SUDAH tutup; entri di open bar berikutnya (BUY di ask, SELL di bid). Fitur M5/M15/H1
    dibangun dari M1 dan baru dipakai setelah bar-nya tutup (diuji tanpa mengintip: --selftest).
  * Gerbang bot yang sama untuk semua varian: jam 07-20 UTC, rasio ATR 0.8-1.6, spread <= batas simbol, target >= 5x
    spread, satu posisi per simbol per varian, jeda 15 menit setelah loss. SL/TP dalam kelipatan ATR14 M5.
  * Hasil dalam R (1R = jarak SL awal) setelah spread. Slippage dan swap TIDAK dimodelkan (optimis); kesesuaian dengan
    fill bot sebenarnya diperiksa oleh scripts/trade_autopsy.py.
  * Periode: data sebelum FREEZE_AT = riwayat (dipakai untuk menyaring, BUKAN bukti: aturan dirancang setelah melihat
    riset sebelumnya pada data yang sama). Data sesudah FREEZE_AT = forward murni; hanya itu yang dihitung sebagai bukti.
  * Vonis forward (ditetapkan di muka). Keluarga = 90 varian terdaftar (varian dengan < 30 trade di jendela itu dikeluarkan).
    Statistik varian = rata-rata jumlah-R harian / (SD harian / sqrt(hari)); nilai kritis = kuantil 95% dari sebaran maksimum
    keluarga pada bootstrap stasioner (White Reality Check satu-langkah, blok 5 hari, B = 2000):
      terbukti  : >= 20 hari DAN >= 300 trade DAN rata-rata R bersih > 0 DAN statistik varian >= nilai kritis keluarga
                  DAN rata-rata R paruh-validasi riwayat > 0
      kandidat  : >= 10 hari DAN rata-rata R bersih > 0 DAN t (kluster per hari) >= 2.0 (tanpa koreksi; bukan bukti)
      gugur     : >= 300 trade DAN rata-rata + 2 SE < 0
      selain itu: belum terbukti
    Kalibrasi (--selftest dan skrip diagnosa pada data acak murni 10x70 hari / 10x20 hari): p keluarga <= 0.05 pada 0/10 replikasi
    di kedua panjang sampel; SD t per varian 0.99 (70 hari) dan 1.15 (20 hari).
  * Tidak ada yang otomatis masuk ke bot: "approved_for_bot" di knowledge.json hanya diisi MANUSIA setelah vonis "terbukti".
  * Pola baru: tambahkan aturan di build_rules(), naikkan REGISTRY_VERSION, isi RULE_SINCE[id] dengan tanggal penambahan;
    bukti forward aturan itu dihitung sejak tanggal tersebut (bukan mundur).

    .venv\Scripts\python.exe scripts\scalp_lab.py --update            # tarik bar M1 terbaru dari MT5 (baca-saja)
    .venv\Scripts\python.exe scripts\scalp_lab.py --run               # simulasi semua varian + laporan + skill
    .venv\Scripts\python.exe scripts\scalp_lab.py --daily             # --update, autopsi trade, pola luar (pola_luar.py), lalu --run (jadwal harian; > 21:00 UTC)
    .venv\Scripts\python.exe scripts\scalp_lab.py --selftest          # uji kausalitas, simulator, statistik acak/tertanam, jalur forward
    .venv\Scripts\python.exe scripts\scalp_lab.py --parity            # cocokkan dengan quick_scalp_backtest.py pada data tersimpan
    .venv\Scripts\python.exe scripts\scalp_lab.py --rebase            # arsipkan ledger/state (mulai periode forward baru setelah aturan diubah sengaja)

Catatan vonis: "rata-rata R bersih" = R konservatif (SL dihitung lebih dulu bila SL dan TP tersentuh di bar M1 yang sama); R optimistis dan
R bruto (spread nol) hanya dilaporkan sebagai rentang/penjelas, tidak dipakai untuk vonis.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import math
import os
import pickle
import subprocess
import sys
import time
import zlib
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import indicator_tournament as IT  # noqa: E402  (indikator & Reality Check yang sudah diuji)

# ----------------------------------------------------------------------------- konstanta
REGISTRY_VERSION = 1
FREEZE_AT = pd.Timestamp("2026-12-23 00:00:00")   # UTC naif: bar >= ini = forward murni untuk registry v1
RULE_SINCE: dict[str, pd.Timestamp] = {}            # id aturan -> tanggal mulai bukti forward (default FREEZE_AT)

LAB_DIR = ROOT / "data" / "lab"
BARS_DIR = LAB_DIR / "bars"
LEDGER_DAILY = LAB_DIR / "ledger_forward_daily.csv"
LEDGER_WATCH = LAB_DIR / "trades_watch_forward.csv"
STATE_PATH = LAB_DIR / "state.json"
KNOW_PATH = LAB_DIR / "knowledge.json"
REPORT_PATH = ROOT / "docs" / "lab_scalping.md"
SKILL_PATH = ROOT / "docs" / "skill_scalping.md"
AUTOPSY_PATH = LAB_DIR / "autopsy_summary.json"
POLA_LUAR_PATH = LAB_DIR / "pola_luar.json"          # ringkasan pola dari sumber luar (video/buku), ditulis scripts/pola_luar.py
RISET_PATH = LAB_DIR / "riset_ringkasan.json"        # ringkasan riset besar indikator/metode, ditulis scripts/riset_lapor.py

SESSION_START, SESSION_END = 7, 20      # jam UTC sesi quick_scalp
MIN_TP_SPREAD = 5.0                     # target >= 5x spread (sama dengan bot)
ATR_RATIO = (0.8, 1.6)                  # filter rezim ATR risk engine
COOLDOWN_MIN = 15                       # jeda setelah loss (menit)
WARM = 300                              # bar pemanasan indikator
MAX_HARD = 30                           # batas atas t_hard semua model keluar
SYMBOLS13 = ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD", "AUDUSD", "USDCAD", "NZDUSD",
             "EURJPY", "GBPJPY", "XAGUSD", "US500", "US30", "DE40"]

EXITS: dict[str, dict] = {
    # lock = fraksi TP yang memicu SL ke entry + buf x TP (None = tanpa kunci); prog = batas progres (dalam SL) saat time stop lunak
    "X1_bot":     dict(tp=0.35, sl=1.2, lock=0.6, buf=0.1, t_stop=10, t_hard=15, prog=0.35),
    "X2_seimbang": dict(tp=0.6, sl=0.6, lock=None, buf=0.0, t_stop=15, t_hard=20, prog=0.30),
    "X3_tp_besar": dict(tp=1.0, sl=0.5, lock=None, buf=0.0, t_stop=20, t_hard=30, prog=0.30),
}
WATCH_VARIANTS = {"B00_bot_pullback/X1_bot"}          # trade rinci disimpan (kalibrasi simulator vs fill bot)

RULE_INFO: dict[str, tuple[str, str]] = {
    # id: (kelompok, deskripsi)
    "T01_ema_cross":       ("tunggal", "EMA9 memotong EMA21 (M1), tanpa filter"),
    "T02_rsi7_revert":     ("tunggal", "RSI7 M1 kembali masuk dari <30 / >70 (lawan arah)"),
    "T03_stoch_extreme":   ("tunggal", "Stochastic 14-3-3 M1 silang di zona <20 / >80 (lawan arah)"),
    "T04_macd_flip":       ("tunggal", "histogram MACD 12-26-9 M1 memotong nol"),
    "T05_bb_fade":         ("tunggal", "close M1 kembali ke dalam Bollinger 20x2 setelah di luar (lawan arah)"),
    "T06_bb_squeeze":      ("tunggal", "Bollinger M1 menyempit lalu close menembus band"),
    "T07_donchian20":      ("tunggal", "close M1 menembus high/low 20 bar sebelumnya"),
    "T08_engulfing":       ("tunggal", "candle engulfing M1"),
    "T09_pinbar":          ("tunggal", "pin bar M1 (ekor panjang, badan kecil)"),
    "T10_supertrend5":     ("tunggal", "Supertrend 10x3 M5 berbalik arah"),
    "T11_sar5":            ("tunggal", "Parabolic SAR 0.02/0.2 M5 berbalik arah"),
    "B00_bot_pullback":    ("dasar",   "aturan bot sekarang: tren M5 + pullback EMA20 M1 + candle konfirmasi"),
    "F01_ema_cross_t5":    ("tunggal+tren", "EMA9/21 M1 silang searah tren M5"),
    "F02_rsi7_pullback":   ("tunggal+tren", "RSI7 M1 berbalik lewat 40/60 searah tren M5"),
    "F03_stoch_t5":        ("tunggal+tren", "Stochastic M1 silang dari <30 / >70 searah tren M5"),
    "F04_macd_t5":         ("tunggal+tren", "histogram MACD M1 memotong nol searah tren M5"),
    "F05_donchian_t5":     ("tunggal+tren", "tembus 20 bar M1 searah tren M5"),
    "F06_engulf_pb":       ("tunggal+tren", "engulfing di pullback EMA20 searah tren M5"),
    "F07_pinbar_pb":       ("tunggal+tren", "pin bar di pullback EMA20 searah tren M5"),
    "G01_bot_adx25":       ("gabungan", "dasar bot + ADX14 M5 >= 25"),
    "G02_bot_rsi_turn":    ("gabungan", "dasar bot + RSI7 berbalik lewat 40/60 dalam 3 bar"),
    "G03_bot_stoch":       ("gabungan", "dasar bot + Stochastic searah (K>D / K<D)"),
    "G04_bot_macd":        ("gabungan", "dasar bot + histogram MACD searah"),
    "G05_bot_h1":          ("gabungan", "dasar bot + tren H1 searah (EMA50 H1)"),
    "G06_bot_supertrend":  ("gabungan", "dasar bot + Supertrend M5 searah"),
    "G07_bot_ketat":       ("gabungan", "dasar bot + ADX>=25 + tren H1 + Supertrend M5 (konfluensi ketat)"),
    "G08_bot_overlap":     ("gabungan", "dasar bot hanya jam overlap London-New York 12-16 UTC"),
    "G09_donchian_adx_bb": ("gabungan", "tembus 20 bar + ADX>=25 + Bollinger melebar + tren M5"),
    "G10_cross_rsi_adx":   ("gabungan", "EMA9/21 silang + RSI7 searah + ADX>=20"),
    "G11_fade_ekstrem":    ("gabungan", "RSI7 + Stochastic + Bollinger ekstrem bersamaan saat ADX<20 (lawan arah)"),
    "R00_acak":            ("kontrol", "entri acak (arah acak, 1% bar lolos gerbang): menunjukkan biaya murni"),
}
CONTROL_RULES = {"R00_acak"}


# ----------------------------------------------------------------------------- fitur
def _ns(idx) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(idx).as_unit("ns")


def _prev(x: np.ndarray) -> np.ndarray:
    return np.r_[x[:1], x[:-1]]


def xup(a: np.ndarray, b) -> np.ndarray:
    b = np.broadcast_to(np.asarray(b, float), a.shape)
    r = (a > b) & (_prev(a) <= _prev(b))
    r[0] = False
    return r


def xdn(a: np.ndarray, b) -> np.ndarray:
    b = np.broadcast_to(np.asarray(b, float), a.shape)
    r = (a < b) & (_prev(a) >= _prev(b))
    r[0] = False
    return r


def roll_any(x: np.ndarray, n: int) -> np.ndarray:
    return pd.Series(x.astype(float)).rolling(n, min_periods=1).max().to_numpy() > 0


def _resample(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    return df[["open", "high", "low", "close"]].resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


def _align(base_index: pd.DatetimeIndex, htf: pd.DataFrame, minutes: int) -> pd.DataFrame:
    """Baris HTF terakhir yang sudah TUTUP saat bar M1 (open t) tutup di t+1 menit (bar HTF tersedia di open+minutes)."""
    right = htf.copy()
    right["_avail"] = _ns(right.index + pd.Timedelta(minutes=minutes))
    right = right.reset_index(drop=True).sort_values("_avail")
    left = pd.DataFrame({"_avail": _ns(base_index + pd.Timedelta(minutes=1)), "_pos": np.arange(len(base_index))})
    m = pd.merge_asof(left, right, on="_avail", direction="backward").sort_values("_pos")
    m = m.drop(columns=["_avail", "_pos"])
    m.index = base_index
    return m


def build_features(df: pd.DataFrame, point: float, fill_zero_spread: bool = True) -> pd.DataFrame:
    """Fitur per bar M1 (indeks = waktu BUKA bar; nilai dihitung dari bar tersebut dan sebelumnya saja)."""
    df = df.copy()
    df.index = _ns(df.index)
    df = df[~df.index.duplicated(keep="first")].sort_index()
    idx = df.index
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    sp = df["spread"].to_numpy(float)
    hrs = idx.hour.to_numpy()
    if fill_zero_spread:
        med = np.full(24, np.nan)
        for hh in range(24):
            m = (hrs == hh) & (sp > 0)
            if m.any():
                med[hh] = np.median(sp[m])
        overall = float(np.median(sp[sp > 0])) if (sp > 0).any() else 0.0
        med = np.where(np.isfinite(med), med, overall)
        sp = np.where(sp > 0, sp, med[hrs])
    n = len(c)
    F = pd.DataFrame(index=idx)
    F["o"], F["h"], F["l"], F["c"] = o, h, l, c
    F["spr_pts"], F["spr"] = sp, sp * point
    F["hour"] = hrs
    ts_s = idx.asi8 // 1_000_000_000
    F["ts"] = ts_s
    d = np.diff(ts_s, prepend=ts_s[0])
    cs = np.cumsum((d > 180).astype(np.int64))
    end = np.minimum(np.arange(n) + MAX_HARD + 2, n - 1)
    F["gap_ok"] = (cs[end] - cs) == 0
    # --- M1
    e9, e20, e21 = IT.ema(c, 9), IT.ema(c, 20), IT.ema(c, 21)
    F["e9"], F["e20"], F["e21"] = e9, e20, e21
    F["rsi7"] = IT.rsi_calc(c, 7)
    ll, hh_ = pd.Series(l).rolling(14).min().to_numpy(), pd.Series(h).rolling(14).max().to_numpy()
    raw_k = 100.0 * (c - ll) / np.where(hh_ - ll > 0, hh_ - ll, np.nan)
    k = pd.Series(raw_k).rolling(3).mean().to_numpy()
    F["stk"], F["std"] = k, pd.Series(k).rolling(3).mean().to_numpy()
    macd = IT.ema(c, 12) - IT.ema(c, 26)
    F["macd_h"] = macd - IT.ema(macd, 9)
    mid = IT.sma(c, 20)
    sd = pd.Series(c).rolling(20).std(ddof=0).to_numpy()
    F["bb_up"], F["bb_lo"] = mid + 2 * sd, mid - 2 * sd
    bbw = 4 * sd / np.where(mid != 0, mid, np.nan)
    F["bbw"] = bbw
    F["bbw_med"] = pd.Series(bbw).rolling(100).median().to_numpy()
    F["don_hi"] = pd.Series(h).rolling(20).max().shift(1).to_numpy()
    F["don_lo"] = pd.Series(l).rolling(20).min().shift(1).to_numpy()
    body, rng = np.abs(c - o), h - l
    F["body"], F["rng"] = body, rng
    F["up_wick"], F["lo_wick"] = h - np.maximum(o, c), np.minimum(o, c) - l
    F["touch_up"] = pd.Series((l <= e20).astype(int)).rolling(3).max().to_numpy() > 0
    F["touch_dn"] = pd.Series((h >= e20).astype(int)).rolling(3).max().to_numpy() > 0
    # --- M5
    m5 = _resample(df, "5min")
    h5, l5, c5 = m5["high"].to_numpy(float), m5["low"].to_numpy(float), m5["close"].to_numpy(float)
    e20_5, e50_5 = IT.ema(c5, 20), IT.ema(c5, 50)
    atr5 = pd.Series(IT.true_range(h5, l5, c5)).rolling(14).mean().to_numpy()
    f5 = pd.DataFrame({
        "m5_close": c5, "m5_e20": e20_5, "m5_e50": e50_5,
        "m5_slope3": e20_5 - pd.Series(e20_5).shift(3).to_numpy(),
        "m5_atr": atr5, "m5_atr_ratio": atr5 / pd.Series(atr5).rolling(20).mean().to_numpy(),
        "m5_adx": IT.adx_di(h5, l5, c5, 14)[2],
        "m5_st": IT.supertrend_dir(h5, l5, c5, 10, 3.0),
        "m5_sar": IT.psar_dir(h5, l5, 0.02, 0.2),
    }, index=m5.index)
    F = F.join(_align(idx, f5, 5))
    # --- H1 (tren searah: close > EMA50 dan EMA50 naik 3 bar)
    h1 = _resample(df, "1h")
    c1h = h1["close"].to_numpy(float)
    e50h = IT.ema(c1h, 50)
    slope = e50h - pd.Series(e50h).shift(3).to_numpy()
    f1h = pd.DataFrame({"h1_up": ((c1h > e50h) & (slope > 0)).astype(float),
                        "h1_dn": ((c1h < e50h) & (slope < 0)).astype(float)}, index=h1.index)
    F = F.join(_align(idx, f1h, 60))
    F["h1_up"], F["h1_dn"] = F["h1_up"].fillna(0).astype(bool), F["h1_dn"].fillna(0).astype(bool)
    return F


# ----------------------------------------------------------------------------- aturan
def hash_uniform(ts: np.ndarray, salt: int) -> np.ndarray:
    """Bilangan acak seragam [0,1) deterministik dari timestamp (splitmix64): hasilnya tetap saat data baru ditambahkan."""
    add = np.uint64((int(salt) * 0x9E3779B97F4A7C15) % (1 << 64))
    with np.errstate(over="ignore"):
        x = np.asarray(ts).astype(np.uint64) + add
        x = (x ^ (x >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        x = (x ^ (x >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        x = x ^ (x >> np.uint64(31))
    return (x >> np.uint64(11)).astype(np.float64) / float(1 << 53)


def build_rules(A: dict, seed: int = 0) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Semua aturan masuk -> (buy, sell) boolean per bar M1 (nilai bar ke-i memakai bar <= i saja)."""
    o, h, l, c = A["o"], A["h"], A["l"], A["c"]
    e9, e20, e21 = A["e9"], A["e20"], A["e21"]
    rsi7, stk, std, macd_h = A["rsi7"], A["stk"], A["std"], A["macd_h"]
    adx, st, sar = A["m5_adx"], A["m5_st"], A["m5_sar"]
    up5 = (A["m5_e20"] > A["m5_e50"]) & (A["m5_close"] > A["m5_e20"]) & (A["m5_slope3"] > 0)
    dn5 = (A["m5_e20"] < A["m5_e50"]) & (A["m5_close"] < A["m5_e20"]) & (A["m5_slope3"] < 0)
    bull, bear = (c > o) & (c > e9), (c < o) & (c < e9)
    tu, td = A["touch_up"], A["touch_dn"]
    bot_b, bot_s = up5 & tu & bull, dn5 & td & bear
    po, pc = _prev(o), _prev(c)
    eng_b = (c > o) & (pc < po) & (c >= po) & (o <= pc)
    eng_s = (c < o) & (pc > po) & (c <= po) & (o >= pc)
    body, rng, lw, uw = A["body"], A["rng"], A["lo_wick"], A["up_wick"]
    pin_b = (rng > 0) & (lw >= 0.6 * rng) & (body <= 0.3 * rng) & (uw <= 0.15 * rng)
    pin_s = (rng > 0) & (uw >= 0.6 * rng) & (body <= 0.3 * rng) & (lw <= 0.15 * rng)
    pstk = _prev(stk)
    bbw, bbw_med = A["bbw"], A["bbw_med"]
    squeeze = _prev(bbw) < 0.8 * _prev(bbw_med)
    don_b, don_s = c > A["don_hi"], c < A["don_lo"]
    exp_bb = bbw > _prev(bbw)
    rs_up, rs_dn = roll_any(xup(rsi7, 40), 3), roll_any(xdn(rsi7, 60), 3)
    h1u, h1d = A["h1_up"], A["h1_dn"]
    ov = (A["hour"] >= 12) & (A["hour"] < 16)
    cond_b = (rsi7 < 20) & (stk < 20) & (c < A["bb_lo"]) & (adx < 20)
    cond_s = (rsi7 > 80) & (stk > 80) & (c > A["bb_up"]) & (adx < 20)
    fade_b, fade_s = cond_b & ~_prev(cond_b), cond_s & ~_prev(cond_s)

    R: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    R["T01_ema_cross"] = (xup(e9, e21), xdn(e9, e21))
    R["T02_rsi7_revert"] = (xup(rsi7, 30), xdn(rsi7, 70))
    R["T03_stoch_extreme"] = (xup(stk, std) & (pstk < 20), xdn(stk, std) & (pstk > 80))
    R["T04_macd_flip"] = (xup(macd_h, 0.0), xdn(macd_h, 0.0))
    R["T05_bb_fade"] = ((_prev(c) < _prev(A["bb_lo"])) & (c >= A["bb_lo"]),
                        (_prev(c) > _prev(A["bb_up"])) & (c <= A["bb_up"]))
    R["T06_bb_squeeze"] = (squeeze & (c > A["bb_up"]), squeeze & (c < A["bb_lo"]))
    R["T07_donchian20"] = (don_b, don_s)
    R["T08_engulfing"] = (eng_b, eng_s)
    R["T09_pinbar"] = (pin_b, pin_s)
    R["T10_supertrend5"] = ((st == 1) & (_prev(st) == -1), (st == -1) & (_prev(st) == 1))
    R["T11_sar5"] = ((sar == 1) & (_prev(sar) == -1), (sar == -1) & (_prev(sar) == 1))
    R["B00_bot_pullback"] = (bot_b, bot_s)
    R["F01_ema_cross_t5"] = (up5 & xup(e9, e21), dn5 & xdn(e9, e21))
    R["F02_rsi7_pullback"] = (up5 & xup(rsi7, 40), dn5 & xdn(rsi7, 60))
    R["F03_stoch_t5"] = (up5 & xup(stk, std) & (pstk < 30), dn5 & xdn(stk, std) & (pstk > 70))
    R["F04_macd_t5"] = (up5 & xup(macd_h, 0.0), dn5 & xdn(macd_h, 0.0))
    R["F05_donchian_t5"] = (up5 & don_b, dn5 & don_s)
    R["F06_engulf_pb"] = (up5 & tu & eng_b, dn5 & td & eng_s)
    R["F07_pinbar_pb"] = (up5 & tu & pin_b, dn5 & td & pin_s)
    R["G01_bot_adx25"] = (bot_b & (adx >= 25), bot_s & (adx >= 25))
    R["G02_bot_rsi_turn"] = (bot_b & rs_up, bot_s & rs_dn)
    R["G03_bot_stoch"] = (bot_b & (stk > std), bot_s & (stk < std))
    R["G04_bot_macd"] = (bot_b & (macd_h > 0), bot_s & (macd_h < 0))
    R["G05_bot_h1"] = (bot_b & h1u, bot_s & h1d)
    R["G06_bot_supertrend"] = (bot_b & (st == 1), bot_s & (st == -1))
    R["G07_bot_ketat"] = (bot_b & (adx >= 25) & h1u & (st == 1), bot_s & (adx >= 25) & h1d & (st == -1))
    R["G08_bot_overlap"] = (bot_b & ov, bot_s & ov)
    R["G09_donchian_adx_bb"] = (up5 & don_b & (adx >= 25) & exp_bb, dn5 & don_s & (adx >= 25) & exp_bb)
    R["G10_cross_rsi_adx"] = (xup(e9, e21) & (rsi7 > 50) & (adx >= 20), xdn(e9, e21) & (rsi7 < 50) & (adx >= 20))
    R["G11_fade_ekstrem"] = (fade_b, fade_s)
    pick = hash_uniform(A["ts"], 2 * seed + 1) < 0.01          # acak deterministik per timestamp: tidak berubah saat data bertambah
    side = hash_uniform(A["ts"], 2 * seed + 2) < 0.5
    R["R00_acak"] = (pick & side, pick & ~side)
    return R


# ----------------------------------------------------------------------------- simulasi
def sim_one(L: dict, i: int, buy: bool, ex: dict, n: int, spread_scale: float = 1.0):
    """Satu trade dari sinyal di bar i (entri di open i+1). Konvensi = scripts/quick_scalp_backtest.py:
    SL dicek dulu bila SL & TP tersentuh di bar yang sama (konservatif); BUY keluar di bid, SELL di ask (= bid + spread bar itu).
    Return (r, alasan, k_keluar, biaya_r, entry, sl_d, r_opt) atau None bila data kurang.
    r_opt = hasil trade yang sama bila urutan ambigu (SL & TP sama-sama tersentuh dalam satu bar M1) jatuh ke TP: batas optimistis.
    Urutan sebenarnya hanya bisa dipastikan dari data tick; [r, r_opt] adalah rentang yang tidak bisa dipersempit oleh data M1.
    spread_scale = 0.0 memberi trade yang sama tanpa spread: selisihnya dengan hasil normal = biaya spread yang tepat (termasuk efeknya pada
    peluang kena TP/SL), jadi keunggulan bruto aturan masuk terpisah bersih dari biaya."""
    o, h, l, c, spr, atr = L["o"], L["h"], L["l"], L["c"], L["spr"], L["atr"]
    j = i + 1
    if j >= n:
        return None
    a = atr[i]
    tp_d, sl_d = ex["tp"] * a, ex["sl"] * a
    entry = o[j] + (spr[j] * spread_scale if buy else 0.0)
    sl = entry - sl_d if buy else entry + sl_d
    tpp = entry + tp_d if buy else entry - tp_d
    lock = ex["lock"]
    lock_at = (lock * tp_d) if lock is not None else float("inf")
    buf = ex["buf"] * tp_d
    t_stop, t_hard, prog_thr = int(ex["t_stop"]), int(ex["t_hard"]), ex["prog"]
    locked, amb = False, False
    exit_px, reason, k = None, "", j
    for k in range(j, min(j + t_hard + 1, n)):
        add = 0.0 if buy else spr[k] * spread_scale
        hi, lo, cl = h[k] + add, l[k] + add, c[k] + add
        if buy:
            if lo <= sl:
                exit_px, reason = sl, ("lock" if locked else "sl")
                amb = hi >= tpp
                break
            if hi >= tpp:
                exit_px, reason = tpp, "tp"
                break
            if not locked and hi - entry >= lock_at:
                locked, sl = True, entry + buf
        else:
            if hi >= sl:
                exit_px, reason = sl, ("lock" if locked else "sl")
                amb = lo <= tpp
                break
            if lo <= tpp:
                exit_px, reason = tpp, "tp"
                break
            if not locked and entry - lo >= lock_at:
                locked, sl = True, entry - buf
        age = k - j + 1
        prog = ((cl - entry) if buy else (entry - cl)) / sl_d
        if age >= t_hard:
            exit_px, reason = cl, "hard_time"
            break
        if age >= t_stop and prog < prog_thr:
            exit_px, reason = cl, "time"
            break
    if exit_px is None:
        return None
    r = ((exit_px - entry) if buy else (entry - exit_px)) / sl_d
    cost_r = (spr[j] if buy else spr[k]) * spread_scale / sl_d
    r_opt = (tp_d / sl_d) if amb else r
    return r, reason, k, cost_r, entry, sl_d, r_opt


def simulate(L: dict, gate: np.ndarray, buy: np.ndarray, sell: np.ndarray, ex: dict, ts_s: np.ndarray) -> dict:
    """Semua trade satu varian pada satu simbol: satu posisi sekaligus, jeda 15 menit setelah loss."""
    n = len(ts_s)
    both = buy & sell
    idxs = np.flatnonzero(((buy | sell) & ~both) & gate)
    out = {k: [] for k in ("i", "dir", "r", "reason", "cost", "entry", "sl_d", "bars", "r_opt", "r_gross")}
    busy, cool_until = -1, -1
    spr = L["spr"]
    for i in idxs.tolist():
        if i + 1 >= n or i + 1 <= busy or ts_s[i] < cool_until:
            continue
        a = L["atr"][i]
        if not (a > 0) or ex["tp"] * a < MIN_TP_SPREAD * spr[i]:
            continue
        b = bool(buy[i])
        res = sim_one(L, i, b, ex, n)
        if res is None:
            continue
        r, reason, k, cost_r, entry, sl_d, r_opt = res
        res0 = sim_one(L, i, b, ex, n, 0.0)
        out["r_gross"].append(res0[0] if res0 is not None else r)
        out["r_opt"].append(r_opt)
        out["i"].append(i); out["dir"].append(1 if b else -1); out["r"].append(r); out["reason"].append(reason)
        out["cost"].append(cost_r); out["entry"].append(entry); out["sl_d"].append(sl_d); out["bars"].append(k - i)
        busy = k
        if r < 0:
            cool_until = int(ts_s[k]) + COOLDOWN_MIN * 60
    return out


def prepare_symbol(df: pd.DataFrame, point: float, fill_zero_spread: bool = True):
    F = build_features(df, point, fill_zero_spread)
    A = {c: F[c].to_numpy() for c in F.columns}
    L = {"o": A["o"].tolist(), "h": A["h"].tolist(), "l": A["l"].tolist(), "c": A["c"].tolist(),
         "spr": A["spr"].tolist(), "atr": A["m5_atr"].tolist()}
    ts_s = F.index.asi8 // 1_000_000_000
    return F, A, L, ts_s


def common_gate(A: dict, max_spread_pts: float, warm: int = WARM) -> np.ndarray:
    n = len(A["c"])
    g = (A["hour"] >= SESSION_START) & (A["hour"] < SESSION_END)
    g &= np.isfinite(A["m5_atr"]) & (A["m5_atr"] > 0)
    g &= (A["m5_atr_ratio"] >= ATR_RATIO[0]) & (A["m5_atr_ratio"] <= ATR_RATIO[1])
    g &= A["spr_pts"] <= max_spread_pts
    g &= A["gap_ok"]
    g &= np.arange(n) >= warm
    return g


def run_symbol(sym: str, df: pd.DataFrame, point: float, max_spread_pts: float, seed: int = 0,
               only_rules: list[str] | None = None, fill_zero_spread: bool = True):
    """Semua varian pada satu simbol -> (agregat harian, trade rinci varian pantauan)."""
    F, A, L, ts_s = prepare_symbol(df, point, fill_zero_spread)
    gate = common_gate(A, max_spread_pts)
    rules = build_rules(A, seed=seed)
    idx = F.index
    days = idx.normalize()
    agg_parts, watch_parts = [], []
    for rid, (buy, sell) in rules.items():
        if only_rules and rid not in only_rules:
            continue
        for eid, ex in EXITS.items():
            tr = simulate(L, gate, buy, sell, ex, ts_s)
            if not tr["i"]:
                continue
            ii = np.array(tr["i"])
            t = pd.DataFrame({
                "t_sig": idx[ii], "day": days[ii], "dir": tr["dir"], "r": tr["r"], "r_opt": tr["r_opt"], "r_gross": tr["r_gross"], "cost": tr["cost"],
                "reason": tr["reason"], "bars": tr["bars"], "entry": tr["entry"], "sl_d": tr["sl_d"],
                "hour": A["hour"][ii],
            })
            var = f"{rid}/{eid}"
            g = t.assign(win=(t["r"] > 0).astype(int), r2=t["r"] ** 2,
                         amb=((t["r_opt"] - t["r"]).abs() > 1e-12).astype(int)).groupby("day").agg(
                n=("r", "size"), wins=("win", "sum"), sum_r=("r", "sum"), sum_r2=("r2", "sum"), sum_cost=("cost", "sum"),
                sum_r_opt=("r_opt", "sum"), n_amb=("amb", "sum"), sum_r_gross=("r_gross", "sum"))
            g = g.reset_index()
            g.insert(0, "variant", var)
            g.insert(1, "symbol", sym)
            agg_parts.append(g)
            if var in WATCH_VARIANTS:
                w = t.copy()
                w.insert(0, "variant", var)
                w.insert(1, "symbol", sym)
                watch_parts.append(w)
    agg = pd.concat(agg_parts, ignore_index=True) if agg_parts else pd.DataFrame()
    watch = pd.concat(watch_parts, ignore_index=True) if watch_parts else pd.DataFrame()
    return agg, watch, (idx[0], idx[-1])


# ----------------------------------------------------------------------------- statistik
def cluster_t(n_tot: float, sum_r: float, day_sum: np.ndarray, day_n: np.ndarray):
    """Rata-rata R per trade, SE kluster per hari, t, p (normal 2 sisi)."""
    if n_tot < 2:
        return float("nan"), float("nan"), float("nan"), float("nan")
    m = sum_r / n_tot
    v = float(np.sum((day_sum - m * day_n) ** 2)) / (n_tot ** 2)
    # v ~ 0: trade hanya dari satu hari (atau rata-rata tiap hari sama); sisanya cuma galat pembulatan dan t akan meledak
    se = math.sqrt(v) if v > 1e-18 else float("nan")
    t = m / se if se and se > 0 else float("nan")
    p = math.erfc(abs(t) / math.sqrt(2)) if np.isfinite(t) else float("nan")
    return m, se, t, p


def variant_stats(agg: pd.DataFrame, start: pd.Timestamp | None = None, end: pd.Timestamp | None = None) -> pd.DataFrame:
    """Statistik per varian dari agregat harian (semua simbol)."""
    if agg.empty:
        return pd.DataFrame()
    a = agg
    if start is not None:
        a = a[a["day"] >= start]
    if end is not None:
        a = a[a["day"] < end]
    rows = []
    for var, g in a.groupby("variant"):
        d = g.groupby("day").agg(n=("n", "sum"), s=("sum_r", "sum"))
        n_tot, s_tot = float(d["n"].sum()), float(d["s"].sum())
        m, se, t, p = cluster_t(n_tot, s_tot, d["s"].to_numpy(), d["n"].to_numpy())
        rows.append({"variant": var, "n": int(n_tot), "days": int((d["n"] > 0).sum()),
                     "wr": float(g["wins"].sum() / n_tot) if n_tot else float("nan"),
                     "mean_r": m, "se": se, "t": t, "p": p, "cost_r": float(g["sum_cost"].sum() / n_tot) if n_tot else float("nan"),
                     "mean_r_opt": float(g["sum_r_opt"].sum() / n_tot) if n_tot else float("nan"),
                     "mean_r_gross": float(g["sum_r_gross"].sum() / n_tot) if n_tot else float("nan"),
                     "amb": float(g["n_amb"].sum() / n_tot) if n_tot else float("nan"),
                     "sum_r": s_tot})
    return pd.DataFrame(rows).set_index("variant")


def daily_matrix(agg: pd.DataFrame, variants: list[str], days: pd.DatetimeIndex) -> np.ndarray:
    piv = agg[agg["variant"].isin(variants)].groupby(["day", "variant"])["sum_r"].sum().unstack("variant")
    piv.index = _ns(piv.index)          # resolusi waktu harus sama, kalau tidak reindex diam-diam menghasilkan nol
    piv = piv.reindex(index=_ns(days), columns=variants).fillna(0.0)
    return piv.to_numpy(float)


def bh_qvalues(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, float)
    ok = np.isfinite(p)
    q = np.full(p.shape, np.nan)
    pv = p[ok]
    if pv.size == 0:
        return q
    order = np.argsort(pv)
    ranked = pv[order] * pv.size / (np.arange(pv.size) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty_like(ranked)
    out[order] = np.minimum(ranked, 1.0)
    q[ok] = out
    return q


def rc_full(X: np.ndarray, B: int = 2000, block: int = 5, seed: int = 11):
    """White Reality Check satu-langkah (bootstrap stasioner pada baris = hari).
    Return (stat per kolom, nilai kritis 95% dari sebaran maksimum, p-value maksimum).
    stat = rata-rata harian / (SD harian / sqrt(T)); H0 = semua rata-rata nol."""
    T, K = X.shape
    rng = np.random.default_rng(seed)
    mu, sd = X.mean(0), X.std(0, ddof=1)
    sd = np.where(sd > 0, sd, np.nan)
    stat = mu / (sd / np.sqrt(T))
    if not np.isfinite(stat).any():
        return stat, float("nan"), float("nan")
    obs = float(np.nanmax(stat))
    Xc = X - mu
    pj, ar = 1.0 / block, np.arange(T)
    mx = np.empty(B)
    for b in range(B):
        brk = rng.random(T) < pj
        brk[0] = True
        starts = rng.integers(0, T, size=T)
        last = np.maximum.accumulate(np.where(brk, ar, 0))
        idx = (starts[last] + (ar - last)) % T
        xb = Xc[idx]
        sb = xb.std(0, ddof=1)
        sb = np.where(sb > 0, sb, np.nan)
        mx[b] = np.nanmax(xb.mean(0) / (sb / np.sqrt(T)))
    return stat, float(np.quantile(mx, 0.95)), float((mx >= obs).mean())


def family_rc(agg: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, boot: int, min_trades: int = 30, block: int = 5):
    """Reality Check untuk keluarga terdaftar (semua varian non-kontrol dengan >= min_trades pada jendela [start, end)).
    Return (maks stat, p keluarga, nama varian, nilai kritis 95%, {varian: stat})."""
    a = agg[(agg["day"] >= start) & (agg["day"] < end)]
    st = variant_stats(a)
    nan = float("nan")
    if st.empty:
        return nan, nan, [], nan, {}
    names = [v for v in st.index if v.split("/")[0] not in CONTROL_RULES and st.loc[v, "n"] >= min_trades]
    days = pd.bdate_range(start.normalize(), (end - pd.Timedelta(days=1)).normalize())
    if len(names) < 2 or len(days) < 10:
        return nan, nan, names, nan, {}
    X = daily_matrix(a, names, days)
    stat, crit, p = rc_full(X, B=boot, block=block, seed=11)
    sv = {v: float(s) for v, s in zip(names, stat)}
    obs = float(np.nanmax(stat)) if np.isfinite(stat).any() else nan
    return obs, p, names, crit, sv


def verdict_forward(st: pd.Series | None, rc_stat: float, rc_crit: float, days_fw: int, hist_val_mean: float) -> str:
    """Vonis per varian (kriteria dibekukan di docstring modul)."""
    if st is None or not np.isfinite(st.get("n", np.nan)) or st["n"] == 0:
        return "belum ada data forward"
    n, m, se, t = st["n"], st["mean_r"], st["se"], st["t"]
    if n >= 300 and np.isfinite(se) and m + 2 * se < 0:
        return "gugur"
    if (days_fw >= 20 and n >= 300 and m > 0 and np.isfinite(rc_stat) and np.isfinite(rc_crit) and rc_stat >= rc_crit
            and np.isfinite(hist_val_mean) and hist_val_mean > 0):
        return "terbukti"
    if days_fw >= 10 and m > 0 and np.isfinite(t) and t >= 2.0:
        return "kandidat"
    return "belum terbukti"


# ----------------------------------------------------------------------------- data
def load_symbol_cfg() -> dict:
    import yaml

    raw = yaml.safe_load((ROOT / "config" / "symbols.yaml").read_text(encoding="utf-8"))["symbols"]
    return {k: float(v.get("max_spread_points", 30)) for k, v in raw.items() if v.get("enabled", True)}


def load_bars(sym: str):
    p = BARS_DIR / f"{sym}.pkl"
    if not p.exists():
        return None
    d = pickle.load(open(p, "rb"))
    return d["M1"], float(d["point"])


def terminal_running() -> bool:
    """True bila proses terminal64.exe berjalan. mt5.initialize() akan MENYALAKAN terminal bila belum jalan; lab tidak boleh melakukannya
    (mis. saat pengguna sengaja mematikan server dan MT5 lewat file kontrol di Desktop)."""
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq terminal64.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                             timeout=30).stdout
        return "terminal64.exe" in out.lower()
    except Exception:  # noqa: BLE001
        return True      # tidak bisa memastikan: perlakukan seperti biasa (initialize() yang akan gagal bila memang tidak ada)


def update_bars(symbols: list[str], log=print) -> bool:
    """Tarik bar M1 terbaru (baca-saja) dan gabungkan ke data/lab/bars. Return False bila dilewati karena MT5 tidak berjalan."""
    import MetaTrader5 as mt5
    import long_data as LD

    if not terminal_running():
        log("MT5 (terminal64) tidak berjalan: pembaruan bar dilewati. Lab tidak menyalakan terminal sendiri.")
        return False
    if not mt5.initialize():
        raise SystemExit("MT5 tidak bisa diinisialisasi (terminal harus berjalan).")
    BARS_DIR.mkdir(parents=True, exist_ok=True)
    now_utc = pd.Timestamp.now("UTC").tz_localize(None)
    try:
        for s in symbols:
            got = LD.fetch(s, "M1")
            if got is None:
                log(f"  ! {s}: tidak ada data")
                continue
            df, point, _ = got
            df.index = _ns(df.index)
            df = df[df.index + pd.Timedelta(minutes=1) <= now_utc + pd.Timedelta(seconds=5)]   # buang bar yang belum tutup
            old = load_bars(s)
            if old is not None:
                df = pd.concat([old[0], df])
                df = df[~df.index.duplicated(keep="last")].sort_index()
            pickle.dump({"M1": df, "point": point}, open(BARS_DIR / f"{s}.pkl", "wb"))
            log(f"  {s:7s} {len(df):7d} bar M1  {str(df.index[0])[:16]} -> {str(df.index[-1])[:16]}")
    finally:
        mt5.shutdown()
    return True


def registry_hash() -> str:
    blob = json.dumps({"v": REGISTRY_VERSION, "rules": RULE_INFO, "exits": EXITS, "gate": [SESSION_START, SESSION_END, MIN_TP_SPREAD,
                                                                                         ATR_RATIO, COOLDOWN_MIN, WARM],
                       "freeze": str(FREEZE_AT)}, sort_keys=True, default=str)
    blob += inspect.getsource(build_rules) + inspect.getsource(sim_one) + inspect.getsource(simulate) + inspect.getsource(build_features)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


# ----------------------------------------------------------------------------- jalankan semua
def lower_priority() -> None:
    IT.lower_priority()


def run_all(symbols: list[str], cfg: dict, boot: int, log=print) -> dict:
    t0 = time.time()
    aggs, watches, spans = [], [], {}
    for s in symbols:
        got = load_bars(s)
        if got is None:
            log(f"  ! {s}: belum ada bar (jalankan --update)")
            continue
        df, point = got
        agg, watch, span = run_symbol(s, df, point, cfg.get(s, 30.0), seed=zlib.crc32(s.encode()) & 0xFFFF)
        aggs.append(agg)
        if not watch.empty:
            watches.append(watch)
        spans[s] = span
        log(f"  {s:7s} selesai ({time.time() - t0:5.1f} dtk) trade total {int(agg['n'].sum()) if not agg.empty else 0}")
        del df
    agg = pd.concat(aggs, ignore_index=True) if aggs else pd.DataFrame()
    watch = pd.concat(watches, ignore_index=True) if watches else pd.DataFrame()
    return {"agg": agg, "watch": watch, "spans": spans}


def _within_closed(df: pd.DataFrame, closed_by_symbol: dict) -> pd.Series:
    """Baris dihitung hanya bila harinya sudah selesai MENURUT DATA SIMBOL ITU SENDIRI (bar terakhir >= hari + 20:31 UTC)."""
    lim = _ns(pd.to_datetime(df["symbol"].map(closed_by_symbol)))
    return pd.Series(_ns(df["day"]) <= lim, index=df.index)


def merge_forward(agg: pd.DataFrame, closed_by_symbol: dict) -> pd.DataFrame:
    """Gabungkan agregat harian forward (hanya hari yang sudah selesai) ke ledger; baris lama TIDAK diubah."""
    LAB_DIR.mkdir(parents=True, exist_ok=True)
    fw = agg[(agg["day"] >= FREEZE_AT.normalize()) & _within_closed(agg, closed_by_symbol)].copy()
    key = ["day", "variant", "symbol"]
    if LEDGER_DAILY.exists():
        old = pd.read_csv(LEDGER_DAILY, parse_dates=["day"])
        old["day"] = _ns(old["day"])
        if not fw.empty:
            fw["day"] = _ns(fw["day"])
            fw = fw.merge(old[key], on=key, how="left", indicator=True)
            new_rows = fw[fw["_merge"] == "left_only"].drop(columns="_merge")
            # peringatan bila hitung ulang berbeda dari ledger (data revisi / kode berubah)
            both = fw[fw["_merge"] == "both"].drop(columns="_merge").merge(old, on=key, suffixes=("", "_old"))
            if len(both) and not np.allclose(both["sum_r"], both["sum_r_old"], atol=1e-6):
                diff = int((~np.isclose(both["sum_r"], both["sum_r_old"], atol=1e-6)).sum())
                print(f"  PERINGATAN: {diff} baris ledger berbeda dari hitung ulang (ledger dipertahankan).")
        else:
            new_rows = fw
        ledger = pd.concat([old, new_rows], ignore_index=True)
    else:
        ledger = fw
    ledger = ledger.sort_values(key).reset_index(drop=True)
    ledger.to_csv(LEDGER_DAILY, index=False)
    return ledger


def merge_watch(watch: pd.DataFrame, closed_by_symbol: dict) -> None:
    if watch.empty:
        return
    w = watch[(watch["t_sig"] >= FREEZE_AT) & _within_closed(watch, closed_by_symbol)].copy()
    if LEDGER_WATCH.exists():
        old = pd.read_csv(LEDGER_WATCH, parse_dates=["t_sig", "day"])
        old["t_sig"], old["day"] = _ns(old["t_sig"]), _ns(old["day"])
        w["t_sig"], w["day"] = _ns(w["t_sig"]), _ns(w["day"])
        k = ["variant", "symbol", "t_sig"]
        w = w.merge(old[k], on=k, how="left", indicator=True)
        w = w[w["_merge"] == "left_only"].drop(columns="_merge")
        w = pd.concat([old, w], ignore_index=True)
    w.sort_values(["t_sig", "symbol"]).to_csv(LEDGER_WATCH, index=False)


# ----------------------------------------------------------------------------- laporan
def fmt(x, d=3, sign=False):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


def md_table(rows: list[list], heads: list[str]) -> str:
    out = ["| " + " | ".join(heads) + " |", "|" + "|".join(["---"] * len(heads)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def analyse(res: dict, ledger: pd.DataFrame, boot: int) -> dict:
    agg = res["agg"]
    if agg.empty:
        return {}
    first = min(s[0] for s in res["spans"].values())
    last = max(s[1] for s in res["spans"].values())
    start = max(s[0] for s in res["spans"].values()).normalize() + pd.Timedelta(days=1)   # irisan data semua simbol
    hist_end = FREEZE_AT.normalize()
    hist = agg[(agg["day"] >= start) & (agg["day"] < hist_end)]
    split = start + (hist_end - start) * 0.6
    split = split.normalize()
    st_all = variant_stats(hist)
    st_dis = variant_stats(hist, end=split)
    st_val = variant_stats(hist, start=split)
    non_ctrl = [v for v in st_all.index if v.split("/")[0] not in CONTROL_RULES]
    obs, rc_p, rc_names, _crit, _sv = family_rc(hist, start, hist_end, boot)
    st_all["q"] = np.nan
    ok = [v for v in non_ctrl]
    st_all.loc[ok, "q"] = bh_qvalues(st_all.loc[ok, "p"].to_numpy())
    # seleksi penemuan -> uji validasi
    cand = st_dis[(st_dis["n"] >= 100) & st_dis.index.isin(non_ctrl)]["t"].dropna()
    best_dis = cand.idxmax() if len(cand) else None
    fw = ledger
    st_fw = variant_stats(fw) if not fw.empty else pd.DataFrame()
    days_fw = int(fw.groupby("day")["n"].sum().gt(0).sum()) if not fw.empty else 0
    rc_fw = (float("nan"), float("nan"), [], float("nan"), {})
    if days_fw >= 10:
        rc_fw = family_rc(fw, FREEZE_AT.normalize(), fw["day"].max() + pd.Timedelta(days=1), boot, min_trades=30)
    verdicts = {}
    for v in non_ctrl:
        row = st_fw.loc[v] if (not st_fw.empty and v in st_fw.index) else None
        hv = st_val.loc[v, "mean_r"] if v in st_val.index else float("nan")
        verdicts[v] = verdict_forward(row, rc_fw[4].get(v, float("nan")), rc_fw[3], days_fw, hv)
    return {"first": first, "last": last, "start": start, "hist_end": hist_end, "split": split,
            "st_all": st_all, "st_dis": st_dis, "st_val": st_val, "rc_hist": (obs, rc_p, rc_names),
            "best_dis": best_dis, "st_fw": st_fw, "days_fw": days_fw, "rc_fw": rc_fw, "verdicts": verdicts,
            "non_ctrl": non_ctrl}


def vname(v: str) -> str:
    rid, eid = v.split("/")
    return f"{rid} · {eid.split('_')[0]}"


def write_report(an: dict, res: dict, run_at: str, h: str, boot: int) -> str:
    st, dis, val = an["st_all"], an["st_dis"], an["st_val"]
    L = []
    L.append("# Laboratorium scalping: uji maju indikator tunggal dan gabungan\n")
    L.append(f"_Dibuat otomatis oleh `scripts/scalp_lab.py` pada {run_at} UTC. Registry v{REGISTRY_VERSION}, hash `{h}`. "
             f"Jangan diedit manual._\n")
    L.append("## 1. Apa ini dan cara membacanya\n")
    L.append("Bot menghasilkan ~7 trade per hari: terlalu sedikit untuk membedakan puluhan indikator. Laboratorium ini menjalankan "
             "**trade bayangan** (tanpa order) untuk 30 aturan masuk x 3 model keluar = 90 varian, pada setiap bar M1 semua 13 simbol bot, "
             "dengan gerbang, biaya spread, dan konvensi keluar yang sama dengan bot. Satuan hasil: **R** (1R = jarak SL awal), setelah spread; "
             "slippage dan swap tidak dimodelkan, jadi hasil nyata bisa lebih buruk.\n")
    L.append(f"* **Riwayat** = data sebelum {FREEZE_AT:%Y-%m-%d} (jendela {an['start']:%Y-%m-%d} s/d {an['hist_end'] - pd.Timedelta(days=1):%Y-%m-%d}; "
             f"penemuan sampai {an['split'] - pd.Timedelta(days=1):%Y-%m-%d}, validasi sesudahnya). Hanya untuk menyaring: aturan dirancang setelah "
             "melihat riset sebelumnya pada data yang sama, jadi riwayat **bukan bukti**.")
    L.append(f"* **Forward** = data sejak {FREEZE_AT:%Y-%m-%d} (tidak pernah dilihat saat aturan dirancang). Hanya ini yang dihitung sebagai bukti.")
    L.append("* Vonis (ditetapkan di muka): **terbukti** = >= 20 hari, >= 300 trade, rata-rata R > 0, statistik harian varian >= nilai kritis 95% "
             "Reality Check seluruh keluarga 90 varian, dan R paruh-validasi riwayat > 0. **kandidat** = >= 10 hari, R > 0, t >= 2 (tanpa koreksi; "
             "hanya penanda, bukan bukti). **gugur** = >= 300 trade dan rata-rata + 2 SE < 0.\n")

    obs, rc_p, rc_names = an["rc_hist"]
    n_pos = int((st.loc[an["non_ctrl"], "mean_r"] > 0).sum())
    ctrl = st[np.array([v.split("/")[0] in CONTROL_RULES for v in st.index], dtype=bool)]
    L.append("## 2. Riwayat (penyaringan)\n")
    L.append(f"* Varian dengan R bersih > 0 di riwayat: **{n_pos} dari {len(an['non_ctrl'])}**. "
             f"White Reality Check keluarga (varian >= 100 trade: {len(rc_names)}): t maksimum {fmt(obs, 2)}, **p = {fmt(rc_p, 3)}** "
             f"(B = {boot}; p kecil = ada yang lebih baik dari kebetulan).")
    if not ctrl.empty:
        L.append("* Kontrol entri acak (menunjukkan biaya murni per model keluar): " +
                 "; ".join(f"{vname(v)} {fmt(r['mean_r'], 3, True)} R (bruto tanpa spread {fmt(r['mean_r_gross'], 3, True)}; n={int(r['n'])})"
                           for v, r in ctrl.iterrows()) + ".")
    bd = an["best_dis"]
    if bd:
        vv = val.loc[bd] if bd in val.index else None
        L.append(f"* Uji seleksi: varian terbaik di paruh **penemuan** = `{bd}` (R {fmt(dis.loc[bd, 'mean_r'], 3, True)}, t {fmt(dis.loc[bd, 't'], 2, True)}); "
                 f"di paruh **validasi**: R {fmt(vv['mean_r'], 3, True) if vv is not None else '-'}"
                 f" (SE {fmt(vv['se'], 3) if vv is not None else '-'}, n={int(vv['n']) if vv is not None else 0}). "
                 "Bila validasi tidak positif, keunggulan penemuan hanyalah kebetulan pemilihan-terbaik.")
    base = st.loc[[v for v in st.index if v.startswith("B00_")]] if any(v.startswith("B00_") for v in st.index) else pd.DataFrame()
    if not base.empty:
        L.append("* **Aturan bot sekarang (B00)** per model keluar: " +
                 "; ".join(f"{vname(v)} {fmt(r['mean_r'], 3, True)} R konservatif / {fmt(r['mean_r_opt'], 3, True)} R optimistis "
                           f"(WR {fmt(100 * r['wr'], 0)}%, ambigu {fmt(100 * r['amb'], 1)}%, n={int(r['n'])})" for v, r in base.iterrows()) + ".")
    L.append("")
    top = st.loc[an["non_ctrl"]].sort_values("t", ascending=False).head(12)
    rows = []
    for v, r in top.iterrows():
        rows.append([f"`{v}`", RULE_INFO[v.split("/")[0]][0], int(r["n"]), fmt(100 * r["wr"], 0) + "%", fmt(r["mean_r"], 3, True),
                     fmt(r["mean_r_opt"], 3, True), fmt(r["se"], 3),
                     fmt(r["t"], 2, True), fmt(dis.loc[v, "mean_r"], 3, True) if v in dis.index else "-",
                     fmt(val.loc[v, "mean_r"], 3, True) if v in val.index else "-", fmt(r["mean_r_gross"] - r["mean_r"], 3),
                     fmt(r["mean_r_gross"], 3, True), fmt(r["q"], 2)])
    L.append("**12 varian dengan t tertinggi di riwayat** (SE dan t memakai kluster per hari; q = koreksi BH antar 90 varian):\n")
    L.append(md_table(rows, ["varian", "kelompok", "n", "WR", "R/trade", "R optimistis", "SE", "t", "R penemuan", "R validasi", "biaya R",
                             "R bruto", "q"]))
    L.append("\nKeterangan: **R/trade** memakai urutan konservatif (SL dihitung lebih dulu bila SL dan TP sama-sama tersentuh dalam satu bar M1); "
             "**R optimistis** = trade yang sama bila urutan ambigu itu jatuh ke TP. Kebenaran ada di antara keduanya dan hanya data tick yang bisa "
             "menyempitkan rentang (autopsi trade nyata menunjukkan hasil nyata cenderung di sisi lebih baik). **R bruto** = R trade yang sama bila spread nol: "
             "ukuran keunggulan aturan masuk itu sendiri; biaya R = R bruto - R/trade (termasuk pengaruh spread pada peluang kena TP/SL).")
    L.append("")
    fam = st.loc[an["non_ctrl"]].copy()
    fam["rule"] = [v.split("/")[0] for v in fam.index]
    fam["grp"] = [RULE_INFO[r][0] for r in fam["rule"]]
    g = fam.groupby("grp").agg(varian=("n", "size"), rata_R=("mean_r", "mean"), terbaik=("mean_r", "max"), terburuk=("mean_r", "min"))
    L.append("**Ringkasan per kelompok** (rata-rata R bersih antar varian; negatif = biaya lebih besar dari keunggulan):\n")
    L.append(md_table([[k, int(r["varian"]), fmt(r["rata_R"], 3, True), fmt(r["terbaik"], 3, True), fmt(r["terburuk"], 3, True)] for k, r in g.iterrows()],
                      ["kelompok", "varian", "rata-rata R", "terbaik", "terburuk"]))
    L.append("")

    L.append("## 3. Forward (bukti)\n")
    if an["days_fw"] == 0:
        L.append(f"Belum ada hari forward yang selesai (mulai {FREEZE_AT:%Y-%m-%d} 00:00 UTC). Tabel ini terisi sendiri setiap kali `--daily` dijalankan.\n")
    else:
        sf = an["st_fw"]
        L.append(f"Hari forward selesai: **{an['days_fw']}**. Reality Check forward (varian >= 50 trade): "
                 f"p = **{fmt(an['rc_fw'][1], 3)}** ({len(an['rc_fw'][2])} varian).\n")
        rows = []
        for v in sorted(an["non_ctrl"], key=lambda x: -(sf.loc[x, "t"] if x in sf.index and np.isfinite(sf.loc[x, "t"]) else -9))[:15]:
            if v not in sf.index:
                continue
            r = sf.loc[v]
            rows.append([f"`{v}`", int(r["n"]), fmt(r["mean_r"], 3, True), fmt(r["se"], 3), fmt(r["t"], 2, True), an["verdicts"].get(v, "-")])
        L.append(md_table(rows, ["varian", "n", "R/trade", "SE", "t", "vonis"]))
        L.append("")
    cnt = pd.Series(list(an["verdicts"].values())).value_counts()
    L.append("Vonis saat ini: " + ", ".join(f"{k}: {v}" for k, v in cnt.items()) + ".\n")

    L.append("## 4. Batasan yang harus diingat\n")
    L.append("* Slippage, latensi, dan swap tidak dimodelkan; spread memakai kolom historis MT5 (jadwal per jam, bukan tick). Kecocokan simulator dengan fill bot diukur terpisah oleh `scripts/trade_autopsy.py`.")
    L.append("* 90 varian diuji bersamaan: pemenang di riwayat hampir selalu hasil pemilihan-terbaik. Itu sebabnya hanya forward + Reality Check yang dihitung.")
    L.append("* Tidak ada hasil di sini yang otomatis dipakai bot. Aturan baru hanya boleh masuk ke bot setelah vonis `terbukti` DAN persetujuan pengguna (`approved_for_bot` di `data/lab/knowledge.json`).")
    L.append("* \"Tidak ada bukti\" bukan \"mustahil\": daya uji terbatas, dan hanya parameter baku yang diuji.\n")
    text = "\n".join(L)
    REPORT_PATH.write_text(text, encoding="utf-8")
    return text


def write_knowledge(an: dict, h: str, run_at: str) -> dict:
    st = an["st_all"]
    variants = []
    for v in an["non_ctrl"]:
        r = st.loc[v]
        fw = an["st_fw"].loc[v] if (not an["st_fw"].empty and v in an["st_fw"].index) else None
        variants.append({
            "id": v, "grup": RULE_INFO[v.split("/")[0]][0], "deskripsi": RULE_INFO[v.split("/")[0]][1],
            "riwayat": {"n": int(r["n"]), "mean_r": None if not np.isfinite(r["mean_r"]) else round(float(r["mean_r"]), 4),
                        "t": None if not np.isfinite(r["t"]) else round(float(r["t"]), 2)},
            "forward": None if fw is None else {"n": int(fw["n"]), "mean_r": round(float(fw["mean_r"]), 4),
                                                "t": None if not np.isfinite(fw["t"]) else round(float(fw["t"]), 2)},
            "vonis": an["verdicts"].get(v, "belum terbukti"),
        })
    old = {}
    if KNOW_PATH.exists():
        try:
            old = json.loads(KNOW_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            old = {}
    know = {
        "registry_version": REGISTRY_VERSION, "registry_hash": h, "freeze_at": f"{FREEZE_AT:%Y-%m-%dT%H:%M:%SZ}", "updated_at": run_at,
        "forward_days": an["days_fw"],
        "family": {"rc_p_history": None if not np.isfinite(an["rc_hist"][1]) else round(float(an["rc_hist"][1]), 4),
                   "rc_p_forward": None if not np.isfinite(an["rc_fw"][1]) else round(float(an["rc_fw"][1]), 4),
                   "n_variants": len(an["non_ctrl"])},
        "variants": variants,
        "approved_for_bot": old.get("approved_for_bot", []),   # diisi MANUSIA saja
        "catatan": "Tidak ada yang dipakai bot kecuali tercantum di approved_for_bot oleh pengguna.",
    }
    KNOW_PATH.parent.mkdir(parents=True, exist_ok=True)
    KNOW_PATH.write_text(json.dumps(know, indent=1, ensure_ascii=False), encoding="utf-8")
    return know


def pola_luar_lines(ext: dict) -> list[str]:
    """Bagian skill untuk pola dari sumber luar (video, buku): hanya membaca ringkasan yang ditulis scripts/pola_luar.py."""
    L = ["## 6. Pola dari sumber luar (video, buku, kursus)\n"]
    if not ext:
        L.append("Belum ada pola luar yang diuji (`scripts/pola_luar.py --history`).\n")
        return L
    h5, h1 = ext.get("hist_m5") or {}, ext.get("hist_m1") or {}
    e5, e1 = ext.get("edge_m5") or {}, ext.get("edge_m1") or {}
    fw = ext.get("forward") or {}
    L.append("Setiap pola luar diuji dengan standar yang sama: aturan dirumuskan persis dari sumbernya dan dibekukan sebelum hasil dilihat, biaya spread nyata, "
             "kontrol entri acak, riwayat M5 (sekitar 17 bulan) dan M1 (sekitar 3 bulan, jalur tepat), lalu forward harian. Rincian: `docs/pola_luar.md`. "
             "Pola luar hanya layak dipertimbangkan untuk open posisi bila vonisnya \"terbukti\" dan pengguna menyetujui.\n")

    def cell(h: dict) -> str:
        return f"{fmt(h.get('mean'), 3, True)}R (t {fmt(h.get('t'), 2, True)}; n={h.get('n', 0)})" if h.get("n") else "-"

    fw_txt = (f"{fmt(fw.get('mean'), 3, True)}R (t {fmt(fw.get('t'), 2, True)}; n={fw.get('n')}, {fw.get('days')} hari)" if fw.get("n")
              else "belum ada hari forward selesai")
    vlabel = {"terbukti": "terbukti (menunggu persetujuan)", "kandidat": "kandidat", "tidak_terbukti": "tidak terbukti",
              "gugur_riwayat": "tidak terbukti (rugi di riwayat)", "gugur": "gugur di forward", "belum_diuji": "belum diuji"}
    L.append(md_table([[ext.get("pattern", "?"), vlabel.get(ext.get("verdict"), ext.get("verdict", "?")), cell(h5), cell(h1),
                        f"{fmt(e5.get('mean_gross'), 3, True)}R (t {fmt(e5.get('t_gross'), 2, True)})" if e5.get("n") else "-", fw_txt, "tidak"]],
                      ["pola", "vonis", "riwayat M5: R bersih", "riwayat M1 (tepat): R bersih", "beda bruto vs entri acak (M5)", "forward", "dipakai bot"]))
    L.append("")
    L.append(f"* **{ext.get('pattern', '?')} - {ext.get('title', '')}.** Sumber: {ext.get('source', '-')} (didaftarkan {ext.get('registered', '-')}). {ext.get('rule', '')}")
    L.append(f"* Vonis: {ext.get('sentence', '-')}")
    if h5.get("n"):
        L.append(f"* Sampel M5: {h5.get('n')} trade, menang {100 * (h5.get('wr') or 0):.0f}% (impas kasar 33% untuk TP 2R, ditambah biaya spread "
                 f"{fmt(h5.get('cost'), 3)}R per trade); R bruto {fmt(h5.get('mean_gross'), 3, True)}R tidak berbeda dari entri acak "
                 f"(selisih {fmt(e5.get('mean_gross'), 3, True)}R, t {fmt(e5.get('t_gross'), 2, True)}"
                 + (f"; M1 {fmt(e1.get('mean_gross'), 3, True)}R, t {fmt(e1.get('t_gross'), 2, True)}" if e1.get("n") else "") + "): sinyalnya tidak membawa informasi arah, hasil bersih = biaya.")
    nt = ext.get("no_trade_symbols") or []
    if nt:
        L.append(f"* Simbol tanpa trade karena gerbang spread bot menolak semua sinyalnya: {', '.join(nt)}.")
    L.append("* Untuk melihat area dan status pola hari ini (baca-saja, bukan sinyal yang disetujui bot): `.venv\\Scripts\\python.exe scripts\\pola_luar.py --status`.\n")
    return L


def riset_lines(ring: dict) -> list[str]:
    """Bagian skill untuk riset besar (scripts/riset_besar.py dkk.): hanya membaca ringkasan yang ditulis scripts/riset_lapor.py."""
    if not ring:
        return []
    terbukti, kandidat = ring.get("terbukti") or [], ring.get("kandidat") or []
    L = [f"## 7. Riset besar indikator, metode, dan model ({ring.get('tanggal', '-')})\n"]
    if terbukti:
        L.append(f"**{len(terbukti)} konfigurasi lolos semua uji riwayat** (saringan, validasi, holdout, uji kebetulan). Belum boleh dipakai bot "
                 "sebelum lolos uji maju dan disetujui pengguna.\n")
    elif kandidat:
        L.append(f"**Tidak ada yang terbukti untung setelah biaya.** {len(kandidat)} konfigurasi lolos saringan, validasi, dan holdout tetapi "
                 "gagal uji kebetulan: hanya layak diuji maju tanpa uang.\n")
    else:
        L.append("**Tidak ada indikator, metode, atau kombinasi yang terbukti untung setelah biaya** (tidak ada yang lolos saringan, "
                 "validasi, dan holdout sekaligus).\n")
    L.append(md_table([[t["tf"], t["hari"], t["layak"], fmt(t["median_net"], 3, True), f"{100 * t['positif']:.1f}%", fmt(t["t_maks"], 2, True),
                        fmt(t["t_acak"], 2, True), t["finalis"], t["lolos_hold"]] for t in ring.get("tabel", [])],
                      ["TF", "hari", "konfigurasi layak", "median net (R)", "net > 0", "t terbaik asli", "t terbaik data acak", "finalis",
                       "lolos holdout"]))
    L.append("")
    for x in (terbukti + kandidat)[:8]:
        L.append(f"* {'TERBUKTI' if x in terbukti else 'Kandidat (bukan pemicu masuk)'}: {x['tf']} {x['di']} `{x['konfigurasi']}` - holdout n={x['n']}, "
                 f"win {100 * x['win']:.0f}%, net {x['net']:+.3f}R, t {x['t']:+.2f}.")
    bot, kel = ring.get("bot") or [], ring.get("keluar") or {}
    if bot:
        L.append("* Aturan bot sekarang pada simulasi ini (holdout, 13 simbol): "
                 + "; ".join(f"{b['tf']} {b['hold_net']:+.3f}R (menang {100 * b['hold_win']:.0f}%)" for b in bot) + ".")
    if kel:
        L.append("* Model keluar lebih menentukan daripada indikator (median semua konfigurasi, rata-rata 4 TF): "
                 + ", ".join(f"{k} {v:+.3f}R" for k, v in sorted(kel.items(), key=lambda kv: -kv[1]))
                 + ". E1 = TP 0.35/SL 1.2 ATR (bot), E2 0.6/0.6, E3 1.0/0.5, E4 2.0/1.0, E5 SL 1.5 + trailing 2.0, E6 SL 3.0 keluar "
                   "setelah 12 bar. Stop lebar paling sedikit rugi karena spread kecil dibanding jarak stop, tetapi tetap rugi.")
    ml, mus = ring.get("ml") or {}, ring.get("musiman") or {}
    L.append(f"* Model belajar mesin walk-forward: {len(ml.get('lulus') or [])} dari {ml.get('jumlah', 0)} varian lulus. Pola jam/musiman dan ORB: "
             f"{len(mus.get('lulus') or [])} dari {mus.get('jumlah', 0)} aturan lulus.")
    L += ring.get("uji_maju") or []                            # hasil uji maju tanpa order (scripts/riset_maju.py)
    L.append("* Peringkat indikator dari data lama bukan petunjuk untung: bandingkan kolom t terbaik asli dengan data acak. Rincian: "
             "`docs/riset_besar.md` dan `docs/riset_besar_tabel.md`.\n")
    return L


def write_skill(an: dict, know: dict, run_at: str) -> None:
    """docs/skill_scalping.md: ringkasan pengetahuan yang SUDAH teruji, otomatis dari lab + autopsi (bukan opini)."""
    import yaml

    risk = yaml.safe_load((ROOT / "config" / "risk.yaml").read_text(encoding="utf-8")).get("risk", {})
    qs = risk.get("quick_scalp", {})
    st = an["st_all"]
    nc = an["non_ctrl"]
    fam = st.loc[nc]
    cnt = pd.Series(list(an["verdicts"].values())).value_counts().to_dict()
    proven = [v for v, k in an["verdicts"].items() if k == "terbukti"]
    cands = [v for v, k in an["verdicts"].items() if k == "kandidat"]
    gone = [v for v, k in an["verdicts"].items() if k == "gugur"]
    approved = know.get("approved_for_bot", [])
    auto: dict = {}
    if AUTOPSY_PATH.exists():
        try:
            auto = json.loads(AUTOPSY_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            auto = {}
    L = ["# Skill scalping OtoTrade (pengetahuan yang sudah teruji)\n",
         f"_Dihasilkan otomatis oleh `scripts/scalp_lab.py` pada {run_at} UTC dari `docs/lab_scalping.md` dan "
         "`docs/belajar_dari_transaksi.md`. Jangan diedit manual._\n",
         "## 1. Status bukti\n"]
    if proven:
        L.append("**Terbukti forward (menunggu persetujuan pengguna):** " + ", ".join(f"`{v}`" for v in proven) + ".\n")
    else:
        L.append("**Belum ada aturan masuk yang terbukti untung setelah biaya.** "
                 f"Hari forward selesai: {an['days_fw']} (vonis butuh >= 20 hari dan >= 300 trade per varian). "
                 f"Sebaran vonis: {', '.join(f'{k}: {v}' for k, v in cnt.items())}.\n")
    if cands:
        L.append("Kandidat (dipantau, belum bukti): " + ", ".join(f"`{v}`" for v in cands) + ".\n")
    if gone:
        L.append(f"Gugur di forward ({len(gone)} varian): " + ", ".join(f"`{v}`" for v in gone[:12]) + (" ..." if len(gone) > 12 else "") + ".\n")
    L.append(f"Dipakai bot dari hasil lab saat ini: {', '.join(approved) if approved else 'tidak ada'}.\n")

    L.append("## 2. Fakta riwayat yang sudah teruji (jendela "
             f"{an['start']:%Y-%m-%d} s/d {an['hist_end'] - pd.Timedelta(days=1):%Y-%m-%d}, 13 simbol)\n")
    npos = int((fam["mean_r"] > 0).sum())
    nopt = int((fam["mean_r_opt"] > 0).sum())
    gross = fam["mean_r_gross"]
    x1 = fam[[v.endswith("/X1_bot") for v in fam.index]]
    ctrl = st[np.array([v.split("/")[0] in CONTROL_RULES for v in st.index], dtype=bool)]
    L.append(f"* **{npos} dari {len(fam)}** varian punya R bersih > 0 (urutan SL/TP konservatif); {nopt} dari {len(fam)} pada batas optimistis.")
    L.append(f"* Keunggulan aturan masuk itu sendiri (R bruto tanpa spread) berkisar {gross.min():+.3f} s/d {gross.max():+.3f}R, median {gross.median():+.3f}R; "
             f"biaya spread (median) pada model keluar bot (X1) {(x1['mean_r_gross'] - x1['mean_r']).median():.3f}R per trade. Selama R bruto < biaya, trade merugi.")
    if not ctrl.empty:
        L.append("* Kontrol entri acak: bruto " + "; ".join(f"{vname(v)} {r['mean_r_gross']:+.3f}R" for v, r in ctrl.iterrows())
                 + " (entri acak tidak punya keunggulan: bruto seharusnya mendekati nol; simpangan kecil adalah kebetulan sampel, "
                 "hasil bersih = -biaya).")
    base = st[st.index.str.startswith("B00_")]
    if not base.empty:
        L.append("* Aturan bot sekarang (B00): " + "; ".join(
            f"{vname(v)} {r['mean_r']:+.3f}R konservatif / {r['mean_r_opt']:+.3f}R optimistis (n={int(r['n'])})" for v, r in base.iterrows()) + ".")
    L.append(f"* White Reality Check riwayat: p = {fmt(an['rc_hist'][1], 3)} (p kecil = ada keunggulan di atas kebetulan; di sini tidak ada).\n")
    b0 = st.loc["B00_bot_pullback/X1_bot"] if "B00_bot_pullback/X1_bot" in st.index else None
    if b0 is not None:
        rows = []
        for v in x1.index:
            rid = v.split("/")[0]
            if rid[0] not in "FG":
                continue
            r = st.loc[v]
            rows.append((r["mean_r_gross"] - b0["mean_r_gross"], [rid, RULE_INFO[rid][1], int(r["n"]), fmt(r["mean_r"], 3, True),
                                                  fmt(r["mean_r_gross"], 3, True), fmt(r["mean_r_gross"] - b0["mean_r_gross"], 3, True),
                                                  fmt(r["t"], 2, True)]))
        rows.sort(key=lambda x: -x[0])
        L.append("**Filter tambahan dibanding aturan dasar bot** (model keluar X1; R bruto dasar "
                 f"{b0['mean_r_gross']:+.3f}R). Selisih kecil dan t negatif berarti filter itu tidak menambah keunggulan:\n")
        L.append(md_table([r for _, r in rows], ["aturan", "deskripsi", "n", "R bersih", "R bruto", "selisih bruto vs dasar", "t"]))
        L.append("")

    L.append("## 3. Pelajaran dari transaksi nyata (autopsi)\n")
    if auto:
        tc = auto.get("type_counts", {})
        L.append(f"* {auto.get('n')} trade quick_scalp tertutup: menang {100 * auto.get('win_rate', 0):.0f}% vs win rate impas {100 * auto.get('breakeven_wr', 0):.0f}%; "
                 f"laba bersih {auto.get('pnl', 0):+.2f}. Jenis keluar: " + ", ".join(f"{k} {v}" for k, v in tc.items()) + ".")
        if auto.get("r_diff_real_minus_sim") is not None:
            L.append(f"* Simulator vs nyata: selisih R {auto['r_diff_real_minus_sim']:+.3f}R (nyata - simulasi); R nyata dalam rentang konservatif-optimistis "
                     f"(toleransi 0.1R) pada {100 * (auto.get('sim_inside_bracket_pct') or 0):.0f}% trade. Angka lab dipakai sebagai perkiraan, bukan jaminan.")
        L.append(f"* Fitur kondisi sinyal yang membedakan menang/kalah: p terkecil {auto.get('min_feature_p', float('nan')):.3f} "
                 f"(ambang koreksi {auto.get('bonferroni', float('nan')):.4f}): tidak ada yang andal; jangan menurunkan filter dari sampel sekecil ini.\n")
    else:
        L.append("Autopsi belum dijalankan (`scripts/trade_autopsy.py`).\n")

    L += ["## 4. Aturan operasional yang berlaku sekarang (dibaca dari config)\n",
          f"* Profil: `{risk.get('strategy_profile')}`; risiko per trade {qs.get('risk_pct')} dari ekuitas (lot minimum broker berlaku).",
          f"* Masuk: tren M5 (EMA20>EMA50, harga>EMA20, EMA20 naik) + pullback EMA20 M1 + candle konfirmasi; jam {qs.get('session_start_utc_hour')}-{qs.get('session_end_utc_hour')} UTC.",
          f"* Keluar: TP {qs.get('tp_atr_mult')} x ATR, SL {qs.get('sl_atr_mult')} x ATR, kunci profit di {qs.get('lock_at_tp_fraction')} dari TP, time stop {qs.get('time_stop_minutes')}/{qs.get('hard_time_stop_minutes')} menit.",
          f"* Target minimal {qs.get('min_tp_spread_multiple')} x spread; rollover {qs.get('rollover_start_utc_hour')}-{qs.get('rollover_end_utc_hour')} UTC tanpa entri.",
          f"* Pagar harian: maks {risk.get('max_losses_per_day')} loss, {risk.get('max_trades_per_day')} trade, rugi harian {risk.get('max_daily_loss_pct')}, kunci laba {risk.get('max_daily_profit_pct')} dari saldo awal hari.",
          "",
          "## 5. Daftar periksa sebelum membuka posisi (hanya yang punya bukti)\n",
          "1. Gerbang biaya dulu: spread <= batas simbol dan TP >= 5 x spread (biaya per trade = spread / jarak SL; pada X1 sekitar 0.04R). Tanpa keunggulan bruto, biaya ini adalah hasil rata-rata.",
          "2. Rasio ATR M5 antara 0.8 dan 1.6; jam sesi 07-20 UTC; satu posisi per simbol; jeda 15 menit setelah loss.",
          "3. Jangan menambah filter (ADX, RSI, Stochastic, MACD, tren H1, Supertrend, jam overlap) ke aturan bot: tidak ada yang terbukti menambah keunggulan (bagian 2).",
          "4. Win rate tinggi bukan bukti: dengan target kecil dan SL besar, win rate impas sekitar 72%; yang dinilai adalah R per trade setelah biaya.",
          "5. Setiap trade tertutup masuk ke autopsi; pelajaran hanya jadi aturan setelah lolos uji laboratorium dan disetujui pengguna.",
          "6. Pola dari sumber luar (video, buku, kursus) bukan syarat atau pemicu masuk selama vonisnya bukan \"terbukti\" (bagian 6). Sinyalnya boleh dilihat sebagai "
          "informasi, tetapi tidak menaikkan keyakinan atau ukuran posisi.",
          ""]
    ext: dict = {}
    if POLA_LUAR_PATH.exists():
        try:
            ext = json.loads(POLA_LUAR_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            ext = {}
    L += pola_luar_lines(ext)
    ring: dict = {}
    if RISET_PATH.exists():
        try:
            ring = json.loads(RISET_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            ring = {}
    if ring:
        try:
            ring["uji_maju"] = json.loads((LAB_DIR / "maju" / "state.json").read_text(encoding="utf-8")).get("skill_lines", [])
        except Exception:  # noqa: BLE001   uji maju belum pernah dijalankan
            pass
    L += riset_lines(ring)
    L += [f"## {8 if ring else 7}. Menambah pola baru\n",
          "Pola dari lab sendiri: tambahkan aturan di `build_rules()` dan `RULE_INFO`, naikkan `REGISTRY_VERSION`, isi `RULE_SINCE[id]` dengan tanggal hari itu "
          "(bukti forward aturan baru dihitung sejak tanggal itu; riwayat hanya penyaring), lalu jalankan `--rebase` bila ledger lama harus dipisah.\n",
          "Pola dari sumber luar (video, buku): pakai `scripts/pola_luar.py` sebagai kerangka. Rumuskan aturan persis dari sumbernya dan bekukan sebelum melihat hasil, "
          "uji riwayat M5 dan M1 dengan kontrol acak, catat forward harian; ringkasannya masuk ke bagian 6 secara otomatis."]
    SKILL_PATH.write_text("\n".join(L) + "\n", encoding="utf-8")


def do_run(symbols: list[str], boot: int, log=print) -> None:
    cfg = load_symbol_cfg()
    log(f"Simulasi {len(symbols)} simbol x {len(RULE_INFO) * len(EXITS)} varian ...")
    res = run_all(symbols, cfg, boot, log)
    if res["agg"].empty:
        raise SystemExit("Tidak ada data. Jalankan --update dulu.")
    last = max(s[1] for s in res["spans"].values())
    # satu hari selesai bila bar terakhir simbol itu >= hari + 20:31 UTC: sinyal terakhir 19:59, masuk 20:00, keluar paksa paling lama 30 menit
    closed_by_symbol = {s: (sp[1] - pd.Timedelta(hours=20, minutes=31)).normalize() for s, sp in res["spans"].items()}
    ledger = merge_forward(res["agg"], closed_by_symbol)
    merge_watch(res["watch"], closed_by_symbol)
    an = analyse(res, ledger, boot)
    run_at = f"{pd.Timestamp.now('UTC'):%Y-%m-%d %H:%M}"
    h = registry_hash()
    st = {}
    if STATE_PATH.exists():
        try:
            st = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            st = {}
    if st.get("registry_hash") and st["registry_hash"] != h:
        log(f"PERINGATAN: hash registry berubah ({st['registry_hash']} -> {h}). Bukti forward lama dibuat dengan kode berbeda; "
            "naikkan REGISTRY_VERSION dan mulai periode forward baru bila perubahan disengaja.")
    st.update({"registry_hash": st.get("registry_hash") or h, "registry_hash_now": h, "freeze_at": str(FREEZE_AT), "last_run": run_at,
               "last_bar": str(last)})
    STATE_PATH.write_text(json.dumps(st, indent=1), encoding="utf-8")
    write_report(an, res, run_at, h, boot)
    know = write_knowledge(an, h, run_at)
    write_skill(an, know, run_at)
    log(f"Laporan: {REPORT_PATH}\nSkill  : {SKILL_PATH}\nKnowledge: {KNOW_PATH}")


# ----------------------------------------------------------------------------- uji mandiri
def _synth_m1(seed: int, n: int = 30000, phi: float = 0.0, ou: float = 0.0, spread_pts: float = 8.0, point: float = 0.00001,
              start: str = "2026-09-07 00:00") -> pd.DataFrame:
    """M1 sintetis: return AR(1) (phi>0 momentum, <0 balik arah) atau deviasi OU (ou>0 = balik ke rata-rata)."""
    rng = np.random.default_rng(seed)
    sd = 0.00035
    e = rng.normal(0, sd, n)
    r = np.zeros(n)
    if ou > 0:
        dev = np.zeros(n)
        for i in range(1, n):
            dev[i] = (1 - ou) * dev[i - 1] + e[i]
        logp = np.cumsum(rng.normal(0, sd * 0.25, n)) + dev
    else:
        for i in range(1, n):
            r[i] = phi * r[i - 1] + e[i]
        logp = np.cumsum(r)
    # high/low = ekstrem jembatan Brown dari open ke close, diambil dari sebaran eksak (kontinu): konsisten dengan jalur harga
    # dan tanpa bias pemantauan-diskret (jalur 12 langkah membuat SL dekat terlalu jarang tersentuh).
    prev = np.r_[logp[0], logp[:-1]]
    b = logp - prev
    u1, u2 = rng.random(n), rng.random(n)
    mx = (b + np.sqrt(b * b - 2.0 * sd * sd * np.log(1.0 - u1))) / 2.0       # >= max(0, b)
    mn = (-b + np.sqrt(b * b - 2.0 * sd * sd * np.log(1.0 - u2))) / 2.0      # kedalaman di bawah open, >= max(0, -b)
    o, h, l, c = (1.10 * np.exp(x) for x in (prev, prev + mx, prev - mn, logp))
    idx = pd.date_range(start, periods=n, freq="1min")
    # hanya hari kerja
    df = pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "spread": spread_pts}, index=idx)
    return df[df.index.day_of_week < 5]


def check_forward(check) -> None:
    """Uji jalur forward pada salinan sementara (tanpa menyentuh ledger/laporan sungguhan): FREEZE_AT dimundurkan agar ada 'hari forward'."""
    import tempfile

    if load_bars("XAUUSD") is None or load_bars("USDJPY") is None:
        print("  (dilewati: bar tersimpan belum ada; jalankan --update)")
        return
    names = ("FREEZE_AT", "LAB_DIR", "LEDGER_DAILY", "LEDGER_WATCH", "STATE_PATH", "KNOW_PATH", "REPORT_PATH", "SKILL_PATH", "AUTOPSY_PATH", "POLA_LUAR_PATH")
    saved = {k: globals()[k] for k in names}
    try:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            globals().update(FREEZE_AT=pd.Timestamp("2026-12-08"), LAB_DIR=td, LEDGER_DAILY=td / "l.csv", LEDGER_WATCH=td / "w.csv",
                             STATE_PATH=td / "s.json", KNOW_PATH=td / "k.json", REPORT_PATH=td / "r.md", SKILL_PATH=td / "s.md",
                             AUTOPSY_PATH=td / "a.json", POLA_LUAR_PATH=td / "pl.json")
            quiet = lambda *a, **k: None  # noqa: E731
            # keadaan nyata hari pertama: belum ada hari forward -> ledger hanya berisi header; lalu berisi baris setelah hari tutup
            globals().update(FREEZE_AT=pd.Timestamp("2026-12-30"))
            do_run(["XAUUSD"], 300, log=quiet)
            check("belum ada hari forward: ledger kosong (header saja) dan tidak menimbulkan galat",
                  LEDGER_DAILY.exists() and len(pd.read_csv(LEDGER_DAILY)) == 0)
            globals().update(FREEZE_AT=pd.Timestamp("2026-12-08"))
            do_run(["XAUUSD", "USDJPY"], 300, log=quiet)
            first = LEDGER_DAILY.read_text(encoding="utf-8")
            do_run(["XAUUSD", "USDJPY"], 300, log=quiet)
            second = LEDGER_DAILY.read_text(encoding="utf-8")
            led = pd.read_csv(LEDGER_DAILY, parse_dates=["day"])
            know = json.loads(KNOW_PATH.read_text(encoding="utf-8"))
            ok_v = {"belum terbukti", "kandidat", "gugur", "terbukti", "belum ada data forward"}
            check("ledger forward idempoten (dijalankan dua kali = isi identik)", first == second and len(led) > 0, f"({len(led)} baris)")
            check("ledger hanya berisi hari sesudah FREEZE_AT", bool((led["day"] >= pd.Timestamp("2026-12-08")).all()),
                  f"(hari {led['day'].min():%m-%d}..{led['day'].max():%m-%d})")
            check("vonis dihitung untuk semua varian dengan nilai yang sah",
                  len(know["variants"]) == len(RULE_INFO) * len(EXITS) - len(EXITS) and all(v["vonis"] in ok_v for v in know["variants"]),
                  f"(hari forward {know['forward_days']}, {len(know['variants'])} varian)")
            check("laporan dan skill terbentuk", REPORT_PATH.exists() and SKILL_PATH.exists() and "Hari forward selesai" in REPORT_PATH.read_text(encoding="utf-8"))
    finally:
        globals().update(saved)


def rebase() -> int:
    """Arsipkan ledger forward + state + knowledge (tidak menghapus apa pun) agar periode forward baru dapat dimulai setelah aturan diubah sengaja."""
    files = [p for p in (LEDGER_DAILY, LEDGER_WATCH, STATE_PATH, KNOW_PATH) if p.exists()]
    if not files:
        print("Tidak ada ledger/state untuk diarsipkan.")
        return 0
    dest = LAB_DIR / f"arsip_{pd.Timestamp.now('UTC'):%Y%m%d_%H%M%S}"
    dest.mkdir(parents=True, exist_ok=True)
    for p in files:
        p.replace(dest / p.name)
    print(f"Diarsipkan ke {dest}. Naikkan REGISTRY_VERSION dan FREEZE_AT di scalp_lab.py sebelum --run berikutnya.")
    return 0


def selftest(boot: int = 400) -> int:
    ok = True

    def check(name: str, cond: bool, info: str = "") -> None:
        nonlocal ok
        ok &= bool(cond)
        print(f"  [{'OK' if cond else 'GAGAL'}] {name} {info}")

    print("1) Kausalitas fitur (nilai bar t tidak boleh berubah bila data masa depan ditambah)")
    df = _synth_m1(1, n=12000)
    cut = 8000
    F1 = build_features(df.iloc[:cut], 0.00001)
    F2 = build_features(df, 0.00001)
    F2c = F2.iloc[: len(F1)]
    bad = []
    for col in F1.columns:
        a, b = F1[col].to_numpy(), F2c[col].to_numpy()
        if a.dtype == bool or b.dtype == bool:
            eq = np.array_equal(a, b)
        else:
            eq = np.allclose(a.astype(float), b.astype(float), equal_nan=True, rtol=1e-9, atol=1e-12)
        if not eq and col != "gap_ok":      # gap_ok melihat ke depan terbatas pada kontiguitas data (bukan harga)
            bad.append(col)
    check("fitur identik pada bar yang sama", not bad, f"(kolom beda: {bad})")
    A = {c: F2[c].to_numpy() for c in F2.columns}
    A1 = {c: F1[c].to_numpy() for c in F1.columns}
    R1, R2 = build_rules(A1, seed=3), build_rules(A, seed=3)
    diff = [k for k in R1 if not (np.array_equal(R1[k][0], R2[k][0][:cut]) and np.array_equal(R1[k][1], R2[k][1][:cut]))]
    check("sinyal semua aturan identik pada bar yang sama", not diff, f"(aturan beda: {diff})")

    print("2) Konvensi simulator: biaya, urutan SL-TP, kunci profit")
    L = {"o": [100.0] * 12, "h": [100.0, 100.5, 100.6, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0],
         "l": [100.0, 100.0, 99.9, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0],
         "c": [100.0] * 12, "spr": [0.1] * 12, "atr": [1.0] * 12}
    ex = dict(tp=0.35, sl=1.2, lock=0.6, buf=0.1, t_stop=10, t_hard=15, prog=0.35)
    res = sim_one(L, 0, True, ex, 12)
    # entri 100.1 (ask); TP = 100.45; bar 1: bid high 100.5 >= 100.45 -> TP, R = 0.35/1.2
    check("BUY: spread dibayar di entri, TP tercapai", res is not None and res[1] == "tp" and abs(res[0] - 0.35 / 1.2) < 1e-9, f"{res}")
    L2 = dict(L, h=[100.0, 100.5, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0],
              l=[100.0, 98.7, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0])
    res2 = sim_one(L2, 0, True, ex, 12)
    check("SL dicek lebih dulu bila TP & SL tersentuh di bar yang sama", res2 is not None and res2[1] == "sl" and abs(res2[0] + 1.0) < 1e-9, f"{res2}")
    check("urutan ambigu: batas optimistis = TP; tanpa ambigu r_opt = r", res2 is not None and abs(res2[6] - 0.35 / 1.2) < 1e-9
          and res is not None and abs(res[6] - res[0]) < 1e-12, f"{res2}")
    L3 = dict(L, h=[100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0],
              l=[100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0], c=[100.0] * 12)
    res3 = sim_one(L3, 0, False, ex, 12)   # SELL: entri bid 100.0; keluar saat time stop di ask (100.1)
    check("SELL: spread dibayar di keluar (time stop)", res3 is not None and res3[1] in ("time", "hard_time") and res3[0] < 0, f"{res3}")

    print("3) Statistik: data acak murni tidak boleh 'menemukan' edge; momentum/OU yang ditanam harus terdeteksi")
    m1, se1, t1, _ = cluster_t(49, 1.0, np.array([1.0]), np.array([49]))     # 1/49*49 != 1: galat pembulatan murni
    check("trade hanya dari satu hari: rata-rata ada, SE dan t kosong", abs(m1 - 1 / 49) < 1e-12 and np.isnan(se1) and np.isnan(t1), f"(t={t1})")
    cfg_sp = 1e9   # tanpa batas spread di data sintetik
    cases = [("acak murni", dict(phi=0.0)), ("momentum AR1 phi=+0.30", dict(phi=0.30)), ("balik-arah OU", dict(ou=0.12))]
    start = pd.Timestamp("2026-09-07")
    for label, kw in cases:
        aggs = []
        for s in range(2):
            d = _synth_m1(10 + s, n=60000, spread_pts=1.0, **kw)
            agg, _, span = run_symbol(f"S{s}", d, 0.00001, cfg_sp, seed=s)
            aggs.append(agg)
        agg = pd.concat(aggs, ignore_index=True)
        days_ix = agg["day"]
        s0, e0 = days_ix.min() + pd.Timedelta(days=1), days_ix.max()
        obs, p, names, crit, sv = family_rc(agg, s0, e0, boot)
        stt = variant_stats(agg[(agg["day"] >= s0) & (agg["day"] < e0)])
        nn = [v for v in stt.index if v.split("/")[0] not in CONTROL_RULES]
        best = stt.loc[nn, "mean_r"].max()
        print(f"     {label:26s}: varian {len(nn)}, R terbaik {best:+.3f}, RC p = {p:.3f}")
        if label == "acak murni":
            check("acak murni: RC tidak menolak H0", (not np.isfinite(p)) or p > 0.05, f"(p={p:.3f})")
            ct = stt.loc[[v for v in stt.index if v.startswith("R00_")], "t"]
            check("kontrol acak: tidak berbeda nyata dari nol (|t| < 3.5)", bool((ct.abs() < 3.5).all()), f"(t={ct.round(2).to_dict()})")
        else:
            check(f"{label}: RC menolak H0 (edge ditanam terdeteksi)", np.isfinite(p) and p <= 0.05, f"(p={p:.3f})")
    print("4) Jalur forward: ledger idempoten, hanya hari sesudah FREEZE, vonis tanpa galat (salinan sementara)")
    check_forward(check)
    print("HASIL:", "LULUS" if ok else "GAGAL")
    return 0 if ok else 1


def parity(symbols: list[str]) -> int:
    """Cocokkan B00 x X1 dengan scripts/quick_scalp_backtest.py pada data yang sama (data bar tersimpan)."""
    import quick_scalp_backtest as QB
    from app.quick_scalp import DEFAULT_PARAMS

    cfg = load_symbol_cfg()
    allok = True
    for s in symbols:
        got = load_bars(s)
        if got is None:
            print(f"{s}: tidak ada bar")
            continue
        df, point = got
        df2 = df[["open", "high", "low", "close", "spread"]].copy()
        df2.index = pd.DatetimeIndex(df2.index).as_unit("ns")
        df2.index.name = "time"
        feats = QB.features(df2)
        sig = QB.signals(feats, dict(DEFAULT_PARAMS), point, cfg.get(s, 30.0))
        theirs = QB.simulate(df2, sig, dict(DEFAULT_PARAMS), point)
        F, A, L, ts_s = prepare_symbol(df2, point, fill_zero_spread=False)
        A["gap_ok"] = np.ones(len(ts_s), dtype=bool)         # backtest lama tidak punya penjaga celah data
        gate = common_gate(A, cfg.get(s, 30.0), warm=0)    # ... dan tidak punya pemanasan 300 bar
        buy, sell = build_rules(A)["B00_bot_pullback"]
        mine = simulate(L, gate, buy, sell, EXITS["X1_bot"], ts_s)
        tt = {(t["time"], t["dir"]): (t["r"], t["reason"]) for t in theirs}
        mm = {(F.index[i], "BUY" if d > 0 else "SELL"): (r, rs) for i, d, r, rs in zip(mine["i"], mine["dir"], mine["r"], mine["reason"])}
        common = set(tt) & set(mm)
        dr = [abs(tt[k][0] - mm[k][0]) for k in common]
        same_reason = sum(1 for k in common if tt[k][1] == mm[k][1])
        ok = len(tt) == len(mm) and len(common) == len(tt) and (max(dr) if dr else 0) < 1e-9 and same_reason == len(common)
        allok &= ok
        print(f"{s:7s} backtest lama n={len(tt):4d} | lab n={len(mm):4d} | sama={len(common):4d} | maks |dR|={max(dr) if dr else 0:.2e} "
              f"| alasan sama={same_reason} -> {'COCOK' if ok else 'BEDA'}")
    return 0 if allok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--daily", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--rebase", action="store_true", help="arsipkan ledger/state forward (mulai periode baru setelah aturan diubah sengaja)")
    ap.add_argument("--parity", action="store_true")
    ap.add_argument("--symbols", default="")
    ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args()
    lower_priority()
    syms = [x for x in a.symbols.split(",") if x] or list(load_symbol_cfg().keys())
    if a.rebase:
        return rebase()
    if a.selftest:
        return selftest(min(a.boot, 600))
    if a.parity:
        return parity(syms)
    if a.update or a.daily:
        if not update_bars(syms):
            return 0      # MT5 tidak berjalan: tidak ada data baru, tidak ada yang dihitung ulang, tidak menyalakan terminal
    if a.daily:
        try:
            import trade_autopsy

            trade_autopsy.main()
        except Exception as e:  # noqa: BLE001   autopsi tidak boleh menggagalkan laboratorium
            print(f"autopsi dilewati: {type(e).__name__}: {e}")
        try:
            import pola_luar

            pola_luar.daily()
        except Exception as e:  # noqa: BLE001   pola dari sumber luar tidak boleh menggagalkan laboratorium
            print(f"pola luar dilewati: {type(e).__name__}: {e}")
        try:
            import riset_maju

            riset_maju.daily()
        except Exception as e:  # noqa: BLE001   uji maju tanpa order tidak boleh menggagalkan laboratorium
            print(f"uji maju dilewati: {type(e).__name__}: {e}")
    if a.run or a.daily:
        do_run(syms, a.boot)
    if not (a.update or a.run or a.daily):
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
