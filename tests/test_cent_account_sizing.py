"""Tes keputusan owner akun cent.

Tiga kasus wajib:
1. Akun standar (USD): pip value dari tick = 10 USD/lot/pip;
   equity 11.26 -> min lot menolak (implied ~7.1% > cap 3%).
2. Akun cent (USC): equity 1126 USC (~11.26 USD nyata), pip value
   dari tick = 10 USC/lot/pip; lot minimum jauh di bawah 1.5%
   dan trade boleh jalan.
3. Tick value tidak tersedia: fail-closed (lot 0,
   tick_value_unavailable), walau calc_profit tersedia.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings, get_risk_config, get_symbols_config  # noqa: E402
from app.risk import RiskEngine  # noqa: E402
from app.scalping import (  # noqa: E402
    detect_account_kind,
    is_cent_currency,
    pip_value_per_lot_from_tick,
    size_position_from_tick,
)
from app.schemas import SymbolSpec, TradePlan  # noqa: E402


class FakeClient:
    """calc_profit SENGAJA tersedia: membuktikan tick tetap otoritatif."""

    def __init__(self) -> None:
        self.spec = SymbolSpec(symbol="EURUSD", digits=5, point=0.00001,
                               tick_size=0.00001, tick_value=1.0, volume_min=0.01,
                               volume_max=100.0, volume_step=0.01, contract_size=100000.0)

    def resolve_symbol(self, symbol):
        return symbol

    def symbol_spec(self, symbol):
        return self.spec

    def tick(self, symbol):
        return {"bid": 1.1, "ask": 1.1001}

    def rates(self, *a, **k):
        return pd.DataFrame()

    def calc_profit(self, side, symbol, volume, entry, exit_price):
        diff = (exit_price - entry) if side == "BUY" else (entry - exit_price)
        return diff * volume * 100000.0

    def calc_margin(self, side, symbol, volume, price):
        return 110.0 * volume


def _engine(mode: str = "paper") -> RiskEngine:
    return RiskEngine(FakeClient(), Settings(execution_mode=mode, allow_live=False, auto_execute=True),
                      get_risk_config(), get_symbols_config())


def _plan() -> TradePlan:
    return TradePlan(symbol="EURUSD", decision="BUY", confidence=0.7, entry_price=1.1000,
                     stop_loss=1.0992, grade="A", quality_score=80,
                     take_profits=[{"price": 1.10056, "percent": 50}, {"price": 1.10112, "percent": 50}])


def _spec(tick_value, tick_size=0.00001):
    return {"volume_step": 0.01, "volume_min": 0.01, "volume_max": 100.0,
            "tick_size": tick_size, "tick_value": tick_value, "point": 0.00001, "stops_level": 0}


def test_pip_value_from_tick_and_cent_detection():
    assert pip_value_per_lot_from_tick(1.0, 0.00001, 0.0001) == pytest.approx(10.0)
    assert pip_value_per_lot_from_tick(0.0, 0.00001, 0.0001) is None
    assert pip_value_per_lot_from_tick(1.0, 0.0, 0.0001) is None
    assert pip_value_per_lot_from_tick(None, None, 0.0001) is None
    assert is_cent_currency("USC") is True
    assert is_cent_currency("USD") is False
    assert detect_account_kind("USC") == "cent"
    assert detect_account_kind("USD") == "standard"
    assert detect_account_kind(None) == "unknown"
    # Deteksi dari tick value bila referensi standar diberikan
    assert detect_account_kind(None, pip_value_per_lot=0.1, expected_standard_pip_value=10.0) == "cent"
    # Nama server BUKAN sumber deteksi: fungsi tidak menerimanya sama sekali.


def test_case1_standard_account_min_lot_rejected():
    r = size_position_from_tick(
        equity=11.26, sl_pips=8, trade_tick_value=1.0, trade_tick_size=0.00001,
        pip_size_price=0.0001, grade="A", account_currency="USD")
    assert r.pip_value_per_lot == pytest.approx(10.0)
    assert r.account_kind == "standard"
    assert not r.accepted and r.reason == "min_lot_risk_too_high"

    # Jalur demo/live: hard cap tetap menolak (tanpa override paper).
    engine_demo = _engine(mode="demo")
    lot, _a, _p, warnings = engine_demo._size(
        plan=_plan(), symbol="EURUSD", resolved="EURUSD", entry=1.1, sl=1.0992,
        equity=11.26, margin_free=10.0, spec=_spec(1.0),
        cfg=get_symbols_config().symbols["EURUSD"], account_currency="USD")
    assert lot == 0.0
    assert any("min_lot_risk_too_high" in w for w in warnings)
    assert any("account_kind=standard" in w for w in warnings)

    # Jalur paper: lot minimum diizinkan khusus simulasi (forward-test
    # pada saldo kecil yang sama), dengan warning eksplisit.
    engine_paper = _engine(mode="paper")
    lot_p, _a2, _p2, warnings_p = engine_paper._size(
        plan=_plan(), symbol="EURUSD", resolved="EURUSD", entry=1.1, sl=1.0992,
        equity=11.26, margin_free=10.0, spec=_spec(1.0),
        cfg=get_symbols_config().symbols["EURUSD"], account_currency="USD")
    assert lot_p == pytest.approx(0.01)
    assert any("paper_min_lot_override" in w for w in warnings_p)


def test_case2_cent_account_trade_allowed_at_min_lot_and_above():
    # Equity 1126 USC (~11.26 USD nyata), tick value 1 USC/tick/lot.
    r = size_position_from_tick(
        equity=1126, sl_pips=8, trade_tick_value=1.0, trade_tick_size=0.00001,
        pip_size_price=0.0001, grade="A", account_currency="USC")
    assert r.account_kind == "cent"
    assert r.accepted
    # Risk A 1.5% dari 1126 = 16.89 USC; loss/lot = 8*10 = 80 USC -> 0.21 lot
    assert r.lot == pytest.approx(0.21)
    assert r.actual_risk_pct == pytest.approx(0.015, abs=0.001)

    # Lot minimum 0.01 pada equity cent kecil sekalipun jauh di bawah grade:
    r2 = size_position_from_tick(
        equity=100, sl_pips=8, trade_tick_value=1.0, trade_tick_size=0.00001,
        pip_size_price=0.0001, grade="B", account_currency="USC")
    assert r2.accepted and r2.lot == pytest.approx(0.01)
    assert r2.actual_risk_pct == pytest.approx(0.008)  # 0.8% <= cap 3%

    engine = _engine()
    lot, amt, pct_points, warnings = engine._size(
        plan=_plan(), symbol="EURUSD", resolved="EURUSD", entry=1.1, sl=1.0992,
        equity=1126.0, margin_free=100000.0, spec=_spec(1.0),
        cfg=get_symbols_config().symbols["EURUSD"], account_currency="USC")
    assert lot == pytest.approx(0.21, abs=0.011)
    assert amt == pytest.approx(16.8, abs=0.5)
    assert pct_points == pytest.approx(1.49, abs=0.05)
    assert any("account_kind=cent" in w and "currency=USC" in w for w in warnings)


def test_case3_tick_value_unavailable_fail_closed():
    r = size_position_from_tick(
        equity=1126, sl_pips=8, trade_tick_value=0.0, trade_tick_size=0.00001,
        pip_size_price=0.0001, grade="A", account_currency="USC")
    assert not r.accepted and r.reason == "tick_value_unavailable" and r.lot == 0.0

    engine = _engine()  # FakeClient.calc_profit tersedia, tetapi tidak dipakai
    lot, amt, pct, warnings = engine._size(
        plan=_plan(), symbol="EURUSD", resolved="EURUSD", entry=1.1, sl=1.0992,
        equity=1126.0, margin_free=100000.0, spec=_spec(0.0),
        cfg=get_symbols_config().symbols["EURUSD"], account_currency="USC")
    assert lot == 0.0 and amt == 0.0 and pct == 0.0
    assert any("tick_value_unavailable" in w for w in warnings)

    # tick_size 0 juga fail-closed
    lot2, _a, _p, w2 = engine._size(
        plan=_plan(), symbol="EURUSD", resolved="EURUSD", entry=1.1, sl=1.0992,
        equity=1126.0, margin_free=100000.0, spec=_spec(1.0, tick_size=0.0),
        cfg=get_symbols_config().symbols["EURUSD"], account_currency="USC")
    assert lot2 == 0.0
    assert any("tick_value_unavailable" in w for w in w2)


def test_hard_cap_still_enforced_on_cent_account():
    # Equity cent sangat kecil (10 USC): min lot implied 8% > cap 3% -> tolak.
    r = size_position_from_tick(
        equity=10, sl_pips=8, trade_tick_value=1.0, trade_tick_size=0.00001,
        pip_size_price=0.0001, grade="A", account_currency="USC")
    assert not r.accepted and r.reason == "min_lot_risk_too_high"
