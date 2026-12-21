"""Tes rebalance scalping: sizing ladder, min-lot, EV, urutan manajemen,
guard akun real, config baru, dan backtest hipotetis deterministik."""
from __future__ import annotations

import csv
import sys
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.backtest import replay_close_csv, simulate_hypothetical_trades  # noqa: E402
from app.config import Settings, get_agents_config, get_risk_config, get_symbols_config  # noqa: E402
from app.execution import ExecutionEngine  # noqa: E402
from app.orchestrator import Orchestrator  # noqa: E402
from app.risk import RiskEngine  # noqa: E402
from app.scalping import (  # noqa: E402
    estimate_ev_r,
    evaluate_entry_6stage,
    grade_from_score,
    passes_ev_gate,
    position_management_decision,
    quality_score,
    size_position,
    weighted_avg_win_r,
)
from app.schemas import AccountSnapshot, RiskDecision, SymbolSpec, TradePlan  # noqa: E402


class FakeClient:
    def __init__(self, trade_mode: int = 0) -> None:
        self.trade_mode = trade_mode
        self.order_calls = 0
        self.spec = SymbolSpec(
            symbol="EURUSD", digits=5, point=0.00001, tick_size=0.00001,
            tick_value=1.0, volume_min=0.01, volume_max=100.0,
            volume_step=0.01, contract_size=100000.0,
        )

    def resolve_symbol(self, symbol):
        return symbol

    def symbol_spec(self, symbol):
        return self.spec

    def tick(self, symbol):
        return {"bid": 1.10000, "ask": 1.10010, "time": 0}

    def rates(self, *a, **k):
        return pd.DataFrame()

    def calc_profit(self, side, symbol, volume, entry, exit_price):
        diff = (exit_price - entry) if side == "BUY" else (entry - exit_price)
        return diff * volume * 100000.0

    def calc_margin(self, side, symbol, volume, price):
        return 110.0 * volume

    def account_snapshot(self):
        return AccountSnapshot(login=1, server="Real-Server" if self.trade_mode == 2 else "Demo-Server",
                               trade_mode=self.trade_mode, connected=True)

    def market_order(self, **kwargs):
        self.order_calls += 1
        return {"retcode": 10009, "order": 1, "price": 1.1, "comment": "ok"}


class FakeMarket:
    def rates(self, *a, **k):
        return pd.DataFrame()


SPEC = {"volume_step": 0.01, "volume_min": 0.01, "volume_max": 100.0,
        "tick_size": 0.00001, "tick_value": 1.0, "point": 0.00001, "stops_level": 0}


def _plan(**over) -> TradePlan:
    base = dict(
        symbol="EURUSD", decision="BUY", confidence=0.7,
        entry_price=1.1000, stop_loss=1.0992,
        take_profits=[{"price": 1.10056, "percent": 50}, {"price": 1.10112, "percent": 50}],
        grade="A", quality_score=80,
        p_win_hist=0.58, avg_win_r=1.05, avg_loss_r=1.0, cost_r=0.10,
    )
    base.update(over)
    return TradePlan(**base)


def _market_ctx(**over) -> dict:
    ctx = {
        "price": 1.1000, "spread_points": 10, "point": 0.00001,
        "session_ok": True, "session": "london",
        "paused": False, "kill_switch": False,
        "atr_regime_ratio": 1.0, "tick_age_seconds": 5,
        "spec": dict(SPEC), "tick": {}, "resolved": "EURUSD",
        "quality_score": 80, "candidate_score": 80,
        "candidate": {"score": 80, "grade": "A"},
        "memory": {"samples": 25, "win_rate": 0.58},
    }
    ctx.update(over)
    return ctx


def _stats(**over) -> dict:
    st = {"trades_today": 0, "losses_today": 0, "consecutive_losses": 0,
          "daily_loss_pct": 0.0, "closed_pnl_today": 0.0, "start_balance_today": 10000.0,
          "max_drawdown_pct": 0.0, "last_loss_time": None}
    st.update(over)
    return st


def _engine(settings=None, client=None) -> RiskEngine:
    return RiskEngine(
        client or FakeClient(),
        settings or Settings(execution_mode="paper", allow_live=False, auto_execute=True),
        get_risk_config(), get_symbols_config(),
    )


# ---------------------------------------------------------------------------
# Sizing ladder & min-lot
# ---------------------------------------------------------------------------

def test_grade_thresholds():
    assert grade_from_score(100) == "A"
    assert grade_from_score(75) == "A"
    assert grade_from_score(74) == "B"
    assert grade_from_score(60) == "B"
    assert grade_from_score(59) == "C"


def test_sizing_ladder_exact():
    # EURUSD: SL 8 pip, pip value $10/lot -> loss/lot $80
    a = size_position(equity=10000, sl_pips=8, pip_value_per_lot=10, grade="A")
    assert a.accepted and a.lot == pytest.approx(1.87)  # 150/80=1.875 floor step
    assert a.actual_risk_pct == pytest.approx(0.01496, abs=1e-6)
    b = size_position(equity=10000, sl_pips=8, pip_value_per_lot=10, grade="B")
    assert b.accepted and b.lot == pytest.approx(0.93)  # 75/80=0.9375
    c = size_position(equity=10000, sl_pips=8, pip_value_per_lot=10, grade="C")
    assert not c.accepted and c.reason == "grade_c_no_trade" and c.lot == 0.0


def test_min_lot_rejected_on_11_usd_account():
    r = size_position(equity=11.26, sl_pips=8, pip_value_per_lot=10, grade="A")
    assert not r.accepted
    assert r.reason == "min_lot_risk_too_high"
    assert r.lot == 0.0
    assert r.implied_risk_pct == pytest.approx(0.8 / 11.26, abs=1e-4)  # ~7.1%


def test_min_lot_within_hard_cap_is_explicit():
    # Equity 100, grade B: raw lot < min, tetapi implied 0.8% <= 3%
    r = size_position(equity=100, sl_pips=8, pip_value_per_lot=10, grade="B")
    assert r.accepted and r.lot == pytest.approx(0.01)
    assert any("min_lot_within_hard_cap" in w for w in r.warnings)
    assert r.actual_risk_pct == pytest.approx(0.008)


def test_risk_engine_size_min_lot_rejection_reason():
    # Mode demo: hard cap 3% tetap menolak lot minimum pada saldo 11.26.
    # (Mode paper memakai override khusus simulasi -- lihat test_cent.)
    engine = _engine(settings=Settings(execution_mode="demo", allow_live=False, auto_execute=True))
    lot, _amt, _pct, warnings = engine._size(
        plan=_plan(), symbol="EURUSD", resolved="EURUSD", entry=1.1, sl=1.0992,
        equity=11.26, margin_free=10.0, spec=dict(SPEC), cfg=get_symbols_config().symbols["EURUSD"],
    )
    assert lot == 0.0
    assert any("min_lot_risk_too_high" in w for w in warnings)


def test_risk_engine_size_grade_b():
    engine = _engine()
    plan = _plan(grade="B", quality_score=65)
    lot, amt, pct_points, _w = engine._size(
        plan=plan, symbol="EURUSD", resolved="EURUSD", entry=1.1, sl=1.0992,
        equity=10000.0, margin_free=9000.0, spec=dict(SPEC), cfg=get_symbols_config().symbols["EURUSD"],
    )
    assert lot == pytest.approx(0.93, abs=0.011)
    assert amt == pytest.approx(0.93 * 80, abs=1.0)
    assert pct_points == pytest.approx(0.744, abs=0.01)  # poin persen


# ---------------------------------------------------------------------------
# EV gate
# ---------------------------------------------------------------------------

def test_ev_formula_and_gate():
    assert estimate_ev_r(0.58, 1.05, 1.0, 0.10) == pytest.approx(0.089)
    assert estimate_ev_r(0.50, 1.05, 1.0, 0.10) == pytest.approx(-0.075)
    assert passes_ev_gate(0.089) is True
    assert passes_ev_gate(0.05) is False  # wajib > 0.05R (strict)
    assert passes_ev_gate(0.051) is True
    assert weighted_avg_win_r([(0.7, 50), (1.4, 50)]) == pytest.approx(1.05)


def test_risk_engine_ev_gate_rejects_thin_edge():
    engine = _engine()
    plan = _plan(p_win_hist=0.50, avg_win_r=1.05, avg_loss_r=1.0, cost_r=0.20)
    dec = engine.evaluate(plan=plan, market_ctx=_market_ctx(), account={
        "equity": 10000, "margin_free": 9000, "trade_mode": 0}, open_positions=[],
        stats=_stats(), news_ctx={"blackout": {"active": False}}, terminal={})
    assert not dec.approved
    assert dec.expected_ev_r == pytest.approx(-0.175)
    assert any("EV" in r for r in dec.reasons)


def test_risk_engine_min_lot_rejection_in_evaluate(pinned_risk_clock):
    engine = _engine(settings=Settings(execution_mode="demo", allow_live=False, auto_execute=True))
    dec = engine.evaluate(plan=_plan(), market_ctx=_market_ctx(), account={
        "equity": 11.26, "margin_free": 10.0, "trade_mode": 0}, open_positions=[],
        stats=_stats(), news_ctx={"blackout": {"active": False}},
        terminal={"connected": True, "trade_allowed": True})
    assert not dec.approved
    assert any("min_lot_risk_too_high" in r for r in dec.reasons)


def test_risk_engine_approved_baseline(pinned_risk_clock):
    engine = _engine()
    dec = engine.evaluate(plan=_plan(), market_ctx=_market_ctx(), account={
        "equity": 10000, "margin_free": 9000, "trade_mode": 0}, open_positions=[],
        stats=_stats(), news_ctx={"blackout": {"active": False}}, terminal={})
    assert dec.approved, dec.reasons
    assert dec.grade == "A"
    assert dec.lot == pytest.approx(1.87, abs=0.011)


# ---------------------------------------------------------------------------
# Guard akun real
# ---------------------------------------------------------------------------

def test_real_account_guard_risk_engine_even_with_auto_execute():
    settings = Settings(execution_mode="demo", allow_live=False, auto_execute=True)
    engine = _engine(settings=settings)
    dec = engine.evaluate(plan=_plan(), market_ctx=_market_ctx(), account={
        "equity": 11.26, "margin_free": 10.0, "trade_mode": 2, "login": 92045776, "server": "FinexBisnisSolusi-Real"},
        open_positions=[], stats=_stats(), news_ctx={"blackout": {"active": False}},
        terminal={"connected": True, "trade_allowed": True})
    assert not dec.approved
    assert any("trade_mode=2" in r and "ALLOW_LIVE=false" in r for r in dec.reasons)


def test_real_account_guard_paper_mode_simulation_allowed(pinned_risk_clock):
    # Mode paper pada terminal akun real: simulasi lokal boleh jalan
    # (tidak ada order_send), dengan warning eksplisit. Demo tetap ditolak.
    engine = _engine()  # paper
    dec = engine.evaluate(plan=_plan(), market_ctx=_market_ctx(), account={
        "equity": 10000, "margin_free": 9000, "trade_mode": 2, "login": 92045776,
        "server": "FinexBisnisSolusi-Real", "currency": "USD"},
        open_positions=[], stats=_stats(), news_ctx={"blackout": {"active": False}}, terminal={})
    assert dec.approved, dec.reasons
    assert dec.checks.get("real_account_guard") is True
    assert any("mode paper" in w for w in dec.warnings)


def test_real_account_guard_execution_engine_no_order_send():
    client = FakeClient(trade_mode=2)
    settings = Settings(execution_mode="demo", allow_live=False, auto_execute=True)
    engine = ExecutionEngine(client, FakeMarket(), settings=settings,
                             risk_cfg=get_risk_config(), symbols_cfg=get_symbols_config())
    risk = RiskDecision(approved=True, lot=0.01, risk_amount=0.8, risk_pct=0.75, rr=1.4)
    report = engine.execute_plan(
        object(), plan=_plan(), risk=risk, market_ctx=_market_ctx(),
        account={"trade_mode": 2}, terminal={"connected": True, "trade_allowed": True},
    )
    assert report.status == "rejected"
    assert "REAL" in report.message
    assert client.order_calls == 0


# ---------------------------------------------------------------------------
# Urutan manajemen posisi
# ---------------------------------------------------------------------------

def test_position_management_order_be_partial_trail():
    d1 = position_management_decision(progress_r=0.4, age_minutes=1)
    assert d1["actions"] == []
    d2 = position_management_decision(progress_r=0.6, age_minutes=2)
    assert d2["actions"] == ["breakeven"]
    assert d2["new_sl_r"] == pytest.approx(0.0625)
    d3 = position_management_decision(progress_r=0.8, age_minutes=3, breakeven_done=True)
    assert d3["actions"] == ["partial_tp"]
    d4 = position_management_decision(progress_r=1.2, age_minutes=5, breakeven_done=True,
                                      partial_done=True, current_sl_r=0.0625, trail_distance_r=0.4)
    assert d4["actions"] == ["trailing"]
    assert d4["new_sl_r"] == pytest.approx(0.8)
    # Semua belum dilakukan pada progress 1.2R: urutan persis BE -> partial -> trail
    dall = position_management_decision(progress_r=1.2, age_minutes=5, trail_distance_r=0.4)
    assert dall["actions"] == ["breakeven", "partial_tp", "trailing"]


def test_position_management_trailing_only_forward_and_time_stops():
    d = position_management_decision(progress_r=1.0, age_minutes=5, breakeven_done=True,
                                     partial_done=True, current_sl_r=0.9, trail_distance_r=0.4)
    assert "trailing" not in d["actions"]  # candidate 0.6R < SL 0.9R: tidak mundur
    ts = position_management_decision(progress_r=0.2, age_minutes=12)
    assert ts["close_reason"] == "time_stop"
    ts2 = position_management_decision(progress_r=0.4, age_minutes=12)
    assert ts2["close_reason"] is None
    hard = position_management_decision(progress_r=0.9, age_minutes=20, breakeven_done=True, partial_done=True)
    assert hard["close_reason"] == "hard_time_stop"
    inv = position_management_decision(progress_r=-0.2, age_minutes=1, invalidation_hit=True)
    assert inv["close_reason"] == "invalidation"


class _StubSession:
    def __init__(self):
        self.added = []

    def add(self, obj):
        self.added.append(obj)

    def flush(self):
        pass


def test_execution_manage_one_be_then_partial_paper():
    from app.db import Trade
    from app.utils import db_now

    settings = Settings(execution_mode="paper", allow_live=False, auto_execute=True)
    engine = ExecutionEngine(FakeClient(), FakeMarket(), settings=settings,
                             risk_cfg=get_risk_config(), symbols_cfg=get_symbols_config())
    session = _StubSession()
    plan = _plan()
    trade = Trade(symbol="EURUSD", side="BUY", volume=0.10, remaining_volume=0.10,
                  entry_price=1.1000, sl=1.0992, tp=1.10112, status="open", mode="paper",
                  magic=1, plan=plan.model_dump(), risk_amount=0.8, notes="",
                  opened_at=db_now())
    trade.breakeven_done = False
    trade.partial_done = False
    now = db_now()
    # progress 0.6R -> BE+buffer (entry + 0.5 pip)
    engine._manage_one(session, trade, 1.10048, 0.0008, now)
    assert trade.breakeven_done is True
    assert trade.sl == pytest.approx(1.10005, abs=1e-9)
    # progress 0.8R -> partial 50%
    engine._manage_one(session, trade, 1.10064, 0.0008, now)
    assert trade.partial_done is True
    assert trade.remaining_volume == pytest.approx(0.05, abs=0.011)


# ---------------------------------------------------------------------------
# Formula 6 tahap
# ---------------------------------------------------------------------------

def _good_ctx() -> dict:
    return {
        "env": {
            "connected": True, "paused": False, "kill_switch": False,
            "session": "london", "spread_points": 10, "max_spread_points": 12,
            "news_blackout_active": False, "atr_ratio": 1.0,
            "now": datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc),
            "tick_age_seconds": 10,
        },
        "h1": {"price": 1.1005, "close": 1.1005, "ema20": 1.1000, "ema50": 1.0990,
               "rsi14": 55, "ema_separation_pips": 10},
        "m5": {"price": 1.1005, "close": 1.1005, "ema20": 1.1000, "rsi14": 55,
               "last_candles": [{"high": 1.1000, "low": 1.0990},
                                {"high": 1.1002, "low": 1.1000}]},
        "m1": {"price": 1.1005, "close": 1.1005, "ema9": 1.1000, "vwap": 1.1000,
               "volume_last": 300, "vol_sma20": 100,
               "william_r": -50, "william_r_prev": -70,
               "patterns": [{"pattern": "morning_star", "direction": "bullish"}],
               "last_candles": [{"high": 1.1000, "low": 1.0995, "close": 1.1000},
                                {"high": 1.1006, "low": 1.1000, "close": 1.1005}]},
        "entry_price": 1.1005, "structure_level": 1.1000, "atr_m5": 0.0008,
        "sl_pips": 8, "spread_pips": 1.0, "tp_pips": 11.2, "rr": 1.4,
        "atr_h1_pips": 10,
        "take_profits_r": [(0.7, 50), (1.4, 50)],
        "memory": {"samples": 25, "win_rate": 0.58, "avg_loss_r": 1.0, "cost_r": 0.10},
        "equity": 10000, "pip_value_per_lot": 10.0,
        "volume_min": 0.01, "volume_step": 0.01, "volume_max": 100.0,
    }


def test_six_stage_approved():
    dec = evaluate_entry_6stage(_good_ctx())
    assert dec.approved, dec.to_dict()
    assert dec.direction == "BUY"
    assert dec.grade in ("A", "B")
    assert dec.score >= 60
    assert dec.ev_r is not None and dec.ev_r > 0.05


def test_six_stage_failures():
    ctx = _good_ctx(); ctx["env"]["paused"] = True
    d = evaluate_entry_6stage(ctx)
    assert (d.stage, d.reason) == ("stage1_environment", "paused")

    ctx = _good_ctx(); ctx["env"]["atr_ratio"] = 1.7
    assert evaluate_entry_6stage(ctx).reason == "atr_regime_out_of_range"

    ctx = _good_ctx(); ctx["env"]["tick_age_seconds"] = 61
    assert evaluate_entry_6stage(ctx).reason == "tick_too_old"

    ctx = _good_ctx(); ctx["env"]["now"] = datetime(2026, 12, 4, 19, 0, tzinfo=timezone.utc)  # Jumat
    assert evaluate_entry_6stage(ctx).reason == "friday_cutoff"

    ctx = _good_ctx(); ctx["h1"]["rsi14"] = 50
    d = evaluate_entry_6stage(ctx)
    assert d.stage == "stage2_h1_bias"

    ctx = _good_ctx(); ctx["m5"]["rsi14"] = 45
    assert evaluate_entry_6stage(ctx).stage == "stage3_m5_confirm"

    ctx = _good_ctx(); ctx["m1"]["volume_last"] = 100
    d = evaluate_entry_6stage(ctx)
    assert d.stage == "stage4_m1_trigger"

    ctx = _good_ctx(); ctx["sl_pips"] = 2.0; ctx["tp_pips"] = 3.0; ctx["rr"] = 1.5
    d = evaluate_entry_6stage(ctx)
    assert d.reason == "sl_below_2_2x_spread"

    ctx = _good_ctx(); ctx["memory"] = {"samples": 25, "win_rate": 0.50, "avg_loss_r": 1.0, "cost_r": 0.30}
    d = evaluate_entry_6stage(ctx)
    assert d.stage == "stage6_economics" and d.reason == "ev_below_minimum"

    ctx = _good_ctx(); ctx["equity"] = 11.26
    d = evaluate_entry_6stage(ctx)
    assert d.reason == "min_lot_risk_too_high"


def test_quality_score_memory_neutral_under_20_samples():
    q = quality_score(direction="BUY", h1=_good_ctx()["h1"], m5=_good_ctx()["m5"],
                      m1=_good_ctx()["m1"], env=_good_ctx()["env"],
                      spread_pips=1.0, sl_pips=8, tp_pips=11.2, atr_h1_pips=10,
                      memory={"samples": 3, "win_rate": 0.1})
    assert q["components"]["memory"] == 5.0
    assert q["components"]["trend"] + q["components"]["trigger"] > 0


# ---------------------------------------------------------------------------
# Config & file
# ---------------------------------------------------------------------------

def test_risk_config_new_model():
    raw = yaml.safe_load((ROOT / "config" / "risk.yaml").read_text(encoding="utf-8"))
    assert raw["risk_mode"] == "pct_equity"
    assert raw["risk_pct_by_grade"] == {"A": 0.015, "B": 0.0075, "C": 0.0}
    assert raw["max_risk_pct_hard"] == 0.03
    assert raw["risk"]["min_rr"] == 1.4
    assert raw["paper_allow_min_lot"] is True
    assert raw["risk"]["paper_allow_min_lot"] is True
    assert raw["risk"]["max_trades_per_day"] == 10
    cfg = get_risk_config()
    assert cfg.risk_pct_for_grade("A") == 0.015
    assert cfg.risk_pct_for_grade("B") == 0.0075
    assert cfg.risk_pct_for_grade("C") == 0.0
    assert cfg.max_risk_pct_hard == 0.03


def test_symbols_and_agents_config():
    scfg = get_symbols_config()
    for sym, c in scfg.symbols.items():
        assert c.min_rr >= 1.4, sym
        assert not hasattr(c, "risk_pct") or getattr(c, "risk_pct", None) is None, sym
    assert scfg.symbols["EURUSD"].max_spread_points == 12
    assert scfg.symbols["GBPUSD"].max_spread_points == 15
    assert scfg.symbols["USDJPY"].max_spread_points == 12
    assert scfg.symbols["XAUUSD"].max_spread_points == 45
    raw = yaml.safe_load((ROOT / "config" / "symbols.yaml").read_text(encoding="utf-8"))
    assert all("risk_pct" not in c for c in raw["symbols"].values())

    pipe = get_agents_config().pipeline
    assert pipe.min_candidate_score == 60
    assert pipe.min_brief_confidence == 0.45
    assert pipe.min_manager_confidence == 0.45
    assert pipe.max_decisions_per_day == 40
    assert pipe.scan_interval_seconds == 15
    assert pipe.symbol_cooldown_minutes == 5
    assert pipe.candidate_cooldown_minutes == 3


def test_env_safety_invariants():
    """.env boleh paper/demo/live, tetapi tidak boleh kombinasi berbahaya.

    Nilai pasti EXECUTION_MODE bukan invarian: owner sengaja memakai demo.
    Yang diperiksa adalah keamanan: live+allow_live bersamaan ditolak, dan
    mode live (akun real) wajib start paused. Paper/demo tetap lolos.
    """
    env_path = ROOT / ".env"
    if not env_path.exists():
        pytest.skip("no .env")
    vals = {}
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip().lstrip("\ufeff")] = v.strip()

    def _truthy(value) -> bool:
        return str(value or "").strip().lower() in ("1", "true", "yes", "on")

    mode = str(vals.get("EXECUTION_MODE", "")).strip().lower()
    assert mode in ("paper", "demo", "live"), f"EXECUTION_MODE tidak dikenal: {mode!r}"
    allow_live = _truthy(vals.get("ALLOW_LIVE"))
    start_paused = _truthy(vals.get("START_PAUSED"))
    # Kombinasi berbahaya: live + allow_live sekaligus.
    assert not (mode == "live" and allow_live), "live + ALLOW_LIVE=true tidak boleh bersamaan di .env"
    # Akun real (mode live) wajib start paused.
    if mode == "live":
        assert start_paused, "mode live (akun real) wajib START_PAUSED=true"


def test_run_backend_bat_port_8010_and_real_start_state():
    """Banner .bat harus jujur: status mulai dibaca dari .env (startup_mode.py), bukan klaim PAUSED yang dikeraskan.

    Dulu banner selalu menulis "server mulai dalam keadaan PAUSED" padahal START_PAUSED=false di .env membuat
    server langsung aktif (dan dengan AUTO_EXECUTE=true mengirim order demo otomatis).
    """
    text = (ROOT / "run_backend.bat").read_text(encoding="utf-8")
    assert "127.0.0.1:8010" in text
    assert "--port 8010" in text
    assert "8000" not in text
    assert "startup_mode.py" in text
    assert "dalam keadaan PAUSED" not in text


def test_run_backend_lan_bat_banner_is_dynamic_too():
    text = (ROOT / "run_backend_lan.bat").read_text(encoding="utf-8")
    assert "--port 8010" in text
    assert "startup_mode.py" in text
    assert "dalam keadaan PAUSED" not in text


# ---------------------------------------------------------------------------
# _notify_auto benar-benar mengirim, dengan dedup + rate limit
# ---------------------------------------------------------------------------

def test_notify_auto_sends_with_dedup_and_rate_limit():
    class FakeTG:
        enabled = True

        def __init__(self):
            self.sent = []

        def send(self, text, level="info"):
            self.sent.append((text, level))
            return True

    orch = object.__new__(Orchestrator)
    orch.telegram = FakeTG()
    orch._notify_auto_seen = {}
    orch._notify_auto_last_at = 0.0
    orch._notify_auto("halo dunia", "info")
    orch._notify_auto("halo dunia", "info")  # dedup 60s
    assert len(orch.telegram.sent) == 1
    orch._notify_auto("pesan lain", "info")  # rate limit 1.5s
    assert len(orch.telegram.sent) == 1
    orch._notify_auto_last_at = 0.0
    orch._notify_auto("pesan lain", "info")
    assert len(orch.telegram.sent) == 2


# ---------------------------------------------------------------------------
# Backtest hipotetis
# ---------------------------------------------------------------------------

def test_backtest_hypothetical_400_trades_and_metrics():
    res = simulate_hypothetical_trades(400)
    assert res["n_trades"] == 400
    assert res["mode"] == "hypothetical_zero_drift_random_walk"
    assert 0.0 <= res["win_rate"] <= 1.0
    assert res["ev_r_after_cost"] == res["avg_r_after_cost"]
    assert res["max_drawdown_r"] >= 0
    assert res["sizing_rejections_at_tested_equity"]["min_lot_risk_too_high"] == 400
    # EV simulasi nol-drift setelah biaya TIDAK positif untuk seed default
    assert res["ev_r_after_cost"] < 0


def test_backtest_deterministic():
    a = simulate_hypothetical_trades(60, seed=20261206)
    b = simulate_hypothetical_trades(60, seed=20261206)
    assert a["ev_r_after_cost"] == b["ev_r_after_cost"]
    assert a["total_r_after_cost"] == b["total_r_after_cost"]


def test_backtest_csv_replay(tmp_path):
    path = tmp_path / "ohlc.csv"
    closes = []
    price = 1.1000
    for i in range(240):
        price += 0.0002 if (i // 20) % 2 == 0 else -0.0001
        closes.append(price)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["time", "open", "high", "low", "close"])
        for i, c in enumerate(closes):
            w.writerow([i, c, c + 0.0003, c - 0.0003, c])
    res = replay_close_csv(path, max_trades=50)
    assert res["mode"] == "csv_replay"
    assert res["n_trades"] >= 5
