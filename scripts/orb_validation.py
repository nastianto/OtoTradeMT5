"""Validasi out-of-sample ORB60 RR3 TS4h dari bar M5 (riset terisolasi).

Tidak menyentuh jalur live: read-only ke cache harga, tanpa order_send,
tanpa perubahan config. Menghasilkan docs/ORB_VALIDATION.md.

Aturan yang dibekukan (sama dengan uji ORB sebelumnya, hanya resolusi
opening range yang dipindah ke M5 supaya cakupan data lebih panjang):
  - Sesi London 07:00-16:00 UTC, New York 13:00-21:00 UTC.
  - Opening range = 12 bar M5 pertama (60 menit).
  - Filter lebar range: 0.2 .. 1.5 x ATR H1.
  - Breakout: close M5 pertama melewati batas range + 0.2 x ATR M5.
  - Stop: sisi seberang range + buffer, harus 0.5 .. 2.0 x ATR M5.
  - Target: 3R, time stop 4 jam, satu trade per simbol/sesi/hari.
  - Biaya: spread bar entry x point / jarak SL, dalam satuan R.
"""
from __future__ import annotations

import json
import pickle
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean, median

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "walkforward_cache"
OUT_MD = ROOT / "docs" / "ORB_VALIDATION.md"
OUT_JSON = ROOT / "data" / "orb_validation.json"

SESSIONS = {"london": ("07:00", "16:00"), "new_york": ("13:00", "21:00")}
WIDTH_MIN = 60
RR = 3.0
TIME_STOP_H = 4
BUFFER_ATR = 0.2
WIDTH_MIN_ATR = 0.2
WIDTH_MAX_ATR = 1.5
SL_MIN_ATR = 0.5
SL_MAX_ATR = 2.0
PLACEBO_ITERS = 200
PLACEBO_SEED = 20261207
SHIFTS = (-60, -30, 0, 30, 60)


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    h, l, c = df["high"], df["low"], df["close"]
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def load(symbol: str, suffix: str) -> pd.DataFrame | None:
    path = CACHE / f"{symbol}_{suffix}.pkl"
    if not path.exists():
        return None
    with path.open("rb") as fh:
        df = pickle.load(fh)
    return df.sort_index()


def points() -> dict[str, float]:
    """Ukuran point per simbol dari terminal MT5 (fallback heuristik)."""
    out: dict[str, float] = {}
    try:
        import MetaTrader5 as mt5

        mt5.initialize()
        for sym in symbols():
            info = mt5.symbol_info(sym)
            if info is not None:
                out[sym] = float(info.point)
        mt5.shutdown()
    except Exception:  # noqa: BLE001
        pass
    return out


def symbols() -> list[str]:
    seen: list[str] = []
    for p in sorted(CACHE.glob("*_M5_50000.pkl")):
        name = p.name[: -len("_M5_50000.pkl")]
        if (CACHE / f"{name}_H1_20000.pkl").exists():
            seen.append(name)
    return seen


def epochs(index: pd.DatetimeIndex) -> np.ndarray:
    """Detik epoch UTC dari index apa pun resolusinya (ns/us/ms)."""
    idx = index.tz_convert("UTC").tz_localize(None) if index.tz is not None else index
    return idx.to_numpy().astype("datetime64[s]").astype("int64")


def session_epochs(day, hhmm: str, shift_min: int) -> int:
    hh, mm = (int(x) for x in hhmm.split(":"))
    dt = datetime(day.year, day.month, day.day, hh, mm, tzinfo=timezone.utc) + timedelta(minutes=shift_min)
    return int(dt.timestamp())


def simulate(arr: dict, entry_idx: int, direction: str, stop: float, target: float,
             deadline: int, rr: float) -> tuple[float, str]:
    """Kembalikan (R kotor, alasan keluar). SL didahulukan bila satu bar menyentuh keduanya."""
    entry = float(arr["open"][entry_idx])
    times = arr["times"]
    hi, lo, cl = arr["high"], arr["low"], arr["close"]
    sl_dist = abs(entry - stop)
    if sl_dist <= 0:
        return 0.0, "invalid"
    k = entry_idx
    n = len(times)
    last_close = entry
    while k < n and times[k] < deadline:
        if direction == "BUY":
            if lo[k] <= stop:
                return -1.0, "sl"
            if hi[k] >= target:
                return rr, "tp"
        else:
            if hi[k] >= stop:
                return -1.0, "sl"
            if lo[k] <= target:
                return rr, "tp"
        last_close = float(cl[k])
        k += 1
    r = (last_close - entry) / sl_dist if direction == "BUY" else (entry - last_close) / sl_dist
    return float(r), "time_stop"


def run_symbol(sym: str, point: float, shift_min: int = 0) -> tuple[list[dict], list[dict], Counter]:
    m5 = load(sym, "M5_50000")
    h1 = load(sym, "H1_20000")
    if m5 is None or h1 is None or m5.empty or h1.empty:
        return [], [], Counter({"no_data": 1})
    m5 = m5.copy()
    h1 = h1.copy()
    m5["atr"] = atr(m5)
    h1["atr"] = atr(h1)
    arr = {
        "times": epochs(m5.index),
        "open": m5["open"].to_numpy(float),
        "high": m5["high"].to_numpy(float),
        "low": m5["low"].to_numpy(float),
        "close": m5["close"].to_numpy(float),
        "spread": m5["spread"].to_numpy(float),
        "atr": m5["atr"].to_numpy(float),
    }
    h1_times = epochs(h1.index)
    h1_atr = h1["atr"].to_numpy(float)

    trades: list[dict] = []
    candidates: list[dict] = []
    rej: Counter = Counter()

    first_day = m5.index[0].date()
    last_day = m5.index[-1].date()
    day = first_day
    while day <= last_day:
        for sess, (start_s, end_s) in SESSIONS.items():
            s0 = session_epochs(day, start_s, shift_min)
            s1 = session_epochs(day, end_s, shift_min)
            h1_idx = int(np.searchsorted(h1_times, s0, side="right") - 1)
            if h1_idx < 20:
                rej["h1_warmup"] += 1
                continue
            a_h1 = float(h1_atr[h1_idx])
            if not np.isfinite(a_h1) or a_h1 <= 0:
                rej["h1_atr_missing"] += 1
                continue
            j0 = int(np.searchsorted(arr["times"], s0, side="left"))
            j_or_end = j0 + 12
            if j_or_end >= len(arr["times"]) or int(arr["times"][j0]) != s0:
                rej["range_incomplete"] += 1
                continue
            if int(arr["times"][j_or_end - 1]) != s0 + 11 * 300:
                rej["range_incomplete"] += 1
                continue
            or_high = float(np.max(arr["high"][j0:j_or_end]))
            or_low = float(np.min(arr["low"][j0:j_or_end]))
            width = or_high - or_low
            if width > WIDTH_MAX_ATR * a_h1 or width < WIDTH_MIN_ATR * a_h1:
                rej["range_width_filter"] += 1
                continue
            j_end = int(np.searchsorted(arr["times"], s1, side="left"))
            traded = False
            for j in range(j_or_end, j_end - 1):
                a5 = float(arr["atr"][j])
                if not np.isfinite(a5) or a5 <= 0:
                    continue
                buf = BUFFER_ATR * a5
                close = float(arr["close"][j])
                if close > or_high + buf:
                    direction, stop = "BUY", or_low - buf
                elif close < or_low - buf:
                    direction, stop = "SELL", or_high + buf
                else:
                    continue
                entry_idx = j + 1
                entry = float(arr["open"][entry_idx])
                sl_dist = abs(entry - stop)
                if sl_dist < SL_MIN_ATR * a5 or sl_dist > SL_MAX_ATR * a5:
                    continue
                target = entry + RR * sl_dist if direction == "BUY" else entry - RR * sl_dist
                deadline = int(arr["times"][entry_idx]) + TIME_STOP_H * 3600
                r_gross, reason = simulate(arr, entry_idx, direction, stop, target, deadline, RR)
                spread_price = float(arr["spread"][j]) * point
                cost_r = spread_price / sl_dist if sl_dist > 0 else 0.0
                trades.append({
                    "symbol": sym, "session": sess, "direction": direction,
                    "day": str(day), "month": str(day)[:7],
                    "entry_time": str(pd.Timestamp(int(arr["times"][entry_idx]), unit="s", tz="UTC")),
                    "sl_pips_price": sl_dist, "r_gross": r_gross,
                    "cost_r": cost_r, "r_net": r_gross - cost_r,
                    "r_net2": r_gross - 2 * cost_r, "exit": reason,
                })
                candidates.append({
                    "sym": sym, "j0": j_or_end, "j_end": j_end,
                    "atr": a5, "point": point, "session": sess, "day": str(day),
                })
                traded = True
                break
            if not traded:
                rej["no_breakout_passing_stop"] += 1
        day = day + timedelta(days=1)
    return trades, candidates, rej


def load_arrays(sym: str) -> dict | None:
    m5 = load(sym, "M5_50000")
    if m5 is None or m5.empty:
        return None
    m5 = m5.copy()
    m5["atr"] = atr(m5)
    return {
        "times": epochs(m5.index),
        "open": m5["open"].to_numpy(float),
        "high": m5["high"].to_numpy(float),
        "low": m5["low"].to_numpy(float),
        "close": m5["close"].to_numpy(float),
        "spread": m5["spread"].to_numpy(float),
        "atr": m5["atr"].to_numpy(float),
    }


def placebo(candidates: list[dict], arrays: dict[str, dict], iters: int, seed: int) -> dict:
    """Entry waktu dan arah acak di dalam sesi, aturan exit identik."""
    rng = np.random.default_rng(seed)
    evs: list[float] = []
    for _ in range(iters):
        total = 0.0
        n = 0
        for c in candidates:
            arr = arrays.get(c["sym"])
            if arr is None:
                continue
            j0, j_end = c["j0"], c["j_end"] - 1
            if j_end <= j0:
                continue
            j = int(rng.integers(j0, j_end))
            direction = "BUY" if rng.random() < 0.5 else "SELL"
            a5 = float(arr["atr"][j]) if np.isfinite(arr["atr"][j]) else float(c["atr"])
            if a5 <= 0:
                continue
            entry_idx = j + 1
            entry = float(arr["open"][entry_idx])
            sl_dist = 1.0 * a5
            stop = entry - sl_dist if direction == "BUY" else entry + sl_dist
            target = entry + RR * sl_dist if direction == "BUY" else entry - RR * sl_dist
            deadline = int(arr["times"][entry_idx]) + TIME_STOP_H * 3600
            r_gross, _ = simulate(arr, entry_idx, direction, stop, target, deadline, RR)
            cost_r = float(arr["spread"][j]) * c["point"] / sl_dist if sl_dist > 0 else 0.0
            total += r_gross - cost_r
            n += 1
        if n:
            evs.append(total / n)
    evs_sorted = sorted(evs)
    return {
        "iters": len(evs_sorted),
        "mean_ev": mean(evs_sorted) if evs_sorted else 0.0,
        "p05": evs_sorted[int(0.05 * (len(evs_sorted) - 1))] if evs_sorted else 0.0,
        "p50": evs_sorted[int(0.50 * (len(evs_sorted) - 1))] if evs_sorted else 0.0,
        "p95": evs_sorted[int(0.95 * (len(evs_sorted) - 1))] if evs_sorted else 0.0,
        "max": evs_sorted[-1] if evs_sorted else 0.0,
        "min": evs_sorted[0] if evs_sorted else 0.0,
        "raw": evs_sorted,
    }


def percentile_of(value: float, distribution: list[float]) -> float:
    if not distribution:
        return 0.0
    below = sum(1 for x in distribution if x <= value)
    return 100.0 * below / len(distribution)


def summarize(trades: list[dict]) -> dict:
    if not trades:
        return {"n": 0}
    r = np.array([t["r_net"] for t in trades], float)
    r2 = np.array([t["r_net2"] for t in trades], float)
    wins = int((r > 0).sum())
    equity = np.cumsum(r)
    peak = np.maximum.accumulate(np.concatenate([[0.0], equity]))
    dd = float(np.max(peak - np.concatenate([[0.0], equity])))
    return {
        "n": len(trades),
        "win_rate": wins / len(trades),
        "avg_r": float(r.mean()),
        "avg_r_2x_cost": float(r2.mean()),
        "total_r": float(r.sum()),
        "max_dd_r": dd,
        "exits": dict(Counter(t["exit"] for t in trades)),
        "avg_cost_r": float(np.mean([t["cost_r"] for t in trades])),
    }


def group(trades: list[dict], key: str) -> dict:
    buckets: dict[str, list[dict]] = defaultdict(list)
    for t in trades:
        buckets[t[key]].append(t)
    return {k: summarize(v) for k, v in sorted(buckets.items())}


def main() -> None:
    all_syms = symbols()
    syms = list(all_syms)
    pts = points()
    if pts:
        # Simbol tanpa symbol_info (delisted/berganti nama) punya cache basi:
        # point-nya tidak bisa diverifikasi, jadi dikeluarkan.
        syms = [s for s in all_syms if s in pts]
    excluded_syms = [s for s in all_syms if s not in syms]
    fallback = {"EURUSD": 1e-5, "GBPUSD": 1e-5, "AUDUSD": 1e-5, "NZDUSD": 1e-5,
                "USDCAD": 1e-5, "USDJPY": 1e-3, "EURJPY": 1e-3, "GBPJPY": 1e-3,
                "XAUUSD": 0.01, "XAGUSD": 0.001, "DE40": 0.1, "US30": 0.1}
    all_trades: list[dict] = []
    all_cands: list[dict] = []
    rej_total: Counter = Counter()
    for sym in syms:
        point = pts.get(sym) or fallback.get(sym) or 1e-5
        trades, cands, rej = run_symbol(sym, point, 0)
        all_trades.extend(trades)
        all_cands.extend(cands)
        rej_total.update(rej)

    arrays = {s: load_arrays(s) for s in syms}
    base = summarize(all_trades)
    plac = placebo(all_cands, arrays, PLACEBO_ITERS, PLACEBO_SEED)
    pct = percentile_of(base.get("avg_r", 0.0), plac["raw"])

    shifts: dict[str, dict] = {}
    for sh in SHIFTS:
        if sh == 0:
            shifts["0"] = base
            continue
        tr: list[dict] = []
        for sym in syms:
            point = pts.get(sym) or fallback.get(sym) or 1e-5
            t, _c, _r = run_symbol(sym, point, sh)
            tr.extend(t)
        shifts[str(sh)] = summarize(tr)

    per_month = group(all_trades, "month")
    per_symbol = group(all_trades, "symbol")
    per_session = group(all_trades, "session")

    verdict = "TIDAK LAYAK"
    total_r = base.get("total_r", 0.0) or 0.0
    top_symbol = ""
    top_r = 0.0
    for name, s in per_symbol.items():
        if abs(s.get("total_r", 0.0)) > abs(top_r):
            top_r = s.get("total_r", 0.0)
            top_symbol = name
    concentration = abs(top_r) / abs(total_r) if total_r else 0.0
    if base.get("n", 0) < 100:
        verdict = "TIDAK KONKLUSIF (sampel di bawah 100)"
    elif base.get("avg_r", -1) <= 0:
        verdict = "TIDAK LAYAK (EV tidak positif)"
    elif base.get("avg_r_2x_cost", -1) <= 0:
        verdict = "TIDAK LAYAK (tidak tahan biaya dua kali lipat)"
    elif concentration >= 0.5:
        verdict = f"TIDAK LAYAK (hasil ditopang satu simbol: {top_symbol})"
    elif pct >= 95:
        verdict = "LAYAK UJI FORWARD"
    else:
        verdict = "TIDAK LAYAK (tidak mengalahkan plasebo)"

    payload = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "rules": {
            "opening_range": "12 bar M5 (60 menit)",
            "sessions": SESSIONS,
            "rr": RR,
            "time_stop_h": TIME_STOP_H,
            "buffer_atr": BUFFER_ATR,
            "width_filter_atr_h1": [WIDTH_MIN_ATR, WIDTH_MAX_ATR],
            "sl_clamp_atr_m5": [SL_MIN_ATR, SL_MAX_ATR],
        },
        "symbols": syms,
        "points": {s: pts.get(s) or fallback.get(s) or 1e-5 for s in syms},
        "base": base,
        "placebo": {k: v for k, v in plac.items() if k != "raw"},
        "real_ev_percentile_vs_placebo": pct,
        "shifts": shifts,
        "per_month": per_month,
        "per_symbol": per_symbol,
        "per_session": per_session,
        "rejections": dict(rej_total),
        "verdict": verdict,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    lines: list[str] = []
    lines.append("# Validasi Out-of-Sample ORB60 (M5, RR3, TS 4 jam)\n")
    lines.append(f"Dibuat: {payload['generated']}\n")
    lines.append("Riset terisolasi. Tidak ada order, tidak ada perubahan config live.\n")
    lines.append("## Aturan\n")
    lines.append("- Opening range: 12 bar M5 (60 menit) pertama sesi.")
    lines.append("- Sesi: London 07:00-16:00 UTC, New York 13:00-21:00 UTC.")
    lines.append("- Breakout: close M5 pertama melewati batas range + 0.2 x ATR M5.")
    lines.append("- Filter lebar range: 0.2 .. 1.5 x ATR H1.")
    lines.append("- Stop: sisi seberang range, wajib 0.5 .. 2.0 x ATR M5.")
    lines.append("- Target 3R, time stop 4 jam, satu trade per simbol/sesi/hari.")
    lines.append("- Biaya: spread bar entry dalam satuan R.\n")
    lines.append("## Hasil utama\n")
    if base.get("n"):
        lines.append("| Metrik | Nilai |")
        lines.append("|---|---|")
        lines.append(f"| Trade | {base['n']} |")
        lines.append(f"| Win rate | {base['win_rate']*100:.2f}% |")
        lines.append(f"| Avg R setelah biaya | {base['avg_r']:.4f}R |")
        lines.append(f"| Avg R biaya 2x | {base['avg_r_2x_cost']:.4f}R |")
        lines.append(f"| Total R | {base['total_r']:.2f}R |")
        lines.append(f"| Max drawdown | {base['max_dd_r']:.2f}R |")
        lines.append(f"| Rata-rata biaya | {base['avg_cost_r']:.4f}R |")
        lines.append(f"| Distribusi exit | {base['exits']} |")
    else:
        lines.append("Tidak ada trade.")
    lines.append("\n## Uji plasebo (entry waktu dan arah acak, exit identik)\n")
    lines.append(f"- Iterasi: {plac['iters']}")
    lines.append(f"- Rata-rata EV plasebo: {plac['mean_ev']:.4f}R")
    lines.append(f"- Persentil 5 / 50 / 95: {plac['p05']:.4f} / {plac['p50']:.4f} / {plac['p95']:.4f}")
    lines.append(f"- EV nyata berada di persentil **{pct:.1f}** dari distribusi plasebo")
    lines.append(f"- Min / max plasebo: {plac['min']:.4f} / {plac['max']:.4f}\n")
    lines.append("## Uji geser jam sesi\n")
    lines.append("| Geser (menit) | Trade | Win rate | Avg R |")
    lines.append("|---|---|---|---|")
    for k in ("-60", "-30", "0", "30", "60"):
        s = shifts.get(k, {})
        if not s or not s.get("n"):
            lines.append(f"| {k} | 0 | - | - |")
        else:
            lines.append(f"| {k} | {s['n']} | {s['win_rate']*100:.1f}% | {s['avg_r']:.4f}R |")
    lines.append("\n## Per bulan\n")
    lines.append("| Bulan | Trade | Win rate | Avg R | Max DD |")
    lines.append("|---|---|---|---|---|")
    for k, s in per_month.items():
        lines.append(f"| {k} | {s['n']} | {s['win_rate']*100:.1f}% | {s['avg_r']:.4f}R | {s['max_dd_r']:.2f}R |")
    lines.append("\n## Per sesi\n")
    lines.append("| Sesi | Trade | Win rate | Avg R |")
    lines.append("|---|---|---|---|")
    for k, s in per_session.items():
        lines.append(f"| {k} | {s['n']} | {s['win_rate']*100:.1f}% | {s['avg_r']:.4f}R |")
    lines.append("\n## Per simbol\n")
    lines.append("| Simbol | Trade | Win rate | Avg R |")
    lines.append("|---|---|---|---|")
    for k, s in per_symbol.items():
        lines.append(f"| {k} | {s['n']} | {s['win_rate']*100:.1f}% | {s['avg_r']:.4f}R |")
    lines.append("\n## Penolakan\n")
    for k, v in rej_total.most_common():
        lines.append(f"- {k}: {v}")
    lines.append("\n## Konsentrasi hasil\n")
    if base.get("n") and per_symbol:
        contrib = sorted(
            ((k, s.get("total_r", 0.0), s.get("n", 0)) for k, s in per_symbol.items()),
            key=lambda x: abs(x[1]), reverse=True,
        )
        top_name, top_total, top_n = contrib[0]
        rest_n = base["n"] - top_n
        rest_r = base["total_r"] - top_total
        rest_avg = rest_r / rest_n if rest_n else 0.0
        lines.append(f"Total {base['total_r']:.2f}R tidak tersebar merata. Kontributor terbesar: "
                     f"{top_name} {top_n} trade x {top_total / top_n:.3f}R = {top_total:.2f}R.")
        lines.append(f"Tanpa {top_name}: {rest_n} trade, rata-rata **{rest_avg:.4f}R per trade** "
                     f"(total {rest_r:.2f}R).")
        if base["total_r"] and abs(top_total) / abs(base["total_r"]) >= 0.5:
            lines.append(f"Artinya hasil agregat ditopang satu simbol dengan sampel kecil, "
                         f"bukan keunggulan yang menyebar.")
        excluded = excluded_syms
        if excluded:
            lines.append(f"Simbol dikeluarkan karena `symbol_info` kosong: {', '.join(excluded)}.")
        months = list(per_month.items())
        if months:
            worst = min(months, key=lambda kv: kv[1].get("avg_r", 0.0))
            best = max(months, key=lambda kv: kv[1].get("avg_r", 0.0))
            lines.append(f"Stabilitas per bulan tidak konsisten: {worst[0]} "
                         f"{worst[1].get('avg_r', 0.0):.3f}R, {best[0]} "
                         f"{best[1].get('avg_r', 0.0):.3f}R.")
    lines.append("\n## Kesimpulan\n")
    lines.append(f"**{verdict}**\n")
    lines.append("Catatan metodologi: satu sel grid dipilih dari uji sebelumnya, sehingga hasil ini "
                 "tetap harus dibaca sebagai hipotesis. Plasebo dan uji geser jam dipakai untuk "
                 "mendeteksi artefak, bukan untuk membuktikan keunggulan. Backtest bukan jaminan "
                 "masa depan; slippage dan spread broker bisa lebih buruk dari data historis.")
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({
        "verdict": verdict,
        "base": {k: v for k, v in base.items()},
        "placebo": {k: v for k, v in plac.items() if k != "raw"},
        "percentile": round(pct, 2),
        "shifts": {k: {"n": v.get("n"), "avg_r": v.get("avg_r")} for k, v in shifts.items()},
    }, indent=2, default=str))


if __name__ == "__main__":
    main()
