"""Tes profil strategi quick scalp (backend/app/quick_scalp.py)."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.agents.hunter import HunterAgent  # noqa: E402
from app.config import AgentConfig, Settings, get_risk_config, get_symbols_config  # noqa: E402
from app.quick_scalp import (  # noqa: E402
    DEFAULT_PARAMS,
    PROFILE_NAME,
    build_levels,
    compute_features,
    evaluate_signal,
    management_for,
    params_from_config,
    profile_active,
)
from app.risk import RiskEngine  # noqa: E402
from app.scalping import position_management_decision  # noqa: E402


def _uptrend_frames(end: datetime, *, pullback: bool = True):
    """M5 naik stabil; M1 naik lalu pullback ke EMA20 dan ditutup candle bullish."""
    m5_idx = pd.date_range(end=end, periods=120, freq="5min", tz="UTC")
    base = 1.1000 + np.arange(120) * 0.00008
    m5 = pd.DataFrame(
        {"open": base - 0.00002, "high": base + 0.0004, "low": base - 0.0004, "close": base},
        index=m5_idx,
    )
    m1_idx = pd.date_range(end=end, periods=80, freq="1min", tz="UTC")
    c = base[-1] - 0.0010 + np.arange(80) * 0.00002
    o = c - 0.00001
    h = c + 0.00005
    low = c - 0.00005
    if pullback:
        # 3 bar terakhir sebelum bar berjalan: dip menembus EMA20, lalu bullish kuat
        low[-4] = c[-4] - 0.0008
        o[-2] = c[-2] - 0.0002
        c[-2] = c[-2] + 0.0001
        h[-2] = c[-2] + 0.00002
    m1 = pd.DataFrame({"open": o, "high": h, "low": low, "close": c}, index=m1_idx)
    return m1, m5


def test_profile_flag_and_params_from_repo_config():
    cfg = get_risk_config()
    assert profile_active(cfg) is True
    p = params_from_config(cfg)
    assert p["tp_atr_mult"] < p["sl_atr_mult"]
    assert set(DEFAULT_PARAMS) <= set(p)


def test_closed_bar_only_features_drop_forming_bar():
    end = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)
    m1, m5 = _uptrend_frames(end)
    feat = compute_features(m1, m5, now=end.replace(second=20))
    assert feat["ok"]
    # bar 10:00 masih berjalan -> sinyal dari bar 09:59
    assert feat["signal_bar_time"].startswith("2026-12-15T09:59")


def test_buy_signal_on_pullback_in_m5_uptrend():
    end = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)
    m1, m5 = _uptrend_frames(end)
    feat = compute_features(m1, m5, now=end.replace(second=20))
    sig = evaluate_signal(feat, spread_price=0.00005)
    assert sig["direction"] == "BUY", sig
    assert 0 < sig["tp_dist"] < sig["sl_dist"]


def test_no_signal_without_pullback_confirmation():
    end = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)
    m1, m5 = _uptrend_frames(end, pullback=False)
    feat = compute_features(m1, m5, now=end.replace(second=20))
    feat["m1_touch_ema20_up"] = False
    assert evaluate_signal(feat, spread_price=0.00006)["direction"] is None


def test_target_must_cover_spread_and_session_hours():
    end = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)
    m1, m5 = _uptrend_frames(end)
    feat = compute_features(m1, m5, now=end.replace(second=20))
    wide = evaluate_signal(feat, spread_price=0.01)
    assert wide["direction"] is None and "spread" in wide["reason"]
    night = dict(feat, signal_hour_utc=3)
    assert evaluate_signal(night, spread_price=0.00006)["direction"] is None


def test_levels_and_profit_lock_management():
    sl, tp = build_levels("SELL", 1.2000, 0.0003, 0.0010)
    assert abs(sl - 1.2010) < 1e-12 and abs(tp - 1.1997) < 1e-12
    mgmt = management_for(DEFAULT_PARAMS, tp_dist=0.00035, sl_dist=0.0012, pip=0.0001)
    assert mgmt["partial_at_r"] >= 50 and mgmt["trail_after_r"] >= 50
    assert mgmt["time_stop_minutes"] == 10 and mgmt["hard_time_stop_minutes"] == 15
    # Saat 60% target tercapai SL dikunci di atas entry (profit kecil terjamin).
    lock_r = mgmt["breakeven_at_r"]
    dec = position_management_decision(
        progress_r=lock_r + 0.01,
        age_minutes=2,
        be_at_r=lock_r,
        be_buffer_r=mgmt["be_buffer_pips"] * 0.0001 / 0.0012,
        partial_at_r=mgmt["partial_at_r"],
        trail_after_r=mgmt["trail_after_r"],
        time_stop_minutes=mgmt["time_stop_minutes"],
        hard_time_stop_minutes=mgmt["hard_time_stop_minutes"],
    )
    assert "breakeven" in dec["actions"] and dec["new_sl_r"] > 0
    assert not dec["take_partial"]


def _hunter_plan():
    hunter = HunterAgent("hunter", AgentConfig(name="Hunter", model="dummy"), object())
    sig = {"direction": "BUY", "tp_dist": 0.0004, "sl_dist": 0.0012, "reason": "uji"}
    return hunter._quick_scalp_plan(
        "EURUSD",
        {"price": 1.1000, "bid": 1.1000, "ask": 1.10007},
        {"score": 55, "quick_scalp": sig},
    )


def test_hunter_builds_quick_scalp_plan_from_ask():
    plan = _hunter_plan()
    assert plan.decision == "BUY" and plan.strategy_mode == PROFILE_NAME
    assert plan.entry_price == 1.10007
    assert len(plan.take_profits) == 1 and plan.take_profits[0].percent == 100.0
    assert plan.rr < 1


def _evaluate(mode: str):
    settings = Settings(execution_mode=mode, allow_live=(mode == "live"), auto_execute=True)
    engine = RiskEngine(object(), settings, get_risk_config(), get_symbols_config())
    plan = _hunter_plan()
    return engine.evaluate(
        plan=plan,
        market_ctx={
            "price": 1.1000,
            "spread_points": 7,
            "point": 0.00001,
            "session_ok": True,
            "session": "london",
            "paused": False,
            "kill_switch": False,
            "atr_regime_ratio": 1.0,
            "tick_age_seconds": 2,
            "spec": {
                "point": 0.00001,
                "trade_tick_value": 1.0,
                "trade_tick_size": 0.00001,
                "volume_min": 0.01,
                "volume_step": 0.01,
                "volume_max": 100,
            },
            "candidate": {"score": 55, "grade": "B"},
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


def test_risk_accepts_quick_scalp_geometry_on_demo_with_ev_warning(pinned_risk_clock):
    dec = _evaluate("demo")
    assert dec.approved, dec.reasons
    assert dec.lot > 0
    assert dec.checks.get("rr") is True
    assert dec.checks.get("sl_distance") is True
    assert dec.checks.get("tp_spread_multiple") is True
    assert dec.checks.get("ev_gate") is True  # hanya peringatan di demo
    assert any("quick scalp demo" in w for w in dec.warnings)


def test_risk_keeps_ev_gate_hard_on_live(pinned_risk_clock):
    dec = _evaluate("live")
    assert dec.checks.get("ev_gate") is False
    assert not dec.approved


# ------------------------------------------------- loss beruntun harian
def test_consecutive_losses_count_only_today():
    """3 loss lama (hari lain) tidak boleh mengunci entry hari ini selamanya."""
    from datetime import timedelta

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.db import Base, Trade
    from app.stats import compute_stats
    from app.utils import db_now

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    s = Session(engine)
    old = db_now() - timedelta(days=5)
    for k in range(3):
        s.add(Trade(ticket=100 + k, symbol="EURUSD", side="BUY", volume=0.01, entry_price=1.1, status="closed",
                    profit=-0.4, mode="demo", opened_at=old, closed_at=old + timedelta(minutes=k)))
    s.commit()
    st = compute_stats({"balance": 5000, "equity": 5000, "login": 1}, s)
    assert st["consecutive_losses"] == 0
    assert st["consecutive_losses_all"] == 3
    now = db_now()
    for k in range(2):
        s.add(Trade(ticket=200 + k, symbol="EURUSD", side="BUY", volume=0.01, entry_price=1.1, status="closed",
                    profit=-0.4, mode="demo", opened_at=now, closed_at=now + timedelta(seconds=k)))
    s.commit()
    assert compute_stats({"balance": 5000, "equity": 5000, "login": 1}, s)["consecutive_losses"] == 2


def test_daily_reset_zeroes_daily_counters():
    """Reset limit harian: trade/loss/PnL sebelum reset_at tidak dihitung lagi."""
    from datetime import timedelta

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.db import Base, Trade
    from app.stats import compute_stats
    from app.utils import db_now

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    s = Session(engine)
    now = db_now()
    t0 = now.replace(hour=0, minute=0, second=1, microsecond=0)
    for k in range(10):
        s.add(Trade(ticket=300 + k, symbol="XAUUSD", side="SELL", volume=0.01, entry_price=3600.0,
                    status="closed", profit=-4.0 if k >= 8 else 2.0, mode="demo",
                    opened_at=t0 + timedelta(seconds=k), closed_at=t0 + timedelta(seconds=k, milliseconds=500)))
    s.commit()
    acct = {"balance": 5000, "equity": 5000, "login": 1}
    before = compute_stats(acct, s)
    assert before["trades_today"] == 10 and before["losses_today"] == 2 and before["consecutive_losses"] == 2
    after = compute_stats(acct, s, reset_at=t0 + timedelta(seconds=30))
    assert after["trades_today"] == 0
    assert after["losses_today"] == 0
    assert after["consecutive_losses"] == 0
    assert after["closed_pnl_today"] == 0
    assert after["daily_loss_pct"] == 0
    # reset kemarin tidak berpengaruh pada hari ini
    stale = compute_stats(acct, s, reset_at=t0 - timedelta(days=1))
    assert stale["trades_today"] == 10


def test_quick_scalp_gold_sl_bound_follows_atr(pinned_risk_clock):
    """XAU: SL 1.2x ATR (~88 pip emas) tidak boleh ditolak oleh batas pip forex 25."""
    from app.schemas import TradePlan

    settings = Settings(execution_mode="demo", allow_live=False, auto_execute=True)
    engine = RiskEngine(object(), settings, get_risk_config(), get_symbols_config())
    plan = TradePlan(symbol="XAUUSD", decision="SELL", confidence=0.6, entry_price=3790.0,
                     stop_loss=3798.78, take_profits=[{"price": 3787.44, "percent": 100}],
                     grade="B", quality_score=60, strategy_mode=PROFILE_NAME, validity_minutes=5,
                     p_win_hist=0.71, avg_win_r=0.195, avg_loss_r=0.56, cost_r=0.0)
    dec = engine.evaluate(
        plan=plan,
        market_ctx={"price": 3790.0, "spread_points": 18, "point": 0.01, "atr_m5": 7.32, "session_ok": True,
                    "session": "newyork", "paused": False, "kill_switch": False, "atr_regime_ratio": 1.0,
                    "tick_age_seconds": 2,
                    "spec": {"point": 0.01, "trade_tick_value": 1.0, "trade_tick_size": 0.01,
                             "volume_min": 0.01, "volume_step": 0.01, "volume_max": 100}},
        account={"trade_mode": 0, "equity": 5000, "margin_free": 4900, "currency": "USD"},
        open_positions=[],
        stats={"trades_today": 0, "losses_today": 0, "consecutive_losses": 0, "daily_loss_pct": 0.0,
               "closed_pnl_today": 0.0, "start_balance_today": 5000.0, "max_drawdown_pct": 0.0, "last_loss_time": None},
        news_ctx={"blackout": {"active": False}},
        terminal={"connected": True, "trade_allowed": True},
    )
    assert dec.checks.get("sl_distance") is True, dec.reasons
    assert dec.approved, dec.reasons


def test_calibrated_tick_value_prefers_order_calc_profit():
    """Broker yang salah isi trade_tick_value (XAU 10, XAG 0.1) dikoreksi oleh order_calc_profit."""
    from app.mt5_client import calibrated_tick_value

    # XAUUSD: 100 tick x 0.01 x 100 oz = 100 USD per lot -> 1.0 per tick
    assert calibrated_tick_value(10.0, lambda n: n * 1.0) == 1.0
    # XAGUSD: 0.001 x 5000 oz = 5 USD per tick
    assert calibrated_tick_value(0.1, lambda n: n * 5.0) == 5.0
    # cocok (selisih <= 5%): nilai broker dipertahankan
    assert calibrated_tick_value(0.6164, lambda n: -n * 0.62) == 0.6164
    # order_calc_profit gagal: tetap nilai broker
    assert calibrated_tick_value(1.0, lambda n: None) == 1.0
    assert calibrated_tick_value(1.0, lambda n: (_ for _ in ()).throw(RuntimeError())) == 1.0


def test_quick_scalp_risk_cap_keeps_gold_lot_small():
    """Dengan tick value emas yang benar (1.0/tick), quick scalp tetap lot kecil lewat quick_scalp.risk_pct."""
    from app.schemas import TradePlan

    settings = Settings(execution_mode="demo", allow_live=False, auto_execute=True)
    engine = RiskEngine(object(), settings, get_risk_config(), get_symbols_config())
    plan = TradePlan(symbol="XAUUSD", decision="SELL", confidence=0.6, entry_price=3618.85,
                     stop_loss=3622.96, take_profits=[{"price": 3617.69, "percent": 100}],
                     grade="B", quality_score=70, strategy_mode=PROFILE_NAME, validity_minutes=5)
    spec = {"tick_value": 1.0, "tick_size": 0.01, "point": 0.01, "volume_min": 0.01,
            "volume_step": 0.01, "volume_max": 100.0}
    lot, risk_amount, pct, _w = engine._size(plan=plan, symbol="XAUUSD", resolved="XAUUSD", entry=3618.85,
                                             sl=3622.96, equity=5000.0, margin_free=0.0, spec=spec,
                                             cfg=None, account_currency="USD")
    assert lot == 0.01
    assert abs(risk_amount - 4.11) < 0.01  # 1R = kerugian SL sebenarnya


def test_session_hours_shown_in_local_time():
    from app.utils import local_hours_text, local_tz_label, utc_hour_to_local

    assert local_hours_text(7, 20, offset_hours=7) == "14:00-03:00 WIB"
    assert local_hours_text(7, 20, offset_hours=8) == "15:00-04:00 WITA"
    assert local_hours_text(7, 20, offset_hours=9) == "16:00-05:00 WIT"
    assert local_hours_text(7, 20, offset_hours=0) == "07:00-20:00 UTC+0"
    assert utc_hour_to_local(7, offset_hours=-5) == "02:00"
    assert local_tz_label(5.5) == "UTC+5:30"
    feat = {"ok": True, "signal_hour_utc": 22, "m5_atr14": 1.0}
    reason = evaluate_signal(feat, spread_price=0.0)["reason"]
    assert "di luar jam quick scalp" in reason and "jam scalp" in reason


def test_session_focus_per_symbol():
    from app.quick_scalp import session_focus

    gold = ["london", "newyork"]
    jpy = ["london", "newyork", "asian"]
    t = lambda h, m=0: datetime(2026, 12, 17, h, m, tzinfo=timezone.utc)  # noqa: E731
    assert session_focus(gold, t(9))["mode"] == "in"
    assert session_focus(gold, t(2))["mode"] == "off"          # Asia: emas di luar sesinya
    assert session_focus(jpy, t(2))["mode"] == "in"            # JPY: sesi Asia buka
    assert session_focus(gold, t(21, 30))["mode"] == "rollover"
    assert session_focus(jpy, t(23, 0))["mode"] == "rollover"


def _strong_sell_feat(**over):
    feat = {
        "ok": True, "signal_hour_utc": 2, "signal_bar_time": "2026-12-17T02:00:00+00:00",
        "m5_close": 99.0, "m5_ema20": 99.5, "m5_ema50": 100.5, "m5_ema20_slope3": -0.3,
        "m5_atr14": 1.0, "m5_atr_sma20": 1.0,
        "m1_open": 99.3, "m1_close": 99.1, "m1_ema9": 99.2, "m1_ema20": 99.2,
        "m1_touch_ema20_up": False, "m1_touch_ema20_down": True,
    }
    feat.update(over)
    return feat


def test_off_session_needs_strong_signal():
    strong = evaluate_signal(_strong_sell_feat(), spread_price=0.02, session_mode="off", max_spread_price=0.1)
    assert strong["direction"] == "SELL" and strong["off_session"]
    # trend lemah: jarak EMA kecil -> hanya screening
    weak = evaluate_signal(_strong_sell_feat(m5_ema50=99.7), spread_price=0.02, session_mode="off",
                           max_spread_price=0.1)
    assert weak["direction"] is None and "belum cukup kuat" in weak["reason"]
    # sinyal yang sama lolos saat sesi buka
    assert evaluate_signal(_strong_sell_feat(m5_ema50=99.7), spread_price=0.02, session_mode="in")["direction"] == "SELL"
    # spread > 60% batas -> ditolak di luar sesi
    wide = evaluate_signal(_strong_sell_feat(), spread_price=0.07, session_mode="off", max_spread_price=0.1)
    assert wide["direction"] is None
    # rollover -> tidak ada entry
    assert evaluate_signal(_strong_sell_feat(), spread_price=0.02, session_mode="rollover")["direction"] is None


def test_off_session_management_is_shorter():
    normal = management_for(dict(DEFAULT_PARAMS), tp_dist=0.35, sl_dist=1.2, pip=0.1)
    off = management_for(dict(DEFAULT_PARAMS), tp_dist=0.35, sl_dist=1.2, pip=0.1, off_session=True)
    assert off["hard_time_stop_minutes"] < normal["hard_time_stop_minutes"]
    assert off["time_stop_minutes"] < normal["time_stop_minutes"]


def test_risk_session_check_follows_symbol_session(monkeypatch):
    """Quick scalp: sesi buka lolos, luar sesi hanya plan sinyal kuat, rollover ditolak."""
    from app import utils
    from app.schemas import TradePlan

    settings = Settings(execution_mode="demo", allow_live=False, auto_execute=True)
    engine = RiskEngine(object(), settings, get_risk_config(), get_symbols_config())

    def session_check(hour, pattern, symbol="XAUUSD"):
        monkeypatch.setattr(utils, "utcnow", lambda: datetime(2026, 12, 17, hour, 30, tzinfo=timezone.utc))
        plan = TradePlan(symbol=symbol, decision="SELL", confidence=0.6, entry_price=3790.0,
                         stop_loss=3798.78, take_profits=[{"price": 3787.44, "percent": 100}],
                         grade="B", quality_score=60, strategy_mode=PROFILE_NAME, pattern=pattern,
                         validity_minutes=5)
        dec = engine.evaluate(
            plan=plan, account={"trade_mode": 0, "equity": 5000, "margin_free": 4900, "currency": "USD"},
            market_ctx={"price": 3790.0, "session": "asian", "session_ok": False, "spread_points": 18,
                        "point": 0.01, "atr_m5": 7.32, "paused": False, "kill_switch": False},
            stats={"trades_today": 0, "losses_today": 0, "consecutive_losses": 0, "daily_loss_pct": 0.0},
            open_positions=[], news_ctx={"blackout": {"active": False}},
            terminal={"connected": True, "trade_allowed": True},
        )
        return dec.checks.get("session")

    assert session_check(9, "quick_scalp_pullback") is True              # London: emas buka
    assert session_check(2, "quick_scalp_pullback") is False             # Asia: emas luar sesi
    assert session_check(2, "quick_scalp_pullback_offsession") is True   # sinyal kuat luar sesi
    assert session_check(21, "quick_scalp_pullback_offsession") is False  # rollover
    assert session_check(2, "quick_scalp_pullback", symbol="USDJPY") is True  # JPY: sesi Asia buka
