from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.db import AgentRun, Base, Brief, Decision, Event  # noqa: E402
from app.office import office_activity  # noqa: E402


def _session() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return Session(engine)


def _seed(s: Session) -> None:
    t0 = datetime(2026, 12, 16, 8, 0, 0)
    s.add_all(
        [
            Brief(symbol="EURUSD", bias="bullish", confidence=0.62, regime="trend", created_at=t0),
            AgentRun(agent="macro", symbol="EURUSD", model="m", status="ok", duration_ms=4200, created_at=t0 + timedelta(seconds=1)),
            Decision(symbol="EURUSD", decision="BUY", confidence=0.7, created_at=t0 + timedelta(seconds=2)),
            Decision(symbol="GBPUSD", decision="NO_TRADE", confidence=0.0, created_at=t0 + timedelta(seconds=3)),
            Event(level="warning", source="risk", message="EURUSD BUY ditolak risiko: spread", created_at=t0 + timedelta(seconds=4)),
            Event(level="trade", source="execution", message="CLOSE EURUSD BUY #1 -> tp PnL $1.20 (+1.40R)", created_at=t0 + timedelta(seconds=5)),
            Event(level="info", source="orchestrator", message="Trading dipause (dashboard).", created_at=t0 + timedelta(seconds=6)),
            Event(level="info", source="pipeline", message="GBPUSD: NO_TRADE (0.00) - Hunter: tidak ada kandidat.", created_at=t0 + timedelta(seconds=7)),
        ]
    )
    s.commit()


def test_history_maps_items_to_agents_in_order():
    s = _session()
    _seed(s)
    res = office_activity(s)
    assert res["history"] is True
    items = res["items"]
    # NO_TRADE dari tabel decisions tidak diduplikasi (sudah ada event pipeline).
    assert [(it["source"], it["agent"]) for it in items] == [
        ("brief", 0),
        ("agent_run", 0),
        ("decision", 1),
        ("event", 2),
        ("event", 3),
        ("event", None),
        ("event", 1),
    ]
    close = items[4]
    assert close["kind"] == "trade_close"
    assert close["symbol"] == "EURUSD"
    assert res["cursor"] == {"ev": 4, "run": 1, "brief": 1, "dec": 2}


def test_cursor_returns_only_new_items():
    s = _session()
    _seed(s)
    cursor = office_activity(s)["cursor"]
    assert office_activity(s, cursor)["items"] == []

    s.add(Event(level="trade", source="execution", message="BUY EURUSD 0.01 lot filled", created_at=datetime(2026, 12, 16, 9)))
    s.add(AgentRun(agent="hunter", symbol="XAUUSD", status="error", error="timeout", created_at=datetime(2026, 12, 16, 9, 0, 1)))
    s.commit()
    res = office_activity(s, cursor)
    assert res["history"] is False
    assert [(it["kind"], it["agent"]) for it in res["items"]] == [("trade", 3), ("warning", 1)]
    assert res["cursor"]["ev"] == cursor["ev"] + 1
    assert res["cursor"]["run"] == cursor["run"] + 1
    assert office_activity(s, res["cursor"])["items"] == []
