from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.agents.base import BaseAgent  # noqa: E402
from app.config import AgentConfig, Settings, get_risk_config, get_symbols_config  # noqa: E402
from app.execution import ExecutionEngine  # noqa: E402
from app.indicators import build_features, candidate_score  # noqa: E402
from app.llm import extract_output_text, parse_json_text  # noqa: E402
from app.risk import RiskEngine  # noqa: E402
from app.schemas import SymbolSpec, TradePlan  # noqa: E402
from app.utils import pip_size, price_to_pips, round_step  # noqa: E402


class DummyLLM:
    pass


class FakeClient:
    def __init__(self) -> None:
        self.spec = SymbolSpec(
            symbol="EURUSD",
            digits=5,
            point=0.00001,
            tick_size=0.00001,
            tick_value=1.0,
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
            contract_size=100000.0,
        )

    def resolve_symbol(self, symbol: str) -> str:
        return symbol

    def symbol_spec(self, symbol: str) -> SymbolSpec:
        return self.spec

    def tick(self, symbol: str) -> dict:
        return {"bid": 1.10000, "ask": 1.10010}

    def rates(self, *args, **kwargs):
        return pd.DataFrame()

    def calc_profit(self, side, symbol, volume, entry, exit_price):
        diff = (exit_price - entry) if side == "BUY" else (entry - exit_price)
        return diff * volume * 100000.0

    def calc_margin(self, side, symbol, volume, price):
        return 110.0 * volume


class FakeMarket:
    def rates(self, *args, **kwargs):
        return pd.DataFrame()


def _ohlc(n: int = 260, drift: float = 0.00004) -> pd.DataFrame:
    idx = pd.date_range("2026-01-01", periods=n, freq="h", tz="UTC")
    base = 1.10 + np.arange(n) * drift
    wave = np.sin(np.arange(n) / 7) * 0.0012
    close = base + wave
    open_ = np.roll(close, 1)
    open_[0] = close[0]
    high = np.maximum(open_, close) + 0.0004
    low = np.minimum(open_, close) - 0.0004
    return pd.DataFrame(
        {
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "tick_volume": np.full(n, 100),
        },
        index=idx,
    )


def test_pip_and_rounding():
    assert pip_size("EURUSD") == 0.0001
    assert pip_size("USDJPY") == 0.01
    assert pip_size("XAUUSD") == 0.1
    assert price_to_pips("EURUSD", 0.0030) == pytest.approx(30.0)
    assert round_step(1.239, 0.01, "down") == pytest.approx(1.23)
    assert round_step(0.004, 0.01, "down") == 0.0


def test_json_extraction():
    payload = {
        "output": [
            {"type": "message", "content": [{"type": "output_text", "text": '{"a": 1}'}]}
        ]
    }
    assert extract_output_text(payload) == '{"a": 1}'
    assert parse_json_text("```json\n{\"ok\": true}\n```") == {"ok": True}
    assert parse_json_text("prose {\"ok\": false} tail") == {"ok": False}


def test_json_repair_variants():
    # trailing commas
    assert parse_json_text('{"a": 1, "b": [1, 2,],}') == {"a": 1, "b": [1, 2]}
    # smart quotes
    assert parse_json_text('{"note": \u201cbullish\u201d}') == {"note": "bullish"}
    # truncated mid string: salvage everything before the cut
    truncated = '{"bias": "bullish", "confidence": 0.7, "narrative": "harga naik teru'
    data = parse_json_text(truncated)
    assert data["bias"] == "bullish"
    assert data["confidence"] == 0.7
    assert isinstance(data["narrative"], str)
    # truncated right after a key colon: drop the dangling field
    data = parse_json_text('{"bias": "bearish", "confidence": 0.6, "regime":')
    assert data["bias"] == "bearish"
    assert "regime" not in data
    # unbalanced nesting (missing closers)
    data = parse_json_text('{"a": {"b": [1, 2')
    assert data["a"]["b"] == [1, 2]
    # trailing prose containing a brace
    assert parse_json_text('{"ok": true} note: {ignore}') == {"ok": True}
    with pytest.raises(ValueError):
        parse_json_text("   ")


def test_build_features_and_candidate():
    features = build_features(_ohlc(), symbol="EURUSD")
    assert features["rows"] == 260
    assert features["price"] > 0
    assert "trend" in features
    assert len(features["last_candles"]) == 10

    crafted = {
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
        # Tahap 3 (M5) + tahap 4 (M1) formula 6 tahap:
        "M5": {
            "price": 1.10,
            "ema20": 1.099,
            "rsi14": 55,
            "atr": 0.0008,
            "atr_sma20": 0.0008,
            "trend": {"atr": 0.0008},
            "last_candles": [
                {"open": 1.099, "high": 1.0995, "low": 1.0988, "close": 1.0992},
                {"open": 1.0992, "high": 1.1001, "low": 1.0991, "close": 1.10},
            ],
        },
        "M1": {
            "price": 1.10,
            "ema9": 1.099,
            "vwap": 1.099,
            "volume_last": 300,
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
    score = candidate_score(
        crafted, spread_points=5, max_spread_points=18, session_ok=True, price=1.10
    )
    assert score["direction"] == "BUY"
    assert score["score"] >= 70


def test_brief_aliases_and_levels():
    agent = BaseAgent("research", AgentConfig(name="r", model="x"), DummyLLM())
    brief = agent.clean_brief(
        {
            "bias_": "bearish",
            "bias_confidence": "0.62",
            "regime_": "trend_down",
            "narrative_id": "Turun dari resistance.",
            "key_levels": {"supports": ["4032-4036", 4010.5], "resistances": [4082]},
            "scenarios": [{"trigger": "reject", "direction": "bearish"}],
        },
        symbol="XAUUSD",
    )
    assert brief.symbol == "XAUUSD"
    assert brief.bias == "bearish"
    assert brief.confidence == pytest.approx(0.62)
    assert brief.regime == "trend_down"
    assert brief.narrative == "Turun dari resistance."
    assert brief.key_levels["supports"] == [4010.5]
    assert brief.key_levels["resistances"] == [4082.0]

    low = agent.clean_brief({"bias": "flat", "confidence_level": "low"}, symbol="EURUSD")
    assert low.bias == "neutral"
    assert low.confidence == pytest.approx(0.3)


def test_trade_plan_cleanup():
    agent = BaseAgent("manager", AgentConfig(name="m", model="x"), DummyLLM())
    plan = agent.clean_plan(
        {"decision": "LONG", "confidence": 2.5, "entry_price": 1.1},
        symbol="EURUSD",
    )
    # Directional signal without SL/TP must be cancelled.
    assert plan.decision == "NO_TRADE"
    assert plan.confidence == 1.0

    plan = agent.clean_plan(
        {
            "decision": "sell",
            "confidence": 0.8,
            "entry_price": 1.1,
            "stop_loss": 1.103,
            "take_profits": [{"price": 1.094, "percent": 50}],
            "entry_zone": [1.1, 1.101],
        },
        symbol="EURUSD",
    )
    assert plan.decision == "SELL"
    assert plan.take_profits[0].price == 1.094


def test_risk_sizing():
    settings = Settings(execution_mode="paper", auto_execute=False)
    risk_cfg = get_risk_config()
    symbols_cfg = get_symbols_config()
    engine = RiskEngine(FakeClient(), settings, risk_cfg, symbols_cfg)
    plan = TradePlan(
        symbol="EURUSD",
        decision="BUY",
        confidence=0.8,
        entry_price=1.1000,
        stop_loss=1.0990,
        take_profits=[{"price": 1.1014, "percent": 100}],
        grade="A",
        quality_score=80,
    )
    lot, risk_amount, risk_pct, warnings = engine._size(
        plan=plan,
        symbol="EURUSD",
        resolved="EURUSD",
        entry=1.1000,
        sl=1.0990,
        equity=100000.0,
        margin_free=90000.0,
        spec={
            "volume_step": 0.01,
            "volume_min": 0.01,
            "volume_max": 100.0,
            "tick_size": 0.00001,
            "tick_value": 1.0,
        },
        cfg=symbols_cfg.symbols["EURUSD"],
    )
    # Model baru: grade A = 1.5% equity. SL 10 pip = $100/lot pada
    # EURUSD sehingga $1500 / $100 = 15 lot; risk_pct hasil dalam
    # poin persen = 1.5.
    assert lot == pytest.approx(15.0)
    assert risk_amount == pytest.approx(1500.0)
    assert risk_pct == pytest.approx(1.5)
    assert isinstance(warnings, list)


def test_execution_helpers():
    settings = Settings(execution_mode="paper", auto_execute=True)
    engine = ExecutionEngine(
        FakeClient(),
        FakeMarket(),
        settings=settings,
        risk_cfg=get_risk_config(),
        symbols_cfg=get_symbols_config(),
    )
    spec = FakeClient().spec
    assert engine._norm_volume(1.234, spec) == pytest.approx(1.23)
    assert engine._norm_volume(0.001, spec) == 0.0
    assert engine._profit("BUY", "EURUSD", 1.0, 1.1000, 1.1010) == pytest.approx(100.0)
    assert engine._profit("SELL", "EURUSD", 1.0, 1.1000, 1.0990) == pytest.approx(100.0)

    friday_late = datetime(2026, 11, 6, 21, 0, tzinfo=timezone.utc)
    friday_noon = datetime(2026, 11, 6, 12, 0, tzinfo=timezone.utc)
    assert engine._weekend_close_due(friday_late.replace(tzinfo=None)) is True
    assert engine._weekend_close_due(friday_noon.replace(tzinfo=None)) is False


def test_trade_learning():
    from app.learning import aggregate, pattern_tag, streak_of

    # Pola kandidat dipetakan konsisten.
    assert pattern_tag(["Momentum Sniper 1-5m BUY", "volume"]) == "momentum_sniper"
    assert pattern_tag(["Pattern bullish reversal + Williams%R oversold"]) == "williams_bounce"
    assert pattern_tag(["Volume spike condition met"]) == "volume_spike"
    assert pattern_tag(["H4+H1 bullish alignment"]) == "trend_alignment"
    assert pattern_tag(["tidak dikenal"]) == "other"

    # Streak loss dihitung dari trade terbaru.
    assert streak_of(["loss", "loss", "win", "loss"]) == 2
    assert streak_of(["win", "loss"]) == 0
    assert streak_of([]) == 0

    rows = [
        {"result": "win", "profit": 1.0, "r": 1.2},
        {"result": "loss", "profit": -1.0, "r": -1.0},
        {"result": "win", "profit": 2.0, "r": 1.5},
        {"result": "loss", "profit": -0.5, "r": -0.5},
    ]
    st = aggregate(rows)
    assert st["n"] == 4
    assert st["wins"] == 2
    assert st["win_rate"] == pytest.approx(0.5)
    assert st["pnl"] == pytest.approx(1.5)
    assert st["streak"] == 0
    assert st["last"] == "WLWL"  # urutan sesi daftar (terbaru dulu di data asli)

    # Cooldown: 3 loss beruntun tapi sudah tua -> tidak aktif.
    from app.learning import cooldown_reason
    from datetime import timedelta
    from app.utils import db_now

    old = [{"result": "loss", "profit": -1, "r": -1, "created_at": db_now() - timedelta(minutes=300)}] * 3
    assert cooldown_reason("EURUSD", old) is None
    fresh = [{"result": "loss", "profit": -1, "r": -1, "created_at": db_now() - timedelta(minutes=10)}] * 3
    reason = cooldown_reason("EURUSD", fresh)
    assert reason is not None and "cooldown" in reason


def test_knowledge_refresh():
    from app import learning
    from app.db import init_db

    init_db()  # instalasi baru: tabel dibuat saat startup server, di test buat manual
    # Refresh memuat/membuat snapshot knowledge (versi >= 1).
    st = learning.maybe_refresh(min_interval=0.0, force=True)
    assert st is not None
    assert st["version"] >= 1
    assert st["total"] >= 0
    assert "symbols" in st and "global" in st and "updated_at" in st

    # Tanpa transaksi baru: versi tidak naik walau dihitung ulang.
    st2 = learning.maybe_refresh(min_interval=0.0, force=True)
    assert st2 is not None and st2["version"] == st["version"]

    # Cek biasa setelah mark_dirty: tidak ada trade baru -> tidak ada update.
    learning.mark_dirty()
    st3 = learning.maybe_refresh(min_interval=0.0)
    assert st3 is None or st3["version"] >= st["version"]

    # state() selalu mengembalikan snapshot terakhir untuk API/dashboard.
    ks = learning.state()
    assert ks.get("version") >= 1
    assert ks.get("last_memory_id", -1) >= 0
