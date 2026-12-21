"""Tes chat pengguna <-> agen Virtual Office."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.agent_chat import reply, route_agent, rule_reply  # noqa: E402
from app.config import AgentConfig  # noqa: E402


class _Res:
    def __init__(self, text):
        self.text = text


class _LLM:
    def __init__(self, text=None, fail=False):
        self.text, self.fail, self.calls = text, fail, []

    def call_text(self, **kw):
        self.calls.append(kw)
        if self.fail:
            raise RuntimeError("down")
        return _Res(self.text)


class _Cfg:
    def get(self, k, d=None):
        return "quick_scalp" if k == "strategy_profile" else d


class _AgentsCfg:
    agents = {k: AgentConfig(name=k, model="m", fallbacks=["f"]) for k in ("macro", "hunter", "manager", "executor")}


class _Orch:
    def __init__(self, llm):
        self.llm = llm
        self.agents_cfg = _AgentsCfg()
        self.risk_cfg = _Cfg()
        self.last_pipeline = {"EURUSD": "quick scalp: trend M5 naik, belum ada pullback"}

    def status(self):
        return {"mode": "demo", "paused": False, "account": {"equity": 5000}, "stats": {"closed_pnl_today": 0, "trades_today": 0}}

    def positions(self):
        return []

    def decisions(self, limit=6):
        return []

    def events(self, limit=10):
        return [{"created_at": "x", "source": "risk", "level": "warning", "message": "EURUSD ditolak"}]


def test_route_by_topic():
    assert route_agent("kenapa belum ada sinyal scalp?") == 1
    assert route_agent("berapa risiko dan batas rugi hari ini") == 2
    assert route_agent("posisi yang terbuka apa saja, sudah breakeven?") == 3
    assert route_agent("bagaimana berita dan bias makro USD") == 0


def test_llm_reply_uses_agent_model_and_data_context():
    llm = _LLM("Belum ada pullback di EURUSD, Bos.")
    out = reply(_Orch(llm), 1, "kenapa belum entry?")
    assert out["source"] == "llm" and out["name"] == "Andi"
    assert "EURUSD" in llm.calls[0]["user"] and llm.calls[0]["model"] == "m"
    assert out["mood"] and out["gesture"]


def test_fallback_to_data_reply_when_llm_down():
    out = reply(_Orch(_LLM(fail=True)), "auto", "kenapa belum ada sinyal?")
    assert out["source"] == "rule" and out["agent"] == 1
    assert "EURUSD" in out["text"]


def test_rule_reply_positions_and_empty_message():
    assert "tidak ada posisi" in rule_reply(3, "posisi?", {"open_positions": []})
    try:
        reply(_Orch(_LLM()), 0, "   ")
        raise AssertionError("harus error")
    except ValueError:
        pass
