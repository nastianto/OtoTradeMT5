"""Tes jalur entry paksa demo (``demo_force_entry``)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import forced_entry as forced  # noqa: E402
from app.config import Settings  # noqa: E402
from app.mt5_client import magic_matches  # noqa: E402
from app.schemas import SymbolSpec  # noqa: E402

SPEC = SymbolSpec(
    symbol="EURUSD",
    digits=5,
    point=0.00001,
    tick_size=0.00001,
    tick_value=1.0,
    volume_min=0.01,
    volume_max=100.0,
    volume_step=0.01,
    stops_level=0,
)


def test_requested_requires_demo_and_flag():
    assert forced.requested(Settings(execution_mode="demo", demo_force_entry=True)) is True
    assert forced.requested(Settings(execution_mode="demo", demo_force_entry=False)) is False
    assert forced.requested(Settings(execution_mode="paper", demo_force_entry=True)) is False
    assert forced.requested(Settings(execution_mode="live", demo_force_entry=True)) is False


def test_guard_rejects_real_account_even_when_requested():
    st = forced.guard(is_requested=True, trade_mode=2, connected=True)
    assert st["active"] is False
    assert st["account_is_demo"] is False
    assert "REAL" in st["reason"]
    assert "tidak pernah dilewati" in st["reason"]


def test_guard_allows_demo_and_requires_connection():
    ok = forced.guard(is_requested=True, trade_mode=0, connected=True)
    assert ok["active"] is True
    assert ok["account_is_demo"] is True
    off = forced.guard(is_requested=False, trade_mode=0, connected=True)
    assert off["active"] is False
    no_conn = forced.guard(is_requested=True, trade_mode=0, connected=False)
    assert no_conn["active"] is False
    assert "tidak terhubung" in no_conn["reason"]


def test_pick_best_candidate_highest_score_with_direction():
    candidates = {
        "EURUSD": {"candidate": {"score": 72, "direction": "BUY"}},
        "GBPUSD": {"candidate": {"score": 45, "direction": "SELL"}},
        "XAUUSD": {"candidate": {"score": 90, "direction": "none"}},
        "USDJPY": {"candidate": {"score": 60, "direction": "BUY"}},
    }
    symbol, item = forced.pick_best_candidate(candidates)
    assert symbol == "EURUSD"
    assert item["candidate"]["score"] == 72


def _candidate(**over):
    base = {"score": 76, "grade": "A", "direction": "BUY", "rr": 1.4, "pattern": "morning_star"}
    base.update(over)
    return base


def test_build_plan_buy_uses_structure_sl_and_candidate_rr():
    plan, why = forced.build_forced_plan(
        symbol="EURUSD",
        candidate=_candidate(),
        market_ctx={"supports": [1.0985], "resistances": [1.1050], "atr_m5": 0.0008},
        price=1.1000,
        spec=SPEC,
    )
    assert why == ""
    assert plan is not None
    assert plan.decision == "BUY"
    assert plan.stop_loss == pytest.approx(1.0985)
    # SL 15 pips, RR 1.4 -> TP 21 pips di atas entry.
    assert plan.take_profits[0].price == pytest.approx(1.1021)
    assert plan.strategy_mode == forced.MODE_NAME
    assert "[ENTRY PAKSA UJI" in plan.thesis


def test_build_plan_falls_back_to_atr_and_min_stops():
    plan, _ = forced.build_forced_plan(
        symbol="EURUSD",
        candidate=_candidate(rr=1.0),
        market_ctx={"supports": [], "resistances": [], "atr_m5": 0.0010},
        price=1.1000,
        spec=SPEC,
    )
    assert plan.stop_loss == pytest.approx(1.0990)  # 1.0 x ATR M5
    assert plan.take_profits[0].price == pytest.approx(1.1010)  # RR min 1.0

    tight = SymbolSpec(**{**SPEC.model_dump(), "stops_level": 100})  # 10 pips
    plan2, _ = forced.build_forced_plan(
        symbol="EURUSD",
        candidate=_candidate(),
        market_ctx={"supports": [1.09999], "resistances": [], "atr_m5": 0.0001},
        price=1.1000,
        spec=tight,
    )
    assert plan2.stop_loss == pytest.approx(1.0990)  # dipaksa jarak minimum broker


def test_build_plan_sell_uses_resistance():
    plan, _ = forced.build_forced_plan(
        symbol="EURUSD",
        candidate=_candidate(direction="SELL"),
        market_ctx={"supports": [], "resistances": [1.1015], "atr_m5": 0.0008},
        price=1.1000,
        spec=SPEC,
    )
    assert plan.decision == "SELL"
    assert plan.stop_loss == pytest.approx(1.1015)
    assert plan.take_profits[0].price == pytest.approx(1.0979)  # 15 pips x 1.4


def test_forced_risk_cap_three_percent_equity():
    ok, loss, why = forced.check_forced_risk(
        volume=0.01, sl_distance=0.0010, symbol="EURUSD", spec=SPEC, equity=5000
    )
    assert ok is True
    assert loss == pytest.approx(1.0)  # 0.01 lot x 10 pip x $10/pip
    assert why == ""

    rejected, loss2, why2 = forced.check_forced_risk(
        volume=1.0, sl_distance=0.0020, symbol="EURUSD", spec=SPEC, equity=5000
    )
    assert rejected is False
    assert loss2 == pytest.approx(200.0)  # > 3% x 5000 = 150
    assert "3% equity" in why2


def test_forced_risk_fail_closed_without_tick_value():
    no_tick = SymbolSpec(**{**SPEC.model_dump(), "tick_value": 0.0})
    ok, _loss, why = forced.check_forced_risk(
        volume=0.01, sl_distance=0.0010, symbol="EURUSD", spec=no_tick, equity=5000
    )
    assert ok is False
    assert "tidak tersedia" in why


def test_orchestrator_forced_path_is_noop_when_flag_off():
    from app.orchestrator import Orchestrator

    class Snapshot:
        def model_dump(self):
            return {"trade_mode": 0, "connected": True, "equity": 5000.0}

    class Client:
        def account_snapshot(self):
            return Snapshot()

    orch = object.__new__(Orchestrator)
    orch.settings = Settings(execution_mode="demo", demo_force_entry=False)
    orch._demo_force_entry_last_reason = ""
    orch._count_open_forced_trades = lambda: 0
    orch.client = Client()
    orch._scan_candidates = {"EURUSD": {"candidate": {"score": 99, "direction": "BUY"}}}

    state = orch.demo_force_entry_state({"trade_mode": 0, "connected": True})
    assert state["requested"] is False
    assert state["active"] is False
    assert orch._try_forced_demo_entry() is None


def test_orchestrator_forced_path_rejects_second_when_one_open():
    from app.orchestrator import Orchestrator

    class Snapshot:
        def model_dump(self):
            return {"trade_mode": 0, "connected": True, "equity": 5000.0}

    class Client:
        def account_snapshot(self):
            return Snapshot()

    orch = object.__new__(Orchestrator)
    orch.settings = Settings(execution_mode="demo", demo_force_entry=True)
    orch._demo_force_entry_last_reason = ""
    orch._count_open_forced_trades = lambda: 1  # sudah ada satu posisi paksa
    orch.client = Client()
    orch._scan_candidates = {"EURUSD": {"candidate": {"score": 99, "direction": "BUY"}}}

    state = orch.demo_force_entry_state({"trade_mode": 0, "connected": True})
    assert state["active"] is True
    assert state["used"] is True
    assert state["open_forced"] == 1
    assert orch._try_forced_demo_entry() is None


def test_magic_filter_is_explicit_not_wildcard():
    # Posisi magic lain TIDAK terlihat bila filter magic produksi diberikan.
    assert magic_matches(20261106, 20261106) is True
    assert magic_matches(20261107, 20261106) is False
    # Daftar eksplisit boleh menerima lebih dari satu magic.
    assert magic_matches(20261107, {20261106, 20261107}) is True
    # None = pembacaan diagnostik semua posisi.
    assert magic_matches(20261107, None) is True


def test_forced_comment_maps_to_strategy_mode():
    assert forced.strategy_mode_from_comment("FORCED-DEMO-B-45610") == forced.MODE_NAME
    assert forced.strategy_mode_from_comment("OT-B-12345") == ""
    assert forced.strategy_mode_from_comment("") == ""
