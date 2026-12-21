"""Mesin sinyal "extreme scalp" (FADE di ekstrem harga M1) untuk emas.

Fungsi murni (tanpa DB/MT5/LLM), sama pola dengan ``quick_scalp.py``. Dipakai
LEWAT profil quick_scalp: ``risk.yaml -> quick_scalp.ex_enabled: 1``. Dengan
``ex_enabled: 0`` (default) perilaku bot tidak berubah sama sekali.

Ide: harga yang menyentuh high/low 20 bar M1 lalu ditolak (candle tutup
kembali) cenderung kembali ke tengah range, HANYA bila pasar sedang ranging.

Aturan entry (hanya bar M1 yang SUDAH tutup, simbol emas saja):
  SELL bila semua benar:
    1. high bar sinyal >= high tertinggi ``ex_donchian`` bar sebelumnya
    2. high bar sinyal > Bollinger atas (``ex_bb_period``, ``ex_bb_dev``)
    3. RSI(``ex_rsi_period``) > ``ex_rsi_high``
    4. candle tutup kembali di bawah level high itu (penolakan)
    5. wick atas >= ``ex_min_wick_ratio`` x range candle
    6. bukan momentum: < 3 candle besar searah (body > 1.5 ATR) dalam 5 bar
  BUY = kebalikannya. Filter rezim: ADX(14) M5 < ``ex_adx_range_max``;
  ATR M1 dalam ``ex_min_atr_pips``..``ex_max_atr_pips``; spread wajar.

Keluar:
  SL = ujung wick +/- ``ex_sl_buffer_pips`` (skip bila > ``ex_sl_max_pips``).
  TP = clamp(``ex_tp_atr_mult`` x ATR M1, ``ex_tp_min_pips``..``ex_tp_max_pips``),
       dipendekkan ke tengah Bollinger bila lebih dekat (min ``ex_tp_min_pips``).
  Break-even / time-stop lewat ``quick_scalp.management_for`` (parameter
  ``lock_at_tp_fraction``, ``time_stop_minutes`` di blok quick_scalp).

BELUM ADA bukti edge. Impas butuh winrate sekitar 70% setelah spread 2-3 pip.
Uji dulu dengan ``scripts/extreme_scalp_backtest.py`` pada data M1 nyata.
Mode SAR (stop-and-reverse) TIDAK diimplementasikan di sini (butuh flip
setelah SL); ia ada di EA MQL5 dan backtest terpisah.
"""
from __future__ import annotations

from datetime import timezone
from typing import Any

import numpy as np
import pandas as pd

ENGINE_NAME = "extreme_fade"

DEFAULT_PARAMS: dict[str, float] = {
    "ex_enabled": 0.0,            # 0 = mati (default), 1 = pakai mesin ini di profil quick_scalp
    "ex_donchian": 20,
    "ex_bb_period": 20,
    "ex_bb_dev": 2.0,
    "ex_rsi_period": 7,
    "ex_rsi_high": 80.0,
    "ex_rsi_low": 20.0,
    "ex_min_wick_ratio": 0.5,
    "ex_adx_range_max": 22.0,     # ADX M5 di bawah ini = ranging
    "ex_min_atr_pips": 4.0,
    "ex_max_atr_pips": 15.0,
    "ex_tp_atr_mult": 0.8,
    "ex_tp_min_pips": 10.0,
    "ex_tp_max_pips": 20.0,
    "ex_sl_buffer_pips": 3.0,
    "ex_sl_min_pips": 8.0,
    "ex_sl_max_pips": 25.0,
    "ex_min_tp_spread_multiple": 4.0,
}


def _is_gold(symbol: str | None) -> bool:
    s = (symbol or "").upper()
    return "XAU" in s or "GOLD" in s


def _rma(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(alpha=1.0 / n, adjust=False).mean()


def _adx(m5: pd.DataFrame, n: int = 14) -> float:
    h, l, c = (m5[k].astype(float) for k in ("high", "low", "close"))
    up, dn = h.diff(), -l.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=m5.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=m5.index)
    pc = c.shift()
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    atr = _rma(tr, n)
    pdi = 100 * _rma(pdm, n) / atr
    mdi = 100 * _rma(mdm, n) / atr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    val = _rma(dx.fillna(0.0), n).iloc[-1]
    return float(val) if np.isfinite(val) else float("nan")


def compute_features(
    m1: pd.DataFrame | None,
    m5: pd.DataFrame | None,
    *,
    now=None,
    symbol: str | None = None,
    params: dict | None = None,
) -> dict:
    """Fitur dari bar M1/M5 yang sudah tutup. ``ok=False`` bila data/simbol tidak cocok."""
    from .quick_scalp import _closed
    from .utils import pip_size

    if not _is_gold(symbol):
        return {"ok": False, "reason": "extreme_scalp hanya untuk emas (XAU)"}
    p = dict(DEFAULT_PARAMS)
    p.update(params or {})
    n = int(p["ex_donchian"])
    m1c, m5c = _closed(m1, now, 1), _closed(m5, now, 5)
    need1 = max(n, int(p["ex_bb_period"]), 30) + 8
    if m1c is None or m5c is None or len(m1c) < need1 or len(m5c) < 60:
        return {"ok": False, "reason": "data_kurang"}

    o, h, l, c = (m1c[k].astype(float) for k in ("open", "high", "low", "close"))
    pc = c.shift()
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    atr = float(_rma(tr, 14).iloc[-1])
    delta = c.diff()
    up, dn = _rma(delta.clip(lower=0), int(p["ex_rsi_period"])), _rma((-delta).clip(lower=0), int(p["ex_rsi_period"]))
    rs = float(up.iloc[-1] / dn.iloc[-1]) if dn.iloc[-1] > 0 else float("inf")
    rsi = 100.0 - 100.0 / (1.0 + rs) if np.isfinite(rs) else 100.0
    ma = c.rolling(int(p["ex_bb_period"])).mean()
    sd = c.rolling(int(p["ex_bb_period"])).std(ddof=0)
    body = c - o
    big_up = int((body.iloc[-6:-1] > 1.5 * atr).sum())      # 5 bar sebelum bar sinyal
    big_dn = int(((-body).iloc[-6:-1] > 1.5 * atr).sum())
    sig_time = m1c.index[-1]
    try:
        sig_time = sig_time.to_pydatetime()
    except AttributeError:
        pass
    if getattr(sig_time, "tzinfo", None) is None:
        sig_time = sig_time.replace(tzinfo=timezone.utc)
    return {
        "ok": True,
        "pip": pip_size(symbol or "XAUUSD"),
        "signal_bar_time": sig_time.isoformat(),
        "open": float(o.iloc[-1]), "high": float(h.iloc[-1]), "low": float(l.iloc[-1]), "close": float(c.iloc[-1]),
        "hh": float(h.iloc[-1 - n:-1].max()),   # n bar SEBELUM bar sinyal
        "ll": float(l.iloc[-1 - n:-1].min()),
        "bb_mid": float(ma.iloc[-1]),
        "bb_up": float(ma.iloc[-1] + p["ex_bb_dev"] * sd.iloc[-1]),
        "bb_lo": float(ma.iloc[-1] - p["ex_bb_dev"] * sd.iloc[-1]),
        "rsi": float(rsi),
        "atr_m1": atr,
        "adx_m5": _adx(m5c),
        "big_up": big_up,
        "big_dn": big_dn,
    }


def evaluate(feat: dict | None, *, spread_price: float, params: dict | None, out: dict) -> dict:
    """Isi ``out`` (dict dari quick_scalp.evaluate_signal) dengan hasil mesin ini."""
    p = dict(DEFAULT_PARAMS)
    p.update(params or {})
    if not feat or not feat.get("ok"):
        out["reason"] = "extreme: " + str((feat or {}).get("reason") or "fitur tidak ada")
        return out
    pip = float(feat["pip"])
    atr_pips = feat["atr_m1"] / pip
    if not (p["ex_min_atr_pips"] <= atr_pips <= p["ex_max_atr_pips"]):
        out["reason"] = f"extreme: ATR M1 {atr_pips:.1f} pip di luar {p['ex_min_atr_pips']:.0f}-{p['ex_max_atr_pips']:.0f}"
        return out
    adx = feat["adx_m5"]
    if not np.isfinite(adx) or adx >= p["ex_adx_range_max"]:
        out["reason"] = f"extreme: ADX M5 {adx:.1f} >= {p['ex_adx_range_max']:.0f} (bukan ranging, fade berbahaya)"
        return out
    rng = feat["high"] - feat["low"]
    if rng <= 0:
        out["reason"] = "extreme: candle tanpa range"
        return out
    o, h, l, c = feat["open"], feat["high"], feat["low"], feat["close"]
    direction, extreme = None, 0.0
    if (h >= feat["hh"] and h > feat["bb_up"] and feat["rsi"] > p["ex_rsi_high"] and c < feat["hh"]
            and (h - max(o, c)) / rng >= p["ex_min_wick_ratio"] and feat["big_up"] < 3):
        direction, extreme = "SELL", h + p["ex_sl_buffer_pips"] * pip
    elif (l <= feat["ll"] and l < feat["bb_lo"] and feat["rsi"] < p["ex_rsi_low"] and c > feat["ll"]
            and (min(o, c) - l) / rng >= p["ex_min_wick_ratio"] and feat["big_dn"] < 3):
        direction, extreme = "BUY", l - p["ex_sl_buffer_pips"] * pip
    if direction is None:
        out["reason"] = "extreme: belum ada penolakan di ekstrem 20 bar M1 (high/low + BB + RSI + wick)"
        return out
    sl_dist = abs(c - extreme)
    if sl_dist > p["ex_sl_max_pips"] * pip:
        out["reason"] = f"extreme: SL {sl_dist / pip:.1f} pip > batas {p['ex_sl_max_pips']:.0f} (skip)"
        return out
    sl_dist = max(sl_dist, p["ex_sl_min_pips"] * pip)
    tp_pips = min(p["ex_tp_max_pips"], max(p["ex_tp_min_pips"], p["ex_tp_atr_mult"] * atr_pips))
    tp_dist = tp_pips * pip
    to_mid = abs(c - feat["bb_mid"])
    if p["ex_tp_min_pips"] * pip < to_mid < tp_dist:
        tp_dist = to_mid
    spread = max(0.0, float(spread_price or 0.0))
    if spread > 0 and tp_dist < p["ex_min_tp_spread_multiple"] * spread:
        out["reason"] = (f"extreme: target {tp_dist / pip:.1f} pip < {p['ex_min_tp_spread_multiple']:.0f}x spread "
                         f"{spread / pip:.1f} pip")
        return out
    out.update(
        direction=direction,
        reason=f"extreme fade {direction}: penolakan di ekstrem 20 bar M1, ADX M5 {adx:.0f} (ranging), RSI {feat['rsi']:.0f}",
        tp_dist=tp_dist,
        sl_dist=sl_dist,
        atr_m5=0.0,
        signal_bar_time=feat["signal_bar_time"],
        pattern="extreme_fade",
        engine=ENGINE_NAME,
    )
    return out
