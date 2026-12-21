"""
Backtest bar-level XAUUSD M1: FADE vs SAR vs AUTO (logika sama dengan GoldScalper_Hybrid.mq5).

Pakai:
  python scripts/extreme_scalp_backtest.py --csv XAUUSD_M1.csv --spread-pips 2.5
  python scripts/extreme_scalp_backtest.py --synth            # data sintetis, HANYA untuk cek script jalan

CSV: ekspor MT5 (tab: <DATE> <TIME> <OPEN> <HIGH> <LOW> <CLOSE> ...) atau kolom
time,open,high,low,close. Jam dalam data = jam yang Anda pakai untuk --start-hour/--end-hour.

Batasan: simulasi per candle (bukan tick). Jika SL & TP sama-sama tersentuh dalam
satu candle, SL dianggap kena dulu (konservatif). Slippage/requote tidak dimodelkan.
"""
import argparse
import numpy as np
import pandas as pd

PIP = 0.10  # 1 pip emas = $0.10 pada harga


def load_csv(path):
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    if "date" in df and "time" in df:
        df["time"] = pd.to_datetime(df["date"].astype(str) + " " + df["time"].astype(str))
    else:
        df["time"] = pd.to_datetime(df["time"])
    return df[["time", "open", "high", "low", "close"]].sort_values("time").reset_index(drop=True)


def synth(n=60000, seed=1):
    """Random walk dengan pergantian rezim ranging/tren. Hasil tidak bermakna."""
    rng = np.random.default_rng(seed)
    t = pd.date_range("2026-01-05 00:00", periods=n, freq="min")
    drift = np.zeros(n)
    vol = np.zeros(n)
    i = 0
    while i < n:
        L = rng.integers(60, 400)
        trend = rng.random() < 0.3
        drift[i:i + L] = rng.choice([-1, 1]) * 0.012 if trend else 0
        vol[i:i + L] = 0.35 if trend else 0.28
        i += L
    ret = drift + rng.normal(0, 1, n) * vol
    close = 2000 + np.cumsum(ret)
    open_ = np.r_[close[0], close[:-1]]
    wick = np.abs(rng.normal(0, 0.15, (n, 2)))
    high = np.maximum(open_, close) + wick[:, 0]
    low = np.minimum(open_, close) - wick[:, 1]
    return pd.DataFrame(dict(time=t, open=open_, high=high, low=low, close=close))


def rma(s, n):
    return s.ewm(alpha=1 / n, adjust=False).mean()


def indicators(df, a):
    d = df.copy()
    pc = d.close.shift()
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    d["atr"] = rma(tr, 14)
    delta = d.close.diff()
    up, dn = rma(delta.clip(lower=0), a.rsi_period), rma((-delta).clip(lower=0), a.rsi_period)
    d["rsi"] = 100 - 100 / (1 + up / dn.replace(0, np.nan))
    ma = d.close.rolling(a.bb_period).mean()
    sd = d.close.rolling(a.bb_period).std(ddof=0)
    d["bbm"], d["bbu"], d["bbl"] = ma, ma + a.bb_dev * sd, ma - a.bb_dev * sd
    # Donchian dari N candle sebelum candle sinyal
    d["hh"] = d.high.shift(1).rolling(a.donchian).max()
    d["ll"] = d.low.shift(1).rolling(a.donchian).min()
    body = d.close - d.open
    big_up = (body > 1.5 * d.atr).astype(int)
    big_dn = (-body > 1.5 * d.atr).astype(int)
    d["bigup"] = big_up.shift(1).rolling(5).sum()
    d["bigdn"] = big_dn.shift(1).rolling(5).sum()
    # ADX M5 (dipakai ke M1 tanpa look-ahead: nilai M5 terakhir yang sudah tutup)
    m5 = d.set_index("time").resample("5min").agg(dict(high="max", low="min", close="last")).dropna()
    ph, pl, pcl = m5.high.shift(), m5.low.shift(), m5.close.shift()
    upm, dnm = m5.high - ph, pl - m5.low
    pdm = np.where((upm > dnm) & (upm > 0), upm, 0.0)
    mdm = np.where((dnm > upm) & (dnm > 0), dnm, 0.0)
    tr5 = pd.concat([m5.high - m5.low, (m5.high - pcl).abs(), (m5.low - pcl).abs()], axis=1).max(axis=1)
    atr5 = rma(tr5, 14)
    pdi = 100 * rma(pd.Series(pdm, index=m5.index), 14) / atr5
    mdi = 100 * rma(pd.Series(mdm, index=m5.index), 14) / atr5
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    adx = rma(dx.fillna(0), 14)
    adx.index = adx.index + pd.Timedelta(minutes=5)  # tersedia setelah candle M5 tutup
    d["adx"] = adx.reindex(d.time, method="ffill").values
    return d


def run(d, a):
    t = d.time.dt.hour.values
    O, H, L, C = d.open.values, d.high.values, d.low.values, d.close.values
    atr, rsi, bbu, bbl, bbm = d.atr.values, d.rsi.values, d.bbu.values, d.bbl.values, d.bbm.values
    hh, ll, adx = d.hh.values, d.ll.values, d.adx.values
    bigup, bigdn = d.bigup.values, d.bigdn.values
    sp = a.spread_pips * PIP
    trades = []  # (index_exit, hour_entry, mode, pnl_pips)
    n = len(d)
    i = 60
    flips = []
    pos = None
    day_pnl, cur_day, consec, pause_until, ntoday = 0.0, None, 0, -1, 0
    while i < n - 1:
        day = d.time.iloc[i].date()
        if day != cur_day:
            cur_day, day_pnl, consec, ntoday = day, 0.0, 0, 0
        if pos is None:
            ok = (a.start_hour <= t[i] < a.end_hour and i > pause_until and ntoday < a.max_trades_day
                  and day_pnl > -a.daily_loss_pips and not np.isnan(adx[i]) and not np.isnan(rsi[i])
                  and a.min_atr <= atr[i] / PIP <= a.max_atr)
            if ok:
                allow_fade = a.mode in ("fade", "auto") and adx[i] < a.adx_range
                allow_sar = a.mode in ("sar", "auto") and adx[i] >= a.adx_trend
                sig = None
                if allow_fade:
                    rg = H[i] - L[i]
                    if rg > 0:
                        if (H[i] >= hh[i] and H[i] > bbu[i] and rsi[i] > a.rsi_hi and C[i] < hh[i]
                                and (H[i] - max(O[i], C[i])) / rg >= a.wick and bigup[i] < 3):
                            sig = ("fade", -1, H[i] + a.sl_buf * PIP)
                        elif (L[i] <= ll[i] and L[i] < bbl[i] and rsi[i] < a.rsi_lo and C[i] > ll[i]
                              and (min(O[i], C[i]) - L[i]) / rg >= a.wick and bigdn[i] < 3):
                            sig = ("fade", 1, L[i] - a.sl_buf * PIP)
                elif allow_sar:
                    if C[i] > hh[i]:
                        sig = ("sar", 1, None)
                    elif C[i] < ll[i]:
                        sig = ("sar", -1, None)
                if sig:
                    mode, dr, slp = sig
                    entry = O[i + 1] + (sp if dr > 0 else 0.0)  # buy di ask, sell di bid
                    if mode == "fade":
                        sld = abs(entry - slp)
                        if sld > a.sl_max * PIP:
                            i += 1
                            continue
                        sld = max(sld, a.sl_min * PIP)
                        tpp = min(a.tp_max, max(a.tp_min, a.tp_atr * atr[i] / PIP))
                        tpd = tpp * PIP
                        mid = abs(entry - bbm[i])
                        if a.tp_min * PIP < mid < tpd:
                            tpd = mid
                        pos = dict(mode=mode, dir=dr, entry=entry, sl=entry - dr * sld, tp=entry + dr * tpd,
                                   start=i + 1, h=t[i + 1], dist=sld)
                    else:
                        dist = min(a.sar_max, max(a.sar_min, a.sar_atr * atr[i] / PIP)) * PIP
                        pos = dict(mode=mode, dir=dr, entry=entry, sl=entry - dr * dist, tp=None,
                                   start=i + 1, h=t[i + 1], dist=dist)
                    ntoday += 1
                    i += 1
                    continue
            i += 1
            continue

        # ---- kelola posisi pada candle i ----
        dr = pos["dir"]
        exit_p = None
        if dr > 0:  # long: keluar di bid
            if L[i] <= pos["sl"]:
                exit_p, why = pos["sl"], "sl"
            elif pos["tp"] is not None and H[i] >= pos["tp"]:
                exit_p, why = pos["tp"], "tp"
        else:       # short: keluar di ask = bid + spread
            if H[i] + sp >= pos["sl"]:
                exit_p, why = pos["sl"], "sl"
            elif pos["tp"] is not None and L[i] + sp <= pos["tp"]:
                exit_p, why = pos["tp"], "tp"
        if exit_p is None and pos["mode"] == "fade":
            prof_best = (H[i] - pos["entry"]) if dr > 0 else (pos["entry"] - (L[i] + sp))
            if prof_best >= a.be * PIP:
                be = pos["entry"] + dr * PIP
                pos["sl"] = max(pos["sl"], be) if dr > 0 else min(pos["sl"], be)
            if i - pos["start"] + 1 >= a.time_stop:
                cl = C[i] if dr > 0 else C[i] + sp
                if (cl - pos["entry"]) * dr <= 0:
                    exit_p, why = cl, "time"
        if exit_p is None and pos["mode"] == "sar":
            ns = (H[i] - pos["dist"]) if dr > 0 else (L[i] + sp + pos["dist"])
            pos["sl"] = max(pos["sl"], ns) if dr > 0 else min(pos["sl"], ns)
        if exit_p is None:
            i += 1
            continue

        pnl = (exit_p - pos["entry"]) * dr / PIP
        trades.append((i, pos["h"], pos["mode"], pnl, d.time.iloc[i]))
        day_pnl += pnl
        consec = consec + 1 if pnl < 0 else 0
        mode, was_sl = pos["mode"], why == "sl"
        pos = None
        if consec >= a.max_consec:
            pause_until, consec = i + a.pause_min, 0
            i += 1
            continue
        # SAR: balik arah setelah SL
        if mode == "sar" and was_sl and a.mode in ("sar", "auto"):
            flips = [f for f in flips if i - f < 60]
            ok = (a.start_hour <= t[i] < a.end_hour and not np.isnan(adx[i]) and adx[i] >= a.adx_range
                  and a.min_atr <= atr[i] / PIP <= a.max_atr and len(flips) < a.sar_flips_hour)
            if ok:
                ndir = -dr
                dist = min(a.sar_max, max(a.sar_min, a.sar_atr * atr[i] / PIP)) * PIP
                lvl = exit_p
                entry = lvl + (sp if ndir > 0 else 0.0)
                pos = dict(mode="sar", dir=ndir, entry=entry, sl=entry - ndir * dist, tp=None,
                           start=i, h=t[i], dist=dist)
                flips.append(i)
                ntoday += 1
                # candle yang sama: lanjut ke candle berikutnya agar tidak double-count
        i += 1
    return pd.DataFrame(trades, columns=["idx", "hour", "mode", "pips", "time"])


def report(tr, a):
    if tr.empty:
        print("Tidak ada transaksi.")
        return
    w, l = tr[tr.pips > 0].pips, tr[tr.pips <= 0].pips
    eq = tr.pips.cumsum()
    dd = (eq.cummax() - eq).max()
    pf = w.sum() / abs(l.sum()) if len(l) and l.sum() != 0 else float("inf")
    usd = a.lot * 100 * PIP * tr.pips.sum()  # 1 lot = 100 oz; 1 pip = $0.10
    print(f"Mode={a.mode} | transaksi={len(tr)} | winrate={len(w)/len(tr):.1%} | PF={pf:.2f}")
    print(f"Net={tr.pips.sum():.0f} pip (~${usd:,.0f} @ {a.lot} lot) | MaxDD={dd:.0f} pip")
    print(f"Rata2 win={w.mean():.1f} pip | rata2 loss={l.mean():.1f} pip | expectancy={tr.pips.mean():.2f} pip/trade")
    print("Per mode:\n", tr.groupby("mode").pips.agg(["count", "sum", "mean"]).round(2).to_string())
    print("Per jam (net pip):\n", tr.groupby("hour").pips.agg(["count", "sum"]).round(1).T.to_string())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--csv")
    p.add_argument("--synth", action="store_true")
    p.add_argument("--mode", default="auto", choices=["fade", "sar", "auto"])
    p.add_argument("--all", action="store_true", help="jalankan ketiga mode")
    p.add_argument("--spread-pips", type=float, default=2.5)
    p.add_argument("--lot", type=float, default=0.1)
    p.add_argument("--start-hour", type=int, default=9)
    p.add_argument("--end-hour", type=int, default=18)
    p.add_argument("--donchian", type=int, default=20)
    p.add_argument("--bb-period", type=int, default=20)
    p.add_argument("--bb-dev", type=float, default=2.0)
    p.add_argument("--rsi-period", type=int, default=7)
    p.add_argument("--rsi-hi", type=float, default=80)
    p.add_argument("--rsi-lo", type=float, default=20)
    p.add_argument("--wick", type=float, default=0.5)
    p.add_argument("--adx-range", type=float, default=22)
    p.add_argument("--adx-trend", type=float, default=25)
    p.add_argument("--min-atr", type=float, default=4)
    p.add_argument("--max-atr", type=float, default=15)
    p.add_argument("--tp-atr", type=float, default=0.8)
    p.add_argument("--tp-min", type=float, default=10)
    p.add_argument("--tp-max", type=float, default=20)
    p.add_argument("--sl-buf", type=float, default=3)
    p.add_argument("--sl-min", type=float, default=8)
    p.add_argument("--sl-max", type=float, default=25)
    p.add_argument("--be", type=float, default=7)
    p.add_argument("--time-stop", type=int, default=7)
    p.add_argument("--sar-atr", type=float, default=2.0)
    p.add_argument("--sar-min", type=float, default=8)
    p.add_argument("--sar-max", type=float, default=25)
    p.add_argument("--sar-flips-hour", type=int, default=4)
    p.add_argument("--daily-loss-pips", type=float, default=200)
    p.add_argument("--max-consec", type=int, default=3)
    p.add_argument("--pause-min", type=int, default=30)
    p.add_argument("--max-trades-day", type=int, default=15)
    a = p.parse_args()
    if not a.csv and not a.synth:
        p.error("beri --csv atau --synth")
    df = synth() if a.synth else load_csv(a.csv)
    if a.synth:
        print("*** DATA SINTETIS: hasil tidak mencerminkan pasar nyata ***")
    d = indicators(df, a)
    for m in (["fade", "sar", "auto"] if a.all else [a.mode]):
        a.mode = m
        report(run(d, a), a)
        print("-" * 60)
