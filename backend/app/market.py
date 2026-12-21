from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import mplfinance as mpf  # noqa: E402
import pandas as pd  # noqa: E402

from .config import DATA_DIR, get_symbols_config
from .indicators import build_features, ema
from .mt5_client import MT5Client
from .utils import json_safe, session_name, utc_iso, utcnow

log = logging.getLogger("ototrade.market")

TF_COUNTS = {"D1": 220, "H4": 260, "H1": 260, "M15": 260, "M5": 260, "M1": 120}


class MarketData:
    def __init__(self, client: MT5Client) -> None:
        self.client = client
        self.symbols_cfg = get_symbols_config()
        self._cache: dict[tuple[str, str], tuple[float, pd.DataFrame]] = {}
        self._dxy_cache: tuple[float, dict] | None = None
        self.chart_dir = DATA_DIR / "charts"

    # ------------------------------------------------------------------ data
    def rates(self, symbol: str, timeframe: str, count: int = 260, ttl: int = 20) -> pd.DataFrame:
        key = (symbol, timeframe.upper())
        now = time.time()
        cached = self._cache.get(key)
        if cached and now - cached[0] < ttl:
            return cached[1]
        df = self.client.rates(symbol, timeframe.upper(), count)
        self._cache[key] = (now, df)
        return df

    def features(self, symbol: str, timeframe: str) -> dict:
        df = self.rates(symbol, timeframe, TF_COUNTS.get(timeframe.upper(), 260))
        return build_features(df, symbol=symbol)

    def context(self, symbol: str) -> dict[str, Any]:
        cfg = self.symbols_cfg.symbols.get(symbol)
        resolved = self.client.resolve_symbol(symbol)
        if not resolved:
            return {"symbol": symbol, "error": "symbol_not_found"}
        spec = self.client.symbol_spec(symbol)
        tick = self.client.tick(resolved)
        features = {}
        for tf in ("D1", "H4", "H1", "M15", "M5", "M1"):
            features[tf] = self.features(symbol, tf)

        m15 = self.rates(symbol, "M15", 260)
        # Fitur profil quick scalp (bar M1/M5 yang sudah tutup).
        try:
            from .config import get_risk_config as _risk_cfg
            from .quick_scalp import compute_features as _qs_features
            from .quick_scalp import params_from_config as _qs_params

            features["quick_scalp"] = _qs_features(
                self.rates(symbol, "M1", TF_COUNTS["M1"]),
                self.rates(symbol, "M5", TF_COUNTS["M5"]),
                now=utcnow(),
                symbol=symbol,
                params=_qs_params(_risk_cfg()),
            )
        except Exception as exc:  # noqa: BLE001
            features["quick_scalp"] = {"ok": False, "reason": f"error: {exc}"}
        price = 0.0
        price_source = "tick"
        if tick and float(tick.get("bid", 0) or 0) > 0:
            price = float(tick.get("bid"))
        elif len(m15):
            price = float(m15["close"].iloc[-1])
            price_source = "m15_close"
        else:
            price = float((features.get("H1", {}).get("price") or 0.0))
            price_source = "feature"

        point = spec.point if spec else 0.00001
        bid = float(tick.get("bid", 0) or 0)
        ask = float(tick.get("ask", 0) or 0)
        spread_points = round((ask - bid) / point, 1) if point and ask and bid else float(spec.spread if spec else 0)
        if spread_points <= 0 and spec:
            spread_points = float(spec.spread)
        session = session_name()
        allowed_sessions = cfg.sessions if cfg else ["london", "newyork"]
        session_ok = session in allowed_sessions or (
            session == "london_newyork" and ("london" in allowed_sessions or "newyork" in allowed_sessions)
        )
        h1 = features.get("H1", {})
        _m5f = features.get("M5", {}) or {}
        _atr_m5 = float(_m5f.get("atr") or (h1.get("trend") or {}).get("atr", 0.0) or 0.0)
        _atr_m5_sma20 = float(_m5f.get("atr_sma20") or 0.0)
        _atr_ratio = (_atr_m5 / _atr_m5_sma20) if _atr_m5_sma20 > 0 and _atr_m5 > 0 else None
        try:
            _tick_epoch = int(tick.get("time", 0) or 0)
        except (TypeError, ValueError):
            _tick_epoch = 0
        _tick_age = None
        if _tick_epoch > 0:
            try:
                _server_epoch = int(self.client.server_now().timestamp())
                _tick_age = max(0.0, float(_server_epoch - _tick_epoch))
            except Exception:  # noqa: BLE001
                _tick_age = None
        return {
            "symbol": symbol,
            "resolved": resolved,
            "as_of": utc_iso(),
            "server_time": self.client.server_now().isoformat(),
            "server_offset_seconds": self.client.server_offset_seconds(),
            "session": session,
            "session_ok": session_ok,
            "price": round(price, 6),
            "price_source": price_source,
            "bid": bid,
            "ask": ask,
            "spread_points": spread_points,
            "point": point,
            "digits": spec.digits if spec else 5,
            "spec": spec.model_dump() if spec else {},
            "tick": tick,
            "features": features,
            "supports": h1.get("supports", []),
            "resistances": h1.get("resistances", []),
            "atr_h1": (h1.get("trend") or {}).get("atr", 0.0),
            "atr_m5": _atr_m5,
            "atr_m5_sma20": _atr_m5_sma20,
            "atr_ratio": _atr_ratio,
            "atr_regime_ratio": _atr_ratio,
            "tick_age_seconds": _tick_age,
            "dxy": self.dxy_proxy(),
            "raw": {"m15": m15},
        }

    # ------------------------------------------------------------------ dxy
    def dxy_proxy(self, ttl: int = 300) -> dict:
        if self._dxy_cache and time.time() - self._dxy_cache[0] < ttl:
            return self._dxy_cache[1]
        # Try a broker-provided dollar index first.
        for name in ("USDX", "DXY", "USDIDX", "USDOLLAR"):
            spec = self.client.symbol_spec(name)
            if spec is not None:
                df = self.rates(name, "H1", 80)
                if len(df) > 25:
                    change = (df["close"].iloc[-1] / df["close"].iloc[-25] - 1) * 100
                    result = {
                        "source": name,
                        "change_24h_pct": round(float(change), 4),
                        "price": round(float(df["close"].iloc[-1]), 4),
                    }
                    self._dxy_cache = (time.time(), result)
                    return result
        # Synthetic USD strength from majors.
        pairs = {
            "EURUSD": -1,
            "GBPUSD": -1,
            "AUDUSD": -1,
            "NZDUSD": -1,
            "USDJPY": 1,
            "USDCAD": 1,
            "USDCHF": 1,
        }
        components: dict[str, float] = {}
        values: list[float] = []
        for pair, sign in pairs.items():
            df = self.rates(pair, "H1", 80)
            if len(df) < 25:
                continue
            change = (df["close"].iloc[-1] / df["close"].iloc[-25] - 1) * 100 * sign
            components[pair] = round(float(change), 4)
            values.append(float(change))
        result = {
            "source": "synthetic",
            "change_24h_pct": round(float(sum(values) / len(values)), 4) if values else 0.0,
            "components": components,
        }
        self._dxy_cache = (time.time(), result)
        return result

    # ------------------------------------------------------------------ charts
    def render_chart(
        self,
        symbol: str,
        timeframe: str = "H1",
        bars: int = 140,
        levels: list[float] | None = None,
    ) -> tuple[Path | None, bytes | None]:
        df = self.rates(symbol, timeframe, max(bars + 60, 220)).tail(bars).copy()
        if df.empty or len(df) < 20:
            return None, None
        chart_df = pd.DataFrame(
            {
                "Open": df["open"].astype(float),
                "High": df["high"].astype(float),
                "Low": df["low"].astype(float),
                "Close": df["close"].astype(float),
                "Volume": df["tick_volume"].astype(float),
            },
            index=df.index,
        )
        chart_df["EMA20"] = ema(chart_df["Close"], 20)
        chart_df["EMA50"] = ema(chart_df["Close"], 50)
        mc = mpf.make_marketcolors(
            up="#22c55e",
            down="#ef4444",
            edge="inherit",
            wick="inherit",
            volume="in",
            ohlc="inherit",
        )
        style = mpf.make_mpf_style(
            base_mpf_style="nightclouds",
            marketcolors=mc,
            facecolor="#0b1220",
            figcolor="#0b1220",
            gridcolor="#1f2a3a",
            gridstyle="--",
            rc={
                "axes.labelcolor": "#cbd5e1",
                "xtick.color": "#94a3b8",
                "ytick.color": "#94a3b8",
                "font.size": 8,
            },
        )
        stamp = int(time.time())
        path = self.chart_dir / f"{symbol}_{timeframe}_{stamp}.png"
        addplots = [
            mpf.make_addplot(chart_df["EMA20"], color="#38bdf8", width=1.1),
            mpf.make_addplot(chart_df["EMA50"], color="#f59e0b", width=1.1),
        ]
        kwargs: dict[str, Any] = {
            "type": "candle",
            "style": style,
            "volume": True,
            "addplot": addplots,
            "figsize": (13, 7),
            "title": f"{symbol} {timeframe}",
            "savefig": dict(fname=str(path), dpi=120, bbox_inches="tight", facecolor="#0b1220"),
            "warn_too_much_data": 2000,
        }
        if levels:
            kwargs["hlines"] = dict(
                hlines=[float(x) for x in levels[:8]],
                colors="#a78bfa",
                linestyle="--",
                linewidths=0.8,
            )
        try:
            mpf.plot(chart_df, **kwargs)
            return path, path.read_bytes()
        except Exception:  # noqa: BLE001
            log.exception("Gagal render chart %s %s", symbol, timeframe)
            return None, None

    def cleanup_charts(self, max_age_hours: int = 48) -> None:
        cutoff = time.time() - max_age_hours * 3600
        for path in self.chart_dir.glob("*.png"):
            try:
                if path.stat().st_mtime < cutoff:
                    path.unlink()
            except OSError:
                pass

    # ------------------------------------------------------------------ helpers
    def snapshot_for_llm(self, symbol: str) -> dict:
        ctx = self.context(symbol)
        # Drop bulky raw frames / ticks that are not useful to the model.
        ctx.pop("raw", None)
        ctx["tick"] = {
            k: ctx.get("tick", {}).get(k)
            for k in ("bid", "ask", "last", "volume", "time", "spread")
        }
        return json_safe(ctx)
