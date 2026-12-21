"""Backfill trades.profit dari riwayat deal MT5 + dedup + rebuild trade_memory."""
import io, sys, time, json
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.config import get_settings
from app.db import (
    Order, Trade, TradeMemory, Decision, Setting, add_event, session_scope, db_now,
)
from app.mt5_client import MT5Client
from app.utils import session_name
from app.learning import pattern_tag, mark_dirty
from sqlalchemy import select

settings = get_settings()
client = MT5Client()
client.connect()
print("MT5 connected:", client.account_snapshot().login)

now = db_now()
# Jendela lebar: 40 hari ke belakang.
start = now - timedelta(days=40)
end = now + timedelta(days=1)
print("Fetching deals window:", start, "->", end)
deals = client.history_deals(start, end) or []
print("Total deals fetched:", len(deals))

# Group deals by position_id.
by_pos = {}
for d in deals:
    pid = int(d.get("position_id") or 0)
    by_pos.setdefault(pid, []).append(d)

server_offset = client.server_offset_seconds()
print("server_offset_seconds:", server_offset)


def deal_pnl(ds):
    profit = sum(float(d.get("profit") or 0) for d in ds)
    commission = sum(float(d.get("commission") or 0) for d in ds)
    swap = sum(float(d.get("swap") or 0) for d in ds)
    return profit, commission, swap


def deal_exit_price(ds):
    outs = [d for d in ds if int(d.get("entry") or 0) == 1]
    target = outs[-1] if outs else ds[-1]
    return float(target.get("price") or 0), target


def deal_close_reason(ds, current):
    outs = [d for d in ds if int(d.get("entry") or 0) == 1]
    target = outs[-1] if outs else ds[-1]
    code = int(target.get("reason") or 0)
    mapped = {4: "sl", 5: "tp", 6: "stop_out"}.get(code)
    if mapped:
        return mapped
    if current in ("", "closed_unknown", "closed"):
        return "closed"
    return current


# ------------------------------------------------------------------ 1. Dedup trades
deduped = 0
with session_scope() as s:
    # Tickets with >1 row
    rows = s.scalars(select(Trade)).all()
    by_ticket = {}
    for r in rows:
        if r.ticket is None:
            continue
        by_ticket.setdefault(int(r.ticket), []).append(r)
    dup_tickets = {t: rs for t, rs in by_ticket.items() if len(rs) > 1}
    print("Dup tickets:", len(dup_tickets))
    deleted_trade_ids = set()
    for t, rs in dup_tickets.items():
        # keep: prefer notes != adopted marker; then earliest id
        def key(r):
            adopted = 1 if (r.notes or "").startswith("Diadopsi dari terminal") else 0
            return (adopted, r.id)
        rs_sorted = sorted(rs, key=key)
        keep = rs_sorted[0]
        for r in rs_sorted[1:]:
            # delete its trade_memory rows (window +/-2s)
            mems = s.scalars(
                select(TradeMemory).where(
                    TradeMemory.symbol == r.symbol,
                    TradeMemory.side == (r.side or ""),
                    TradeMemory.entry_price == float(r.entry_price or 0),
                )
            ).all()
            for m in mems:
                if m.created_at is not None and r.closed_at is not None:
                    delta = abs((m.created_at - r.closed_at).total_seconds())
                    if delta <= 3.0:
                        s.delete(m)
            s.delete(r)
            deleted_trade_ids.add(r.id)
            deduped += 1
    s.commit()
print("Deduped trade rows deleted:", deduped)

# ------------------------------------------------------------------ 2. Backfill closed trades from deals
updated = 0
skipped_no_deals = 0
skipped_paper = 0
total_pnl = 0.0
with session_scope() as s:
    trades = s.scalars(select(Trade).where(Trade.status == "closed")).all()
    # also finalize open trades that already have exit deals
    open_trades = s.scalars(select(Trade).where(Trade.status == "open")).all()
    print("Closed trades:", len(trades), "Open trades:", len(open_trades))
    for t in list(open_trades):
        ds = by_pos.get(int(t.ticket or 0)) if t.ticket else None
        if not ds:
            continue
        outs = [d for d in ds if int(d.get("entry") or 0) == 1]
        if not outs:
            continue
        # finalize
        t.status = "closed"
        print("  finalizing open trade", t.id, t.ticket, t.symbol)
    s.commit()

    # Re-query closed after finalization
    trades = s.scalars(select(Trade).where(Trade.status == "closed")).all()
    for t in trades:
        if (t.mode or "") == "paper":
            skipped_paper += 1
            continue
        if not t.ticket or int(t.ticket) <= 0:
            skipped_no_deals += 1
            continue
        ds = by_pos.get(int(t.ticket))
        if not ds:
            skipped_no_deals += 1
            continue
        profit, commission, swap = deal_pnl(ds)
        exit_price, last = deal_exit_price(ds)
        if exit_price <= 0:
            exit_price = float(t.exit_price or t.entry_price or 0)
        new_reason = deal_close_reason(ds, t.close_reason or "")
        # closed_at from last deal time - server_offset, clamped
        closed_at = t.closed_at
        try:
            ts = int(last.get("time") or 0)
            if ts:
                ca = datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None) - timedelta(seconds=server_offset)
                if ca > now:
                    ca = now
                if t.opened_at is not None and ca < t.opened_at:
                    ca = t.opened_at
                closed_at = ca
        except Exception:
            pass

        changed = False
        if round(float(t.profit or 0), 2) != round(profit, 2):
            t.profit = round(profit, 2); changed = True
        if round(float(t.commission or 0), 2) != round(commission, 2):
            t.commission = round(commission, 2); changed = True
        if round(float(t.swap or 0), 2) != round(swap, 2):
            t.swap = round(swap, 2); changed = True
        if exit_price > 0 and round(float(t.exit_price or 0), 6) != round(exit_price, 6):
            t.exit_price = exit_price; changed = True
        if new_reason and new_reason != (t.close_reason or ""):
            t.close_reason = new_reason; changed = True
        if closed_at is not None and t.closed_at != closed_at:
            t.closed_at = closed_at; changed = True
        if (t.risk_amount or 0) > 0:
            rm = round(profit / float(t.risk_amount), 2)
            if round(float(t.r_multiple or 0), 2) != rm:
                t.r_multiple = rm; changed = True
        if changed:
            updated += 1
        total_pnl += profit + commission + swap
    s.commit()
print("Backfilled trades:", updated, "| no-deals:", skipped_no_deals, "| paper:", skipped_paper)

# ------------------------------------------------------------------ 3. Rebuild trade_memory from closed trades
# Delete all memory rows, then recreate one per closed trade with correct result.
with session_scope() as s:
    old_count = s.query(TradeMemory).count()
    s.query(TradeMemory).delete()
    s.commit()
    print("Deleted old trade_memory rows:", old_count)

    trades = s.scalars(select(Trade).where(Trade.status == "closed")).all()
    inserted = 0
    for t in trades:
        pnl = float(t.profit or 0) + float(t.commission or 0) + float(t.swap or 0)
        result = "win" if pnl > 0 else "loss"
        # context from plan + decision
        cand = {}
        if t.decision_id:
            dec = s.get(Decision, t.decision_id)
            if dec is not None and isinstance(dec.payload, dict):
                cand = dec.payload.get("candidate") or {}
        ctx = dict(t.plan or {})
        ctx.update({
            "candidate_score": cand.get("score"),
            "candidate_reasons": (cand.get("reasons") or [])[:8],
            "candidate_direction": cand.get("direction"),
            "entry_session": session_name(t.opened_at) if t.opened_at else "",
            "entry_hour_utc": t.opened_at.hour if t.opened_at else None,
            "held": bool(getattr(t, "held", False)),
            "risk_amount": float(t.risk_amount or 0),
        })
        ptag = pattern_tag(cand.get("reasons")) or str((t.plan or {}).get("pattern") or "")
        trend = str(cand.get("h4_trend") or cand.get("h1_trend") or "")
        tm = TradeMemory(
            symbol=t.symbol,
            side=t.side,
            entry_price=float(t.entry_price or 0),
            sl=float(t.sl or 0),
            tp=float(t.tp or 0),
            profit=round(float(t.profit or 0), 2),
            r_multiple=float(t.r_multiple or 0),
            result=result,
            close_reason=t.close_reason or "",
            trend=trend,
            pattern=ptag,
            context=ctx,
            lesson=f"{t.close_reason}: PnL {float(t.profit or 0):,.2f} | skor entry {cand.get('score', '-')} | pola {ptag}",
            created_at=t.closed_at or t.opened_at or db_now(),
        )
        s.add(tm)
        inserted += 1
    s.commit()
    print("Rebuilt trade_memory rows:", inserted)

# ------------------------------------------------------------------ 4. Stats summary
with session_scope() as s:
    closed = s.scalars(select(Trade).where(Trade.status == "closed")).all()
    wins = sum(1 for t in closed if (float(t.profit or 0)+float(t.commission or 0)+float(t.swap or 0)) > 0)
    losses = sum(1 for t in closed if (float(t.profit or 0)+float(t.commission or 0)+float(t.swap or 0)) < 0)
    tpnl = sum(float(t.profit or 0)+float(t.commission or 0)+float(t.swap or 0) for t in closed)
    print("TOTAL closed:", len(closed), "wins:", wins, "losses:", losses, "pnl:", round(tpnl, 2))
    # consecutive
    ordered = sorted(closed, key=lambda t: t.closed_at or t.opened_at or db_now(), reverse=True)
    streak = 0
    for t in ordered:
        pnl = float(t.profit or 0)+float(t.commission or 0)+float(t.swap or 0)
        if pnl < 0:
            streak += 1
        else:
            break
    print("consecutive_losses (trailing):", streak)
    last_loss = next((t for t in ordered if (float(t.profit or 0)+float(t.commission or 0)+float(t.swap or 0)) < 0), None)
    print("last_loss closed_at:", last_loss.closed_at if last_loss else None)

# ------------------------------------------------------------------ 5. Mark knowledge dirty + event
with session_scope() as s:
    try:
        mark_dirty()
    except Exception as e:
        print("mark_dirty err:", e)
    add_event(s, "info", "execution", f"Backfill PnL dari riwayat deal MT5: {updated} trade diperbarui, {deduped} duplikat dihapus.")
    s.commit()

client.shutdown()
print("DONE")
