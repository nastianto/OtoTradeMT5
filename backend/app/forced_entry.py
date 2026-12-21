"""Jalur entry paksa khusus uji DEMO (``demo_force_entry``).

Jalur ini SENGAJA melewati EV gate strategi, tetapi hanya boleh dipakai bila:
- ``EXECUTION_MODE=demo``, dan
- ``DEMO_FORCE_ENTRY=1`` (default 0), dan
- akun MT5 bukan akun REAL (``trade_mode != 2``).

Ini BUKAN sinyal strategi dan BUKAN bukti edge. Tujuannya hanya membuktikan
jalur order bisa membuka satu posisi di akun demo. Batas keras:
maksimal satu posisi hasil entry paksa dalam satu waktu, lot minimum simbol,
dan risiko satu trade tidak boleh melebihi 3% equity.
"""
from __future__ import annotations

import logging

from .scalping import pip_value_per_lot_from_tick
from .schemas import SymbolSpec, TakeProfit, TradePlan
from .utils import pip_size

log = logging.getLogger("ototrade.forced_entry")

MODE_NAME = "demo_force_entry"
ORDER_COMMENT_PREFIX = "FORCED-DEMO"
MAX_FORCED_POSITIONS = 1
MAX_RISK_PCT = 0.03


def strategy_mode_from_comment(comment: str) -> str:
    """Petakan comment order broker ke strategy_mode internal.

    Posisi yang diadopsi instance produksi harus tetap dikenali sebagai
    entry paksa (bukan trade strategi) dari comment ``FORCED-DEMO...``.
    """
    return MODE_NAME if str(comment or "").upper().startswith(ORDER_COMMENT_PREFIX) else ""


def requested(settings) -> bool:
    """True hanya bila EXECUTION_MODE=demo dan DEMO_FORCE_ENTRY aktif."""
    return str(getattr(settings, "execution_mode", "")) == "demo" and bool(
        getattr(settings, "demo_force_entry", False)
    )


def guard(*, is_requested: bool, trade_mode: int, connected: bool) -> dict:
    """Validasi akun untuk jalur entry paksa. Akun REAL selalu ditolak."""
    trade_mode = int(trade_mode or 0)
    state = {
        "mode": MODE_NAME,
        "requested": bool(is_requested),
        "active": False,
        "trade_mode": trade_mode,
        "account_is_demo": trade_mode != 2,
        "reason": "",
    }
    if not is_requested:
        state["reason"] = "nonaktif (default: butuh EXECUTION_MODE=demo dan DEMO_FORCE_ENTRY=1)"
        return state
    if trade_mode == 2:
        state["reason"] = (
            "DEMO_FORCE_ENTRY DITOLAK: akun REAL terdeteksi (trade_mode=2). "
            "EV gate tidak pernah dilewati di akun real."
        )
        return state
    if not connected:
        state["reason"] = (
            "DEMO_FORCE_ENTRY DITOLAK: terminal MT5 tidak terhubung; "
            "status akun demo tidak bisa diverifikasi."
        )
        return state
    state["active"] = True
    state["reason"] = f"akun demo terverifikasi (trade_mode={trade_mode} != 2)"
    return state


def pick_best_candidate(candidates: dict[str, dict]) -> tuple[str | None, dict | None]:
    """Pilih kandidat skor tertinggi yang punya arah BUY/SELL."""
    best_symbol = None
    best_item = None
    best_score = float("-inf")
    for symbol, item in (candidates or {}).items():
        cand = (item or {}).get("candidate") or item or {}
        if str(cand.get("direction") or "").upper() not in ("BUY", "SELL"):
            continue
        try:
            score = float(cand.get("score") or 0)
        except (TypeError, ValueError):
            score = 0.0
        if score > best_score:
            best_symbol, best_item, best_score = symbol, item, score
    return best_symbol, best_item


def _get(obj, key: str, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def build_forced_plan(
    *,
    symbol: str,
    candidate: dict,
    market_ctx: dict,
    price: float,
    spec: SymbolSpec | dict,
) -> tuple[TradePlan | None, str]:
    """Susun plan entry paksa: lot minimum, SL struktur/ATR, TP dari RR kandidat."""
    direction = str((candidate or {}).get("direction") or "").upper()
    price = float(price or 0)
    if direction not in ("BUY", "SELL"):
        return None, "arah kandidat tidak valid"
    if price <= 0:
        return None, "harga tidak tersedia"

    point = float(_get(spec, "point", market_ctx.get("point") or 0.00001) or 0.00001)
    digits = int(_get(spec, "digits", 5) or 5)
    stops_level = int(_get(spec, "stops_level", 0) or 0)
    min_dist = max(stops_level, 1) * point

    atr = float(market_ctx.get("atr_m5") or market_ctx.get("atr_h1") or 0.0)
    supports = [float(x) for x in (market_ctx.get("supports") or []) if x]
    resistances = [float(x) for x in (market_ctx.get("resistances") or []) if x]

    if direction == "BUY":
        below = [x for x in supports if 0 < x < price]
        structure = max(below) if below else None
        sl = structure if structure is not None else (price - atr if atr > 0 else price - min_dist)
        if price - sl < min_dist or sl >= price:
            sl = price - min_dist
    else:
        above = [x for x in resistances if x > price]
        structure = min(above) if above else None
        sl = structure if structure is not None else (price + atr if atr > 0 else price + min_dist)
        if sl - price < min_dist or sl <= price:
            sl = price + min_dist

    sl = round(sl, digits)
    sl_dist = abs(price - sl)
    if sl_dist <= 0:
        return None, "jarak SL nol"

    try:
        rr = max(1.0, float((candidate or {}).get("rr") or 1.0))
    except (TypeError, ValueError):
        rr = 1.0
    tp = round(price + rr * sl_dist if direction == "BUY" else price - rr * sl_dist, digits)

    score = float((candidate or {}).get("score") or 0)
    grade = str((candidate or {}).get("grade") or "")
    thesis = (
        "[ENTRY PAKSA UJI - BUKAN SINYAL STRATEGI] "
        f"Entry paksa demo {direction} {symbol}: EV gate dilewati karena DEMO_FORCE_ENTRY=1. "
        f"Skor kandidat {score:.0f} grade {grade or '-'}, SL struktur/ATR, RR {rr:.2f}. "
        "Ini bukan bukti strategi punya edge."
    )
    plan = TradePlan(
        symbol=symbol,
        decision=direction,
        confidence=0.5,
        thesis=thesis,
        entry_type="market",
        entry_price=price,
        stop_loss=sl,
        take_profits=[TakeProfit(price=tp, percent=100.0)],
        grade=grade or None,
        quality_score=score,
        pattern=str((candidate or {}).get("pattern") or ""),
        rr=rr,
        validity_minutes=5,
        strategy_mode=MODE_NAME,
        rationale=(
            "demo_force_entry: jalur uji demo, EV gate dilewati. "
            "Bukan sinyal strategi dan tidak boleh dipakai menyimpulkan edge."
        ),
    )
    return plan, ""


def check_forced_risk(
    *,
    volume: float,
    sl_distance: float,
    symbol: str,
    spec: SymbolSpec | dict,
    equity: float,
) -> tuple[bool, float, str]:
    """Cek risiko nominal entry paksa terhadap batas keras 3% equity."""
    pip = pip_size(symbol)
    tick_value = _get(spec, "tick_value", 0.0)
    tick_size = _get(spec, "tick_size", _get(spec, "point", 0.0))
    pip_value = pip_value_per_lot_from_tick(tick_value, tick_size, pip)
    if pip_value is None:
        return False, 0.0, "nilai pip broker tidak tersedia (fail-closed)"
    sl_pips = abs(float(sl_distance or 0)) / pip if pip else 0.0
    loss = float(volume or 0) * sl_pips * float(pip_value)
    cap = float(equity or 0) * MAX_RISK_PCT
    if cap <= 0:
        return False, loss, "equity akun tidak valid"
    if loss > cap + 1e-9:
        return (
            False,
            loss,
            f"risiko ${loss:,.2f} melebihi batas 3% equity ${cap:,.2f}",
        )
    return True, loss, ""
