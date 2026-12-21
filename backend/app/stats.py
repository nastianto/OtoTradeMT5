from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select

from .db import EquitySnapshot, Setting, Trade
from .utils import db_now


def _naive_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=None) if value.tzinfo else value


def compute_stats(account: dict, session, open_positions: list[Any] | None = None, reset_at=None) -> dict[str, Any]:
    now = db_now()
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if reset_at is not None:
        try:
            if reset_at > day_start:
                day_start = reset_at
        except Exception:  # noqa: BLE001
            pass
    week_start = day_start - timedelta(days=now.weekday())

    closed_today = session.scalars(
        select(Trade).where(Trade.status == "closed", Trade.closed_at >= day_start)
    ).all()
    opened_today = session.scalars(
        select(Trade).where(Trade.opened_at >= day_start)
    ).all()
    _seen = set()
    _uniq = []
    for _t in opened_today:
        if _t.ticket and _t.ticket in _seen:
            continue
        if _t.ticket:
            _seen.add(_t.ticket)
        _uniq.append(_t)
    opened_today = _uniq
    all_closed = session.scalars(
        select(Trade).where(Trade.status == "closed").order_by(Trade.closed_at.desc())
    ).all()

    def pnl(t: Trade) -> float:
        return float(t.profit or 0) + float(t.commission or 0) + float(t.swap or 0)

    closed_pnl_today = sum(pnl(t) for t in closed_today)
    wins_today = sum(1 for t in closed_today if pnl(t) > 0)
    losses_today = sum(1 for t in closed_today if pnl(t) < 0)

    total_wins = sum(1 for t in all_closed if pnl(t) > 0)
    total_losses = sum(1 for t in all_closed if pnl(t) < 0)
    gross_profit = sum(pnl(t) for t in all_closed if pnl(t) > 0)
    gross_loss = abs(sum(pnl(t) for t in all_closed if pnl(t) < 0))
    profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else (999.0 if gross_profit > 0 else 0.0)

    r_values = [float(t.r_multiple or 0) for t in all_closed if t.r_multiple]
    avg_r = round(sum(r_values) / len(r_values), 2) if r_values else 0.0

    # Loss beruntun HARI INI (sejak awal hari / reset). Aturan risk
    # "3 loss beruntun = STOP hari ini" tidak boleh terbawa dari hari
    # sebelumnya: dulu riwayat lintas hari dihitung sehingga 3 loss lama
    # mengunci semua entry selamanya (tidak pernah ada trade untuk menang).
    closed_today_desc = sorted(closed_today, key=lambda t: t.closed_at or day_start, reverse=True)
    consecutive_losses = 0
    for t in closed_today_desc:
        if pnl(t) < 0:
            consecutive_losses += 1
        else:
            break
    consecutive_losses_all = 0
    for t in all_closed:
        if pnl(t) < 0:
            consecutive_losses_all += 1
        else:
            break
    last_loss = next((t for t in all_closed if pnl(t) < 0), None)
    last_loss_time = last_loss.closed_at.isoformat() if last_loss and last_loss.closed_at else None

    balance = float(account.get("balance", 0.0) or 0.0)
    equity = float(account.get("equity", 0.0) or 0.0)
    start_balance = balance - closed_pnl_today
    daily_loss_pct = max(0.0, -closed_pnl_today / start_balance * 100) if start_balance > 0 and closed_pnl_today < 0 else 0.0

    # Drawdown dihitung dari peak per-akun (reset saat login MT5 berubah).
    # Snapshot equity lama dari akun lain/demo tidak boleh memicu kill switch.
    login = str(account.get("login") or "")
    peak = equity
    try:
        state = session.get(Setting, "dd_state")
        val = state.value if state is not None else None
        if not isinstance(val, dict):
            val = {}
        prev_login = str(val.get("login") or "")
        prev_peak = float(val.get("peak") or 0)
        if prev_login != login:
            val = {"login": login, "peak": equity}
        else:
            peak = max(prev_peak, equity)
            val["peak"] = peak
        if state is None:
            session.add(Setting(key="dd_state", value=val))
        else:
            state.value = val
    except Exception:  # noqa: BLE001
        peak = equity
    max_dd = (peak - equity) / peak * 100 if peak > 0 and equity < peak else 0.0

    open_pnl = 0.0
    for p in open_positions or []:
        try:
            open_pnl += float(getattr(p, "profit", 0) or (p.get("profit", 0) if isinstance(p, dict) else 0))
        except (TypeError, ValueError):
            pass

    return {
        "balance": round(balance, 2),
        "equity": round(equity, 2),
        "open_pnl": round(open_pnl, 2),
        "closed_pnl_today": round(closed_pnl_today, 2),
        "trades_today": len(opened_today),
        "closed_today": len(closed_today),
        "wins_today": wins_today,
        "losses_today": losses_today,
        "win_rate": round(total_wins / (total_wins + total_losses) * 100, 1) if (total_wins + total_losses) else 0.0,
        "avg_r": avg_r,
        "max_drawdown_pct": round(max_dd, 2),
        "daily_loss_pct": round(daily_loss_pct, 2),
        "total_trades": len(all_closed),
        "total_wins": total_wins,
        "total_losses": total_losses,
        "profit_factor": profit_factor,
        "consecutive_losses": consecutive_losses,
        "consecutive_losses_all": consecutive_losses_all,
        "last_loss_time": last_loss_time,
        "start_balance_today": round(start_balance, 2),
    }
