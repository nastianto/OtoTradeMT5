"""Tes mesin extreme_fade (backend/app/extreme_scalp.py) lewat profil quick_scalp."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import get_risk_config  # noqa: E402
from app.extreme_scalp import DEFAULT_PARAMS, compute_features  # noqa: E402
from app.quick_scalp import (  # noqa: E402
    compute_features as qs_features,
    evaluate_signal,
    params_from_config,
)

END = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)
NOW = END.replace(second=20)   # bar 10:00 masih berjalan -> sinyal dari bar 09:59


def _frames(side: str = "sell", *, trending_m5: bool = False):
    """Rentang sempit (ATR ~5 pip), lalu 6 bar naik/turun kecil, lalu bar penolakan dengan wick panjang."""
    n1 = 90
    i = np.arange(n1)
    c = 2000 + 0.25 * np.sin(i / 3.0)
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + 0.2
    low = np.minimum(o, c) - 0.2
    # dorongan 6 bar sebelum bar sinyal (body kecil, bukan momentum besar)
    for k in range(7, 1, -1):
        j = n1 - k
        step = 0.2 * (8 - k)
        o[j] = c[j - 1]
        c[j] = o[j] + 0.22
        h[j] = c[j] + 0.05
        low[j] = o[j] - 0.05
    # bar sinyal (indeks -2: bar -1 masih berjalan dan dibuang)
    j = n1 - 2
    o[j], c[j] = c[j - 1], c[j - 1] + 0.03   # tutup di bawah high 20 bar = penolakan
    h[j], low[j] = c[j] + 1.0, o[j] - 0.05
    j = n1 - 1
    o[j] = c[j - 1]; c[j] = o[j]; h[j] = o[j]; low[j] = o[j]
    if side == "buy":   # cermin vertikal terhadap 2000
        o, c, h, low = 4000 - o, 4000 - c, 4000 - low, 4000 - h
    idx1 = pd.date_range(end=END, periods=n1, freq="1min", tz="UTC")
    m1 = pd.DataFrame({"open": o, "high": h, "low": low, "close": c}, index=idx1)
    idx5 = pd.date_range(end=END, periods=120, freq="5min", tz="UTC")
    if trending_m5:
        base = 1900 + np.arange(120) * 1.0
    else:
        base = 2000 + 0.3 * np.sin(np.arange(120) / 2.0)
    m5 = pd.DataFrame({"open": base - 0.1, "high": base + 0.4, "low": base - 0.4, "close": base}, index=idx5)
    return m1, m5


def _params(**kw):
    p = params_from_config(get_risk_config())
    p.update(ex_enabled=1.0)
    p.update(kw)
    return p


def test_disabled_by_default_in_repo_config():
    p = params_from_config(get_risk_config())
    assert p["ex_enabled"] == 0.0
    assert set(DEFAULT_PARAMS) <= set(p)
    m1, m5 = _frames()
    assert "extreme" not in qs_features(m1, m5, now=NOW, symbol="XAUUSD", params=p)


def test_non_gold_symbol_is_rejected():
    m1, m5 = _frames()
    assert compute_features(m1, m5, now=NOW, symbol="EURUSD")["ok"] is False


def test_sell_signal_on_upper_rejection_when_ranging():
    m1, m5 = _frames("sell")
    p = _params(ex_adx_range_max=100.0, ex_rsi_high=60.0)
    feat = qs_features(m1, m5, now=NOW, symbol="XAUUSD", params=p)
    ex = feat["extreme"]
    assert ex["ok"], ex
    sig = evaluate_signal(feat, spread_price=0.15, params=p, session_mode="in")
    assert sig["direction"] == "SELL", sig["reason"]
    assert sig["sl_dist"] > sig["tp_dist"] * 0.5 and sig["tp_dist"] >= 1.0 - 1e-9
    assert sig["pattern"] == "extreme_fade"


def test_buy_signal_on_lower_rejection_when_ranging():
    m1, m5 = _frames("buy")
    p = _params(ex_adx_range_max=100.0, ex_rsi_low=40.0)
    feat = qs_features(m1, m5, now=NOW, symbol="XAUUSD", params=p)
    sig = evaluate_signal(feat, spread_price=0.15, params=p, session_mode="in")
    assert sig["direction"] == "BUY", sig["reason"]


def test_trending_m5_blocks_fade_via_adx():
    m1, m5 = _frames("sell", trending_m5=True)
    p = _params(ex_rsi_high=60.0)
    feat = qs_features(m1, m5, now=NOW, symbol="XAUUSD", params=p)
    sig = evaluate_signal(feat, spread_price=0.15, params=p, session_mode="in")
    assert sig["direction"] is None and "ADX" in sig["reason"]


def test_wide_spread_blocks_signal():
    m1, m5 = _frames("sell")
    p = _params(ex_adx_range_max=100.0, ex_rsi_high=60.0)
    feat = qs_features(m1, m5, now=NOW, symbol="XAUUSD", params=p)
    sig = evaluate_signal(feat, spread_price=0.6, params=p, session_mode="in")
    assert sig["direction"] is None and "spread" in sig["reason"]


def test_off_session_and_rollover_never_enter():
    m1, m5 = _frames("sell")
    p = _params(ex_adx_range_max=100.0, ex_rsi_high=60.0)
    feat = qs_features(m1, m5, now=NOW, symbol="XAUUSD", params=p)
    assert evaluate_signal(feat, spread_price=0.15, params=p, session_mode="off")["direction"] is None
    assert evaluate_signal(feat, spread_price=0.15, params=p, session_mode="rollover")["direction"] is None
