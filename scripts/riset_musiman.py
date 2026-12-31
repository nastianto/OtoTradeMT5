"""Pola jam dan musiman (dari literatur) untuk riset_besar. PRE-REGISTRASI: ditulis sebelum hasil dihitung.

Semua aturan di bawah tidak punya parameter yang disetel pada data ini (kecuali uji "jam terbaik" yang memang memilih di IS).
Biaya: beli bayar ask di masuk, jual di bid saat keluar (dan sebaliknya), memakai spread akun per jam. Hasil dalam basis poin
(bps = 0.01%) per trade; t-stat dari rata-rata harian. IS/OOS: M5 IS 2025-08..2026-05, OOS 2026-06..akhir; H1 IS 2023-10..2025-06,
OOS 2025-07..akhir. LULUS bila net > 0 dengan t >= 2 di seluruh data DAN net > 0 di OOS.

1. Pembalikan sekitar fix FX (Krohn, Mueller, Whelan 2024): jendela waktu New York.
   M5: beli USD 19:15->20:55; jual USD 20:55->02:00; beli USD 02:00->08:15; jual USD 11:00->16:45.
   H1: beli USD 20:00->21:00; jual USD 21:00->02:00; beli USD 02:00->08:00; jual USD 11:00->16:00.
   Pasangan: EURUSD, GBPUSD, AUDUSD, NZDUSD, USDJPY, USDCAD (dirata-rata per hari); XAUUSD terpisah.
2. Depresiasi mata uang pada jam kerjanya sendiri (Breedon & Ranaldo 2013):
   EURUSD/GBPUSD jual 03:00->09:00, beli 11:00->16:00; USDJPY beli 19:00->03:00, jual 08:00->16:00;
   AUDUSD jual 19:00->02:00 (H1 20:00->02:00), beli 08:00->16:00.
3. Momentum intraday (Gao, Han, Li, Zhou 2018), M5: sinyal A = arah dari penutupan sesi kemarin sampai 30 menit pertama sesi;
   sinyal B = arah 30 menit sebelum setengah jam terakhir; posisi selama 30 menit terakhir sesi.
4. Momentum "noise area" (Zarattini, Aziz, Barbon 2024), M5: batas = max/min(open sesi, close kemarin) x (1 +- rata-rata |gerak
   dari open| pada menit yang sama 14 hari terakhir); cek tiap 30 menit; keluar bila kembali ke max(batas, VWAP) / min(batas,
   VWAP) atau akhir sesi.
   Sesi (3 dan 4): US500/US30 09:30-16:00 NY; DE40 08:00-16:30 London; lainnya 08:00-16:00 NY.
5. "Jam terbaik" (H1): per simbol per jam NY, rata-rata return satu jam di IS; sel dengan |t| >= 2.5 ditradingkan searah tandanya
   di OOS.
6. ORB 5 menit (Zarattini & Aziz 2023, ditambahkan sebelum hasilnya dihitung): arah bar M5 pertama sesi (bukan doji), masuk di
   open bar kedua, stop di ujung berlawanan bar pertama, target 10R atau akhir sesi. Hasil dalam R (risiko = jarak ke stop).
   Sesi sama dengan butir 3.

    python scripts/riset_musiman.py
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import pickle  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import riset_besar as RB  # noqa: E402

OOS_FROM = {"M5": "2026-06-01", "H1": "2025-07-01"}
IS_FROM = {"M5": "2025-08-01", "H1": "2023-10-01"}
USD_PAIRS = {"EURUSD": -1, "GBPUSD": -1, "AUDUSD": -1, "NZDUSD": -1, "USDJPY": 1, "USDCAD": 1}   # arah "beli USD"
FIX = {"M5": [("19:15", "20:55", 1), ("20:55", "02:00", -1), ("02:00", "08:15", 1), ("11:00", "16:45", -1)],
       "H1": [("20:00", "21:00", 1), ("21:00", "02:00", -1), ("02:00", "08:00", 1), ("11:00", "16:00", -1)]}
LOCAL = {"EURUSD": [("03:00", "09:00", -1), ("11:00", "16:00", 1)], "GBPUSD": [("03:00", "09:00", -1), ("11:00", "16:00", 1)],
         "USDJPY": [("19:00", "03:00", 1), ("08:00", "16:00", -1)], "AUDUSD": [("19:00", "02:00", -1), ("08:00", "16:00", 1)]}


class Bars:
    def __init__(self, sym: str, tf: str):
        df, point = RB.load_bars(sym, tf)
        self.sym, self.tf = sym, tf
        self.ny = df.index.tz_localize("UTC").tz_convert("America/New_York")
        self.ldn = df.index.tz_localize("UTC").tz_convert("Europe/London")
        self.o, self.h, self.l, self.c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.v = df["tick_volume"].to_numpy(float)
        self.spr = df["spread"].to_numpy(float) * point
        self.ts = df.index.asi8 // 1_000_000_000

    def trade_day(self) -> np.ndarray:
        d = self.ny + pd.Timedelta(hours=7)
        return d.year.to_numpy() * 10000 + d.month.to_numpy() * 100 + d.day.to_numpy()


def _mins(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def window_trades(B: Bars, start: str, end: str, side: int) -> pd.DataFrame:
    """Masuk di open bar pertama yang dibuka pada/ setelah `start` (NY), keluar di open bar pertama pada/ setelah `end`."""
    minute = B.ny.hour.to_numpy() * 60 + B.ny.minute.to_numpy()
    td = B.trade_day()
    # menit sejak 17:00 NY, supaya jendela yang melewati tengah malam tetap berurutan
    rel = (minute - 17 * 60) % 1440
    a, b = (_mins(start) - 17 * 60) % 1440, (_mins(end) - 17 * 60) % 1440
    df = pd.DataFrame({"td": td, "rel": rel, "i": np.arange(len(td))})
    ent = df[(df.rel >= a) & (df.rel < a + 60)].groupby("td")["i"].first()
    ex = df[(df.rel >= b) & (df.rel < b + 60)].groupby("td")["i"].first()
    j = pd.concat([ent.rename("in"), ex.rename("out")], axis=1).dropna().astype(int)
    j = j[(j["out"] > j["in"]) & (B.ts[j["out"].to_numpy()] - B.ts[j["in"].to_numpy()] <= 86400)]
    i, k = j["in"].to_numpy(), j["out"].to_numpy()
    gross = side * (B.o[k] - B.o[i]) / B.o[i] * 1e4
    cost = (B.spr[i] if side > 0 else B.spr[k]) / B.o[i] * 1e4
    return pd.DataFrame({"td": j.index.to_numpy(), "gross": gross, "net": gross - cost})


def stats(t: pd.DataFrame, lo: int, hi: int = 99999999) -> dict:
    s = t[(t.td >= lo) & (t.td < hi)]
    if len(s) < 10:
        return dict(n=len(s), gross=float("nan"), net=float("nan"), t=float("nan"), win=float("nan"), pf=float("nan"),
                    total=float(s.net.sum()) if len(s) else 0.0, bulan_pos=float("nan"))
    d = s.groupby("td")[["gross", "net"]].mean()
    tt = d.net.mean() / (d.net.std(ddof=1) / np.sqrt(len(d))) if d.net.std(ddof=1) > 0 else float("nan")
    loss = -s.net[s.net < 0].sum()
    month = s.groupby(s.td // 100).net.sum()
    return dict(n=len(s), gross=float(s.gross.mean()), net=float(s.net.mean()), t=float(tt), win=float((s.net > 0).mean()),
                pf=float(s.net[s.net > 0].sum() / loss) if loss > 0 else float("inf"), total=float(s.net.sum()),
                bulan_pos=float((month > 0).mean()))


def evaluate(name: str, t: pd.DataFrame, tf: str) -> list[dict]:
    lo, oos = int(IS_FROM[tf].replace("-", "")), int(OOS_FROM[tf].replace("-", ""))
    rows = []
    for split, a, b in (("semua", lo, 99999999), ("IS", lo, oos), ("OOS", oos, 99999999)):
        rows.append(dict(aturan=name, tf=tf, bagian=split, **stats(t, a, b)))
    return rows


# ----------------------------------------------------------------------------- momentum intraday & noise area
def session_spec(sym: str) -> tuple[str, int, int]:
    if sym in ("US500", "US30"):
        return "ny", _mins("09:30"), _mins("16:00")
    if sym == "DE40":
        return "ldn", _mins("08:00"), _mins("16:30")
    return "ny", _mins("08:00"), _mins("16:00")


def session_frame(B: Bars) -> pd.DataFrame:
    tz, a, b = session_spec(B.sym)
    t = B.ny if tz == "ny" else B.ldn
    minute = t.hour.to_numpy() * 60 + t.minute.to_numpy()
    day = t.year.to_numpy() * 10000 + t.month.to_numpy() * 100 + t.day.to_numpy()
    df = pd.DataFrame({"day": day, "off": minute - a, "i": np.arange(len(day))})
    return df[(df.off >= 0) & (df.off < b - a)]


def intraday_momentum(B: Bars) -> dict[str, pd.DataFrame]:
    S = session_frame(B)
    _, a, b = session_spec(B.sym)
    length = b - a
    rows = {"A": [], "B": []}
    prev_close = None
    for day, g in S.groupby("day"):
        off = g.off.to_numpy()
        idx = g.i.to_numpy()
        if off[-1] < length - 5 or off[0] > 10:
            prev_close = B.c[idx[-1]]
            continue
        first = idx[off < 30]
        last_in = idx[off >= length - 30]
        mid = idx[(off >= length - 60) & (off < length - 30)]
        if len(first) and len(last_in) and len(mid):
            i, k = last_in[0], last_in[-1]
            for key, sig in (("A", np.sign(B.c[first[-1]] - prev_close) if prev_close else 0),
                             ("B", np.sign(B.c[mid[-1]] - B.o[mid[0]]))):
                if sig:
                    gross = sig * (B.c[k] - B.o[i]) / B.o[i] * 1e4
                    cost = (B.spr[i] if sig > 0 else B.spr[k]) / B.o[i] * 1e4
                    rows[key].append((day, gross, gross - cost))
        prev_close = B.c[idx[-1]]
    return {k: pd.DataFrame(v, columns=["td", "gross", "net"]) for k, v in rows.items()}


def noise_area(B: Bars, lookback: int = 14, every: int = 30) -> pd.DataFrame:
    S = session_frame(B)
    _, a, b = session_spec(B.sym)
    length = b - a
    days = list(S.groupby("day"))
    hist: dict[int, list] = {}
    prev_close = None
    rows = []
    for day, g in days:
        idx = g.i.to_numpy()
        off = g.off.to_numpy()
        if off[0] > 10 or off[-1] < length - 10:
            prev_close = B.c[idx[-1]]
            continue
        op = B.o[idx[0]]
        tp = (B.h[idx] + B.l[idx] + B.c[idx]) / 3.0
        vw = np.cumsum(tp * np.maximum(B.v[idx], 1)) / np.cumsum(np.maximum(B.v[idx], 1))
        move = {int(o_): abs(B.c[i] / op - 1.0) for o_, i in zip(off, idx)}
        pos, entry_i = 0, None
        if prev_close is not None:
            for p, (o_, i) in enumerate(zip(off, idx)):
                if (o_ + 5) % every != 0 or p + 1 >= len(idx):      # bar yang TUTUP tepat di tanda 30 menit
                    continue
                h_ = hist.get(int(o_))
                if not h_ or len(h_) < lookback:
                    continue
                sig = float(np.mean(h_[-lookback:]))
                up, lo = max(op, prev_close) * (1 + sig), min(op, prev_close) * (1 - sig)
                c = B.c[i]
                want = pos
                if c > up:
                    want = 1
                elif c < lo:
                    want = -1
                elif pos > 0 and c < max(up, vw[p]):
                    want = 0
                elif pos < 0 and c > min(lo, vw[p]):
                    want = 0
                if want != pos:
                    k = idx[p + 1]
                    if pos:
                        rows.append(_close(B, day, pos, entry_i, k, B.o[k]))
                    pos, entry_i = want, (k if want else None)
        if pos:
            rows.append(_close(B, day, pos, entry_i, idx[-1], B.c[idx[-1]]))
        for o_, m in move.items():
            hist.setdefault(o_, []).append(m)
        prev_close = B.c[idx[-1]]
    return pd.DataFrame(rows, columns=["td", "gross", "net"])


def _close(B: Bars, day: int, pos: int, i: int, k: int, exit_bid: float) -> tuple:
    gross = pos * (exit_bid - B.o[i]) / B.o[i] * 1e4
    cost = (B.spr[i] if pos > 0 else B.spr[k]) / B.o[i] * 1e4
    return int(day), gross, gross - cost


def orb_first_bar(B: Bars, target_r: float = 10.0) -> pd.DataFrame:
    """ORB 5 menit Zarattini-Aziz. Hasil gross/net dalam R."""
    S = session_frame(B)
    rows = []
    for day, g in S.groupby("day"):
        idx, off = g.i.to_numpy(), g.off.to_numpy()
        if len(idx) < 12 or off[0] != 0:
            continue
        i0, e = idx[0], idx[1]
        d = np.sign(B.c[i0] - B.o[i0])
        if d == 0 or abs(B.c[i0] - B.o[i0]) < 0.05 * (B.h[i0] - B.l[i0]):
            continue
        spr_in = B.spr[e] if d > 0 else 0.0
        entry = B.o[e] + spr_in
        stop = B.l[i0] if d > 0 else B.h[i0]
        risk = (entry - stop) if d > 0 else (stop - entry)
        if not risk > 0:
            continue
        target = entry + d * target_r * risk
        exit_px, k = None, idx[-1]
        for p in idx[1:]:
            s = 0.0 if d > 0 else B.spr[p]
            hi, lo, op = B.h[p] + s, B.l[p] + s, B.o[p] + s
            if d > 0:
                if lo <= stop:
                    exit_px, k = min(stop, op) if p != e else stop, p
                    break
                if hi >= target:
                    exit_px, k = max(target, op), p
                    break
            else:
                if hi >= stop:
                    exit_px, k = max(stop, op) if p != e else stop, p
                    break
                if lo <= target:
                    exit_px, k = min(target, op), p
                    break
        if exit_px is None:
            exit_px = B.c[idx[-1]] + (0.0 if d > 0 else B.spr[idx[-1]])
        net = d * (exit_px - entry) / risk
        cost = (spr_in if d > 0 else B.spr[k]) / risk
        rows.append((int(day), net + cost, net))
    return pd.DataFrame(rows, columns=["td", "gross", "net"])


# ----------------------------------------------------------------------------- jam terbaik (H1)
def best_hours(syms) -> tuple[pd.DataFrame, pd.DataFrame]:
    lo, oos = int(IS_FROM["H1"].replace("-", "")), int(OOS_FROM["H1"].replace("-", ""))
    picked, trades = [], []
    for sym in syms:
        B = Bars(sym, "H1")
        hour = B.ny.hour.to_numpy()
        td = B.trade_day()
        cont = np.r_[B.ts[1:] - B.ts[:-1] == 3600, False]
        r = np.r_[B.o[1:] / B.o[:-1] - 1.0, 0.0] * 1e4
        for hh in range(24):
            m = (hour == hh) & cont & (td >= lo) & (td < oos)
            if m.sum() < 100:
                continue
            x = r[m]
            t = x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))
            if abs(t) >= 2.5:
                side = 1 if t > 0 else -1
                picked.append(dict(simbol=sym, jam_ny=hh, t_is=float(t), rata_is_bps=float(x.mean())))
                mo = (hour == hh) & cont & (td >= oos)
                i = np.flatnonzero(mo)
                gross = side * r[i]
                cost = np.where(side > 0, B.spr[i], B.spr[np.minimum(i + 1, len(r) - 1)]) / B.o[i] * 1e4
                trades.append(pd.DataFrame({"td": td[i], "gross": gross, "net": gross - cost}))
    t = pd.concat(trades) if trades else pd.DataFrame(columns=["td", "gross", "net"])
    return pd.DataFrame(picked), t


# ----------------------------------------------------------------------------- jalankan
def run(log=print) -> dict:
    rows: list[dict] = []
    per_pair: list[dict] = []
    for tf in ("M5", "H1"):
        bars = {s: Bars(s, tf) for s in ["EURUSD", "GBPUSD", "AUDUSD", "NZDUSD", "USDJPY", "USDCAD", "XAUUSD"]}
        for start, end, usd in FIX[tf]:
            name = f"fix {'beli' if usd > 0 else 'jual'} USD {start}->{end} NY"
            parts = []
            for s, d in USD_PAIRS.items():
                t = window_trades(bars[s], start, end, usd * d)
                parts.append(t)
                per_pair += [dict(r, simbol=s) for r in evaluate(name, t, tf)]
            rows += evaluate(name + " (6 pasangan)", pd.concat(parts), tf)
            rows += evaluate(name + " (XAUUSD)", window_trades(bars["XAUUSD"], start, end, -usd), tf)
        parts = []
        for s, wins in LOCAL.items():
            for start, end, side in wins:
                if tf == "H1" and s == "AUDUSD" and start == "19:00":
                    start = "20:00"
                t = window_trades(bars[s], start, end, side)
                parts.append(t)
                per_pair += [dict(r, simbol=s) for r in evaluate(f"jam lokal {start}->{end}", t, tf)]
        rows += evaluate("jam lokal Breedon-Ranaldo (4 pasangan)", pd.concat(parts), tf)
        log(f"{tf}: fix dan jam lokal selesai", flush=True)
    A, Bm, N = [], [], []
    for s in RB.SYMBOLS:
        B = Bars(s, "M5")
        im = intraday_momentum(B)
        na = noise_area(B)
        A.append(im["A"])
        Bm.append(im["B"])
        N.append(na)
        for name, t in (("momentum intraday A", im["A"]), ("momentum intraday B", im["B"]), ("noise area", na)):
            per_pair += [dict(r, simbol=s) for r in evaluate(name, t, "M5")]
        log(f"M5 {s}: momentum intraday dan noise area selesai", flush=True)
    rows += evaluate("momentum intraday A (13 simbol)", pd.concat(A), "M5")
    rows += evaluate("momentum intraday B (13 simbol)", pd.concat(Bm), "M5")
    rows += evaluate("noise area (13 simbol)", pd.concat(N), "M5")
    orb = []
    for s in RB.SYMBOLS:
        t = orb_first_bar(Bars(s, "M5"))
        orb.append(t)
        per_pair += [dict(r, simbol=s) for r in evaluate("ORB 5 menit (R)", t, "M5")]
    rows += evaluate("ORB 5 menit Zarattini, 13 simbol (R)", pd.concat(orb), "M5")
    picked, t = best_hours(RB.SYMBOLS)
    rows += [dict(r) for r in evaluate(f"jam terbaik IS ({len(picked)} sel)", t, "H1") if r["bagian"] == "OOS"]
    out = dict(rows=rows, per_pair=per_pair, picked=picked.to_dict("records"))
    RB.CACHE.mkdir(parents=True, exist_ok=True)
    with open(RB.CACHE / "musiman.pkl", "wb") as f:
        pickle.dump(out, f)
    return out


def main() -> int:
    RB.lower_priority()
    out = run()
    df = pd.DataFrame(out["rows"])
    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print(df.to_string(index=False, float_format=lambda v: f"{v:+.3f}"))
    print(f"jam terbaik: {len(out['picked'])} sel terpilih di IS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
