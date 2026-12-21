"""Feed aktivitas nyata untuk Virtual Office 3D.

Menggabungkan tabel ``events``, ``agent_runs``, ``briefs`` dan ``decisions``
menjadi satu daftar kronologis, lalu memetakan setiap item ke agen yang
mengerjakannya:

    0 = Pak Budi (Agent 1 Macro & Regime)
    1 = Andi     (Agent 2 Signal Hunter)
    2 = Siti     (Agent 3 Portfolio Manager / risiko)
    3 = Rudi     (Agent 4 Execution Supervisor / eksekusi)
    None = sistem (pause/resume/engine)

Hanya membaca database; tidak pernah memicu trading.
"""
from __future__ import annotations

from typing import Any

import re

from sqlalchemy import select

from .config import get_symbols_config
from .db import AgentRun, Brief, Decision, Event
from .utils import utc_iso

AGENT_BY_RUN = {"macro": 0, "research": 0, "hunter": 1, "manager": 2, "executor": 3}

CURSOR_KEYS = ("ev", "run", "brief", "dec")


def _event_agent(source: str, level: str, message: str) -> int | None:
    src = (source or "").lower()
    msg = (message or "").lower()
    if src in ("execution", "executor", "forced_entry"):
        return 3
    if src in ("risk", "learning"):
        return 2
    if src == "pipeline":
        if "manager" in msg:
            return 2
        if "filled" in msg or "pending" in msg or "rejected" in msg:
            return 3
        return 1
    if src == "orchestrator":
        if "skip scan" in msg or "market closed" in msg or "scan" in msg:
            return 1
        if "daily review" in msg:
            return 2
        return None
    if level == "trade":
        return 3
    return None


def _event_kind(level: str, message: str) -> str:
    msg = (message or "").lower()
    if level == "trade":
        if msg.startswith("close") or "-> " in msg:
            return "trade_close"
        return "trade"
    if level in ("error", "warning"):
        return level
    return "info"


def _event_item(e: Event) -> dict[str, Any]:
    level = (e.level or "info").lower()
    return {
        "key": f"ev:{e.id}",
        "source": "event",
        "kind": _event_kind(level, e.message),
        "level": level,
        "agent": _event_agent(e.source, level, e.message),
        "symbol": _symbol_from_message(e.message),
        "text": (e.message or "").strip()[:280],
        "at": utc_iso(e.created_at),
    }


def _known_symbols() -> list[str]:
    try:
        return sorted(get_symbols_config().symbols.keys(), key=len, reverse=True)
    except Exception:  # noqa: BLE001
        return []


def _symbol_from_message(message: str) -> str:
    text = message or ""
    for sym in _known_symbols():
        if re.search(r"(?<![A-Z0-9])" + re.escape(sym) + r"(?![A-Z0-9])", text):
            return sym
    return ""


def _run_item(r: AgentRun) -> dict[str, Any]:
    ok = (r.status or "ok") == "ok"
    secs = (r.duration_ms or 0) / 1000.0
    sym = f" {r.symbol}" if r.symbol else ""
    if ok:
        text = f"Analisa{sym} selesai ({r.model or 'model'}, {secs:.1f} dtk)."
    else:
        text = f"Analisa{sym} gagal: {(r.error or 'error')[:160]}"
    return {
        "key": f"run:{r.id}",
        "source": "agent_run",
        "kind": "agent" if ok else "warning",
        "level": "info" if ok else "warning",
        "agent": AGENT_BY_RUN.get((r.agent or "").lower()),
        "symbol": r.symbol or "",
        "text": text,
        "at": utc_iso(r.created_at),
    }


def _brief_item(b: Brief) -> dict[str, Any]:
    conf = round(float(b.confidence or 0) * 100) if (b.confidence or 0) <= 1 else round(float(b.confidence))
    return {
        "key": f"brief:{b.id}",
        "source": "brief",
        "kind": "brief",
        "level": "info",
        "agent": 0,
        "symbol": b.symbol or "",
        "text": f"Brief {b.symbol}: bias {b.bias}, regime {b.regime}, confidence {conf}%.",
        "at": utc_iso(b.created_at),
    }


def _decision_item(d: Decision) -> dict[str, Any]:
    conf = round(float(d.confidence or 0) * 100) if (d.confidence or 0) <= 1 else round(float(d.confidence))
    return {
        "key": f"dec:{d.id}",
        "source": "decision",
        "kind": "signal",
        "level": "info",
        "agent": 1,
        "symbol": d.symbol or "",
        "text": f"Setup {d.decision} {d.symbol} (confidence {conf}%) diajukan ke Siti untuk cek risiko.",
        "at": utc_iso(d.created_at),
    }


def _parse_cursor(cursor: dict[str, Any] | None) -> dict[str, int] | None:
    if not cursor:
        return None
    out: dict[str, int] = {}
    for key in CURSOR_KEYS:
        try:
            out[key] = max(0, int(cursor.get(key) or 0))
        except (TypeError, ValueError):
            out[key] = 0
    return out


def office_activity(session, cursor: dict[str, Any] | None = None, limit: int = 60) -> dict[str, Any]:
    """Item aktivitas baru sejak ``cursor`` (urut lama → baru).

    Tanpa cursor: kembalikan riwayat terakhir (``history=True``) supaya halaman
    bisa mengisi feed tanpa menganimasikan kejadian lama.
    """
    limit = max(1, min(int(limit or 60), 200))
    cur = _parse_cursor(cursor)
    history = cur is None

    def fetch(model, key: str):
        stmt = select(model)
        if cur is not None:
            stmt = stmt.where(model.id > cur[key]).order_by(model.id.asc())
        else:
            stmt = stmt.order_by(model.id.desc())
        return list(session.scalars(stmt.limit(limit)).all())

    events = fetch(Event, "ev")
    runs = fetch(AgentRun, "run")
    briefs = fetch(Brief, "brief")
    decisions = fetch(Decision, "dec")

    items: list[dict[str, Any]] = []
    items += [_event_item(e) for e in events]
    items += [_run_item(r) for r in runs]
    items += [_brief_item(b) for b in briefs]
    # NO_TRADE/WAIT sudah tercatat sebagai event pipeline; hanya setup arah
    # (BUY/SELL) yang ditampilkan dari tabel decisions.
    items += [_decision_item(d) for d in decisions if str(d.decision or "").upper() in ("BUY", "SELL")]
    items.sort(key=lambda it: (it["at"], it["key"]))
    if history:
        items = items[-limit:]

    def max_id(rows, key: str) -> int:
        base = cur[key] if cur is not None else 0
        return max([base, *[int(r.id) for r in rows]])

    if cur is None:
        # Cursor awal = id terbesar saat ini, terlepas dari limit riwayat.
        new_cursor = {
            "ev": _latest_id(session, Event),
            "run": _latest_id(session, AgentRun),
            "brief": _latest_id(session, Brief),
            "dec": _latest_id(session, Decision),
        }
    else:
        new_cursor = {
            "ev": max_id(events, "ev"),
            "run": max_id(runs, "run"),
            "brief": max_id(briefs, "brief"),
            "dec": max_id(decisions, "dec"),
        }
    return {"items": items, "cursor": new_cursor, "history": history}


def _latest_id(session, model) -> int:
    row = session.scalars(select(model.id).order_by(model.id.desc()).limit(1)).first()
    return int(row or 0)
