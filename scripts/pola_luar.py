r"""Pola dari sumber luar (video, buku, kursus): aturan dirumuskan PERSIS dari sumbernya, dibekukan sebelum hasil dilihat, diuji jujur dengan
biaya spread nyata dan kontrol acak, lalu dicatat ke skill (docs/skill_scalping.md lewat scalp_lab.write_skill). BACA-SAJA: tidak ada order,
tidak mengubah bot atau config.

    .venv\Scripts\python.exe scripts\pola_luar.py --update-m5   # tarik/gabung bar M5 riwayat dari MT5 (terminal harus berjalan)
    .venv\Scripts\python.exe scripts\pola_luar.py --history     # hitung ulang riwayat (M5 ~17 bulan + M1 ~3 bulan) dan tulis laporan
    .venv\Scripts\python.exe scripts\pola_luar.py --daily       # perbarui hasil forward dari bar M1 lab, buat ulang laporan (dipanggil scalp_lab --daily)
    .venv\Scripts\python.exe scripts\pola_luar.py --status      # area dan status P01 hari ini per simbol (untuk pertimbangan open posisi)
    .venv\Scripts\python.exe scripts\pola_luar.py --selftest    # uji mandiri

Pola terdaftar
==============
P01_h4_ny_false_break - video YouTube Shorts "Strategi Scalping Cuma Pakai 1 Candle 4 Jam" (Edwin Ardyanto | Algorithmic Trader, 2026-12-08,
https://www.youtube.com/watch?v=O_knUFtF3fQ). Klaim video: diuji di Bitcoin, emas, dan saham; tanpa indikator.

Aturan P01 (V0 = persis video; dibekukan 2026-12-23, SEBELUM hasil apa pun dilihat; aturan berasal dari sumber luar, bukan dari data kita)
  1. Hari New York = 00:00-24:00 waktu America/New_York (sadar DST). Area = high dan low candle 4 jam pertama hari itu (00:00-04:00 NY).
     Hari tanpa area lengkap (< 75% bar M5 pada 4 jam itu, mis. Minggu) dilewati.
  2. Setelah 04:00 NY, pada candle M5: tunggu satu candle yang CLOSE di luar area (bukan hanya ekor), lalu candle M5 yang CLOSE kembali di
     dalam area. Keduanya di hari NY yang sama (keadaan di-reset tiap hari). Candle close-masuk = sinyal; entri market di open candle M5 berikutnya.
  3. Tembus atas lalu masuk lagi = SELL; tembus bawah lalu masuk lagi = BUY.
  4. SL = ujung ekstrem sisi tembusan: high tertinggi (SELL) / low terendah (BUY) dari candle close-luar pertama sampai candle close-masuk.
     TP = 2 x jarak SL. Posisi yang belum selesai ditutup di akhir hari NY (24:00 NY).
  5. Satu area boleh memberi lebih dari satu setup; satu posisi per simbol pada satu waktu.
  Gerbang biaya sama dengan bot: spread <= batas simbol (config/symbols.yaml) dan TP >= 5 x spread. Selain itu tidak ada filter.

Varian eksploratif (didaftarkan bersamaan; dikoreksi BH): V1 searah tren harian (close kemarin vs SMA20 close harian; tips ke-3 video),
V2 SL hanya di candle tembus pertama, V3 TP 1R, V4 TP 3R, V5 hanya entri 07-20 UTC (jam bot), V6 area UTC tetap 05-09 (WIB-harfiah, tanpa DST).
Kontrol C0: entri acak (waktu dan arah acak dalam hari NY yang sama, jarak SL sama, TP 2R): biaya murni.

Konvensi simulator = scripts/scalp_lab.py (diverifikasi identik di --selftest): BUY masuk di ask (open + spread), SELL keluar di ask; SL dicek lebih
dulu bila SL dan TP tersentuh di bar yang sama (konservatif); r_opt = urutan ambigu jatuh ke TP (batas optimistis); r_gross = trade yang sama
dengan spread nol. Dua resolusi: M5 (17 bulan; jalur di dalam bar tidak diketahui, jadi dilaporkan sebagai rentang) dan M1 (3 bulan; jalur tepat).

Riwayat = hari NY sebelum SINCE_DAY dan sudah lengkap. Karena aturan datang dari luar (tidak disetel pada data kita), riwayat adalah uji
tahan-sampel untuk hipotesis tunggal V0; varian lain eksploratif. Forward = hari NY sejak SINCE_DAY, dihitung harian dari bar M1 lab.
Vonis V0: "terbukti" hanya bila riwayat DAN forward (>= 20 hari, >= 300 trade) menunjukkan R bersih konservatif > 0 dengan t >= 2.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import pickle
import sys
import tempfile
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import indicator_tournament as IT  # noqa: E402
import scalp_lab as SL  # noqa: E402

# ----------------------------------------------------------------------------- konstanta (pra-registrasi)
PATTERN_ID = "P01_h4_ny_false_break"
REGISTERED_AT = "2026-12-23"
SINCE_DAY = 20261223                      # kode hari NY (yyyymmdd) hari forward pertama = 00:00 NY (05:00 UTC) 2026-12-23
SOURCE_URL = "https://www.youtube.com/watch?v=O_knUFtF3fQ"
AREA_MIN = 240                            # menit: candle 4 jam pertama hari
MIN_AREA_FRAC = 0.75
MAX_START_MIN = 30                        # bar pertama hari harus muncul dalam 30 menit pertama
MIN_TP_SPREAD = SL.MIN_TP_SPREAD          # target >= 5 x spread (sama dengan bot)
N_CTRL = 10
SMA_DAYS = 20
BOT_HOURS = (SL.SESSION_START, SL.SESSION_END)
CLOSE_MIN = 1430                          # hari NY dianggap lengkap bila bar terakhirnya >= 23:50 NY (atau hari berikutnya sudah ada)

LAB_DIR = SL.LAB_DIR
BARS5_DIR = LAB_DIR / "bars_m5"
LEDGER_FW = LAB_DIR / "ledger_pola_luar_daily.csv"
STATE_PATH = LAB_DIR / "pola_luar_state.json"
HIST_PATH = LAB_DIR / "pola_luar_history.json"
SUMMARY_PATH = LAB_DIR / "pola_luar.json"
REPORT_PATH = ROOT / "docs" / "pola_luar.md"

VARIANTS: dict[str, dict] = {
    "V0_video": dict(area="ny", sl="exc", tp=2.0, trend=False, hours=None,
                     desc="persis video: area 4 jam pertama hari NY, close di luar lalu close masuk, SL di ekstrem tembusan, TP 2R"),
    "V1_tren_harian": dict(area="ny", sl="exc", tp=2.0, trend=True, hours=None,
                           desc="V0 hanya searah tren harian (close kemarin vs SMA20 close harian)"),
    "V2_sl_candle_pertama": dict(area="ny", sl="first", tp=2.0, trend=False, hours=None,
                                 desc="V0 dengan SL hanya di ujung candle tembus pertama"),
    "V3_tp_1R": dict(area="ny", sl="exc", tp=1.0, trend=False, hours=None, desc="V0 dengan TP 1R"),
    "V4_tp_3R": dict(area="ny", sl="exc", tp=3.0, trend=False, hours=None, desc="V0 dengan TP 3R"),
    "V5_jam_bot": dict(area="ny", sl="exc", tp=2.0, trend=False, hours=BOT_HOURS, desc="V0 hanya entri 07-20 UTC (jam bot)"),
    "V6_area_utc": dict(area="utc", sl="exc", tp=2.0, trend=False, hours=None, desc="V0 dengan area UTC tetap 05-09 (tanpa DST)"),
}
PRIMARY = "V0_video"
CTRL = "C0_acak"


# ----------------------------------------------------------------------------- data
def _fill_zero_spread(sp: np.ndarray, hrs: np.ndarray) -> np.ndarray:
    """Spread 0 -> median jam itu (sama dengan scalp_lab.build_features)."""
    if not (sp > 0).any():
        return sp
    med = np.full(24, np.nan)
    for hh in range(24):
        m = (hrs == hh) & (sp > 0)
        if m.any():
            med[hh] = np.median(sp[m])
    overall = float(np.median(sp[sp > 0]))
    med = np.where(np.isfinite(med), med, overall)
    return np.where(sp > 0, sp, med[hrs])


def make_series(df: pd.DataFrame, point: float, mode: str, step_min: int) -> dict | None:
    """Deret per bar. Indeks df = waktu BUKA bar (UTC naif). mode 'ny' = hari NY (DST), 'utc' = hari mulai 05:00 UTC tetap."""
    if df is None or len(df) == 0:
        return None
    df = df[~df.index.duplicated(keep="first")].sort_index()
    idx = SL._ns(df.index)
    n = len(df)
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    sp = df["spread"].to_numpy(float) if "spread" in df.columns else np.zeros(n)
    hrs = idx.hour.to_numpy()
    sp = _fill_zero_spread(sp, hrs)
    loc = idx.tz_localize("UTC").tz_convert("America/New_York") if mode == "ny" else idx - pd.Timedelta(hours=5)
    day = (loc.year.to_numpy().astype(np.int64) * 10000 + loc.month.to_numpy().astype(np.int64) * 100 + loc.day.to_numpy().astype(np.int64))
    mod = (loc.hour.to_numpy().astype(np.int64) * 60 + loc.minute.to_numpy().astype(np.int64))
    chg = np.flatnonzero(np.diff(day) != 0) + 1
    starts, ends = np.r_[0, chg].astype(np.int64), np.r_[chg, n].astype(np.int64)
    atr = IT.rma(IT.true_range(h, l, c), 14)
    return dict(n=n, step=step_min, point=point, mode=mode, ts=(idx.asi8 // 1_000_000_000).astype(np.int64), hour=hrs, day=day, mod=mod,
                starts=starts, ends=ends, oa=o, ha=h, la=l, ca=c, spr_pts=sp,
                o=o.tolist(), h=h.tolist(), l=l.tolist(), c=c.tolist(), spr=(sp * point).tolist(), atr=atr.tolist(),
                closed=np.r_[np.ones(len(starts) - 1, bool), mod[-1] >= CLOSE_MIN])


def m1_to_m5(df1: pd.DataFrame) -> pd.DataFrame:
    g = df1[["open", "high", "low", "close"]].resample("5min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"})
    g["spread"] = df1["spread"].resample("5min", label="left", closed="left").last()
    return g.dropna(subset=["open", "high", "low", "close"])


def load_m5(sym: str):
    p = BARS5_DIR / f"{sym}.pkl"
    if not p.exists():
        return None
    d = pickle.load(open(p, "rb"))
    return d["M5"], float(d["point"])


def update_m5(symbols: list[str], log=print) -> bool:
    """Tarik bar M5 (baca-saja), gabungkan dengan cache. Riwayat saja: hasil forward memakai bar M1 lab."""
    import MetaTrader5 as mt5
    import long_data as LD

    if not SL.terminal_running():
        log("MT5 (terminal64) tidak berjalan: pembaruan M5 dilewati.")
        return False
    if not mt5.initialize():
        raise SystemExit("MT5 tidak bisa diinisialisasi (terminal harus berjalan).")
    BARS5_DIR.mkdir(parents=True, exist_ok=True)
    now_utc = pd.Timestamp.now("UTC").tz_localize(None)
    try:
        for s in symbols:
            got = LD.fetch(s, "M5")
            if got is None:
                log(f"  ! {s}: tidak ada data M5")
                continue
            df, point, _ = got
            df.index = SL._ns(df.index)
            df = df[df.index + pd.Timedelta(minutes=5) <= now_utc + pd.Timedelta(seconds=5)]
            old = load_m5(s)
            if old is not None:
                df = pd.concat([old[0], df])
                df = df[~df.index.duplicated(keep="last")].sort_index()
            pickle.dump({"M5": df, "point": point}, open(BARS5_DIR / f"{s}.pkl", "wb"))
            log(f"  {s:7s} {len(df):7d} bar M5  {str(df.index[0])[:16]} -> {str(df.index[-1])[:16]}")
    finally:
        mt5.shutdown()
    return True


# ----------------------------------------------------------------------------- deteksi
def detect_day(S: dict, di: int):
    """Mesin keadaan satu hari pada deret detektor S (M5). Return (sinyal, keadaan_akhir, info_area) atau None bila area tidak sah.
    Hanya memakai close/high/low bar yang sudah tutup pada saat sinyal: kausal."""
    s, e = int(S["starts"][di]), int(S["ends"][di])
    m = S["mod"][s:e]
    na = int((m < AREA_MIN).sum())
    if na < int(AREA_MIN / S["step"] * MIN_AREA_FRAC) or m[0] > MAX_START_MIN:
        return None
    a_end = s + na
    hi, lo = float(S["ha"][s:a_end].max()), float(S["la"][s:a_end].min())
    if not hi > lo:
        return None
    h, l, c, atr = S["h"], S["l"], S["c"], S["atr"]
    day = int(S["day"][s])
    sigs: list[dict] = []
    state, ext, first, n_out = 0, 0.0, 0.0, 0
    for k in range(a_end, e):
        ck = c[k]
        if state == 0:
            if ck > hi:
                state, ext, first, n_out = 1, h[k], h[k], 1
            elif ck < lo:
                state, ext, first, n_out = -1, l[k], l[k], 1
        elif state == 1:
            if h[k] > ext:
                ext = h[k]
            if ck > hi:
                n_out += 1
            elif ck >= lo:
                sigs.append(dict(k=k, di=di, day=day, side=-1, ext=ext, first=first, hi=hi, lo=lo, n_out=n_out, atr=atr[k]))
                state = 0
            else:
                state, ext, first, n_out = -1, l[k], l[k], 1
        else:
            if l[k] < ext:
                ext = l[k]
            if ck < lo:
                n_out += 1
            elif ck <= hi:
                sigs.append(dict(k=k, di=di, day=day, side=+1, ext=ext, first=first, hi=hi, lo=lo, n_out=n_out, atr=atr[k]))
                state = 0
            else:
                state, ext, first, n_out = 1, h[k], h[k], 1
    return sigs, (state, ext, first, n_out), (hi, lo, s, a_end, e)


def detect_all(S: dict) -> list[dict]:
    out: list[dict] = []
    for di in range(len(S["starts"])):
        r = detect_day(S, di)
        if r is not None:
            out.extend(r[0])
    return out


def trend_map(S: dict) -> dict[int, int]:
    """Kode hari -> +1 / -1 / 0: close hari sebelumnya di atas/bawah SMA20 close harian (hanya hari yang hampir lengkap)."""
    st, en = S["starts"], S["ends"]
    ok = (en - st) >= int(0.5 * 1440 / S["step"])
    codes, closes = S["day"][st][ok], S["ca"][en[ok] - 1]
    fl: dict[int, int] = {}
    for i in range(SMA_DAYS, len(codes)):
        sma = float(closes[i - SMA_DAYS:i].mean())
        prev = float(closes[i - 1])
        fl[int(codes[i])] = 1 if prev > sma else (-1 if prev < sma else 0)
    return fl


# ----------------------------------------------------------------------------- simulasi
def sim_struct(S: dict, e: int, buy: bool, sl_px, tp_mult: float, d_end: int, scale: float = 1.0, sl_dist=None):
    """Satu trade: entri di open bar e (BUY: + spread). SL/TP diperiksa mulai bar e sampai d_end-1; sisa ditutup di close bar terakhir.
    Konvensi = scalp_lab.sim_one. sl_dist (bila diberi) menggantikan sl_px: SL = entri -/+ sl_dist (untuk kontrol).
    Return (r, alasan, k_keluar, biaya_r, entri, sl_d, r_opt) atau None."""
    o, h, l, c, spr = S["o"], S["h"], S["l"], S["c"], S["spr"]
    entry = o[e] + (spr[e] * scale if buy else 0.0)
    if sl_dist is not None:
        sl_px = entry - sl_dist if buy else entry + sl_dist
    sl_d = (entry - sl_px) if buy else (sl_px - entry)
    if not (sl_d > 0):
        return None
    tp_d = tp_mult * sl_d
    tpp = entry + tp_d if buy else entry - tp_d
    amb = False
    exit_px, reason, k = None, "", e
    for k in range(e, d_end):
        add = 0.0 if buy else spr[k] * scale
        hi, lo = h[k] + add, l[k] + add
        if buy:
            if lo <= sl_px:
                exit_px, reason = sl_px, "sl"
                amb = hi >= tpp
                break
            if hi >= tpp:
                exit_px, reason = tpp, "tp"
                break
        else:
            if hi >= sl_px:
                exit_px, reason = sl_px, "sl"
                amb = lo <= tpp
                break
            if lo <= tpp:
                exit_px, reason = tpp, "tp"
                break
    if exit_px is None:
        k = d_end - 1
        exit_px, reason = c[k] + (0.0 if buy else spr[k] * scale), "eod"
    r = ((exit_px - entry) if buy else (entry - exit_px)) / sl_d
    cost_r = (spr[e] if buy else spr[k]) * scale / sl_d
    return r, reason, k, cost_r, entry, sl_d, (tp_mult if amb else r)


def build_trades(sym: str, sigs: list[dict], Sd: dict, Ss: dict, spec: dict, maxspr: float, tmap: dict[int, int], closed_codes) -> list[dict]:
    """Trade satu varian pada satu simbol, urut waktu, satu posisi sekaligus. Sd = deret detektor (M5), Ss = deret simulasi (M5 atau M1)."""
    recs: list[dict] = []
    same = Ss is Sd
    busy_ts = -1
    ts_s, ts_d, step_s = Ss["ts"], Sd["ts"], Sd["step"] * 60
    hrs_s, sp_pts, spr_s = Ss["hour"], Ss["spr_pts"], Ss["spr"]
    for g in sigs:
        if g["day"] not in closed_codes:
            continue
        k, di = g["k"], g["di"]
        if same:
            e, d_end, sj = k + 1, int(Sd["ends"][di]), di
            if e >= d_end:
                continue
        else:
            t_e = int(ts_d[k]) + step_s
            e = int(np.searchsorted(ts_s, t_e))
            if e >= Ss["n"] or int(ts_s[e]) != t_e or int(Ss["day"][e]) != g["day"]:
                continue
            sj = int(np.searchsorted(Ss["ends"], e, side="right"))
            d_end = int(Ss["ends"][sj])
        t_entry = int(ts_s[e])
        if t_entry <= busy_ts:
            continue
        if spec["hours"] is not None and not (spec["hours"][0] <= int(hrs_s[e]) < spec["hours"][1]):
            continue
        buy = g["side"] > 0
        if spec["trend"] and tmap.get(g["day"], 0) != g["side"]:
            continue
        if sp_pts[e] > maxspr:
            continue
        sl_px = g["ext"] if spec["sl"] == "exc" else g["first"]
        entry0 = Ss["o"][e] + (spr_s[e] if buy else 0.0)
        sl_d0 = (entry0 - sl_px) if buy else (sl_px - entry0)
        if not (sl_d0 > 0) or spec["tp"] * sl_d0 < MIN_TP_SPREAD * spr_s[e]:
            continue
        res = sim_struct(Ss, e, buy, sl_px, spec["tp"], d_end, 1.0)
        if res is None:
            continue
        r, reason, kx, cost_r, entry, sl_d, r_opt = res
        res0 = sim_struct(Ss, e, buy, sl_px, spec["tp"], d_end, 0.0)
        busy_ts = int(ts_s[kx])
        recs.append(dict(symbol=sym, day=g["day"], ts=t_entry, side=g["side"], r=r, r_opt=r_opt, r_gross=(res0[0] if res0 else r), cost_r=cost_r,
                         reason=reason, mins=(kx - e + 1) * Ss["step"], sl_d=sl_d, sl_atr=(sl_d / g["atr"] if g["atr"] > 0 else np.nan),
                         hour=int(hrs_s[e]), n_out=g["n_out"], e=e, sj=sj, d_end=d_end))
    return recs


def control_rows(v0: list[dict], Ss: dict, maxspr: float, sym: str, tp_mult: float = 2.0) -> list[dict]:
    """Kontrol C0: untuk tiap trade V0, N_CTRL entri acak di hari NY yang sama (setelah area, lolos gerbang spread), arah acak, jarak SL sama."""
    rng = np.random.default_rng(zlib.crc32(sym.encode()) & 0xFFFFFFFF)
    mod, sp_pts, spr, o = Ss["mod"], Ss["spr_pts"], Ss["spr"], Ss["o"]
    out: list[dict] = []
    for rec in v0:
        s, d_end = int(Ss["starts"][rec["sj"]]), rec["d_end"]
        cand = np.flatnonzero((mod[s:d_end] >= AREA_MIN) & (sp_pts[s:d_end] <= maxspr)) + s
        cand = cand[cand < d_end - 1]
        if len(cand) == 0:
            continue
        picks = rng.choice(cand, size=N_CTRL)
        sides = rng.random(N_CTRL) < 0.5
        for e, buy in zip(picks.tolist(), sides.tolist()):
            if tp_mult * rec["sl_d"] < MIN_TP_SPREAD * spr[e]:
                continue
            res = sim_struct(Ss, e, buy, None, tp_mult, d_end, 1.0, sl_dist=rec["sl_d"])
            res0 = sim_struct(Ss, e, buy, None, tp_mult, d_end, 0.0, sl_dist=rec["sl_d"])
            if res is None or res0 is None:
                continue
            out.append(dict(symbol=sym, day=rec["day"], ref=f"{sym}:{rec['ts']}", r=res[0], r_opt=res[6], r_gross=res0[0], cost_r=res[3]))
    return out


# ----------------------------------------------------------------------------- statistik
COLS = ["symbol", "day", "ts", "side", "r", "r_opt", "r_gross", "cost_r", "reason", "mins", "sl_d", "sl_atr", "hour", "n_out"]


def _nan(x):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else x


def stats_trades(tr: pd.DataFrame, B: int = 2000, seed: int = 11) -> dict:
    """Rata-rata R dengan galat baku klaster-per-hari (semua simbol di hari yang sama saling terkait) dan CI bootstrap per hari."""
    if tr is None or len(tr) == 0:
        return dict(n=0, days=0)
    tr = tr.assign(win=(tr["r"] > 0).astype(float))
    by = tr.groupby("day").agg(n=("r", "size"), s=("r", "sum"), so=("r_opt", "sum"), sg=("r_gross", "sum"), sc=("cost_r", "sum"), w=("win", "sum"))
    N, G = float(by["n"].sum()), len(by)
    nn = by["n"].to_numpy(float)

    def cl(col: str):
        v = by[col].to_numpy(float)
        m = v.sum() / N
        if G < 2:
            return m, float("nan")
        res = v - m * nn
        return m, float(np.sqrt(G / (G - 1.0) * (res ** 2).sum()) / N)

    m, se = cl("s")
    mo, _ = cl("so")
    mg, seg = cl("sg")
    mc, _ = cl("sc")
    lo = hi = float("nan")
    if G >= 5:
        rng = np.random.default_rng(seed)
        ix = rng.integers(0, G, size=(B, G))
        sv = by["s"].to_numpy(float)
        bm = sv[ix].sum(1) / nn[ix].sum(1)
        lo, hi = (float(x) for x in np.percentile(bm, [2.5, 97.5]))
    return dict(n=int(N), days=int(G), wr=float(by["w"].sum() / N), mean=float(m), se=float(se), t=float(m / se) if se and se > 0 else float("nan"),
                mean_opt=float(mo), mean_gross=float(mg), se_gross=float(seg), t_gross=float(mg / seg) if seg and seg > 0 else float("nan"),
                cost=float(mc), ci_lo=lo, ci_hi=hi, sd=float(tr["r"].std(ddof=1)) if len(tr) > 1 else float("nan"))


def clean(d):
    if isinstance(d, dict):
        return {k: clean(v) for k, v in d.items()}
    if isinstance(d, (list, tuple)):
        return [clean(v) for v in d]
    if isinstance(d, (np.floating, float)):
        return _nan(float(d))
    if isinstance(d, (np.integer,)):
        return int(d)
    return d


def bh_q(p: list[float]) -> list[float]:
    """Benjamini-Hochberg q-value."""
    p = np.asarray(p, float)
    n = len(p)
    o = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank, i in enumerate(o[::-1]):
        r = n - rank
        prev = min(prev, p[i] * n / r)
        q[i] = prev
    return q.tolist()


def norm_p_two(t: float) -> float:
    import math

    if t is None or not np.isfinite(t):
        return float("nan")
    return math.erfc(abs(t) / math.sqrt(2.0))


def edge_vs_control(v0: pd.DataFrame, ctrl: pd.DataFrame) -> dict:
    """Beda V0 dengan rata-rata kontrol pada sinyal yang sama (berpasangan): keunggulan di atas entri acak, per hari-klaster."""
    if v0.empty or ctrl.empty:
        return dict(n=0, days=0)
    cm = ctrl.groupby("ref").agg(c_r=("r", "mean"), c_o=("r_opt", "mean"), c_g=("r_gross", "mean"), c_c=("cost_r", "mean"))
    v = v0.assign(ref=v0["symbol"] + ":" + v0["ts"].astype(str)).merge(cm, left_on="ref", right_index=True, how="inner")
    if v.empty:
        return dict(n=0, days=0)
    d = pd.DataFrame(dict(day=v["day"], r=v["r"] - v["c_r"], r_opt=v["r_opt"] - v["c_o"], r_gross=v["r_gross"] - v["c_g"], cost_r=v["cost_r"] - v["c_c"]))
    return stats_trades(d)


def analyse_view(tr: pd.DataFrame, ctrl: pd.DataFrame) -> dict:
    out: dict = {"variants": {}, "n_total": int(len(tr))}
    for vid in VARIANTS:
        out["variants"][vid] = stats_trades(tr[tr["variant"] == vid])
    out["ctrl"] = stats_trades(ctrl)
    v0 = tr[tr["variant"] == PRIMARY]
    out["edge"] = edge_vs_control(v0, ctrl)
    out["v0_symbol"] = {s: stats_trades(g) for s, g in v0.groupby("symbol")}
    out["v0_side"] = {("SELL" if k < 0 else "BUY"): stats_trades(g) for k, g in v0.groupby("side")}
    out["v0_reason"] = {k: dict(n=int(len(g)), mean=float(g["r"].mean())) for k, g in v0.groupby("reason")}
    if len(v0):
        days = np.sort(v0["day"].unique())
        mid = days[len(days) // 2]
        out["v0_half"] = [stats_trades(v0[v0["day"] < mid]), stats_trades(v0[v0["day"] >= mid])]
        nsym = max(1, int(v0["symbol"].nunique()))
        out["v0_misc"] = dict(mins_median=float(v0["mins"].median()), sl_atr_median=float(v0["sl_atr"].median()),
                              sl_atr_p10=float(v0["sl_atr"].quantile(0.1)), sl_atr_p90=float(v0["sl_atr"].quantile(0.9)),
                              n_out_mean=float(v0["n_out"].mean()), n_out_median=float(v0["n_out"].median()),
                              trades_per_symbol_day=float(len(v0) / max(1, v0["day"].nunique()) / nsym), n_symbols=nsym)
        # PASCA-HOC dan deskriptif (tidak didaftarkan, tidak mengubah vonis): apakah tembusan yang cepat kembali (false break 'asli') berbeda?
        bk: dict = {}
        for lo_, hi_, nm in ((1, 1, "1 candle"), (2, 3, "2-3 candle"), (4, 11, "4-11 candle"), (12, 10 ** 9, ">= 12 candle (>= 1 jam)")):
            sub = v0[(v0["n_out"] >= lo_) & (v0["n_out"] <= hi_)]
            s_ = stats_trades(sub)
            e_ = edge_vs_control(sub, ctrl) if len(sub) and len(ctrl) else {}
            s_.update(edge_gross=e_.get("mean_gross"), edge_t_gross=e_.get("t_gross"), edge_net=e_.get("mean"), edge_t=e_.get("t"))
            bk[nm] = s_
        out["v0_bucket"] = bk
    p = [norm_p_two(out["variants"][v].get("t", float("nan"))) for v in VARIANTS if v != PRIMARY]
    ok = [x for x in p if np.isfinite(x)]
    if ok:
        qs = bh_q(ok)
        it = iter(qs)
        out["bh_q"] = {v: (next(it) if np.isfinite(norm_p_two(out["variants"][v].get("t", float("nan")))) else None) for v in VARIANTS if v != PRIMARY}
    return out


# ----------------------------------------------------------------------------- orkestrasi
def code_hash() -> str:
    blob = json.dumps({"id": PATTERN_ID, "since": SINCE_DAY, "variants": VARIANTS, "area": [AREA_MIN, MIN_AREA_FRAC, MAX_START_MIN], "gate": [MIN_TP_SPREAD],
                       "n_ctrl": N_CTRL, "sma": SMA_DAYS}, sort_keys=True, default=str)
    for fn in (detect_day, sim_struct, build_trades, control_rows, make_series, trend_map):
        blob += inspect.getsource(fn)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def symbol_trades(sym: str, point: float, df5, df1, maxspr: float, want: tuple[str, ...]) -> dict[str, tuple[list[dict], list[dict]]]:
    """Trade semua varian satu simbol untuk tampilan 'M5' (df5) dan/atau 'M1' (df1). Return {tampilan: (trade, kontrol)}; trade memuat kolom variant."""
    out: dict[str, tuple[list[dict], list[dict]]] = {}
    for view in want:
        Sd, Ss, closed = {}, {}, {}
        for mode in ("ny", "utc"):
            if view == "M5":
                if df5 is None:
                    break
                S = make_series(df5, point, mode, 5)
                Sd[mode] = Ss[mode] = S
            else:
                if df1 is None:
                    break
                Sd[mode] = make_series(m1_to_m5(df1), point, mode, 5)
                Ss[mode] = make_series(df1, point, mode, 1)
            if Sd[mode] is None or Ss[mode] is None:
                break
            closed[mode] = {int(Sd[mode]["day"][Sd[mode]["starts"][i]]) for i in range(len(Sd[mode]["starts"])) if Sd[mode]["closed"][i]}
        if len(Sd) < 2:
            continue
        sigs = {m: detect_all(Sd[m]) for m in Sd}
        tmaps = {m: trend_map(Sd[m]) for m in Sd}
        trades: list[dict] = []
        ctrl: list[dict] = []
        for vid, spec in VARIANTS.items():
            m = spec["area"]
            recs = build_trades(sym, sigs[m], Sd[m], Ss[m], spec, maxspr, tmaps[m], closed[m])
            for r in recs:
                r["variant"] = vid
            trades += recs
            if vid == PRIMARY:
                ctrl = control_rows(recs, Ss[m], maxspr, sym)
        out[view] = (trades, ctrl)
    return out


def to_frames(rows: list[dict], ctrl: list[dict]):
    tr = pd.DataFrame(rows)
    if not tr.empty:
        tr = tr[["variant"] + COLS]
    return tr, pd.DataFrame(ctrl)


def history(symbols: list[str], cfg: dict, log=print) -> dict:
    t0 = time.time()
    acc: dict[str, list] = {"M5": [[], []], "M1": [[], []]}
    spans: dict[str, list] = {"M5": [None, None], "M1": [None, None]}
    sym_info: dict[str, dict] = {}
    for s in symbols:
        a5, a1 = load_m5(s), SL.load_bars(s)
        if a5 is None and a1 is None:
            log(f"  ! {s}: tidak ada data")
            continue
        point = (a5 or a1)[1]
        if a5 is not None:                      # berapa sinyal mentah ada, dan berapa yang lolos gerbang spread bot (informasi pelaporan saja)
            Sx = make_series(a5[0], point, "ny", 5)
            sg = [g for g in detect_all(Sx) if g["day"] < SINCE_DAY and g["k"] + 1 < Sx["n"]]
            ks = np.array([g["k"] + 1 for g in sg], dtype=np.int64)
            sym_info[s] = dict(signals=len(sg), spread_ok=int((Sx["spr_pts"][ks] <= cfg.get(s, 30.0)).sum()) if len(ks) else 0,
                               spread_median_pts=float(np.median(Sx["spr_pts"])), spread_limit_pts=float(cfg.get(s, 30.0)))
        res = symbol_trades(s, point, a5[0] if a5 else None, a1[0] if a1 else None, cfg.get(s, 30.0), ("M5", "M1"))
        for view, (tr, ct) in res.items():
            acc[view][0] += [r for r in tr if r["day"] < SINCE_DAY]
            acc[view][1] += [r for r in ct if r["day"] < SINCE_DAY]
        for view, a in (("M5", a5), ("M1", a1)):
            if a is not None:
                f, l = a[0].index[0], a[0].index[-1]
                spans[view] = [str(min(f, pd.Timestamp(spans[view][0])) if spans[view][0] else f)[:10],
                               str(max(l, pd.Timestamp(spans[view][1])) if spans[view][1] else l)[:10]]
        log(f"  {s:7s} M5 {len(res.get('M5', ([], []))[0]):5d} trade-varian | M1 {len(res.get('M1', ([], []))[0]):5d} ({time.time() - t0:.0f} dtk)")
    views: dict = {}
    frames = {v: to_frames(*acc[v]) for v in acc}
    for v, (tr, ct) in frames.items():
        views[v] = analyse_view(tr, ct) if not tr.empty else {"variants": {}, "n_total": 0}
    if not frames["M1"][0].empty and not frames["M5"][0].empty:
        d0 = int(frames["M1"][0]["day"].min())
        t5 = frames["M5"][0]
        c5 = frames["M5"][1]
        views["M5win"] = analyse_view(t5[t5["day"] >= d0], c5[c5["day"] >= d0] if not c5.empty else c5)
        views["M5win"]["from_day"] = d0
    hist = dict(hash=code_hash(), computed_at=f"{pd.Timestamp.now('UTC'):%Y-%m-%d %H:%M}", symbols=symbols, spans=spans, since_day=SINCE_DAY,
                sym_info=sym_info, views=views)
    LAB_DIR.mkdir(parents=True, exist_ok=True)
    HIST_PATH.write_text(json.dumps(clean(hist), indent=1), encoding="utf-8")
    # data trade rinci riwayat (kecil) untuk pemeriksaan manual
    if not frames["M5"][0].empty:
        frames["M5"][0].to_csv(LAB_DIR / "pola_luar_trades_hist_m5.csv", index=False)
    if not frames["M1"][0].empty:
        frames["M1"][0].to_csv(LAB_DIR / "pola_luar_trades_hist_m1.csv", index=False)
    log(f"Riwayat selesai dalam {time.time() - t0:.0f} dtk")
    return clean(hist)


def forward(symbols: list[str], cfg: dict, log=print) -> dict:
    """Hasil forward dari bar M1 lab: hanya hari NY >= SINCE_DAY yang sudah lengkap; ledger harian ditambah, baris lama tidak diubah."""
    rows: list[dict] = []
    ctrl_rows: list[dict] = []
    for s in symbols:
        a1 = SL.load_bars(s)
        if a1 is None:
            continue
        res = symbol_trades(s, a1[1], None, a1[0], cfg.get(s, 30.0), ("M1",))
        if "M1" in res:
            rows += [r for r in res["M1"][0] if r["day"] >= SINCE_DAY]
            ctrl_rows += [r for r in res["M1"][1] if r["day"] >= SINCE_DAY]
    cols = ["day", "variant", "symbol", "n", "wins", "sum_r", "sum_r2", "sum_cost", "sum_r_opt", "n_amb", "sum_r_gross"]
    agg = pd.DataFrame(columns=cols)
    if rows:
        tr = pd.DataFrame(rows)
        tr["wins"] = (tr["r"] > 0).astype(int)
        tr["r2"] = tr["r"] ** 2
        tr["amb"] = (tr["r_opt"] != tr["r"]).astype(int)
        agg = tr.groupby(["day", "variant", "symbol"]).agg(n=("r", "size"), wins=("wins", "sum"), sum_r=("r", "sum"), sum_r2=("r2", "sum"),
                                                          sum_cost=("cost_r", "sum"), sum_r_opt=("r_opt", "sum"), n_amb=("amb", "sum"),
                                                          sum_r_gross=("r_gross", "sum")).reset_index()
    if ctrl_rows:
        ct = pd.DataFrame(ctrl_rows)
        ca = ct.groupby(["day", "symbol"]).agg(n=("r", "size"), sum_r=("r", "sum"), sum_cost=("cost_r", "sum"), sum_r_opt=("r_opt", "sum"),
                                              sum_r_gross=("r_gross", "sum")).reset_index()
        ca["variant"], ca["wins"], ca["sum_r2"], ca["n_amb"] = CTRL, 0, 0.0, 0
        agg = pd.concat([agg, ca[cols]], ignore_index=True)
    LAB_DIR.mkdir(parents=True, exist_ok=True)
    if LEDGER_FW.exists():
        old = pd.read_csv(LEDGER_FW)
        key = ["day", "variant", "symbol"]
        if not agg.empty:
            m = agg.merge(old[key], on=key, how="left", indicator=True)
            new_rows = m[m["_merge"] == "left_only"].drop(columns="_merge")
            both = m[m["_merge"] == "both"].drop(columns="_merge").merge(old, on=key, suffixes=("", "_old"))
            if len(both) and not np.allclose(both["sum_r"], both["sum_r_old"], atol=1e-6):
                log(f"  PERINGATAN: {int((~np.isclose(both['sum_r'], both['sum_r_old'], atol=1e-6)).sum())} baris ledger P01 berbeda dari hitung ulang (ledger dipertahankan).")
        else:
            new_rows = agg
        led = pd.concat([old, new_rows[cols]], ignore_index=True)
    else:
        led = agg[cols] if not agg.empty else pd.DataFrame(columns=cols)
    led = led.sort_values(["day", "variant", "symbol"]).reset_index(drop=True)
    led.to_csv(LEDGER_FW, index=False)
    out: dict = {"days": int(led["day"].nunique()) if not led.empty else 0, "variants": {}}
    for vid in list(VARIANTS) + [CTRL]:
        g = led[led["variant"] == vid]
        if g.empty:
            out["variants"][vid] = dict(n=0, days=0)
            continue
        out["variants"][vid] = ledger_stats(g)
    return out


def ledger_stats(g: pd.DataFrame, B: int = 2000, seed: int = 5) -> dict:
    by = g.groupby("day")[["n", "wins", "sum_r", "sum_r_opt", "sum_r_gross", "sum_cost"]].sum()
    N, G = float(by["n"].sum()), len(by)
    if N == 0:
        return dict(n=0, days=int(G))
    nn = by["n"].to_numpy(float)

    def cl(col):
        v = by[col].to_numpy(float)
        m = v.sum() / N
        if G < 2:
            return m, float("nan")
        res = v - m * nn
        return m, float(np.sqrt(G / (G - 1.0) * (res ** 2).sum()) / N)

    m, se = cl("sum_r")
    return dict(n=int(N), days=int(G), wr=float(by["wins"].sum() / N), mean=float(m), se=float(se), t=float(m / se) if se and se > 0 else float("nan"),
                mean_opt=float(cl("sum_r_opt")[0]), mean_gross=float(cl("sum_r_gross")[0]), cost=float(cl("sum_cost")[0]))


# ----------------------------------------------------------------------------- vonis dan laporan
def fx(x, d=3, sign=True):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


def verdict(hist: dict, fw: dict) -> tuple[str, str]:
    """(kode, kalimat). Hanya V0 yang menentukan vonis."""
    h5 = hist.get("views", {}).get("M5", {}).get("variants", {}).get(PRIMARY) or {}
    h1 = hist.get("views", {}).get("M1", {}).get("variants", {}).get(PRIMARY) or {}
    f0 = (fw or {}).get("variants", {}).get(PRIMARY) or {}

    def g(d: dict, k: str, default: float) -> float:
        v = d.get(k)
        return default if v is None or not np.isfinite(v) else float(v)

    if not h5.get("n"):
        return "belum_diuji", "Belum diuji (riwayat belum dihitung)."
    pos_hist = (g(h5, "mean", -1) > 0 and g(h5, "t", -9) >= 2.0) and (g(h1, "mean", -1) > 0 if h1.get("n") else True)
    dead_hist = g(h5, "n", 0) >= 300 and (g(h5, "mean", 0) + 2 * g(h5, "se", 0)) < 0
    fw_ok = g(f0, "n", 0) >= 300 and g(f0, "days", 0) >= 20 and g(f0, "mean", -1) > 0 and g(f0, "t", -9) >= 2.0
    fw_bad = g(f0, "n", 0) >= 300 and (g(f0, "mean", 0) + 2 * g(f0, "se", 0)) < 0
    if pos_hist and fw_ok:
        return "terbukti", "Terbukti: riwayat dan forward menunjukkan R bersih konservatif > 0 (t >= 2). Menunggu persetujuan pengguna untuk dipakai bot."
    if fw_bad:
        return "gugur", "Gugur di forward: R bersih konservatif jelas di bawah nol."
    if dead_hist:
        return "gugur_riwayat", ("Tidak terbukti: riwayat jelas rugi setelah biaya (R bersih konservatif "
                                 f"{fx(h5.get('mean'))}R, t {fx(h5.get('t'), 2)}). Forward tetap dicatat sebagai konfirmasi.")
    if pos_hist:
        return "kandidat", "Kandidat: riwayat positif (t >= 2) tetapi belum cukup forward; belum bukti."
    return "tidak_terbukti", ("Tidak terbukti di riwayat (R bersih konservatif "
                              f"{fx(h5.get('mean'))}R, t {fx(h5.get('t'), 2)}). Forward tetap dicatat sebagai konfirmasi.")


def md_table(rows: list[list], heads: list[str]) -> str:
    out = ["| " + " | ".join(heads) + " |", "|" + "|".join("---" for _ in heads) + "|"]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def write_report(hist: dict, fw: dict, run_at: str) -> dict:
    code, sentence = verdict(hist, fw)
    V = hist.get("views", {})
    L = ["# Pola dari sumber luar: hasil uji dengan standar lab\n",
         f"_Dibuat otomatis oleh `scripts/pola_luar.py` pada {run_at} UTC. Jangan diedit manual. Kode aturan `{hist.get('hash')}`, "
         f"didaftarkan {REGISTERED_AT}, forward sejak hari New York {SINCE_DAY // 10000}-{SINCE_DAY // 100 % 100:02d}-{SINCE_DAY % 100:02d}._\n",
         "## P01. False breakout candle 4 jam pertama hari New York\n",
         f"**Sumber:** video YouTube Shorts \"Strategi Scalping Cuma Pakai 1 Candle 4 Jam\" (Edwin Ardyanto | Algorithmic Trader, 8 Des 2026, {SOURCE_URL}). "
         "Klaim video: diuji di Bitcoin, emas, dan saham, tanpa indikator; yang ditunjukkan hanya contoh menang dan kalah, bukan statistik.\n",
         "**Sudah ada di skill kita?** Belum dalam bentuk ini. Yang terdekat sudah diuji dan semuanya rugi setelah biaya: ORB (tembus range sesi lalu "
         "IKUT arah; `docs/analisis_trend_orb_long.md`), false break di swing double top/bottom dari video Astronacci (`docs/analisis_video_astronacci.md`, "
         "M5 -0,09R), dan fade Bollinger di lab (T05). Yang BARU di P01: area = candle 4 jam pertama hari New York, sinyal = close di luar lalu close masuk "
         "kembali, SL di ekstrem tembusan, TP 2R, arah berlawanan dengan tembusan.\n",
         "### Aturan (dibekukan sebelum hasil dilihat)\n",
         "1. Hari New York 00:00-24:00 (sadar DST). Area = high-low candle 4 jam pertama hari itu (00:00-04:00 NY).",
         "2. Setelah 04:00 NY, candle M5 yang CLOSE di luar area, lalu candle M5 yang CLOSE kembali di dalam area, keduanya di hari yang sama. "
         "Candle close-masuk = sinyal; entri market di open candle M5 berikutnya.",
         "3. Tembus atas lalu masuk = SELL; tembus bawah lalu masuk = BUY.",
         "4. SL = ekstrem tembusan (high tertinggi / low terendah dari candle close-luar pertama sampai candle close-masuk); TP = 2 x jarak SL; sisa ditutup "
         "di 24:00 NY.",
         "5. Satu posisi per simbol; satu area boleh memberi lebih dari satu setup. Gerbang biaya bot: spread <= batas simbol dan TP >= 5 x spread.\n"]
    sp = hist.get("spans", {})
    info = hist.get("sym_info") or {}
    v0sym = (V.get("M5", {}) or {}).get("v0_symbol") or {}
    no_trade = [s for s in hist.get("symbols", []) if not (v0sym.get(s) or {}).get("n")]
    L.append(f"### Hasil riwayat (hari NY sebelum {SINCE_DAY // 10000}-{SINCE_DAY // 100 % 100:02d}-{SINCE_DAY % 100:02d}; "
             f"{len(hist.get('symbols', [])) - len(no_trade)} dari {len(hist.get('symbols', []))} simbol menghasilkan trade)\n")
    if no_trade:
        why = []
        for s in no_trade:
            i = info.get(s) or {}
            if i.get("signals"):
                why.append(f"{s} ({i['signals']} sinyal mentah, {i.get('spread_ok', 0)} lolos gerbang spread; spread median {i.get('spread_median_pts', 0):.0f} poin vs batas bot {i.get('spread_limit_pts', 0):.0f})")
            else:
                why.append(f"{s} (tidak ada sinyal)")
        L.append("Simbol tanpa trade: " + "; ".join(why) + ". Gerbang spread bot dipakai apa adanya; konfigurasi tidak diubah.\n")
    L.append(f"* **M5** (jendela {sp.get('M5', ['?', '?'])[0]} s/d {sp.get('M5', ['?', '?'])[1]}): jalur di dalam bar M5 tidak diketahui, jadi R bersih dilaporkan sebagai rentang "
             "konservatif (SL lebih dulu) sampai optimistis (TP lebih dulu).")
    L.append(f"* **M1** (jendela {sp.get('M1', ['?', '?'])[0]} s/d {sp.get('M1', ['?', '?'])[1]}): jalur tepat per menit; ini yang paling dipercaya, tetapi sampelnya lebih kecil.\n")
    for view, title in (("M5", "M5, sampel panjang"), ("M1", "M1, jalur tepat"), ("M5win", "M5 pada jendela M1 (cek bias resolusi)")):
        vw = V.get(view)
        if not vw or not vw.get("variants"):
            continue
        rows = []
        for vid, spec in VARIANTS.items():
            s = vw["variants"].get(vid, {})
            if not s.get("n"):
                rows.append([vid, spec["desc"], 0, "-", "-", "-", "-", "-", "-", "-"])
                continue
            q = (vw.get("bh_q") or {}).get(vid)
            rows.append([vid + (" **(utama)**" if vid == PRIMARY else ""), spec["desc"], s["n"], f"{100 * s['wr']:.0f}%", fx(s["mean"]), fx(s["mean_opt"]),
                         fx(s["mean_gross"]), f"{s['cost']:.3f}", fx(s["t"], 2), (f"{q:.2f}" if q is not None else "-")])
        ct = vw.get("ctrl", {})
        if ct.get("n"):
            rows.append([CTRL, "kontrol: entri acak (waktu/arah acak, jarak SL sama, TP 2R)", ct["n"], f"{100 * ct['wr']:.0f}%", fx(ct["mean"]),
                         fx(ct["mean_opt"]), fx(ct["mean_gross"]), f"{ct['cost']:.3f}", fx(ct["t"], 2), "-"])
        L.append(f"**{title}**\n")
        L.append(md_table(rows, ["varian", "deskripsi", "n", "menang", "R bersih (konservatif)", "R bersih (optimistis)", "R bruto", "biaya R", "t", "q (BH)"]))
        L.append("")
    m1, m5 = V.get("M1", {}), V.get("M5", {})
    for view, vw, nm in (("M5", m5, "M5"), ("M1", m1, "M1")):
        s0 = (vw.get("variants") or {}).get(PRIMARY, {})
        if not s0.get("n"):
            continue
        e = vw.get("edge", {})
        L.append(f"**V0 ({nm})**: {s0['n']} trade di {s0['days']} hari; R bersih konservatif {fx(s0['mean'])}R "
                 f"(CI95 {fx(s0.get('ci_lo'))} s/d {fx(s0.get('ci_hi'))}, t {fx(s0['t'], 2)}); optimistis {fx(s0['mean_opt'])}R; bruto {fx(s0['mean_gross'])}R "
                 f"(t {fx(s0.get('t_gross'), 2)}); biaya {s0['cost']:.3f}R."
                 + (f" Selisih terhadap entri acak (berpasangan): bruto {fx(e.get('mean_gross'))}R (t {fx(e.get('t_gross'), 2)}), bersih {fx(e.get('mean'))}R "
                    f"(t {fx(e.get('t'), 2)})." if e.get("n") else ""))
    mm = (m5.get("v0_misc") or {})
    if mm:
        L.append(f"\nGambaran V0 (M5): median SL = {mm.get('sl_atr_median', float('nan')):.2f} x ATR M5 (P10-P90: {mm.get('sl_atr_p10', float('nan')):.2f}-"
                 f"{mm.get('sl_atr_p90', float('nan')):.2f}), median lama posisi {mm.get('mins_median', float('nan')):.0f} menit; harga rata-rata "
                 f"{mm.get('n_out_mean', float('nan')):.1f} candle (median {mm.get('n_out_median', float('nan')):.0f}) close di luar area sebelum masuk kembali; "
                 f"{mm.get('trades_per_symbol_day', float('nan')):.2f} trade per simbol per hari NY ({mm.get('n_symbols', 0)} simbol).")
    bkt = m5.get("v0_bucket") or {}
    bk1 = m1.get("v0_bucket") or {}
    if bkt:
        rows = []
        for nm, s in bkt.items():
            if not s.get("n"):
                continue
            s1 = bk1.get(nm) or {}
            rows.append([nm, s["n"], fx(s["mean"]), fx(s["mean_gross"]), fx(s.get("edge_gross")), fx(s.get("edge_t_gross"), 2),
                         (s1.get("n") or 0), fx(s1.get("mean")) if s1.get("n") else "-", fx(s1.get("edge_gross")) if s1.get("n") else "-"])
        L.append("\n**V0 menurut lama harga di luar area (pasca-hoc, deskriptif; TIDAK mengubah vonis).** Pertanyaannya: apakah tembusan yang cepat kembali "
                 "(false break 'asli') berbeda dari tembusan yang lama di luar? Selisih bruto = R bruto V0 dikurangi R bruto entri acak pada hari yang sama.\n")
        L.append(md_table(rows, ["candle M5 di luar area", "n (M5)", "R bersih", "R bruto", "selisih bruto vs acak", "t selisih", "n (M1)", "R bersih (M1)", "selisih bruto (M1)"]))
        L.append("")
    for view, vw, nm in (("M5", m5, "M5"), ("M1", m1, "M1")):
        if vw.get("v0_symbol"):
            rows = [[s, st["n"], fx(st["mean"]), fx(st["mean_gross"]), fx(st["t"], 2)] for s, st in sorted(vw["v0_symbol"].items(), key=lambda kv: -kv[1].get("n", 0)) if st.get("n")]
            L.append(f"\n**V0 per simbol ({nm})**\n")
            L.append(md_table(rows, ["simbol", "n", "R bersih", "R bruto", "t"]))
        if vw.get("v0_half"):
            a, b = vw["v0_half"]
            L.append(f"\nKestabilan V0 ({nm}), paruh awal vs akhir: {a.get('n', 0)} trade {fx(a.get('mean'))}R vs {b.get('n', 0)} trade {fx(b.get('mean'))}R.")
    L.append("\n### Hasil forward (harian, dari bar M1 lab)\n")
    f0 = (fw or {}).get("variants", {}).get(PRIMARY, {})
    if not f0.get("n"):
        L.append(f"Belum ada hari forward yang selesai (mulai hari New York {SINCE_DAY // 10000}-{SINCE_DAY // 100 % 100:02d}-{SINCE_DAY % 100:02d}). "
                 "Tabel terisi sendiri setiap `--daily` dijalankan; vonis forward butuh >= 20 hari dan >= 300 trade.\n")
    else:
        rows = []
        for vid in list(VARIANTS) + [CTRL]:
            s = fw["variants"].get(vid, {})
            if s.get("n"):
                rows.append([vid, s["n"], s["days"], f"{100 * s['wr']:.0f}%" if s.get("wr") is not None else "-", fx(s["mean"]), fx(s["mean_opt"]),
                             fx(s["mean_gross"]), f"{s['cost']:.3f}", fx(s.get("t"), 2)])
        L.append(md_table(rows, ["varian", "n", "hari", "menang", "R bersih", "R optimistis", "R bruto", "biaya R", "t"]))
        L.append("")
    L.append("\n### Kesimpulan untuk pertimbangan open posisi\n")
    L.append(f"**Vonis: {sentence}**\n")
    if code in ("tidak_terbukti", "gugur_riwayat", "gugur", "belum_diuji"):
        L.append("* Jangan jadikan P01 syarat atau pemicu masuk di bot. Pakai hanya sebagai informasi (lihat `--status`) dan jangan menaikkan keyakinan atau ukuran posisi karenanya.")
    elif code == "kandidat":
        L.append("* Belum cukup bukti. Tetap bukan syarat masuk; tunggu forward.")
    else:
        L.append("* Lolos uji. Integrasi ke bot tetap butuh persetujuan pengguna (kode, restart, dan pagar risiko yang sama).")
    L.append("* Cek cepat sebelum membuka posisi manual: `.venv\\Scripts\\python.exe scripts\\pola_luar.py --status` menampilkan area 4 jam hari ini dan apakah sinyal P01 sedang terbentuk.")
    L.append("* Batasan: yang diuji adalah versi mekanis aturan video. Penilaian visual (garis support/resistance terdekat untuk SL, kekuatan tren harian) tidak teruji. "
             "Varian selain V0 eksploratif; hasil bagus pada satu varian saja tanpa q (BH) rendah bukan bukti.")
    REPORT_PATH.write_text("\n".join(L) + "\n", encoding="utf-8")
    summary = dict(pattern=PATTERN_ID, title="False breakout candle 4 jam pertama hari New York", source=SOURCE_URL, registered=REGISTERED_AT,
                   since_day=SINCE_DAY, verdict=code, sentence=sentence, hash=hist.get("hash"), updated_at=run_at,
                   rule=("Area = high/low candle 4 jam pertama hari New York (00:00-04:00 NY). Candle M5 close di luar area, lalu candle M5 close kembali di dalam: "
                         "masuk berlawanan dengan tembusan (tembus atas = SELL, tembus bawah = BUY); SL di ekstrem tembusan, TP 2 x jarak SL."),
                   hist_m5=(V.get("M5", {}).get("variants", {}) or {}).get(PRIMARY), hist_m1=(V.get("M1", {}).get("variants", {}) or {}).get(PRIMARY),
                   ctrl_m5=V.get("M5", {}).get("ctrl"), edge_m5=V.get("M5", {}).get("edge"), edge_m1=V.get("M1", {}).get("edge"),
                   no_trade_symbols=no_trade, forward=f0, used_by_bot=False)
    SUMMARY_PATH.write_text(json.dumps(clean(summary), indent=1), encoding="utf-8")
    return summary


def load_history() -> dict | None:
    if HIST_PATH.exists():
        try:
            return json.loads(HIST_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return None
    return None


def daily(log=print) -> dict:
    cfg = SL.load_symbol_cfg()
    syms = list(cfg.keys())
    hist = load_history()
    h = code_hash()
    st = {}
    if STATE_PATH.exists():
        try:
            st = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            st = {}
    if hist is None or hist.get("hash") != h:
        if st.get("registered_hash") and st["registered_hash"] != h:
            log(f"PERINGATAN: kode P01 berubah ({st['registered_hash']} -> {h}); bukti forward lama dibuat dengan kode berbeda.")
        log("  menghitung riwayat P01 ...")
        hist = history(syms, cfg, log)
    fw = forward(syms, cfg, log)
    run_at = f"{pd.Timestamp.now('UTC'):%Y-%m-%d %H:%M}"
    st.update({"registered_hash": st.get("registered_hash") or h, "hash_now": h, "since_day": SINCE_DAY, "last_run": run_at})
    LAB_DIR.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(st, indent=1), encoding="utf-8")
    summ = write_report(hist, fw, run_at)
    log(f"  P01: {summ['sentence']}\n  Laporan: {REPORT_PATH}")
    return summ


# ----------------------------------------------------------------------------- status langsung (baca-saja)
def live_status(symbols: list[str], cfg: dict) -> int:
    import MetaTrader5 as mt5
    import long_data as LD

    if not SL.terminal_running():
        print("MT5 (terminal64) tidak berjalan; status tidak bisa dibaca.")
        return 1
    if not mt5.initialize():
        print("MT5 tidak bisa diinisialisasi.")
        return 1
    code, sentence = ("belum_diuji", "")
    summ = SUMMARY_PATH.exists() and json.loads(SUMMARY_PATH.read_text(encoding="utf-8")) or {}
    print(f"P01 status bukti: {summ.get('sentence', 'laporan belum dibuat (jalankan --history)')}")
    print("Hanya informasi untuk pertimbangan open posisi; bukan sinyal yang disetujui bot.\n")
    now = pd.Timestamp.now("UTC").tz_localize(None)
    try:
        for s in symbols:
            broker = LD.resolve(mt5, s)
            if broker is None:
                continue
            info = mt5.symbol_info(broker)
            r = mt5.copy_rates_from_pos(broker, mt5.TIMEFRAME_M5, 0, 900)
            if r is None or len(r) < 100:
                continue
            idx = LD.server_to_utc(r["time"])
            df = pd.DataFrame({"open": r["open"], "high": r["high"], "low": r["low"], "close": r["close"], "spread": r["spread"]}, index=idx)
            df = df[~df.index.isna()]
            df = df[df.index + pd.Timedelta(minutes=5) <= now + pd.Timedelta(seconds=5)]
            S = make_series(df, float(info.point), "ny", 5)
            if S is None:
                continue
            di = len(S["starts"]) - 1
            res = detect_day(S, di)
            if res is None:
                print(f"{s:7s} hari NY {S['day'][S['starts'][di]]}: area belum lengkap atau hari tanpa area (mis. Minggu).")
                continue
            sigs, (state, ext, first, n_out), (hi, lo, a0, a_end, e_) = res
            atr = S["atr"][-1]
            area = f"area {lo:.{info.digits}f}-{hi:.{info.digits}f} (lebar {(hi - lo) / atr:.1f} x ATR M5)" if atr > 0 else f"area {lo}-{hi}"
            last_t = pd.Timestamp(int(S["ts"][-1]), unit="s")
            ny_now = (last_t + pd.Timedelta(minutes=5)).tz_localize("UTC").tz_convert("America/New_York")
            if e_ - a_end <= 0:
                st_txt = "area baru terbentuk; belum ada candle setelah 04:00 NY"
            elif sigs and sigs[-1]["k"] == e_ - 1:
                g = sigs[-1]
                arah = "SELL" if g["side"] < 0 else "BUY"
                st_txt = (f"SINYAL {arah} baru saja terbentuk (candle close-masuk {last_t:%H:%M} UTC buka); SL di {g['ext']:.{info.digits}f}, "
                          f"jarak {abs(g['ext'] - S['c'][-1]) / atr:.2f} x ATR; TP = 2 x jarak SL")
            elif state != 0:
                arah = "SELL" if state > 0 else "BUY"
                st_txt = (f"DI LUAR area ({'atas' if state > 0 else 'bawah'}), {n_out} candle close di luar, ekstrem {ext:.{info.digits}f}; "
                          f"bila candle M5 berikutnya close di dalam area -> {arah} dengan SL di ekstrem")
            else:
                n_prev = len(sigs)
                st_txt = "MENUNGGU: harga di dalam area" + (f" ({n_prev} setup sudah lewat hari ini)" if n_prev else "")
            sp_now = (mt5.symbol_info_tick(broker).ask - mt5.symbol_info_tick(broker).bid) / float(info.point)
            ok_sp = "lolos" if sp_now <= cfg.get(s, 30.0) else "TIDAK lolos"
            print(f"{s:7s} NY {ny_now:%H:%M}  {area}\n         {st_txt}\n         spread {sp_now:.0f} poin (batas {cfg.get(s, 30.0):.0f}: {ok_sp}); gerbang TP >= 5 x spread dicek saat jarak SL diketahui\n")
    finally:
        mt5.shutdown()
    return 0


# ----------------------------------------------------------------------------- uji mandiri
def _mk_day(start_utc: str, bars: list[tuple[float, float, float, float]], fill_to: int = 288, fill_price: float = 95.0, point: float = 0.01,
            spread: float = 2.0) -> pd.DataFrame:
    """Satu hari NY sintetis (bar M5): bars = (o,h,l,c) mulai dari awal hari; sisanya datar di fill_price."""
    idx = pd.date_range(start_utc, periods=fill_to, freq="5min")
    rows = list(bars) + [(fill_price, fill_price, fill_price, fill_price)] * (fill_to - len(bars))
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)
    df["spread"] = spread
    return df


def _area_bars() -> list[tuple[float, float, float, float]]:
    """48 bar M5 area (00:00-04:00 NY): high 100, low 90."""
    b = [(95.0, 95.5, 94.5, 95.0)] * 48
    b[3] = (95.0, 100.0, 94.5, 96.0)
    b[10] = (95.0, 95.5, 90.0, 94.0)
    return b


def selftest() -> int:
    ok = True

    def check(name: str, cond: bool, info: str = "") -> None:
        nonlocal ok
        ok &= bool(cond)
        print(f"  [{'OK' if cond else 'GAGAL'}] {name} {info}")

    print("1) Deteksi pola pada hari sintetis (musim dingin: 00:00 NY = 05:00 UTC)")
    flat = (95.0, 95.0, 95.0, 95.0)

    def day_with(after: list[tuple[float, float, float, float]], start: str = "2026-01-13 05:00") -> dict:
        S = make_series(_mk_day(start, _area_bars() + after), 0.01, "ny", 5)
        return S

    # (1) tembus atas lalu masuk: dua candle (close 101, 103) lalu close 99 -> SELL; SL = high tertinggi (104); first = 102
    S = day_with([(95.0, 102.0, 95.0, 101.0), (101.0, 104.0, 100.5, 103.0), (103.0, 103.5, 98.0, 99.0)])
    g = detect_all(S)
    check("tembus atas (2 candle luar) lalu close masuk = satu sinyal SELL", len(g) == 1 and g[0]["side"] == -1, f"{[(x['side'], x['ext'], x['first'], x['n_out']) for x in g]}")
    check("SL = high tertinggi tembusan (104); candle pertama = 102; 2 candle di luar", len(g) == 1 and g[0]["ext"] == 104.0 and g[0]["first"] == 102.0 and g[0]["n_out"] == 2)
    # (2) hanya ekor di luar, close di dalam: tanpa sinyal
    S = day_with([(95.0, 101.5, 95.0, 99.0), (99.0, 99.5, 94.0, 96.0)])
    check("ekor di luar tetapi close di dalam: tanpa sinyal", len(detect_all(S)) == 0)
    # (3) tembus bawah lalu masuk = BUY, SL = low terendah dari candle close-luar pertama sampai candle close-masuk (87)
    S = day_with([(95.0, 95.0, 87.0, 89.0), (89.0, 92.0, 88.0, 91.0)])
    g = detect_all(S)
    check("tembus bawah lalu close masuk = BUY, SL di low terendah (87)", len(g) == 1 and g[0]["side"] == 1 and g[0]["ext"] == 87.0, f"{[(x['side'], x['ext']) for x in g]}")
    # (4) lompat melintasi area (atas lalu close di bawah low): tanpa sinyal pada lompatan itu; sinyal BUY hanya setelah close masuk dari bawah
    S = day_with([(95.0, 102.0, 95.0, 101.0), (101.0, 101.0, 84.0, 85.0), (85.0, 94.0, 84.5, 93.0)])
    g = detect_all(S)
    check("lompat dari atas ke bawah area tidak jadi sinyal; masuk dari bawah = BUY", len(g) == 1 and g[0]["side"] == 1 and g[0]["ext"] == 84.0, f"{[(x['side'], x['ext']) for x in g]}")
    # (5) tembus tanpa kembali sampai akhir hari, hari berikutnya mulai bersih
    d1 = _mk_day("2026-01-13 05:00", _area_bars() + [(95.0, 102.0, 95.0, 101.0)] + [(101.0, 101.5, 100.5, 101.0)] * 230, fill_price=101.0)
    d2 = _mk_day("2026-01-14 05:00", _area_bars() + [(95.0, 96.0, 94.0, 95.5)])
    S = make_series(pd.concat([d1, d2]), 0.01, "ny", 5)
    check("tidak ada sinyal bila tidak kembali sebelum akhir hari; keadaan di-reset hari berikutnya", len(detect_all(S)) == 0)
    # (6) dua setup dalam satu hari
    S = day_with([(95.0, 102.0, 95.0, 101.0), (101.0, 101.0, 97.0, 99.0), (99.0, 99.0, 88.0, 89.0), (89.0, 94.0, 88.5, 93.0)])
    g = detect_all(S)
    check("satu area memberi dua setup berurutan (SELL lalu BUY)", [x["side"] for x in g] == [-1, 1], f"{[x['side'] for x in g]}")
    # (7) area musim panas: 00:00 NY = 04:00 UTC
    Ssum = make_series(_mk_day("2026-07-14 04:00", _area_bars() + [(95.0, 102.0, 95.0, 101.0), (101.0, 101.0, 97.0, 99.0)]), 0.01, "ny", 5)
    check("area sadar DST: musim panas mulai 04:00 UTC", len(detect_all(Ssum)) == 1 and int(Ssum["mod"][0]) == 0)

    print("2) Kausalitas: menambah data masa depan tidak mengubah sinyal dan trade sebelumnya")
    rng = np.random.default_rng(5)
    df = SL._synth_m1(21, n=40000)
    m5 = m1_to_m5(df)
    cut = m5.index[len(m5) * 2 // 3]
    cut_day = pd.Timestamp(cut).normalize() + pd.Timedelta(hours=12)       # potong di tengah hari UTC
    sa, sb = make_series(m5[m5.index < cut_day], 0.00001, "ny", 5), make_series(m5, 0.00001, "ny", 5)
    ga, gb = detect_all(sa), detect_all(sb)
    last_complete = {int(sa["day"][sa["starts"][i]]) for i in range(len(sa["starts"]) - 1)}
    sig_a = [(x["day"], x["k"], x["side"], x["ext"]) for x in ga if x["day"] in last_complete]
    sig_b = [(x["day"], x["k"], x["side"], x["ext"]) for x in gb if x["day"] in last_complete]
    check("sinyal pada hari yang sudah lengkap identik dengan atau tanpa data sesudahnya", sig_a == sig_b and len(sig_a) > 5, f"(n={len(sig_a)})")

    print("3) Konvensi simulator: parity dengan scalp_lab.sim_one pada keluar SL/TP")
    n = 4000
    z = np.random.default_rng(9)
    cl = 100 + np.cumsum(z.normal(0, 0.05, n))
    op = np.r_[cl[0], cl[:-1]]
    hi_ = np.maximum(op, cl) + np.abs(z.normal(0, 0.03, n))
    lo_ = np.minimum(op, cl) - np.abs(z.normal(0, 0.03, n))
    spr_ = np.full(n, 0.02)
    atr_ = 0.4
    L = {"o": op.tolist(), "h": hi_.tolist(), "l": lo_.tolist(), "c": cl.tolist(), "spr": spr_.tolist(), "atr": [atr_] * n}
    Sx = {"o": L["o"], "h": L["h"], "l": L["l"], "c": L["c"], "spr": L["spr"]}
    ex = dict(tp=2.0 * 1.0, sl=1.0, lock=None, buf=0.0, t_stop=10 ** 6, t_hard=10 ** 6, prog=0.0)
    same = tot = 0
    worst = 0.0
    for i in z.integers(10, n - 3000, size=300).tolist():
        for buy in (True, False):
            a = SL.sim_one(L, i, buy, ex, n)
            if a is None:
                continue
            j = i + 1
            entry = L["o"][j] + (L["spr"][j] if buy else 0.0)
            sl_px = entry - atr_ if buy else entry + atr_
            b = sim_struct(Sx, j, buy, sl_px, 2.0, n)
            tot += 1
            if b is not None and abs(a[0] - b[0]) < 1e-9 and a[1] == b[1] and a[2] == b[2] and abs(a[6] - b[6]) < 1e-9 and abs(a[3] - b[3]) < 1e-9:
                same += 1
            elif b is not None:
                worst = max(worst, abs(a[0] - b[0]))
    check("hasil identik dengan scalp_lab.sim_one (R, alasan, bar keluar, biaya, batas optimistis)", tot > 100 and same == tot, f"({same}/{tot}; selisih terbesar {worst:.2e})")
    # konvensi tangan
    Lh = {"o": [100.0] * 6, "h": [100.0, 100.0, 100.6, 100.0, 100.0, 100.0], "l": [100.0, 99.9, 99.9, 100.0, 100.0, 100.0], "c": [100.0] * 6, "spr": [0.1] * 6}
    r = sim_struct(Lh, 1, True, 99.0, 2.0, 6)          # entri 100.1; SL 99.0 (d 1.1); TP 102.3 tidak tercapai; eod di close 100.0 -> R = -0.1/1.1
    check("BUY: entri di ask, penutupan akhir hari di bid", r is not None and r[1] == "eod" and abs(r[0] - (-0.1 / 1.1)) < 1e-9, f"{r}")
    r = sim_struct(Lh, 1, False, 101.0, 2.0, 6)        # SELL: entri bid 100.0; ask bar2 = 100.7 (< SL 101), eod keluar di ask 100.1 -> R = -0.1
    check("SELL: spread dibayar saat keluar", r is not None and r[1] == "eod" and abs(r[0] - (-0.1 / 1.0)) < 1e-9, f"{r}")
    Lb = {"o": [100.0] * 4, "h": [100.0, 101.0, 100.0, 100.0], "l": [100.0, 97.0, 100.0, 100.0], "c": [100.0] * 4, "spr": [0.0] * 4}
    r = sim_struct(Lb, 1, True, 99.0, 2.0, 4)          # bar 1 menyentuh SL (97<99) dan TP (101 >= 102? tidak) -> pakai TP 1R untuk ambigu
    r2 = sim_struct(dict(Lb, h=[100.0, 102.5, 100.0, 100.0]), 1, True, 99.0, 2.0, 4)
    check("SL didahulukan bila SL dan TP tersentuh di bar yang sama; batas optimistis = TP", r is not None and r[1] == "sl" and r2 is not None and r2[1] == "sl"
          and abs(r2[0] + 1.0) < 1e-9 and abs(r2[6] - 2.0) < 1e-9, f"{r2}")
    r3 = sim_struct(dict(Lh, spr=[0.1] * 6), 1, True, 99.0, 2.0, 6, scale=0.0)
    check("spread nol (R bruto): entri tanpa spread dan biaya nol", r3 is not None and abs(r3[3]) < 1e-12 and abs(r3[4] - 100.0) < 1e-12, f"{r3}")

    print("4) Statistik: jalan acak tidak boleh 'menemukan' keunggulan; pembalikan yang ditanam harus terdeteksi")
    def run_synth(seed: int, ou: float, n_: int = 260000):
        dfx = SL._synth_m1(seed, n=n_, ou=ou)
        m1x = dfx.copy()
        m1x["spread"] = 6.0
        res = symbol_trades("SYN", 0.00001, None, m1x, 1e9, ("M1",))
        trd, ct = res["M1"]
        t_, c_ = to_frames(trd, ct)
        return t_[t_["variant"] == PRIMARY], c_, t_

    v0, ct, allv = run_synth(31, 0.0)
    s0 = stats_trades(v0)
    ed = edge_vs_control(v0, ct)
    check("jalan acak: V0 banyak trade", s0.get("n", 0) >= 200, f"(n={s0.get('n')})")
    check("jalan acak: R bruto V0 tidak berbeda nyata dari nol (|t| < 3.5)", abs(s0.get("t_gross", 9)) < 3.5, f"(bruto {s0.get('mean_gross'):+.3f}, t {s0.get('t_gross'):+.2f})")
    check("jalan acak: V0 sama dengan entri acak (|t| selisih bruto < 3.5)", abs(ed.get("t_gross", 9)) < 3.5, f"(selisih bruto {ed.get('mean_gross'):+.3f}, t {ed.get('t_gross'):+.2f})")
    check("jalan acak: hasil bersih ~ bruto - biaya (selisih < 0.05R)", abs((s0["mean_gross"] - s0["cost"]) - s0["mean"]) < 0.05, f"(bersih {s0['mean']:+.3f}, bruto-biaya {s0['mean_gross'] - s0['cost']:+.3f})")
    v0b, ctb, _ = run_synth(32, 0.04)
    sb_ = stats_trades(v0b)
    edb = edge_vs_control(v0b, ctb)
    check("pembalikan ke rata-rata (OU) ditanam: V0 terdeteksi (bruto t > 3 dan selisih terhadap acak t > 3)", sb_.get("t_gross", 0) > 3 and edb.get("t_gross", 0) > 3,
          f"(bruto {sb_.get('mean_gross'):+.3f} t {sb_.get('t_gross'):+.1f}; selisih t {edb.get('t_gross'):+.1f}; n={sb_.get('n')})")

    print("5) Forward: ledger idempoten dan hanya hari >= SINCE_DAY (salinan sementara)")
    keep = {k: globals()[k] for k in ("LAB_DIR", "LEDGER_FW", "SINCE_DAY", "STATE_PATH", "HIST_PATH", "SUMMARY_PATH", "REPORT_PATH")}
    keep_sl = (SL.load_bars, SL.load_symbol_cfg)
    try:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            globals().update(LAB_DIR=td, LEDGER_FW=td / "led.csv", STATE_PATH=td / "st.json", HIST_PATH=td / "h.json", SUMMARY_PATH=td / "s.json",
                             REPORT_PATH=td / "r.md", SINCE_DAY=20261001)
            dfm = SL._synth_m1(41, n=60000, start="2026-09-07 00:00")
            dfm["spread"] = 6.0
            SL.load_bars = lambda s: (dfm, 0.00001)
            SL.load_symbol_cfg = lambda: {"SYN": 1e9}
            f1 = forward(["SYN"], {"SYN": 1e9}, log=lambda *_: None)
            a = pd.read_csv(td / "led.csv")
            f2 = forward(["SYN"], {"SYN": 1e9}, log=lambda *_: None)
            b = pd.read_csv(td / "led.csv")
            check("ledger forward terisi dan hanya memuat hari >= SINCE_DAY", len(a) > 0 and int(a["day"].min()) >= 20261001, f"({len(a)} baris)")
            check("dijalankan dua kali: ledger identik (idempoten)", a.equals(b))
            fake_h = {"hash": code_hash(), "symbols": ["SYN"], "spans": {}, "views": {"M5": {"variants": {PRIMARY: dict(n=500, days=300, wr=0.3, mean=-0.05, se=0.03, t=-1.7, mean_opt=-0.02,
                      mean_gross=0.0, cost=0.05)}}, "M1": {"variants": {}}}}
            summ = write_report(fake_h, f2, "selftest")
            check("laporan dan ringkasan JSON terbentuk", (td / "r.md").exists() and (td / "s.json").exists() and summ["verdict"] in ("tidak_terbukti", "gugur_riwayat"),
                  f"({summ['verdict']})")
    finally:
        globals().update(keep)
        SL.load_bars, SL.load_symbol_cfg = keep_sl
    print("HASIL:", "LULUS" if ok else "GAGAL")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--update-m5", action="store_true")
    ap.add_argument("--history", action="store_true")
    ap.add_argument("--daily", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--symbols", default="")
    a = ap.parse_args()
    SL.lower_priority()
    cfg = SL.load_symbol_cfg()
    syms = [x for x in a.symbols.split(",") if x] or list(cfg.keys())
    if a.selftest:
        return selftest()
    if a.status:
        return live_status(syms, cfg)
    if a.update_m5:
        update_m5(syms)
    if a.history:
        hist = history(syms, cfg)
        fw = forward(syms, cfg)
        run_at = f"{pd.Timestamp.now('UTC'):%Y-%m-%d %H:%M}"
        st = {"registered_hash": code_hash(), "hash_now": code_hash(), "since_day": SINCE_DAY, "last_run": run_at}
        if STATE_PATH.exists():
            try:
                old = json.loads(STATE_PATH.read_text(encoding="utf-8"))
                st["registered_hash"] = old.get("registered_hash") or st["registered_hash"]
            except Exception:  # noqa: BLE001
                pass
        STATE_PATH.write_text(json.dumps(st, indent=1), encoding="utf-8")
        summ = write_report(hist, fw, run_at)
        print(summ["sentence"], "\nLaporan:", REPORT_PATH)
    if a.daily:
        daily()
    if not (a.update_m5 or a.history or a.daily):
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
