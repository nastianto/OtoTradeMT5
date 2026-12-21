r"""Uji jujur strategi trend_h1 dan ORB (riset terisolasi: backend/app/trend_h1.py, backend/app/orb.py)
di data panjang, dengan aturan yang sama persis seperti hipotesis terpreregistrasi.

Kenapa diulang: uji lama (docs/TREND_H1_TEST.md, docs/ORB_TEST.md) memasangkan bar M5 8 bulan dengan
M1 yang hanya ~35 hari. Sinyal sebelum jendela M1 jatuh ke entry_idx=0 (harga entry salah) lalu
diblokir sebagai "overlap", dan opening range M1 banyak yang "tidak lengkap". Hasil efektifnya hanya
~35 hari data. Di sini seluruh logika dijalankan pada resolusi yang datanya tersedia penuh.

Yang dilakukan:
  * Port sinyal & hasil ke resolusi bar generik (sinyal M5 atau M15, eksekusi M1/M5/M15). Port
    divalidasi terhadap modul asli di jendela M1 (setup dan hasil harus identik).
  * Waktu server -> UTC sadar DST (scripts/long_data.py), 13 simbol.
  * Biaya = spread bar sinyal DENGAN lantai spread tipikal simbol (data lama sering mencatat spread
    terlalu kecil); hasil biaya 2x juga dilaporkan.
  * Statistik: t per trade DAN t klaster-per-hari (simbol berkorelasi), separuh pertama/kedua.

    .venv\Scripts\python.exe scripts\trend_orb_long_backtest.py --data long13.pkl --runs validate,m5,m15
"""
from __future__ import annotations

import argparse
import math
import pickle
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from app import orb as O  # noqa: E402
from app import trend_h1 as T  # noqa: E402
from app.indicators import adx as adx_fn  # noqa: E402
from app.utils import pip_size  # noqa: E402
from app.walkforward import add_causal_indicators  # noqa: E402

SESSION_UTC = (7, 20)  # jam untuk spread tipikal


# --------------------------------------------------------------------------- data
def load_data(path: str) -> dict:
    return pickle.load(open(path, "rb"))


def typical_spreads(data: dict) -> dict[str, float]:
    out = {}
    for s, e in data.items():
        m1 = e.get("M1")
        if m1 is None or not len(m1):
            continue
        hrs = m1.index.hour
        sel = m1["spread"][(hrs >= SESSION_UTC[0]) & (hrs < SESSION_UTC[1])]
        out[s] = float(sel.median()) if len(sel) else float(m1["spread"].median())
    return out


def arrays(df: pd.DataFrame, with_adx: bool = False) -> dict:
    d = add_causal_indicators(df.sort_index())
    if with_adx:
        d["adx"] = adx_fn(d, 14)
    out = {"times": d.index.to_numpy().astype("datetime64[s]").astype("int64")}
    for c in ("open", "high", "low", "close", "ema20", "ema50", "atr", "spread", "adx"):
        if c in d.columns:
            out[c] = d[c].to_numpy(float)
    return out


def add_gap_index(a: dict) -> dict:
    """cg[i] = jumlah celah data > 3 jam (akhir pekan/libur) sampai bar i; dipakai menandai trade yang melintasinya."""
    t = a["times"]
    gap = np.zeros(len(t), dtype=np.int64)
    if len(t) > 1:
        gap[1:] = (np.diff(t) > 10800).astype(np.int64)
    a["cg"] = np.cumsum(gap)
    return a


def first_true(mask: np.ndarray) -> int:
    if not len(mask):
        return -1
    i = int(mask.argmax())
    return i if bool(mask[i]) else -1


# ---------------------------------------------------------------------- trend_h1
_BIAS_CACHE: dict[tuple, np.ndarray] = {}


def h1_bias_array(h1a: dict) -> np.ndarray:
    key = (len(h1a["times"]), int(h1a["times"][0]), int(h1a["times"][-1]), float(h1a["close"][-1]))
    hit = _BIAS_CACHE.get(key)
    if hit is not None:
        return hit
    n = len(h1a["times"])
    out = np.full(n, None, dtype=object)
    for i in range(19, n):
        out[i] = T.h1_bias(float(h1a["close"][i]), float(h1a["ema20"][i]), float(h1a["ema50"][i]),
                           float(h1a["adx"][i]), h1a["high"][i - 19:i + 1], h1a["low"][i - 19:i + 1])
    _BIAS_CACHE[key] = out
    return out


def entry_ok(ft: np.ndarray, ei: int, c_ep: int, fine_sec: int, guard: bool) -> bool:
    """Bar entry harus ada, dan (guard) bukan bar basi setelah celah data (akhir pekan) atau sebelum data halus."""
    if ei >= len(ft):
        return False
    if guard and (c_ep < int(ft[0]) or int(ft[ei]) - c_ep > 3 * fine_sec):
        return False
    return True


def trend_setups(sym: str, point: float, h1a: dict, bias_h1: np.ndarray, sa: dict, fa: dict,
                 sig_sec: int, fine_sec: int, rej: Counter, guard: bool = True) -> list[dict]:
    """Port setia evaluate_trend_setups (hipotesis beku) ke bar sinyal/eksekusi generik.

    guard=False mereproduksi modul apa adanya (untuk validasi); guard=True menolak entry di bar
    basi (akhir pekan) atau di luar jendela data halus."""
    pip = pip_size(sym)
    h1_done = h1a["times"] + 3600
    t = sa["times"]
    n = len(t)
    close_ep = t + sig_sec
    h1_idx_all = np.searchsorted(h1_done, close_ep, side="right") - 1
    ft = fa["times"]
    hold_bars = int(T.MAX_HOLDING_MINUTES * 60 / fine_sec)
    so, sh, sl_, sc = sa["open"], sa["high"], sa["low"], sa["close"]
    sp = sa["spread"]
    prev_bias = None
    touched = False
    blocked = -1
    setups: list[dict] = []
    for j in range(n):
        h1i = int(h1_idx_all[j])
        if h1i < 60 or j < 20:
            continue
        bias = bias_h1[h1i]
        if bias != prev_bias:
            touched = False
            prev_bias = bias
        c_ep = int(close_ep[j])
        mod = (c_ep % 86400) // 60
        in_sess = 420 <= mod < 1260  # london/london_newyork/newyork = 07:00-21:00 UTC (waktu penutupan bar)
        ema20, ema50, atr_h1 = float(h1a["ema20"][h1i]), float(h1a["ema50"][h1i]), float(h1a["atr"][h1i])
        if not (atr_h1 > 0) or not math.isfinite(atr_h1):
            continue
        o_, hh, ll, cc = float(so[j]), float(sh[j]), float(sl_[j]), float(sc[j])
        confirmed = False
        if touched and bias is not None and in_sess:
            if bias == "BUY" and cc > o_ and cc > float(sh[j - 1]):
                confirmed = True
            elif bias == "SELL" and cc < o_ and cc < float(sl_[j - 1]):
                confirmed = True
        if confirmed:
            direction = bias
            ei = int(np.searchsorted(ft, c_ep, side="left"))
            if not entry_ok(ft, ei, c_ep, fine_sec, guard):
                rej["entry_bar_invalid"] += 1
                touched = False
                continue
            if ei < blocked:
                rej["overlap"] += 1
                touched = False
                continue
            entry = float(fa["open"][ei])
            if abs(entry - ema20) > 1.5 * atr_h1:
                rej["anti_chase"] += 1
                touched = False
                continue
            if direction == "BUY":
                swing_dist = entry - float(np.min(sl_[j - 19:j + 1]))
            else:
                swing_dist = float(np.max(sh[j - 19:j + 1])) - entry
            if swing_dist > 1.5 * atr_h1:
                rej["stop_too_far"] += 1
                touched = False
                continue
            sl_dist = max(float(swing_dist), 0.8 * atr_h1)
            if sl_dist <= 0 or pip <= 0:
                rej["geometry"] += 1
                touched = False
                continue
            setups.append({"symbol": sym, "dir": direction, "entry_idx": ei, "entry_time": int(ft[ei]),
                           "entry_price": entry, "sl_dist": sl_dist, "spread_pts": float(sp[j]),
                           "atr_h1": atr_h1, "point": point})
            blocked = ei + hold_bars + 1
            touched = False
            continue
        if bias is None or not in_sess:
            continue
        if bias == "BUY" and ll <= ema20 and ll >= ema50 - 0.25 * atr_h1:
            touched = True
        elif bias == "SELL" and hh >= ema20 and hh <= ema50 + 0.25 * atr_h1:
            touched = True
    return setups


def trend_outcomes(st: dict, fa: dict, fine_sec: int, typ_pts: float) -> list[tuple]:
    """Sel grid (RR x time stop + trailing) per setup. Tuple: (cell, gross_r, cost_floor_r, cost_mod_r)."""
    full = int(T.MAX_HOLDING_MINUTES * 60 / fine_sec)
    ei, entry, sl_dist = st["entry_idx"], st["entry_price"], st["sl_dist"]
    sign = 1.0 if st["dir"] == "BUY" else -1.0
    end = min(len(fa["times"]), ei + full)
    avail = end - ei
    if avail <= 0 or sl_dist <= 0:
        return []
    hi, lo, cl = fa["high"][ei:end], fa["low"][ei:end], fa["close"][ei:end]
    if sign > 0:
        fav, adv = (hi - entry) / sl_dist, (entry - lo) / sl_dist
    else:
        fav, adv = (entry - lo) / sl_dist, (hi - entry) / sl_dist
    close_r = sign * (cl - entry) / sl_dist
    cost_m = st["spread_pts"] * st["point"] / sl_dist
    cost_f = max(st["spread_pts"], typ_pts) * st["point"] / sl_dist
    out = []
    for rr in T.RR_TARGETS:
        for hours in T.TIME_STOPS_HOURS:
            H = int(hours * 3600 / fine_sec)  # jumlah bar halus dalam `hours` jam
            if avail < H:
                continue
            s = first_true(adv[:H] >= 1.0)
            p = first_true(fav[:H] >= float(rr))
            if s >= 0 and (p < 0 or s <= p):
                g = -1.0
            elif p >= 0:
                g = float(rr)
            else:
                g = float(close_r[H - 1])
            out.append((f"RR{float(rr):g}_TS{hours}h", g, cost_f, cost_m,
                        int(fa["cg"][ei + H - 1] - fa["cg"][ei]) > 0))
    if avail >= full:
        trail = (2.0 * st["atr_h1"] / sl_dist) if sl_dist > 0 else 0.0
        sl_r = -1.0
        g = float(close_r[full - 1])
        for k in range(full):
            if adv[k] >= -sl_r:
                g = float(sl_r)
                break
            prog = float(close_r[k])
            if prog >= 1.0 and trail > 0:
                cand = prog - trail
                if cand > sl_r:
                    sl_r = float(cand)
        out.append((T.TRAILING_CELL, g, cost_f, cost_m, int(fa["cg"][ei + full - 1] - fa["cg"][ei]) > 0))
    return out


# --------------------------------------------------------------------------- ORB
_ZONES = {"london": ZoneInfo("Europe/London"), "new_york": ZoneInfo("America/New_York")}
_LOCAL_HOURS = {"london": (8, 17), "new_york": (8, 16)}  # jam lokal pasar (selaras lebar sesi beku 9 jam / 8 jam)
_bounds_cache: dict[tuple[int, str, str], tuple[int, int]] = {}


def session_bounds(day_epoch: int, session: str, anchor: str) -> tuple[int, int]:
    """Batas sesi (epoch UTC). anchor='utc': jendela UTC beku modul. anchor='market': jam lokal
    London 08:00-17:00 / New York 08:00-16:00 mengikuti DST (jendela beku pas bergeser 1 jam separuh tahun)."""
    key = (day_epoch, session, anchor)
    hit = _bounds_cache.get(key)
    if hit is not None:
        return hit
    if anchor == "utc":
        sdef = O.SESSION_DEFS[session]
        sh_, sm_ = map(int, sdef["start"].split(":"))
        eh_, em_ = map(int, sdef["end"].split(":"))
        out = (day_epoch + sh_ * 3600 + sm_ * 60, day_epoch + eh_ * 3600 + em_ * 60)
    else:
        d = datetime.fromtimestamp(day_epoch, tz=timezone.utc).date()
        z = _ZONES[session]
        a, b = _LOCAL_HOURS[session]
        out = (int(datetime(d.year, d.month, d.day, a, 0, tzinfo=z).timestamp()),
               int(datetime(d.year, d.month, d.day, b, 0, tzinfo=z).timestamp()))
    _bounds_cache[key] = out
    return out


def orb_setups(sym: str, point: float, h1a: dict, sa: dict, fa: dict, sig_sec: int, fine_sec: int,
               rej: Counter, stats: Counter, guard: bool = True, ra: dict | None = None,
               or_sec: int | None = None, anchor: str = "utc") -> list[dict]:
    """Port setia find_orb_setups.

    Breakout = close bar sinyal (sa); entry = open bar halus berikutnya (fa). Opening range dari `ra`
    (bar berukuran or_sec); default = bar sinyal. Validasi memakai ra=M1 persis seperti modul asli."""
    pip = pip_size(sym)
    t = sa["times"]
    ft = fa["times"]
    ra = sa if ra is None else ra
    or_sec = sig_sec if or_sec is None else or_sec
    rt = ra["times"]
    h1_done = h1a["times"] + 3600
    days = np.unique(t // 86400)
    setups: list[dict] = []
    for d in days:
        for session in O.SESSION_DEFS:
            s0, s1 = session_bounds(int(d) * 86400, session, anchor)
            h1i = int(np.searchsorted(h1_done, s0, side="right") - 1)
            if h1i < 20:
                stats["warmup"] += 1
                continue
            atr_h1 = float(h1a["atr"][h1i])
            if not (atr_h1 > 0):
                continue
            stats["session_days"] += 1
            for width in O.WIDTHS_MIN:
                i0 = int(np.searchsorted(rt, s0, side="left"))
                i1 = int(np.searchsorted(rt, s0 + width * 60, side="left"))
                if i0 >= len(rt) or i1 - i0 < 1 or int(rt[i0]) != s0 or int(rt[i1 - 1]) != s0 + width * 60 - or_sec:
                    stats["incomplete_range"] += 1
                    rej["incomplete_opening_range"] += 1
                    continue
                or_high = float(np.max(ra["high"][i0:i1]))
                or_low = float(np.min(ra["low"][i0:i1]))
                if (or_high - or_low) > 1.5 * atr_h1 or (or_high - or_low) < 0.2 * atr_h1:
                    rej["range_width_filter"] += 1
                    continue
                or_end = s0 + width * 60
                j0 = int(np.searchsorted(t, or_end, side="left"))
                j1 = int(np.searchsorted(t, s1, side="left"))
                found = None
                for j in range(j0, j1):
                    a = float(sa["atr"][j])
                    if not (a > 0) or not math.isfinite(a):
                        continue
                    buf = 0.2 * a
                    close = float(sa["close"][j])
                    if close > or_high + buf:
                        direction = "BUY"
                    elif close < or_low - buf:
                        direction = "SELL"
                    else:
                        continue
                    c_ep = int(t[j]) + sig_sec
                    ei = int(np.searchsorted(ft, c_ep, side="left"))
                    if not entry_ok(ft, ei, c_ep, fine_sec, guard):
                        # bar entry basi (jeda harian 17:00-18:00 NY / akhir pekan): kandidat ini tak bisa dieksekusi
                        rej["entry_bar_invalid"] += 1
                        continue
                    entry = float(fa["open"][ei])
                    stop = (or_low - buf) if direction == "BUY" else (or_high + buf)
                    sl_dist = abs(entry - stop)
                    if sl_dist < 0.5 * a or sl_dist > 2.0 * a or sl_dist <= 0 or pip <= 0:
                        continue
                    found = ("ok", {"symbol": sym, "dir": direction, "session": session, "width": int(width),
                                    "entry_idx": ei, "entry_time": int(ft[ei]), "entry": entry, "stop": stop,
                                    "sl_dist": sl_dist, "spread_pts": float(sa["spread"][j]), "point": point,
                                    "sess_end": s1})
                    break
                if found is None:
                    rej["no_breakout_passing_stop"] += 1
                elif found[0] != "ok":
                    rej[found[0]] += 1
                else:
                    setups.append(found[1])
    return setups


def orb_outcomes(st: dict, fa: dict, fine_sec: int, typ_pts: float) -> list[tuple]:
    ft = fa["times"]
    ei, entry, sl_dist, stop = st["entry_idx"], st["entry"], st["sl_dist"], st["stop"]
    sign = 1.0 if st["dir"] == "BUY" else -1.0
    cost_m = st["spread_pts"] * st["point"] / sl_dist
    cost_f = max(st["spread_pts"], typ_pts) * st["point"] / sl_dist
    out = []
    for rr in O.RR_TARGETS:
        for ts in O.TIME_STOPS:
            deadline = st["entry_time"] + 4 * 3600 if ts == "4h" else st["sess_end"]
            j_end = int(np.searchsorted(ft, deadline, side="left"))
            if j_end <= ei:
                continue
            if j_end == len(ft) and int(ft[-1]) + fine_sec < deadline:
                continue  # data berakhir sebelum batas waktu: sel tidak dievaluasi penuh
            op, hi, lo, cl = fa["open"][ei:j_end], fa["high"][ei:j_end], fa["low"][ei:j_end], fa["close"][ei:j_end]
            tp_price = entry + sign * float(rr) * sl_dist
            if sign > 0:
                s = first_true(lo <= stop)
                p = first_true(hi >= tp_price)
            else:
                s = first_true(hi >= stop)
                p = first_true(lo <= tp_price)
            if s >= 0 and (p < 0 or s <= p):
                fill = min(float(op[s]), stop) if sign > 0 else max(float(op[s]), stop)
                g = sign * (fill - entry) / sl_dist
            elif p >= 0:
                fill = max(tp_price, float(op[p])) if sign > 0 else min(tp_price, float(op[p]))
                g = sign * (fill - entry) / sl_dist
            else:
                g = sign * (float(cl[-1]) - entry) / sl_dist
            cell = f"ORB{st['width']}_RR{float(rr):g}_{'SESS' if ts == 'session_end' else 'TS4h'}"
            out.append((cell, float(g), cost_f, cost_m, int(fa["cg"][j_end - 1] - fa["cg"][ei]) > 0))
    return out


# ----------------------------------------------------------------------- statistik
def cluster_t(r: np.ndarray, day: np.ndarray) -> float:
    n = len(r)
    if n < 3:
        return 0.0
    e = r - r.mean()
    s = pd.Series(e).groupby(day).sum().to_numpy()
    se = math.sqrt(float((s ** 2).sum())) / n
    return float(r.mean() / se) if se > 0 else 0.0


def cell_table(df: pd.DataFrame, order: list[str], title: str) -> str:
    """brutto = sebelum biaya; netto = setelah biaya (lantai spread tipikal); net-bar = setelah spread bar
    sinyal apa adanya (cara modul beku); 2xbiaya = biaya lantai dilipatgandakan. t dihitung pada netto."""
    lines = [f"\n--- {title} ---",
             f"{'sel':17s} {'n':>6s} {'WR%':>5s} {'brutto':>7s} {'netto':>7s} {'net-bar':>7s} {'2xbiaya':>7s} "
             f"{'t':>6s} {'t-hari':>6s} {'sep1':>7s} {'sep2':>7s} {'totalR':>8s}"]
    for cell in order:
        g = df[df["cell"] == cell]
        if not len(g):
            continue
        r = (g["gross"] - g["cost_f"]).to_numpy()
        day = (g["t"] // 86400).to_numpy()
        m = float(r.mean())
        sd = r.std(ddof=1) if len(r) > 2 else 0.0
        t_tr = m / (sd / math.sqrt(len(r))) if sd > 0 else 0.0
        half = g["t"].median()
        first = (g["t"] <= half).to_numpy()
        h1m = float(r[first].mean()) if first.any() else float("nan")
        h2m = float(r[~first].mean()) if (~first).any() else float("nan")
        lines.append(
            f"{cell:17s} {len(r):6d} {(r > 0).mean() * 100:5.1f} {g['gross'].mean():+7.3f} {m:+7.3f} "
            f"{(g['gross'] - g['cost_m']).mean():+7.3f} {(g['gross'] - 2 * g['cost_f']).mean():+7.3f} "
            f"{t_tr:+6.2f} {cluster_t(r, day):+6.2f} {h1m:+7.3f} {h2m:+7.3f} {r.sum():+8.1f}")
    allr = (df["gross"] - df["cost_f"]).to_numpy()
    lines.append(f"{'rata2 semua sel':17s} {len(allr):6d} {(allr > 0).mean() * 100:5.1f} {df['gross'].mean():+7.3f} "
                 f"{allr.mean():+7.3f}")
    return "\n".join(lines)


def per_year(df: pd.DataFrame, cells: list[str]) -> str:
    g = df[df["cell"].isin(cells)].copy()
    g["year"] = pd.to_datetime(g["t"], unit="s").dt.year
    g["r"] = g["gross"] - g["cost_f"]
    t = g.groupby("year")["r"].agg(["count", "mean"])
    return "  per tahun: " + ", ".join(f"{y}: {int(v['count'])}x {v['mean']:+.3f}R" for y, v in t.iterrows())


def per_season(df: pd.DataFrame, cells: list[str]) -> str:
    """Musim DST AS (waktu sesi UTC berbeda 1 jam terhadap jam buka pasar sebenarnya)."""
    g = df[df["cell"].isin(cells)].copy()
    ny = pd.to_datetime(g["t"], unit="s").dt.tz_localize("UTC").dt.tz_convert("America/New_York")
    g["summer"] = ny.apply(lambda x: bool(x.dst())).to_numpy()
    g["r"] = g["gross"] - g["cost_f"]
    t = g.groupby("summer")["r"].agg(["count", "mean"])
    names = {False: "dingin", True: "panas"}
    return "  per musim: " + ", ".join(f"{names[k]}: {int(v['count'])}x {v['mean']:+.3f}R" for k, v in t.iterrows())


def per_symbol(df: pd.DataFrame, cell: str) -> str:
    g = df[df["cell"] == cell].copy()
    g["r"] = g["gross"] - g["cost_f"]
    t = g.groupby("symbol")["r"].agg(["count", "mean"])
    return "  per simbol: " + ", ".join(f"{s}:{int(v['count'])}x{v['mean']:+.2f}" for s, v in t.iterrows())


def breakdowns(df: pd.DataFrame) -> str:
    """Rincian TANPA memilih sel: rata-rata netto atas SEMUA sel (tiap setup berbobot sama per sel)."""
    g = df.copy()
    g["r"] = g["gross"] - g["cost_f"]
    g["q"] = pd.to_datetime(g["t"], unit="s").dt.to_period("Q").astype(str)
    out = ["  rincian rata-rata SEMUA sel (bebas dari pemilihan sel):"]
    for col, lab in (("symbol", "simbol"), ("sess", "sesi"), ("dir", "arah"), ("q", "kuartal"), ("gap", "lintas-celah")):
        t = g.groupby(col).agg(n=("r", "size"), brutto=("gross", "mean"), netto=("r", "mean"))
        out.append(f"    {lab}: " + ", ".join(f"{k}:{int(v['n'])}/{v['brutto']:+.3f}/{v['netto']:+.3f}" for k, v in t.iterrows()))
    out.append("    (format: jumlah-baris-sel/brutto/netto, R per trade)")
    return "\n".join(out)


COLS = ["cell", "symbol", "t", "gross", "cost_f", "cost_m", "dir", "sess", "gap"]


# ----------------------------------------------------------------------- pipeline
def prep_symbol(e: dict, sig_tf: str, fine_tf: str, win_start=None, margin_days: int = 3):
    h1 = e["H1"]
    sig = e[sig_tf]
    fine = e[fine_tf]
    if win_start is not None:
        sig = sig[sig.index >= win_start - pd.Timedelta(days=margin_days)]
        fine = fine[fine.index >= win_start]
    return arrays(h1, with_adx=True), arrays(sig), add_gap_index(arrays(fine))


def run_trend(data: dict, typ: dict, sig_tf: str, fine_tf: str, win_start=None) -> tuple[pd.DataFrame, Counter]:
    sig_sec = {"M5": 300, "M15": 900}[sig_tf]
    fine_sec = {"M1": 60, "M5": 300, "M15": 900}[fine_tf]
    rows, rej = [], Counter()
    nset = 0
    for s, e in data.items():
        if not all(k in e for k in ("H1", sig_tf, fine_tf)):
            continue
        h1a, sa, fa = prep_symbol(e, sig_tf, fine_tf, win_start)
        bias = h1_bias_array(h1a)
        sets = trend_setups(s, e["point"], h1a, bias, sa, fa, sig_sec, fine_sec, rej)
        nset += len(sets)
        for st in sets:
            mod = (st["entry_time"] % 86400) // 60
            sess = "london" if mod < 720 else ("london_ny" if mod < 960 else "newyork")
            for cell, g, cf, cm, gp in trend_outcomes(st, fa, fine_sec, typ.get(s, 0.0)):
                rows.append((cell, s, st["entry_time"], g, cf, cm, st["dir"], sess, gp))
    rej["__setups"] = nset
    return pd.DataFrame(rows, columns=COLS), rej


def run_orb(data: dict, typ: dict, sig_tf: str, fine_tf: str, win_start=None,
            anchor: str = "utc") -> tuple[pd.DataFrame, Counter]:
    sig_sec = {"M5": 300, "M15": 900}[sig_tf]
    fine_sec = {"M1": 60, "M5": 300, "M15": 900}[fine_tf]
    rows, rej, stats = [], Counter(), Counter()
    nset = 0
    for s, e in data.items():
        if not all(k in e for k in ("H1", sig_tf, fine_tf)):
            continue
        h1a, sa, fa = prep_symbol(e, sig_tf, fine_tf, win_start)
        # eksekusi M1 -> opening range dari M1 (persis modul beku); selain itu dari bar sinyal
        kw = {"ra": fa, "or_sec": 60} if fine_tf == "M1" else {}
        sets = orb_setups(s, e["point"], h1a, sa, fa, sig_sec, fine_sec, rej, stats, anchor=anchor, **kw)
        nset += len(sets)
        for st in sets:
            for cell, g, cf, cm, gp in orb_outcomes(st, fa, fine_sec, typ.get(s, 0.0)):
                rows.append((cell, s, st["entry_time"], g, cf, cm, st["dir"], st["session"], gp))
    rej["__setups"] = nset
    rej["__session_days"] = stats["session_days"]
    return pd.DataFrame(rows, columns=COLS), rej


# ------------------------------------------------------------------- validasi vs modul
def validate(data: dict, typ: dict) -> None:
    """Bandingkan port dengan modul asli di jendela M1: setup dan hasil per sel harus identik.

    Bingkai M5 dipotong tepat di awal jendela M1 (margin 0) supaya modul asli, yang memasangkan
    bar M5 dengan M1, tidak menghasilkan entry palsu di entry_idx=0 seperti pada uji lama."""
    print("\n===== VALIDASI port vs modul asli (jendela M1, tanpa margin) =====", flush=True)
    tot = {"trend_mod": 0, "trend_port": 0, "trend_match": 0, "orb_mod": 0, "orb_port": 0, "orb_match": 0}
    geo_t = geo_o = 0
    maxd_t = maxd_o = 0.0
    n_out_t = n_out_o = 0
    only_mod: list = []
    only_port: list = []
    for s, e in data.items():
        if not all(k in e for k in ("H1", "M5", "M1")):
            continue
        m1 = e["M1"]
        w0 = m1.index[0]
        m5c = e["M5"][e["M5"].index >= w0]
        h1a, sa, fa = prep_symbol(e, "M5", "M1", w0, margin_days=0)
        # --- trend
        prep = T.prepare_trend_frames(e["H1"], m5c, m1)
        mod_sets, _rej, _st = T.evaluate_trend_setups(prep, symbol=s, point=e["point"])
        port_sets = trend_setups(s, e["point"], h1a, h1_bias_array(h1a), sa, fa, 300, 60, Counter(), guard=False)
        key_m = {(c["entry_time"], c["direction"]): c for c in mod_sets}
        key_p = {(c["entry_time"], c["dir"]): c for c in port_sets}
        tot["trend_mod"] += len(key_m)
        tot["trend_port"] += len(key_p)
        both = set(key_m) & set(key_p)
        tot["trend_match"] += len(both)
        only_mod += [(s, "trend", k) for k in set(key_m) - both]
        only_port += [(s, "trend", k) for k in set(key_p) - both]
        for k in both:
            cm, cp = key_m[k], key_p[k]
            if abs(cm["entry_price"] - cp["entry_price"]) > 1e-9 or abs(cm["sl_dist_price"] - cp["sl_dist"]) > 1e-9:
                geo_t += 1
            mod_out = {o["cell"]: o["final_r"] for o in T.trend_outcomes_for_candidate(prep, cm)}
            for cell, g, _cf, c_mod, _gp in trend_outcomes(cp, fa, 60, typ.get(s, 0.0)):
                if cell in mod_out:
                    n_out_t += 1
                    maxd_t = max(maxd_t, abs((g - c_mod) - float(mod_out[cell])))
        # --- orb
        prep_o = O.prepare_orb_frames(e["H1"], m5c, m1)
        mod_o, _r, _s2 = O.find_orb_setups(prep_o, symbol=s, point=e["point"])
        port_o = orb_setups(s, e["point"], h1a, sa, fa, 300, 60, Counter(), Counter(), guard=False,
                            ra=fa, or_sec=60)  # opening range dari M1, persis seperti modul asli
        km = {(c["entry_time"], c["direction"], c["width_min"], c["session"]): c for c in mod_o}
        kp = {(c["entry_time"], c["dir"], c["width"], c["session"]): c for c in port_o}
        tot["orb_mod"] += len(km)
        tot["orb_port"] += len(kp)
        bo = set(km) & set(kp)
        tot["orb_match"] += len(bo)
        only_mod += [(s, "orb", k) for k in set(km) - bo]
        only_port += [(s, "orb", k) for k in set(kp) - bo]
        for k in bo:
            if abs(km[k]["entry_price"] - kp[k]["entry"]) > 1e-9 or abs(km[k]["sl_dist_price"] - kp[k]["sl_dist"]) > 1e-9:
                geo_o += 1
            mod_out = {o["cell"]: o["final_r"] for o in O.orb_outcomes_for_candidate(prep_o, km[k])}
            for cell, g, _cf, c_mod, _gp in orb_outcomes(kp[k], fa, 60, typ.get(s, 0.0)):
                if cell in mod_out:
                    n_out_o += 1
                    maxd_o = max(maxd_o, abs((g - c_mod) - float(mod_out[cell])))
    print(f"trend_h1: modul={tot['trend_mod']} port={tot['trend_port']} identik={tot['trend_match']} "
          f"| beda geometri={geo_t} | hasil dibandingkan={n_out_t}, selisih maks={maxd_t:.2e}")
    print(f"ORB     : modul={tot['orb_mod']} port={tot['orb_port']} identik={tot['orb_match']} "
          f"| beda geometri={geo_o} | hasil dibandingkan={n_out_o}, selisih maks={maxd_o:.2e}")
    for lab, lst in (("hanya di modul", only_mod), ("hanya di port", only_port)):
        if lst:
            print(f"   {lab}: {len(lst)} contoh: {lst[:3]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--runs", default="validate,m5,m15")
    ap.add_argument("--which", default="trend,orb")
    ap.add_argument("--anchor", default="utc", help="utc (jendela beku) | market (jam lokal London/NY, DST) | both")
    ap.add_argument("--dump", default="", help="folder untuk menyimpan DataFrame hasil per-trade (pickle)")
    ap.add_argument("--symbols", default="", help="batasi simbol, pisah koma")
    args = ap.parse_args()
    data = load_data(args.data)
    if args.symbols:
        keep = set(args.symbols.split(","))
        data = {k: v for k, v in data.items() if k in keep}
    typ = typical_spreads(data)
    print("spread tipikal (poin):", {k: round(v, 1) for k, v in typ.items()}, flush=True)
    runs = args.runs.split(",")
    which = args.which.split(",")
    if "validate" in runs:
        validate(data, typ)

    plan = []
    if "m1" in runs:   # resolusi eksekusi M1 di jendela M1 (kalibrasi)
        w0 = max(e["M1"].index[0] for e in data.values() if "M1" in e)
        plan.append(("kalibrasi sinyal M5 + eksekusi M1 (jendela M1)", "M5", "M1", w0))
        plan.append(("kalibrasi sinyal M5 + eksekusi M5 (jendela M1 yang sama)", "M5", "M5", w0))
    if "m5" in runs:
        plan.append(("ATURAN BEKU sinyal M5 + eksekusi M5 (data M5 penuh)", "M5", "M5", None))
    if "m15" in runs:
        plan.append(("VARIAN SKALA M15: sinyal M15 + eksekusi M15 (data M15 penuh)", "M15", "M15", None))
    anchors = ["utc", "market"] if args.anchor == "both" else [args.anchor]
    jobs = []
    for title, sig_tf, fine_tf, w0 in plan:
        for strat in which:
            for anc in (anchors if strat == "orb" else ["-"]):
                jobs.append((title, sig_tf, fine_tf, w0, strat, anc))
    for title, sig_tf, fine_tf, w0, strat, anc in jobs:
        if True:
            t0 = pd.Timestamp.now()
            if strat == "trend":
                df, rej = run_trend(data, typ, sig_tf, fine_tf, w0)
                order = T.cell_ids()
            else:
                df, rej = run_orb(data, typ, sig_tf, fine_tf, w0, anchor=anc)
                order = O.cell_ids()
            tag = f"{strat}{'_' + anc if anc != '-' else ''}_{sig_tf}{fine_tf}{'_win' if w0 is not None else ''}"
            if args.dump:
                Path(args.dump).mkdir(parents=True, exist_ok=True)
                df.to_pickle(str(Path(args.dump) / f"{tag}.pkl"))
            span = ""
            if len(df):
                span = f"{pd.to_datetime(df['t'].min(), unit='s').date()} .. {pd.to_datetime(df['t'].max(), unit='s').date()}"
            print(f"\n######## {strat.upper()}{' [' + anc + ']' if anc != '-' else ''} | {title} | setup={rej.get('__setups')} {span} "
                  f"| penolakan={ {k: v for k, v in rej.items() if not k.startswith('__')} }", flush=True)
            if not len(df):
                continue
            print(cell_table(df, order, f"{strat} {sig_tf}/{fine_tf}"), flush=True)
            best = (df.assign(r=df["gross"] - df["cost_f"]).groupby("cell")["r"].mean().sort_values(ascending=False))
            top = best.index[0]
            print(f"  sel terbaik (deskriptif, bukan pemenang): {top} {best.iloc[0]:+.3f}R")
            print(per_year(df, [top]))
            print(per_season(df, [top]))
            print(per_symbol(df, top))
            print(breakdowns(df))
            print(f"  [{(pd.Timestamp.now() - t0).total_seconds():.0f}s]", flush=True)


if __name__ == "__main__":
    main()
