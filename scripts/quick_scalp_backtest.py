r"""Backtest riset profil quick scalp di data M1 broker (MT5, read-only).

Memutar ulang aturan backend/app/quick_scalp.py per bar M1 tertutup:
entry di open bar berikutnya (BUY di ask, SELL di bid), SL/TP/kunci
profit/time stop disimulasikan per bar M1 (bila SL & TP tersentuh di bar
yang sama dianggap SL: konservatif). Satu posisi per simbol, cooldown
15 menit setelah loss, batas spread dari config/symbols.yaml, filter ATR
regime [0.8, 1.6] seperti risk engine.

Hasil dalam R (1R = jarak SL awal), biaya spread sudah termasuk.

    .venv\Scripts\python.exe scripts\quick_scalp_backtest.py [--days 60]
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.quick_scalp import DEFAULT_PARAMS  # noqa: E402

SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD", "AUDUSD", "USDCAD", "NZDUSD", "EURJPY", "GBPJPY"]


def load_m1(symbol: str, bars: int) -> tuple[pd.DataFrame, float] | None:
    import MetaTrader5 as mt5

    info = mt5.symbol_info(symbol)
    if info is None:
        return None
    mt5.symbol_select(symbol, True)
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M1, 0, min(int(bars), 99999))
    if rates is None or len(rates) == 0:
        return None
    tick = mt5.symbol_info_tick(symbol)
    raw = (tick.time if tick else time.time()) - time.time()
    offset = round(raw / 3600) * 3600
    if abs(raw) > 15 * 3600:  # tick basi (pasar tutup/akhir pekan) -> offset salah; asumsikan GMT+2
        offset = 7200
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"] - offset, unit="s")
    return df.set_index("time")[["open", "high", "low", "close", "spread"]], float(info.point)


def features(m1: pd.DataFrame, pullback: int = 3) -> pd.DataFrame:
    """Fitur per bar M1 tertutup (vektor), sama dengan compute_features."""
    m5 = m1.resample("5min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}
    ).dropna()
    c5 = m5["close"]
    e20 = c5.ewm(span=20, adjust=False).mean()
    e50 = c5.ewm(span=50, adjust=False).mean()
    tr = pd.concat([m5.high - m5.low, (m5.high - c5.shift()).abs(), (m5.low - c5.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    f5 = pd.DataFrame({
        "m5_close": c5, "m5_ema20": e20, "m5_ema50": e50,
        "m5_ema20_slope3": e20 - e20.shift(3), "m5_atr14": atr,
        "atr_ratio": atr / atr.rolling(20).mean(),
        "m5_sep_prev6": (e20 - e50).shift(6),
        "m5_atr_prev24": atr.shift(24),
    })
    # Bar M5 yang tersedia saat bar M1 (open t) tutup di t+1: M5 dengan open+5 <= t+1.
    f5.index = f5.index + pd.Timedelta(minutes=5)
    c1 = m1["close"]
    e9_1 = c1.ewm(span=9, adjust=False).mean()
    e20_1 = c1.ewm(span=20, adjust=False).mean()
    touch_up = (m1["low"] <= e20_1).astype(int).rolling(pullback).max() > 0
    touch_dn = (m1["high"] >= e20_1).astype(int).rolling(pullback).max() > 0
    f1 = pd.DataFrame({
        "m1_open": m1["open"], "m1_close": c1, "m1_ema9": e9_1,
        "touch_up": touch_up, "touch_dn": touch_dn, "spread": m1["spread"],
    })
    f1["avail"] = f1.index + pd.Timedelta(minutes=1)
    merged = pd.merge_asof(f1.reset_index().sort_values("avail"), f5.reset_index().rename(columns={"time": "t5"}),
                           left_on="avail", right_on="t5", direction="backward")
    return merged.set_index("time")


def signals(f: pd.DataFrame, p: dict, point: float, max_spread_pts: float) -> pd.DataFrame:
    hour = f.index.hour
    up = (f.m5_ema20 > f.m5_ema50) & (f.m5_close > f.m5_ema20) & (f.m5_ema20_slope3 > 0)
    dn = (f.m5_ema20 < f.m5_ema50) & (f.m5_close < f.m5_ema20) & (f.m5_ema20_slope3 < 0)
    bull = (f.m1_close > f.m1_open) & (f.m1_close > f.m1_ema9)
    bear = (f.m1_close < f.m1_open) & (f.m1_close < f.m1_ema9)
    buy = up & f.touch_up & bull
    sell = dn & f.touch_dn & bear
    ok = (hour >= p["session_start_utc_hour"]) & (hour < p["session_end_utc_hour"]) & (f.m5_atr14 > 0)
    tp = p["tp_atr_mult"] * f.m5_atr14
    ok &= tp >= p["min_tp_spread_multiple"] * f.spread * point
    ok &= f.spread <= max_spread_pts
    ok &= (f.atr_ratio >= 0.8) & (f.atr_ratio <= 1.6)
    out = f[(buy | sell) & ok].copy()
    out["direction"] = np.where(buy[(buy | sell) & ok], "BUY", "SELL")
    return out


def simulate(m1: pd.DataFrame, sig: pd.DataFrame, p: dict, point: float) -> list[dict]:
    o, h, l, c = (m1[k].to_numpy() for k in ("open", "high", "low", "close"))
    spr = m1["spread"].to_numpy() * point
    idx = {t: i for i, t in enumerate(m1.index)}
    trades: list[dict] = []
    busy_until = -1
    cooldown_until = pd.Timestamp.min
    for t, row in sig.iterrows():
        i = idx.get(t)
        if i is None or i + 1 >= len(o) or i + 1 <= busy_until or t < cooldown_until:
            continue
        atr = row.m5_atr14
        tp_d, sl_d = p["tp_atr_mult"] * atr, p["sl_atr_mult"] * atr
        j = i + 1
        buy = row.direction == "BUY"
        entry = o[j] + (spr[j] if buy else 0.0)
        sl = entry - sl_d if buy else entry + sl_d
        tpp = entry + tp_d if buy else entry - tp_d
        lock_at = p["lock_at_tp_fraction"] * tp_d
        locked = False
        exit_px, reason, k = None, "", j
        for k in range(j, min(j + int(p["hard_time_stop_minutes"]) + 1, len(o))):
            # harga yang relevan untuk menutup: BUY keluar di bid, SELL di ask
            hi = h[k] + (0 if buy else spr[k])
            lo = l[k] + (0 if buy else spr[k])
            cl = c[k] + (0 if buy else spr[k])
            if buy:
                if lo <= sl:
                    exit_px, reason = sl, "sl" if not locked else "lock"
                    break
                if hi >= tpp:
                    exit_px, reason = tpp, "tp"
                    break
                if not locked and hi - entry >= lock_at:
                    locked, sl = True, entry + p["lock_buffer_tp_fraction"] * tp_d
            else:
                if hi >= sl:
                    exit_px, reason = sl, "sl" if not locked else "lock"
                    break
                if lo <= tpp:
                    exit_px, reason = tpp, "tp"
                    break
                if not locked and entry - lo >= lock_at:
                    locked, sl = True, entry - p["lock_buffer_tp_fraction"] * tp_d
            age = k - j + 1
            prog = ((cl - entry) if buy else (entry - cl)) / sl_d
            if age >= p["hard_time_stop_minutes"]:
                exit_px, reason = cl, "hard_time"
                break
            if age >= p["time_stop_minutes"] and prog < 0.35:
                exit_px, reason = cl, "time"
                break
        if exit_px is None:
            continue
        r = ((exit_px - entry) if buy else (entry - exit_px)) / sl_d
        trades.append({"time": t, "dir": row.direction, "r": r, "reason": reason})
        busy_until = k
        if r < 0:
            cooldown_until = m1.index[k] + pd.Timedelta(minutes=15)
    return trades


def summarize(trades: list[dict]) -> dict:
    if not trades:
        return {"n": 0, "wr": 0.0, "exp": 0.0, "sum": 0.0, "pf": 0.0, "full_sl": 0, "maxdd": 0.0}
    r = np.array([t["r"] for t in trades])
    wins, losses = r[r > 0], r[r < 0]
    eq = np.cumsum(r)
    dd = float(np.max(np.maximum.accumulate(eq) - eq)) if len(eq) else 0.0
    return {
        "n": len(r), "wr": float((r > 0).mean() * 100), "exp": float(r.mean()), "sum": float(r.sum()),
        "pf": float(wins.sum() / -losses.sum()) if len(losses) else float("inf"),
        "full_sl": int(sum(1 for t in trades if t["reason"] == "sl")), "maxdd": dd,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=69, help="maks ~69 hari (99999 bar M1)")
    args = ap.parse_args()
    import MetaTrader5 as mt5

    if not mt5.initialize():
        raise SystemExit("MT5 tidak bisa diinisialisasi")
    cfg = yaml.safe_load((ROOT / "config" / "symbols.yaml").read_text(encoding="utf-8"))["symbols"]
    bars = args.days * 1440
    data = {}
    for s in SYMBOLS:
        got = load_m1(s, bars)
        if got:
            data[s] = got
    mt5.shutdown()

    variants = {
        "1.2/0.35 + kunci (aktif)": dict(DEFAULT_PARAMS),
        "1.2/0.35 tanpa kunci": dict(DEFAULT_PARAMS, lock_at_tp_fraction=9.0),
        "0.9/0.45 + kunci": dict(DEFAULT_PARAMS, sl_atr_mult=0.9, tp_atr_mult=0.45),
        "1.0/0.5 + kunci": dict(DEFAULT_PARAMS, sl_atr_mult=1.0, tp_atr_mult=0.5),
        "1.2/0.35 tanpa spread": dict(DEFAULT_PARAMS, _zero_spread=True),
    }
    first = min(df.index[0] for df, _ in data.values())
    last = max(df.index[-1] for df, _ in data.values())
    mid = first + (last - first) / 2
    print(f"Data {first:%Y-%m-%d} s/d {last:%Y-%m-%d} ({len(data)} simbol); paruh 2 mulai {mid:%Y-%m-%d}")
    feats = {s: features(df) for s, (df, _) in data.items()}
    for name, p in variants.items():
        all_trades = []
        for s, (df, point) in data.items():
            sig = signals(feats[s], p, point, float(cfg.get(s, {}).get("max_spread_points", 30)))
            sim_df = df.assign(spread=0) if p.get("_zero_spread") else df
            for t in simulate(sim_df, sig, p, point):
                t["symbol"] = s
                all_trades.append(t)
        tot = summarize(all_trades)
        h1 = summarize([t for t in all_trades if t["time"] < mid])
        h2 = summarize([t for t in all_trades if t["time"] >= mid])
        print(f"{name:28s} n={tot['n']:4d} WR={tot['wr']:5.1f}% exp={tot['exp']:+.3f}R sum={tot['sum']:+6.1f}R "
              f"PF={tot['pf']:.2f} SLpenuh={tot['full_sl']:3d} maxDD={tot['maxdd']:.1f}R | "
              f"paruh1 {h1['exp']:+.3f}R (n={h1['n']}) paruh2 {h2['exp']:+.3f}R (n={h2['n']})")
        if name.endswith("(aktif)"):
            by = pd.DataFrame(all_trades).groupby("symbol")["r"].agg(["count", "mean", "sum"]).round(3)
            print(by.to_string())


if __name__ == "__main__":
    main()
