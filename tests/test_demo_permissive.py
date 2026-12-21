"""Tes mode uji eksplisit ``demo_permissive``.

Fokus:
- default OFF tidak mengubah perilaku gate lama;
- mode aktif: stage 4 opsional hanya bila skor >= 45 dan H1/M5 searah;
- guard akun REAL selalu menolak mode uji;
- penanda mode terbawa ke plan/trade.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.agents.hunter import HunterAgent  # noqa: E402
from app.config import AgentConfig, Settings, get_agents_config, get_risk_config, get_symbols_config  # noqa: E402
from app.demo_permissive import guard, requested, stage4_optional_allowed  # noqa: E402
from app.execution import ExecutionEngine  # noqa: E402
from app.indicators import candidate_score  # noqa: E402
from app.risk import RiskEngine  # noqa: E402
from app.schemas import TradePlan  # noqa: E402


class DummyLLM:
    pass


class BareClient:
    """Client minimal: guard akun real menolak sebelum sizing memakai MT5."""


class FakeSession:
    def __init__(self) -> None:
        self.added = []
        self._next_id = 1

    def add(self, obj) -> None:
        self.added.append(obj)

    def flush(self) -> None:
        for obj in self.added:
            if getattr(obj, "id", None) is None:
                obj.id = self._next_id
                self._next_id += 1


def _features(*, m5_confirm: bool = True, m1_volume: float = 100.0) -> dict:
    m5_close = 1.10 if m5_confirm else 1.098
    return {
        "H4": {"trend": {"trend": "bullish", "atr": 0.001}, "rsi14": 55},
        "H1": {
            "trend": {"trend": "bullish", "atr": 0.001, "price": 1.10},
            "rsi14": 55,
            "ema20": 1.0995,
            "ema50": 1.0985,
            "adx": 26,
            "patterns": [{"direction": "bullish"}],
        },
        "M15": {"trend": {"trend": "bullish"}, "patterns": [{"direction": "bullish"}]},
        "M5": {
            "price": m5_close,
            "ema20": 1.099,
            "rsi14": 55,
            "atr": 0.0008,
            "atr_sma20": 0.0008,
            "trend": {"atr": 0.0008, "trend": "bullish" if m5_confirm else "bearish"},
            "last_candles": [
                {"open": 1.099, "high": 1.0995, "low": 1.0988, "close": 1.0992},
                {"open": 1.0992, "high": 1.1001, "low": 1.0991, "close": m5_close},
            ],
        },
        "M1": {
            "price": 1.10,
            "ema9": 1.099,
            "vwap": 1.099,
            "volume_last": m1_volume,
            "vol_sma20": 100,
            "william_r": -50,
            "william_r_prev": -70,
            "patterns": [{"pattern": "morning_star", "direction": "bullish"}],
            "last_candles": [
                {"open": 1.0995, "high": 1.0998, "low": 1.0985, "close": 1.099},
                {"open": 1.099, "high": 1.1001, "low": 1.0989, "close": 1.10},
            ],
        },
    }


def _score(**kwargs) -> dict:
    return candidate_score(
        _features(**{k: v for k, v in kwargs.items() if k in ("m5_confirm", "m1_volume")}),
        spread_points=5,
        max_spread_points=18,
        session_ok=True,
        price=1.10,
        demo_permissive=bool(kwargs.get("demo_permissive")),
    )


def _hunter() -> HunterAgent:
    return HunterAgent("hunter", AgentConfig(name="h", model="x"), DummyLLM())


def _market_ctx() -> dict:
    feats = _features(m1_volume=100.0)
    return {
        "symbol": "EURUSD",
        "price": 1.10,
        "spread_points": 5,
        "session_ok": True,
        "session": "london",
        "atr_m5": 0.0008,
        "atr_h1": 0.001,
        "supports": [1.0995],
        "resistances": [1.1020],
        "point": 0.00001,
        "features": feats,
    }


_CANDIDATE = {"score": 72, "grade": "A", "direction": "BUY", "reasons": ["test"], "pattern": "morning_star"}


# --------------------------------------------------------------- default OFF
def test_default_candidate_still_rejects_stage4_with_cap():
    out = _score()
    assert out["stage_failed"] == "stage4_m1_trigger"
    assert out["score"] <= 59
    assert out["grade"] == "C"
    assert "mode" not in out


def test_default_hunter_still_rejects_missing_m1_trigger():
    assert _hunter()._deterministic_plan("EURUSD", _market_ctx(), dict(_CANDIDATE)) is None


# --------------------------------------------------------------- mode aktif
def test_permissive_candidate_allows_stage4_when_score_ge_45():
    out = _score(demo_permissive=True)
    assert out["stage_failed"] == "stage4_optional"
    assert out["stage4_optional"] is True
    assert out["score"] > 59
    assert out["mode"] == "demo_permissive"
    assert out["demo_permissive"] is True


def test_permissive_does_not_bypass_stage3():
    out = _score(m5_confirm=False, demo_permissive=True)
    assert out["stage_failed"] == "stage3_m5_confirm"
    assert out["score"] <= 55
    assert out["mode"] == "demo_permissive"


def test_permissive_hunter_can_plan_without_m1_trigger():
    plan = _hunter()._deterministic_plan(
        "EURUSD", _market_ctx(), dict(_CANDIDATE), demo_permissive=True
    )
    assert plan is not None
    assert plan.decision == "BUY"
    assert plan.strategy_mode == "demo_permissive"
    assert "[DEMO PERMISSIVE" in plan.thesis


def test_stage4_optional_rule():
    assert stage4_optional_allowed(score=45, h1_m5_aligned=True) is True
    assert stage4_optional_allowed(score=44.9, h1_m5_aligned=True) is False
    assert stage4_optional_allowed(score=80, h1_m5_aligned=False) is False


# --------------------------------------------------------------- guard akun
def test_guard_rejects_real_account_even_when_requested():
    st = guard(is_requested=True, trade_mode=2, connected=True, execution_mode="demo")
    assert st["requested"] is True
    assert st["active"] is False
    assert st["account_is_demo"] is False
    assert "REAL" in st["reason"]
    assert "tidak pernah dilonggarkan" in st["reason"]


def test_guard_allows_only_demo_account():
    st = guard(is_requested=True, trade_mode=0, connected=True, execution_mode="demo")
    assert st["active"] is True
    assert st["account_is_demo"] is True
    assert "demo" in st["reason"]


def test_guard_off_by_default():
    st = guard(is_requested=False, trade_mode=0, connected=True, execution_mode="demo")
    assert st["active"] is False
    assert st["reason"] == "nonaktif (default)"


def test_guard_refuses_unverified_connection():
    st = guard(is_requested=True, trade_mode=0, connected=False, execution_mode="demo")
    assert st["active"] is False
    assert "tidak terhubung" in st["reason"]


def test_requested_from_env_or_yaml(monkeypatch):
    from app import config

    config.clear_config_cache()
    monkeypatch.setenv("DEMO_PERMISSIVE", "1")
    try:
        assert requested() is True
    finally:
        monkeypatch.delenv("DEMO_PERMISSIVE", raising=False)
        config.clear_config_cache()
    # Default repo: OFF.
    assert requested() is False


def test_permissive_plan_still_passes_through_ev_gate():
    """Mode uji TIDAK mem-bypass EV gate: ini keterbatasan yang disengaja."""
    settings = Settings(
        execution_mode="demo",
        allow_live=False,
        auto_execute=True,
        demo_permissive=True,
    )
    engine = RiskEngine(BareClient(), settings, get_risk_config(), get_symbols_config())
    plan = TradePlan(
        symbol="EURUSD",
        decision="BUY",
        confidence=0.9,
        entry_price=1.1000,
        stop_loss=1.0992,
        take_profits=[{"price": 1.10056, "percent": 50}, {"price": 1.10112, "percent": 50}],
        grade="A",
        quality_score=80,
        p_win_hist=0.50,
        avg_win_r=1.05,
        avg_loss_r=1.0,
        cost_r=0.20,
        strategy_mode="demo_permissive",
    )
    dec = engine.evaluate(
        plan=plan,
        market_ctx={
            "price": 1.1000,
            "spread_points": 10,
            "point": 0.00001,
            "session_ok": True,
            "session": "london",
            "paused": False,
            "kill_switch": False,
            "atr_regime_ratio": 1.0,
            "tick_age_seconds": 5,
            "spec": {"point": 0.00001},
            "quality_score": 80,
            "candidate": {"score": 80, "grade": "A"},
        },
        account={"trade_mode": 0, "equity": 10000, "margin_free": 9000, "currency": "USD"},
        open_positions=[],
        stats={
            "trades_today": 0,
            "losses_today": 0,
            "consecutive_losses": 0,
            "daily_loss_pct": 0.0,
            "closed_pnl_today": 0.0,
            "start_balance_today": 10000.0,
            "max_drawdown_pct": 0.0,
            "last_loss_time": None,
        },
        news_ctx={"blackout": {"active": False}},
        terminal={"connected": True, "trade_allowed": True},
    )
    assert not dec.approved
    assert dec.checks.get("ev_gate") is False
    assert any("EV" in r for r in dec.reasons)


def test_risk_engine_still_rejects_real_account_in_demo_permissive():
    settings = Settings(
        execution_mode="demo",
        allow_live=False,
        auto_execute=True,
        demo_permissive=True,
    )
    engine = RiskEngine(BareClient(), settings, get_risk_config(), get_symbols_config())
    plan = TradePlan(
        symbol="EURUSD",
        decision="BUY",
        confidence=0.9,
        entry_price=1.1000,
        stop_loss=1.0992,
        take_profits=[{"price": 1.10112, "percent": 100}],
        grade="A",
        quality_score=80,
        strategy_mode="demo_permissive",
    )
    dec = engine.evaluate(
        plan=plan,
        market_ctx={
            "price": 1.1000,
            "spread_points": 10,
            "point": 0.00001,
            "session_ok": True,
            "session": "london",
            "paused": False,
            "kill_switch": False,
            "atr_regime_ratio": 1.0,
            "tick_age_seconds": 5,
            "spec": {"point": 0.00001},
            "quality_score": 80,
            "candidate": {"score": 80, "grade": "A"},
        },
        account={"trade_mode": 2, "equity": 10000, "margin_free": 9000, "currency": "USD"},
        open_positions=[],
        stats={
            "trades_today": 0,
            "losses_today": 0,
            "consecutive_losses": 0,
            "daily_loss_pct": 0.0,
            "closed_pnl_today": 0.0,
            "start_balance_today": 10000.0,
            "max_drawdown_pct": 0.0,
            "last_loss_time": None,
        },
        news_ctx={"blackout": {"active": False}},
        terminal={"connected": True, "trade_allowed": True},
    )
    assert not dec.approved
    assert dec.checks.get("real_account_guard") is False
    assert any("REAL" in r for r in dec.reasons)


# --------------------------------------------------------------- penanda trade
def test_trade_record_carries_strategy_mode_marker():
    engine = ExecutionEngine(
        BareClient(),
        object(),
        settings=Settings(execution_mode="paper", auto_execute=True),
        risk_cfg=get_risk_config(),
        symbols_cfg=get_symbols_config(),
    )
    plan = TradePlan(
        symbol="EURUSD",
        decision="BUY",
        confidence=0.8,
        entry_price=1.1000,
        stop_loss=1.0992,
        take_profits=[{"price": 1.1012, "percent": 100}],
        grade="A",
        quality_score=80,
        strategy_mode="demo_permissive",
    )
    trade = engine._open_trade_record(
        FakeSession(),
        plan=plan,
        decision_id=None,
        volume=0.01,
        price=1.1000,
        sl=1.0992,
        tp=1.1012,
        mode="demo",
        ticket=None,
        order_id=None,
        risk_amount=10.0,
        strategy_mode=plan.strategy_mode,
    )
    assert trade.strategy_mode == "demo_permissive"
    assert trade.plan.get("strategy_mode") == "demo_permissive"
