r"""Backtest riset setup price action berbasis struktur (materi Astronacci Ch.1 & Ch.7).

Aturan swing (Ch.1): kandidat swing high = bar dengan high tertinggi berjalan;
SAH ketika bar berikutnya menembus LOW bar kandidat (inside bar menunggu sampai
mother candle ditembus). Swing low kebalikannya. Swing baru diketahui saat
konfirmasi (tanpa melihat masa depan).

Setup yang diuji (sinyal di TF M5/M15/H1 hasil resample M1; eksekusi & exit
disimulasikan per bar M1, entry di open bar M1 berikutnya, BUY di ask / keluar
di bid; SL & TP di bar yang sama -> dianggap SL):

  fb   False break (double top/bottom, Ch.7): bar menembus swing high terakhir
       tetapi close kembali di bawahnya; SELL saat bar berikutnya menembus low
       bar false break. SL di atas high bar false break. (Buy kebalikannya.)
  pb   Akhir koreksi dalam trend (cangkul, Ch.1): struktur HH+HL; BUY saat swing
       low baru (yang lebih tinggi) terkonfirmasi. SL di bawah swing low itu.
  ib   Inside bar searah trend (Ch.1/Ch.7): struktur HH+HL; BUY saat mother
       candle ditembus ke atas. SL di bawah low mother candle.

Target: kelipatan R tetap (1.5R / 2R) atau 'mm' = measured move (Ch.7: jarak
puncak->neckline untuk fb; panjang kaki trend terakhir untuk pb/ib).
Time stop: tutup paksa setelah max_hold bar sinyal.

    .venv\Scripts\python.exe scripts\structure_backtest.py [--cache m1.pkl] [--days 69]
"""
from __future__ import annotations

import argparse
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from app.quick_scalp import DEFAULT_PARAMS  # noqa: E402
from quick_scalp_backtest import SYMBOLS, load_m1, summarize  # noqa: E402

TF_MIN = {"M5": 5, "M15": 15, "H1": 60}


def resample(m1: pd.DataFrame, minutes: int) -> pd.DataFrame:
    return m1.resample(f"{minutes}min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "spread": "max"}
    ).dropna()


def find_swings(h: np.ndarray, l: np.ndarray) -> tuple[list, list]:
    """Swing high/low sesuai aturan video. Return list (idx_bar_swing, idx_bar_konfirmasi, harga)."""
    highs, lows = [], []
    state, ch, cl = "hi", 0, 0  # bergantian: cari swing high, lalu swing low, dst.
    for k in range(1, len(h)):
        if state == "hi":
            if h[k] > h[ch]:
                ch = k
            elif l[k] < l[ch]:  # low bar puncak ditembus -> swing high sah
                highs.append((ch, k, h[ch]))
                state, cl = "lo", ch + 1 + int(np.argmin(l[ch + 1:k + 1]))
        else:
            if l[k] < l[cl]:
                cl = k
            elif h[k] > h[cl]:  # high bar lembah ditembus -> swing low sah
                lows.append((cl, k, l[cl]))
                state, ch = "hi", cl + 1 + int(np.argmax(h[cl + 1:k + 1]))
    return highs, lows


def tf_signals(b: pd.DataFrame, setup: str, tp_mode: str, atr_min: float, keep_both: bool = False,
               strict: bool = False) -> list[dict]:
    """strict=True: aturan yang bisa dijalankan live tanpa melihat masa depan (ATR saat order
    dipasang; order batal bila level SL tersentuh sebelum terisi). strict=False = perilaku lama."""
    o, h, l, c = (b[k].to_numpy() for k in ("open", "high", "low", "close"))
    n = len(c)
    tr = np.maximum(h - l, np.maximum(np.abs(h - np.r_[c[0], c[:-1]]), np.abs(l - np.r_[c[0], c[:-1]])))
    atr = pd.Series(tr).rolling(14).mean().to_numpy()
    highs, lows = find_swings(h, l)
    # swing yang SUDAH diketahui pada bar k (dikonfirmasi <= k)
    hi_known = [[] for _ in range(n)]
    lo_known = [[] for _ in range(n)]
    for sw in highs:
        hi_known[sw[1]].append(sw)
    for sw in lows:
        lo_known[sw[1]].append(sw)
    H, L = [], []  # swing terkonfirmasi sejauh ini
    out = []
    pending = None  # (dir, trigger_price, sl, tp_dist_or_None, expire_k)
    for k in range(1, n):
        new_low = False
        new_high = False
        for sw in hi_known[k]:
            H.append(sw)
            new_high = True
        for sw in lo_known[k]:
            L.append(sw)
            new_low = True
        if not (atr[k] > 0):
            continue
        up = len(H) >= 2 and len(L) >= 2 and H[-1][2] > H[-2][2] and L[-1][2] > L[-2][2]
        dn = len(H) >= 2 and len(L) >= 2 and H[-1][2] < H[-2][2] and L[-1][2] < L[-2][2]

        def emit(direction, sl, mm):
            entry_ref = c[k]
            risk = (entry_ref - sl) if direction == "BUY" else (sl - entry_ref)
            if risk <= atr_min * atr[k] or risk > 3 * atr[k]:
                return
            out.append({"k": k, "dir": direction, "sl": sl, "mm": mm, "atr": atr[k]})

        # pemicu pending (fb & ib): bar k menembus level pemicu
        if pending is not None:
            d, trig, sl, mm, exp, atr0 = pending
            a_ref = atr0 if strict else atr[k]  # strict: ATR saat order dipasang (tanpa melihat bar pemicu)
            if k > exp:
                pending = None
            elif (d == "SELL" and l[k] < trig) or (d == "BUY" and h[k] > trig):
                if (d == "SELL" and h[k] < sl) or (d == "BUY" and l[k] > sl):
                    entry_ref = trig
                    risk = (entry_ref - sl) if d == "BUY" else (sl - entry_ref)
                    if atr_min * a_ref < risk <= 3 * a_ref:
                        out.append({"k": k, "dir": d, "sl": sl, "mm": mm, "atr": a_ref, "trig": trig})
                elif keep_both:
                    # Bar yang sama menembus pemicu DAN SL: urutan intrabar tak diketahui.
                    # Ditandai agar uji bisa menghitungnya sebagai loss (batas pesimis)
                    # atau mengurutkannya di data yang lebih halus (both="sim").
                    risk = (trig - sl) if d == "BUY" else (sl - trig)
                    if atr_min * a_ref < risk <= 3 * a_ref:
                        out.append({"k": k, "dir": d, "sl": sl, "mm": mm, "atr": a_ref, "trig": trig,
                                    "both": True})
                pending = None
                continue
            elif strict and ((d == "SELL" and h[k] >= sl) or (d == "BUY" and l[k] <= sl)):
                # Level SL tersentuh SEBELUM order terisi: setup batal (bisa dijalankan live
                # oleh monitor: batalkan order pending bila harga melewati level SL).
                pending = None

        if setup == "fb" and H and L:
            sh, slw = H[-1][2], L[-1][2]
            if h[k] > sh and c[k] < sh and c[k] < o[k]:
                pending = ("SELL", l[k], h[k], sh - slw, k + 3, atr[k])
            elif l[k] < slw and c[k] > slw and c[k] > o[k]:
                pending = ("BUY", h[k], l[k], sh - slw, k + 3, atr[k])
        elif setup == "pb":
            if new_low and up:
                leg = H[-1][2] - L[-2][2]
                emit("BUY", L[-1][2], leg)
            elif new_high and dn:
                leg = H[-2][2] - L[-1][2]
                emit("SELL", H[-1][2], leg)
        elif setup == "ib" and k >= 2:
            inside = h[k] <= h[k - 1] and l[k] >= l[k - 1]
            if inside and up:
                pending = ("BUY", h[k - 1], l[k - 1], H[-1][2] - L[-1][2], k + 3, atr[k])
            elif inside and dn:
                pending = ("SELL", l[k - 1], h[k - 1], H[-1][2] - L[-1][2], k + 3, atr[k])
    return out


def simulate(m1: pd.DataFrame, b: pd.DataFrame, sigs: list[dict], tf_min: int, tp_mode: str,
             max_hold: int, point: float, session: tuple[float, float] | None, max_spread_pts: float) -> list[dict]:
    o, h, l, c = (m1[k].to_numpy() for k in ("open", "high", "low", "close"))
    sp_pts = m1["spread"].to_numpy()
    spr = sp_pts * point
    m1_pos = m1.index.searchsorted(b.index + pd.Timedelta(minutes=tf_min))  # bar M1 pertama setelah bar sinyal tutup
    trades, busy_until = [], -1
    for s in sigs:
        j = int(m1_pos[s["k"]])
        if j >= len(o) or j <= busy_until:
            continue
        t = m1.index[j]
        hr = t.hour + t.minute / 60
        if session and not (session[0] <= hr < session[1]):
            continue
        if sp_pts[j] > max_spread_pts:
            continue
        buy = s["dir"] == "BUY"
        entry = o[j] + (spr[j] if buy else 0.0)
        sl = s["sl"] - (0 if buy else -spr[j])  # SELL: SL dicek di ask, beri ruang spread
        sl_d = (entry - sl) if buy else (sl - entry)
        if sl_d <= max(3 * spr[j], 0):
            continue
        if tp_mode == "mm":
            tp_d = max(s["mm"], 1.0 * sl_d)
        else:
            tp_d = float(tp_mode) * sl_d
        tpp = entry + tp_d if buy else entry - tp_d
        end = min(j + max_hold * tf_min, len(o) - 1)
        exit_px, reason, k = None, "", j
        for k in range(j, end + 1):
            hi = h[k] + (0 if buy else spr[k])
            lo = l[k] + (0 if buy else spr[k])
            if buy:
                if lo <= sl:
                    exit_px, reason = sl, "sl"
                    break
                if hi >= tpp:
                    exit_px, reason = tpp, "tp"
                    break
            else:
                if hi >= sl:
                    exit_px, reason = sl, "sl"
                    break
                if lo <= tpp:
                    exit_px, reason = tpp, "tp"
                    break
        if exit_px is None:
            exit_px, reason = c[k] + (0 if buy else spr[k]), "time"
        r = ((exit_px - entry) if buy else (entry - exit_px)) / sl_d
        trades.append({"time": t, "dir": s["dir"], "r": r, "reason": reason, "tp_r": tp_d / sl_d})
        busy_until = k
    return trades


def tstat(trades: list[dict]) -> float:
    r = np.array([t["r"] for t in trades])
    return float(r.mean() / (r.std(ddof=1) / np.sqrt(len(r)))) if len(r) > 2 else 0.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", help="pickle dict simbol -> (df_m1, point)")
    ap.add_argument("--days", type=int, default=69)
    ap.add_argument("--all-hours", action="store_true", help="tanpa filter jam sesi quick scalp")
    args = ap.parse_args()
    if args.cache:
        data = pickle.load(open(args.cache, "rb"))
    else:
        import MetaTrader5 as mt5
        if not mt5.initialize():
            raise SystemExit("MT5 tidak bisa diinisialisasi")
        data = {s: g for s in SYMBOLS if (g := load_m1(s, args.days * 1440))}
        mt5.shutdown()
    cfg = yaml.safe_load((ROOT / "config" / "symbols.yaml").read_text(encoding="utf-8"))["symbols"]
    p = DEFAULT_PARAMS
    session = None if args.all_hours else (p["session_start_utc_hour"], p["session_end_utc_hour"])
    first = min(df.index[0] for df, _ in data.values())
    last = max(df.index[-1] for df, _ in data.values())
    mid = first + (last - first) / 2
    print(f"Data {first:%Y-%m-%d} s/d {last:%Y-%m-%d}, {len(data)} simbol, "
          f"sesi={'semua jam' if session is None else session}; paruh 2 mulai {mid:%Y-%m-%d}")
    print("Pembanding: quick scalp aktif = WR 73.8%, exp -0.031R/trade, PF 0.83")
    hold = {"M5": 24, "M15": 16, "H1": 12}
    rows = []
    for tf, mins in TF_MIN.items():
        bars = {s: resample(df, mins) for s, (df, _) in data.items()}
        for setup in ("fb", "pb", "ib"):
            sigs = {s: tf_signals(bars[s], setup, "", 0.25) for s in data}
            for tp_mode in ("1.5", "2", "mm"):
                trades = []
                for s, (df, point) in data.items():
                    ms = float(cfg.get(s, {}).get("max_spread_points", 30))
                    for t in simulate(df, bars[s], sigs[s], mins, tp_mode, hold[tf], point, session, ms):
                        t["symbol"] = s
                        trades.append(t)
                tot = summarize(trades)
                h1 = summarize([t for t in trades if t["time"] < mid])
                h2 = summarize([t for t in trades if t["time"] >= mid])
                xau = summarize([t for t in trades if t["symbol"] == "XAUUSD"])
                fx = summarize([t for t in trades if t["symbol"] != "XAUUSD"])
                rows.append(dict(tf=tf, setup=setup, tp=tp_mode, n=tot["n"], wr=round(tot["wr"], 1),
                                 exp=round(tot["exp"], 3), pf=round(tot["pf"], 2), sumR=round(tot["sum"], 1),
                                 maxdd=round(tot["maxdd"], 1), t=round(tstat(trades), 2),
                                 h1=round(h1["exp"], 3), h2=round(h2["exp"], 3),
                                 xau=round(xau["exp"], 3), xau_n=xau["n"], fx=round(fx["exp"], 3), fx_n=fx["n"]))
                r = rows[-1]
                print(f"{tf:3s} {setup:2s} TP={tp_mode:3s} n={r['n']:4d} WR={r['wr']:5.1f}% exp={r['exp']:+.3f}R "
                      f"PF={r['pf']:.2f} sum={r['sumR']:+6.1f}R DD={r['maxdd']:5.1f}R t={r['t']:+.2f} | "
                      f"p1 {r['h1']:+.3f} p2 {r['h2']:+.3f} | XAU {r['xau']:+.3f}(n={r['xau_n']}) "
                      f"FX {r['fx']:+.3f}(n={r['fx_n']})", flush=True)
    out = ROOT / "data" / "structure_backtest_results.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"Tersimpan: {out}")


if __name__ == "__main__":
    main()
