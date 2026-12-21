from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .utils import utc_iso


def ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False).mean()


def sma(series: pd.Series, period: int) -> pd.Series:
    return series.rolling(period).mean()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return (100 - (100 / (1 + rs))).fillna(50)


def williams_r(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"].rolling(period).max()
    low = df["low"].rolling(period).min()
    close = df["close"]
    rng = (high - low).replace(0, np.nan)
    return ((high - close) / rng * -100).fillna(-50)


def macd(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    line = ema(series, fast) - ema(series, slow)
    sig = ema(line, signal)
    hist = line - sig
    return line, sig, hist


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"]
    low = df["low"]
    close = df["close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [(high - low), (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False).mean()


def adx(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"]
    low = df["low"]
    up = high.diff()
    down = -low.diff()
    plus_dm = np.where((up > down) & (up > 0), up, 0.0)
    minus_dm = np.where((down > up) & (down > 0), down, 0.0)
    tr = pd.concat(
        [
            high - low,
            (high - high.shift(1)).abs(),
            (low - low.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr_s = tr.ewm(alpha=1 / period, adjust=False).mean()
    plus_di = 100 * pd.Series(plus_dm, index=df.index).ewm(alpha=1 / period, adjust=False).mean() / atr_s
    minus_di = 100 * pd.Series(minus_dm, index=df.index).ewm(alpha=1 / period, adjust=False).mean() / atr_s
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return dx.ewm(alpha=1 / period, adjust=False).mean().fillna(0)


def swing_points(df: pd.DataFrame, left: int = 2, right: int = 2) -> dict[str, list[dict]]:
    highs: list[dict] = []
    lows: list[dict] = []
    if len(df) < left + right + 2:
        return {"highs": highs, "lows": lows}
    h = df["high"].to_numpy()
    l = df["low"].to_numpy()
    for i in range(left, len(df) - right):
        window_h = h[i - left : i + right + 1]
        window_l = l[i - left : i + right + 1]
        if h[i] == window_h.max() and np.sum(window_h == h[i]) == 1:
            highs.append({"index": int(i), "price": float(h[i]), "time": utc_iso(df.index[i].to_pydatetime())})
        if l[i] == window_l.min() and np.sum(window_l == l[i]) == 1:
            lows.append({"index": int(i), "price": float(l[i]), "time": utc_iso(df.index[i].to_pydatetime())})
    return {"highs": highs[-6:], "lows": lows[-6:]}


def structure_from_swings(swings: dict[str, list[dict]]) -> dict[str, Any]:
    highs = [x["price"] for x in swings.get("highs", [])]
    lows = [x["price"] for x in swings.get("lows", [])]
    hh = len(highs) >= 2 and highs[-1] > highs[-2]
    hl = len(lows) >= 2 and lows[-1] > lows[-2]
    lh = len(highs) >= 2 and highs[-1] < highs[-2]
    ll = len(lows) >= 2 and lows[-1] < lows[-2]
    if hh and hl:
        label = "bullish_structure"
    elif lh and ll:
        label = "bearish_structure"
    else:
        label = "range_or_transition"
    # BOS / CHoCH detection against the previous swing extreme.
    bos = "none"
    choch = "none"
    if len(highs) >= 2 and len(lows) >= 2:
        prev_high = highs[-2]
        prev_low = lows[-2]
        last_high = highs[-1]
        last_low = lows[-1]
        # Bullish BOS: close above previous swing high in an uptrend.
        if last_high > prev_high and hl:
            bos = "bullish_bos"
        # Bearish BOS: close below previous swing low in a downtrend.
        elif last_low < prev_low and lh:
            bos = "bearish_bos"
        # CHoCH: structure break against the prevailing trend.
        if lh and hl:
            choch = "bullish_choch"
        elif hh and ll:
            choch = "bearish_choch"
    # Next swing targets (where price is likely to reach).
    next_target_up = None
    next_target_down = None
    if len(highs) >= 1:
        next_target_up = highs[-1]
    if len(lows) >= 1:
        next_target_down = lows[-1]
    return {
        "label": label,
        "higher_highs": hh,
        "higher_lows": hl,
        "lower_highs": lh,
        "lower_lows": ll,
        "last_high": highs[-1] if highs else None,
        "last_low": lows[-1] if lows else None,
        "prev_high": highs[-2] if len(highs) >= 2 else None,
        "prev_low": lows[-2] if len(lows) >= 2 else None,
        "bos": bos,
        "choch": choch,
        "next_target_up": next_target_up,
        "next_target_down": next_target_down,
    }


def fibonacci_levels(swing_high: float, swing_low: float) -> dict[str, float]:
    """Fibonacci retracement/extension levels between two swing extremes."""
    diff = swing_high - swing_low
    if diff == 0:
        return {}
    levels = {
        "0.0": swing_low,
        "0.236": swing_low + diff * 0.236,
        "0.382": swing_low + diff * 0.382,
        "0.5": swing_low + diff * 0.5,
        "0.618": swing_low + diff * 0.618,
        "0.786": swing_low + diff * 0.786,
        "1.0": swing_high,
        "1.272": swing_high + diff * 0.272,
        "1.618": swing_high + diff * 0.618,
    }
    return {k: round(v, 6) for k, v in levels.items()}


def cluster_levels(levels: list[float], atr_value: float, max_levels: int = 4) -> list[float]:
    if not levels:
        return []
    if not levels:
        return []
    tolerance = max(atr_value * 0.4, 1e-9)
    levels = sorted(levels)
    clusters: list[list[float]] = []
    for price in levels:
        if clusters and abs(price - np.mean(clusters[-1])) <= tolerance:
            clusters[-1].append(price)
        else:
            clusters.append([price])
    merged = [float(np.mean(c)) for c in clusters]
    # Prefer clusters with more touches, then closest to current price.
    merged.sort(key=lambda x: -sum(1 for p in levels if abs(p - x) <= tolerance))
    return merged[:max_levels]


def candle_patterns(df: pd.DataFrame, lookback: int = 12) -> list[dict]:
    out: list[dict] = []
    if len(df) < 3:
        return out
    data = df.tail(lookback + 1)
    for i in range(1, len(data)):
        row = data.iloc[i]
        prev = data.iloc[i - 1]
        o, h, l, c = float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"])
        po, pc = float(prev["open"]), float(prev["close"])
        body = abs(c - o)
        rng = max(h - l, 1e-12)
        upper = h - max(o, c)
        lower = min(o, c) - l
        bearish = c < o
        bullish = c > o
        patterns: list[tuple[str, str, float]] = []
        if body / rng < 0.1:
            patterns.append(("doji", "neutral", 0.4))
        if lower > body * 2 and upper < body * 1.2 and bullish:
            patterns.append(("hammer", "bullish", 0.7))
        if upper > body * 2 and lower < body * 1.2 and bearish:
            patterns.append(("shooting_star", "bearish", 0.7))
        if bullish and pc < po and c > po and o <= pc:
            patterns.append(("bullish_engulfing", "bullish", 0.85))
        if bearish and pc > po and c < po and o >= pc:
            patterns.append(("bearish_engulfing", "bearish", 0.85))
        if i >= 2:
            prev2 = data.iloc[i - 2]
            p2o, p2h, p2l, p2c = (
                float(prev2["open"]),
                float(prev2["high"]),
                float(prev2["low"]),
                float(prev2["close"]),
            )
            ph, pl = float(prev["high"]), float(prev["low"])
            p2_rng = max(p2h - p2l, 1e-12)
            p1_rng = max(ph - pl, 1e-12)
            # Morning Star (3-candle bullish reversal)
            if (
                p2c < p2o
                and abs(p2c - p2o) > p2_rng * 0.5
                and abs(pc - po) < p1_rng * 0.4
                and bullish
                and c > (p2o + p2c) / 2.0
            ):
                patterns.append(("morning_star", "bullish", 0.9))
            # Evening Star (3-candle bearish reversal)
            if (
                p2c > p2o
                and abs(p2c - p2o) > p2_rng * 0.5
                and abs(pc - po) < p1_rng * 0.4
                and bearish
                and c < (p2o + p2c) / 2.0
            ):
                patterns.append(("evening_star", "bearish", 0.9))
        if abs(c - o) < rng * 0.25 and (upper > body or lower > body):
            patterns.append(("spinning_top", "neutral", 0.3))
        for name, direction, strength in patterns:
            out.append(
                {
                    "time": utc_iso(data.index[i].to_pydatetime()),
                    "pattern": name,
                    "direction": direction,
                    "strength": strength,
                    "open": o,
                    "high": h,
                    "low": l,
                    "close": c,
                }
            )
    return out[-8:]


def trend_view(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty or len(df) < 60:
        return {"trend": "unknown", "strength": 0.0}
    close = df["close"]
    e20 = ema(close, 20)
    e50 = ema(close, 50)
    e200 = ema(close, 200) if len(df) >= 200 else ema(close, min(100, len(df)))
    price = float(close.iloc[-1])
    atr_v = float(atr(df).iloc[-1] or 0.0)
    spread = abs(float(e20.iloc[-1]) - float(e50.iloc[-1]))
    strength = min(1.0, spread / atr_v) if atr_v else 0.0
    if price > e20.iloc[-1] > e50.iloc[-1] > e200.iloc[-1]:
        trend = "bullish"
    elif price < e20.iloc[-1] < e50.iloc[-1] < e200.iloc[-1]:
        trend = "bearish"
    elif price > e50.iloc[-1] and e20.iloc[-1] > e50.iloc[-1]:
        trend = "bullish_weak"
    elif price < e50.iloc[-1] and e20.iloc[-1] < e50.iloc[-1]:
        trend = "bearish_weak"
    else:
        trend = "ranging"
    return {
        "trend": trend,
        "strength": round(strength, 3),
        "price": price,
        "ema20": round(float(e20.iloc[-1]), 6),
        "ema50": round(float(e50.iloc[-1]), 6),
        "ema200": round(float(e200.iloc[-1]), 6),
        "atr": round(atr_v, 6),
    }


def build_features(df: pd.DataFrame, symbol: str = "") -> dict[str, Any]:
    if df is None or df.empty:
        return {"error": "no_data", "symbol": symbol}
    close = df["close"]
    vol = df["tick_volume"] if "tick_volume" in df.columns else pd.Series(0, index=df.index)
    sma20_close = sma(close, 20)
    vol_sma20 = sma(vol, 20)
    e20 = ema(close, 20)
    e50 = ema(close, 50)
    e9 = ema(close, 9)
    e200 = ema(close, 200) if len(df) >= 200 else ema(close, min(100, len(df)))
    # VWAP kumulatif atas seluruh jendela fitur (aproksimasi sesi untuk
    # pullback check tahap 4; bukan VWAP sesi broker yang presisi).
    _vol = df["tick_volume"].astype(float) if "tick_volume" in df.columns else pd.Series(0.0, index=df.index)
    _typical = (df["high"].astype(float) + df["low"].astype(float) + df["close"].astype(float)) / 3.0
    _pv = (_typical * _vol).cumsum()
    _vv = _vol.cumsum()
    vwap_v = (_pv / _vv.replace(0, np.nan)).fillna(_typical)
    rsi_v = rsi(close)
    wr_v = williams_r(df)
    macd_line, macd_sig, macd_hist = macd(close)
    atr_v = atr(df)
    atr_sma20_v = sma(atr_v, 20)
    adx_v = adx(df)
    swings = swing_points(df)
    structure = structure_from_swings(swings)
    atr_last = float(atr_v.iloc[-1] or 0.0)
    price = float(close.iloc[-1])
    # Fibonacci levels from the last swing high/low for entry/TP reference.
    fibs = {}
    if swings["highs"] and swings["lows"]:
        fibs = fibonacci_levels(swings["highs"][-1]["price"], swings["lows"][-1]["price"])
    supports = cluster_levels(
        [x["price"] for x in swings["lows"] if x["price"] < price] or [float(df["low"].tail(40).min())],
        atr_last,
    )
    resistances = cluster_levels(
        [x["price"] for x in swings["highs"] if x["price"] > price] or [float(df["high"].tail(40).max())],
        atr_last,
    )
    patterns = candle_patterns(df)
    last = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else last
    change_pct = ((price - float(prev["close"])) / float(prev["close"]) * 100) if float(prev["close"]) else 0.0
    return {
        "symbol": symbol,
        "rows": int(len(df)),
        "last_time": utc_iso(df.index[-1].to_pydatetime()),
        "price": round(price, 6),
        "change_pct_last_bar": round(change_pct, 4),
        "trend": trend_view(df),
        "ema20": round(float(e20.iloc[-1]), 6),
        "ema50": round(float(e50.iloc[-1]), 6),
        "ema9": round(float(e9.iloc[-1]), 6),
        "vwap": round(float(vwap_v.iloc[-1]), 6),
        "ema200": round(float(e200.iloc[-1]), 6),
        "rsi14": round(float(rsi_v.iloc[-1] or 50), 2),
        "sma20_close": round(float(sma20_close.iloc[-1] or 0), 6),
        "vol_sma20": round(float(vol_sma20.iloc[-1] or 0), 4),
        "volume_last": float(df["tick_volume"].iloc[-1]) if "tick_volume" in df.columns else 0.0,
        "volume_prev": float(df["tick_volume"].iloc[-2]) if ("tick_volume" in df.columns and len(df) > 1) else 0.0,
        "rsi_prev": round(float(rsi_v.iloc[-2] or 50), 2) if len(rsi_v) > 1 else None,
        "william_r": round(float(wr_v.iloc[-1] or -50), 2),
        "william_r_prev": round(float(wr_v.iloc[-2] or -50), 2) if len(wr_v) > 1 else None,
        "william_r_min10": round(float(wr_v.tail(10).min() or -50), 2),
        "william_r_max10": round(float(wr_v.tail(10).max() or -50), 2),
        "macd": round(float(macd_line.iloc[-1] or 0), 6),
        "macd_signal": round(float(macd_sig.iloc[-1] or 0), 6),
        "macd_hist": round(float(macd_hist.iloc[-1] or 0), 6),
        "atr": round(atr_last, 6),
        "atr_sma20": round(float(atr_sma20_v.iloc[-1] or 0.0), 6),
        "atr_pct": round((atr_last / price * 100) if price else 0.0, 4),
        "adx": round(float(adx_v.iloc[-1] or 0), 2),
        "volatility": "high" if adx_v.iloc[-1] > 30 else ("low" if adx_v.iloc[-1] < 18 else "normal"),
        "structure": structure,
        "swings": swings,
        "fibonacci": fibs,
        "supports": [round(x, 6) for x in supports],
        "resistances": [round(x, 6) for x in resistances],
        "patterns": patterns,
        "last_candles": summarize_candles(df, 10),
        "bar": {
            "open": float(last["open"]),
            "high": float(last["high"]),
            "low": float(last["low"]),
            "close": float(last["close"]),
            "tick_volume": float(last.get("tick_volume", 0)),
        },
    }


def summarize_candles(df: pd.DataFrame, n: int = 10) -> list[dict]:
    out = []
    for idx, row in df.tail(n).iterrows():
        o, h, l, c = float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"])
        body = abs(c - o)
        rng = max(h - l, 1e-12)
        out.append(
            {
                "time": utc_iso(idx.to_pydatetime()),
                "open": round(o, 6),
                "high": round(h, 6),
                "low": round(l, 6),
                "close": round(c, 6),
                "body_pct": round(body / rng * 100, 1),
                "direction": "bull" if c > o else ("bear" if c < o else "flat"),
                "volume": float(row.get("tick_volume", 0)),
            }
        )
    return out




def candidate_score(
    features: dict[str, dict],
    *,
    spread_points: float,
    max_spread_points: float,
    session_ok: bool = True,
    price: float | None = None,
    demo_permissive: bool = False,
) -> dict[str, Any]:
    """Pre-filter deterministik formula 6 tahap (pengganti pipeline lama).

    Mengembalikan score 0-100 + direction + grade + components.
    Tahap 1 (lingkungan penuh) dan tahap 6 (ekonomi dengan geometri
    plan final) ditegakkan lagi di RiskEngine; fungsi ini adalah
    penyaring awal tahap 2-5 agar Hunter hanya menerima kandidat
    yang bias H1, konfirmasi M5, dan trigger M1-nya sudah benar.

    ``demo_permissive=True`` (mode uji eksplisit) membuat tahap 4
    opsional bila skor >= 45 dan H1/M5 searah. Default False:
    perilaku lama persis sama.
    """
    from .demo_permissive import stage4_optional_allowed
    from .scalping import evaluate_stage2, evaluate_stage3, evaluate_stage4, grade_from_score, quality_score
    from .utils import pip_size

    h4 = features.get("H4", {}) or {}
    h1 = features.get("H1", {}) or {}
    m15 = features.get("M15", {}) or {}
    m5 = features.get("M5", {}) or {}
    m1 = features.get("M1", {}) or {}
    if not h1 or h1.get("error"):
        return {"score": 0, "direction": "none", "reasons": ["data_h1_missing"], "grade": "C", "components": {}}

    t4 = (h4.get("trend") or {}).get("trend", "unknown") if isinstance(h4.get("trend"), dict) else "unknown"
    t1 = (h1.get("trend") or {}).get("trend", "unknown") if isinstance(h1.get("trend"), dict) else "unknown"
    t15 = (m15.get("trend") or {}).get("trend", "unknown") if isinstance(m15.get("trend"), dict) else "unknown"
    rsi1 = h1.get("rsi14", 50) or 50
    atr1 = (h1.get("trend") or {}).get("atr", 0) or 0

    symbol = str(h1.get("symbol") or features.get("symbol") or "")
    try:
        pip = pip_size(symbol) if symbol else 0.0001
    except Exception:
        pip = 0.0001
    px = float(price or h1.get("price") or (h1.get("trend") or {}).get("price") or 0.0)
    # spread poin -> pips (asumsi umum 10 poin per pip untuk FX/XAU)
    spread_pips = float(spread_points or 0.0) / 10.0
    atr_m5_price = float((m5.get("trend") or {}).get("atr") or m5.get("atr") or 0.0)
    atr_m5_pips = (atr_m5_price / pip) if pip and atr_m5_price else 0.0
    sl_pips_est = min(max(atr_m5_pips, 5.0), 9.0) if atr_m5_pips else 8.0
    tp_pips_est = 1.4 * sl_pips_est
    atr_ratio = None
    atr_sma20 = float(m5.get("atr_sma20") or 0.0)
    atr_m5_last = float(m5.get("atr") or atr_m5_price or 0.0)
    if atr_sma20 > 0 and atr_m5_last > 0:
        atr_ratio = atr_m5_last / atr_sma20

    env = {
        "session": "london" if session_ok else "asian",
        "session_ok": bool(session_ok),
        "spread_points": float(spread_points or 0.0),
        "max_spread_points": float(max_spread_points or 0.0),
        "atr_ratio": atr_ratio,
        "entry_price": px,
        "atr_m5": atr_m5_price,
        "structure_level": 0.0,
    }
    # Jarak EMA H1 dalam pips untuk komponen trend.
    h1_ext = dict(h1)
    try:
        ema20_v = float(h1.get("ema20") or (h1.get("trend") or {}).get("ema20") or 0.0)
        ema50_v = float(h1.get("ema50") or (h1.get("trend") or {}).get("ema50") or 0.0)
        if pip and ema20_v and ema50_v:
            h1_ext["ema_separation_pips"] = abs(ema20_v - ema50_v) / pip
    except (TypeError, ValueError):
        pass
    if px and not h1_ext.get("price"):
        h1_ext["price"] = px

    direction, reason2 = evaluate_stage2(h1_ext)
    reasons: list[str] = []
    base_env_score = dict(env)

    def _mark(out: dict) -> dict:
        if sl_pips_est > 0:
            out.setdefault("rr", round(float(tp_pips_est) / float(sl_pips_est), 2))
        else:
            out.setdefault("rr", 1.0)
        if demo_permissive:
            out["demo_permissive"] = True
            out["mode"] = "demo_permissive"
        return out

    def _quality(dir_pointer):
        return quality_score(
            direction=dir_pointer,
            h1=h1_ext,
            m5=m5,
            m1=m1,
            env=base_env_score,
            spread_pips=spread_pips,
            sl_pips=sl_pips_est,
            tp_pips=tp_pips_est,
            atr_h1_pips=(float(atr1) / pip if pip and atr1 else 0.0),
            memory={},
        )

    if direction is None:
        q = _quality(None)
        return _mark({
            "score": int(max(0, min(50, round(q["score"])))),
            "direction": "none",
            "reasons": [reason2],
            "grade": "C",
            "components": q["components"],
            "stage_failed": "stage2_h1_bias",
            "h4_trend": t4, "h1_trend": t1, "m15_trend": t15, "rsi_h1": rsi1, "atr_h1": atr1,
        })

    ok3, reason3 = evaluate_stage3(m5, direction)
    if not ok3:
        q = _quality(direction)
        return _mark({
            "score": int(max(0, min(55, round(q["score"])))),
            "direction": direction,
            "reasons": [reason3],
            "grade": grade_from_score(min(55, q["score"])),
            "components": q["components"],
            "stage_failed": "stage3_m5_confirm",
            "h4_trend": t4, "h1_trend": t1, "m15_trend": t15, "rsi_h1": rsi1, "atr_h1": atr1,
        })

    ok4, reason4, pattern = evaluate_stage4(m1, direction, entry_price=px, atr_m5=atr_m5_price or None)
    q = _quality(direction)
    stage4_optional = False
    if not ok4:
        # Mode uji: tahap 4 opsional bila skor >= 45 dan H1/M5 searah.
        # Di sini ok3 sudah True sehingga arah H1 yang dipakai tahap 3
        # memang dikonfirmasi M5. Default (demo_permissive=False) tetap
        # menolak persis seperti sebelumnya.
        if demo_permissive and stage4_optional_allowed(score=q["score"], h1_m5_aligned=ok3):
            stage4_optional = True
        else:
            return _mark({
                "score": int(max(0, min(59, round(q["score"])))),
                "direction": direction,
                "reasons": [reason4],
                "grade": grade_from_score(min(59, q["score"])),
                "components": q["components"],
                "stage_failed": "stage4_m1_trigger",
                "pattern": pattern,
                "h4_trend": t4, "h1_trend": t1, "m15_trend": t15, "rsi_h1": rsi1, "atr_h1": atr1,
            })

    score = int(max(0, min(100, round(q["score"]))))
    if stage4_optional:
        reasons = [
            f"stage4 M1 opsional (demo_permissive): {reason4 or 'trigger M1 tidak ada'}",
            "H1 bias + M5 confirm searah",
            f"quality score {score} grade {q['grade']} components={q['components']}",
        ]
    else:
        reasons = [
            f"M1 trigger {pattern} + volume spike + Williams %R ({direction})",
            "H1 bias + M5 confirm searah",
            f"quality score {score} grade {q['grade']} components={q['components']}",
        ]
    return _mark({
        "score": score,
        "direction": direction,
        "reasons": reasons,
        "grade": q["grade"],
        "components": q["components"],
        "pattern": pattern,
        "stage_failed": "stage4_optional" if stage4_optional else "",
        "stage4_optional": stage4_optional,
        "h4_trend": t4, "h1_trend": t1, "m15_trend": t15, "rsi_h1": rsi1, "atr_h1": atr1,
    })
