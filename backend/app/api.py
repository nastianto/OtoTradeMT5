from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from .config import DATA_DIR, get_agents_config, save_agents_config, save_risk_config
from .db import session_scope
from .office import office_activity
from .orchestrator import Orchestrator

router = APIRouter(prefix="/api")


def _orch(request: Request) -> Orchestrator:
    orch = getattr(request.app.state, "orchestrator", None)
    if orch is None:
        raise HTTPException(status_code=503, detail="Orchestrator belum siap")
    return orch


# ---------------------------------------------------------------------- status
@router.get("/status")
def status(request: Request) -> dict:
    return _orch(request).status()


@router.get("/memory")
def memory(request: Request) -> dict:
    from .db import session_scope, TradeMemory
    with session_scope() as session:
        rows = session.query(TradeMemory).order_by(TradeMemory.created_at.desc()).limit(50).all()
    # win rate by symbol
    from collections import defaultdict
    stats = defaultdict(lambda: {"wins": 0, "losses": 0, "pnl": 0.0})
    for r in rows:
        s = stats[r.symbol]
        if r.result == "win":
            s["wins"] += 1
        else:
            s["losses"] += 1
        s["pnl"] += float(r.profit or 0)
    summary = {k: {"wins": v["wins"], "losses": v["losses"], "win_rate": round(v["wins"] / (v["wins"] + v["losses"]) * 100, 1) if (v["wins"] + v["losses"]) else 0, "pnl": round(v["pnl"], 2)} for k, v in stats.items()}
    # Agregasi pembelajaran (per simbol/pola, cooldown, pelajaran).
    try:
        from .learning import overview as _learning_overview, maybe_refresh as _maybe, state as _state
        _maybe(min_interval=0.0)   # pastikan knowledge segar saat dashboard dibuka
        learn = _learning_overview()
        kstate = _state()
    except Exception:  # noqa: BLE001
        learn, kstate = {}, {}
    return {
        "memory": [{"id": r.id, "symbol": r.symbol, "side": r.side, "profit": r.profit, "result": r.result, "reason": r.close_reason, "pattern": r.pattern or "", "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows],
        "summary": summary,
        "learning": learn,
        "knowledge": kstate,
    }


@router.get("/account")
def account(request: Request) -> dict:
    return _orch(request).client.account_snapshot().model_dump()


@router.get("/config")
def config(request: Request) -> dict:
    orch = _orch(request)
    agents = get_agents_config()
    return {
        "mode": orch.settings.execution_mode,
        "auto_execute": orch.settings.auto_execute,
        "allow_live": orch.settings.allow_live,
        "max_llm_calls_per_day": orch.settings.max_llm_calls_per_day,
        "symbols": list(orch.symbols_cfg.symbols.keys()),
        "risk": orch.risk_cfg.risk,
        "sessions": {k: v.model_dump() for k, v in orch.risk_cfg.sessions.items()},
        "agents": {
            key: {
                "name": cfg.name,
                "model": cfg.model,
                "fallbacks": cfg.fallbacks,
                "vision": cfg.vision,
                "temperature": cfg.temperature,
                "max_output_tokens": cfg.max_output_tokens,
                "timeout_seconds": cfg.timeout_seconds,
            }
            for key, cfg in agents.agents.items()
        },
        "pipeline": agents.pipeline.model_dump(),
        "demo_permissive": orch.demo_permissive_state(),
        "demo_force_entry": orch.demo_force_entry_state(),
    }


@router.get("/agents")
def agents(request: Request) -> dict:
    cfg = get_agents_config()
    orch = _orch(request)
    usage = {row["agent"]: row for row in orch.usage()}
    return {
        "agents": [
            {
                "key": key,
                "name": agent.name,
                "model": agent.model,
                "fallbacks": agent.fallbacks,
                "vision": agent.vision,
                "usage": usage.get(key, {}),
            }
            for key, agent in cfg.agents.items()
        ],
        "llm": orch.llm.budget_status(),
    }


# ---------------------------------------------------------------------- trading
@router.get("/positions")
def positions(request: Request) -> dict:
    orch = _orch(request)
    return {"positions": orch.positions(), "mode": orch.settings.execution_mode}


@router.get("/trades")
def trades(request: Request, limit: int = Query(100, ge=1, le=500)) -> dict:
    return {"trades": _orch(request).trades(limit=limit)}


@router.get("/orders")
def orders(request: Request, limit: int = Query(50, ge=1, le=300)) -> dict:
    return {"orders": _orch(request).orders(limit=limit)}


@router.get("/decisions")
def decisions(request: Request, limit: int = Query(50, ge=1, le=300)) -> dict:
    return {"decisions": _orch(request).decisions(limit=limit)}


@router.get("/briefs")
def briefs(request: Request, limit: int = Query(30, ge=1, le=200)) -> dict:
    return {"briefs": _orch(request).briefs(limit=limit)}


@router.get("/events")
def events(
    request: Request,
    limit: int = Query(100, ge=1, le=500),
    level: str | None = Query(None),
) -> dict:
    raw = _orch(request).events(limit=limit, level=level)
    evs = raw if isinstance(raw, list) else (raw.get("events", []) if isinstance(raw, dict) else [])
    filtered = []
    for e in evs:
        src = str(e.get("source", "")).lower()
        lvl = str(e.get("level", "")).lower()
        msg = str(e.get("message", "")).lower()
        if lvl == "trade":
            filtered.append(e)
        elif src == "execution" and ("close" in msg or "filled" in msg or "pending" in msg):
            filtered.append(e)
        elif src == "pipeline" and ("filled" in msg or "pending" in msg):
            filtered.append(e)
    return {"events": filtered[:limit]}


@router.get("/office/activity")
def office_activity_feed(
    request: Request,
    ev: int | None = Query(None, ge=0),
    run: int | None = Query(None, ge=0),
    brief: int | None = Query(None, ge=0),
    dec: int | None = Query(None, ge=0),
    limit: int = Query(60, ge=1, le=200),
) -> dict:
    """Feed aktivitas nyata (events, agent runs, brief, setup) untuk Virtual Office.

    Tanpa parameter cursor: riwayat terakhir + cursor awal. Dengan cursor
    (ev/run/brief/dec dari respons sebelumnya): hanya item baru.
    """
    cursor = None
    if any(v is not None for v in (ev, run, brief, dec)):
        cursor = {"ev": ev, "run": run, "brief": brief, "dec": dec}
    with session_scope() as session:
        return office_activity(session, cursor=cursor, limit=limit)


@router.post("/office/chat")
async def office_chat(request: Request) -> dict:
    """Pengguna bicara dengan agen Virtual Office (baca-saja, tanpa aksi trading)."""
    from .agent_chat import reply as agent_reply

    orch = _orch(request)
    try:
        payload = await request.json()
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=400, detail="Body harus JSON")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Body harus objek JSON")
    try:
        return await asyncio.to_thread(
            agent_reply, orch, payload.get("agent", "auto"), payload.get("message", ""), payload.get("history") or []
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/equity")
def equity(request: Request, limit: int = Query(288, ge=1, le=2000)) -> dict:
    return {"equity": _orch(request).equity_curve(limit=limit)}


@router.get("/stats")
def stats(request: Request) -> dict:
    return _orch(request).status()["stats"]


@router.get("/usage")
def usage(request: Request) -> dict:
    orch = _orch(request)
    return {"usage": orch.usage(), "llm": orch.llm.budget_status()}


# ---------------------------------------------------------------------- market
@router.get("/symbols")
def symbols(request: Request) -> dict:
    orch = _orch(request)
    out = []
    for symbol, cfg in orch.symbols_cfg.symbols.items():
        resolved = orch.client.resolve_symbol(symbol)
        spec = orch.client.symbol_spec(symbol)
        bid, ask, source = orch.execution.prices(symbol)
        out.append(
            {
                "symbol": symbol,
                "resolved": resolved,
                "enabled": cfg.enabled,
                "cluster": cfg.cluster,
                "sessions": cfg.sessions,
                "max_spread_points": cfg.max_spread_points,
                "min_rr": cfg.min_rr,
                "risk_pct_by_grade": orch.risk_cfg.risk_pct_by_grade,
                "max_risk_pct_hard": orch.risk_cfg.max_risk_pct_hard,
                "bid": bid,
                "ask": ask,
                "price_source": source,
                "spread_points": ((ask - bid) / spec.point) if spec and ask and bid else None,
                "digits": spec.digits if spec else None,
            }
        )
    return {"symbols": out}


@router.get("/symbols/{symbol}")
def symbol_detail(request: Request, symbol: str) -> dict:
    return _orch(request).symbol_detail(symbol.upper())


@router.get("/news")
def news(request: Request) -> dict:
    return _orch(request).news_payload()


@router.get("/entry-conditions")
async def entry_conditions(request: Request) -> dict:
    """Kondisi masuk (biaya) per simbol -- BACA-SAJA, tanpa aksi trading.

    Spread vs ATR M5 sekarang, gerbang biaya bot, dan profil jam (jam termurah).
    Lihat backend/app/entry_conditions.py dan docs/analisis_pola_harga.md.
    """
    from .entry_conditions import get_service

    orch = _orch(request)
    return await asyncio.to_thread(get_service(request.app, orch).snapshot)


@router.get("/chart/{filename}")
def chart(filename: str) -> FileResponse:
    charts_dir = (DATA_DIR / "charts").resolve()
    path = (charts_dir / Path(filename).name).resolve()
    if not str(path).startswith(str(charts_dir)) or not path.is_file():
        raise HTTPException(status_code=404, detail="Chart tidak ditemukan")
    return FileResponse(path, media_type="image/png")


# ---------------------------------------------------------------------- control
@router.post("/control/{action}")
async def control(
    request: Request,
    action: str,
    confirm: bool = Query(False),
    symbol: str | None = Query(None),
) -> dict:
    orch = _orch(request)
    action = action.lower()
    if action == "pause":
        await asyncio.to_thread(orch.pause, "dashboard")
        return {"ok": True, "action": action, "paused": orch.paused}
    if action in ("resume", "unkill"):
        await asyncio.to_thread(orch.resume)
        return {"ok": True, "action": action, "paused": orch.paused, "kill_switch": orch.kill_switch}
    if action == "scan":
        results = await asyncio.to_thread(orch.manual_scan, symbol)
        return {"ok": True, "action": action, "results": results}
    if action == "closeall":
        if not confirm:
            raise HTTPException(status_code=400, detail="Tambahkan ?confirm=true")
        from .db import session_scope

        def _close() -> list[dict]:
            with session_scope() as session:
                return orch.execution.close_all(session, reason="dashboard_closeall")

        closed = await asyncio.to_thread(_close)
        return {"ok": True, "action": action, "closed": closed}
    if action == "close":
        t = request.query_params.get("ticket")
        if not t:
            raise HTTPException(status_code=400, detail="ticket required")
        try:
            res = await asyncio.to_thread(orch.client.close_position, int(t))
            return {"ok": True, "action": action, "result": res}
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc))
    if action == "resetdaily":
        if not confirm:
            raise HTTPException(status_code=400, detail="Tambahkan ?confirm=true")
        res = await asyncio.to_thread(orch.reset_daily_limits)
        return {"ok": True, "action": action, **res}

    if action == "kill":
        if not confirm:
            raise HTTPException(status_code=400, detail="Tambahkan ?confirm=true")
        await asyncio.to_thread(orch._trigger_kill, "dashboard")
        return {"ok": True, "action": action, "kill_switch": orch.kill_switch}
    if action == "hold":
        ticket = request.query_params.get("ticket")
        state = str(request.query_params.get("state", "true")).lower() in ("true", "1", "yes", "on")
        if not ticket:
            raise HTTPException(status_code=400, detail="ticket required")
        try:
            res = await asyncio.to_thread(orch.hold_trade, int(ticket), state)
            return {"ok": True, "action": action, **res}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    if action == "holdall":
        if not confirm:
            raise HTTPException(status_code=400, detail="Tambahkan ?confirm=true")
        state = str(request.query_params.get("state", "true")).lower() in ("true", "1", "yes", "on")
        await asyncio.to_thread(orch.hold_all_trades, state)
        return {"ok": True, "action": action, "hold_all": orch.hold_all, "state": state}
    if action == "telegram_test":
        ok = await asyncio.to_thread(orch.test_telegram)
        return {"ok": ok}
    raise HTTPException(status_code=404, detail=f"Aksi tidak dikenal: {action}")


@router.post("/config/agents")
async def save_agents(request: Request) -> dict:
    orch = _orch(request)
    payload = await request.json()
    save_agents_config(payload)
    await asyncio.to_thread(orch.reload_config)
    return {"ok": True, "agents": orch.usage() and get_agents_config().agents and {k: v.model_dump() for k, v in get_agents_config().agents.items()}}


@router.post("/config/risk")
async def save_risk(request: Request) -> dict:
    orch = _orch(request)
    payload = await request.json()
    save_risk_config(payload)
    await asyncio.to_thread(orch.reload_config)
    return {"ok": True}


@router.post("/config/reload")
async def reload_config(request: Request) -> dict:
    orch = _orch(request)
    await asyncio.to_thread(orch.reload_config)
    return {"ok": True}
@router.websocket("/ws")
async def websocket_status(websocket: WebSocket) -> None:
    orch: Orchestrator = websocket.app.state.orchestrator
    await websocket.accept()
    try:
        while True:
            try:
                payload: dict[str, Any] = await asyncio.to_thread(orch.status)
                await websocket.send_json(payload)
            except Exception as exc:  # noqa: BLE001
                if isinstance(exc, WebSocketDisconnect):
                    return
                try:
                    await websocket.send_json({"error": str(exc)})
                except WebSocketDisconnect:
                    return
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        return
