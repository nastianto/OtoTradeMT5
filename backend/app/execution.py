from __future__ import annotations

import logging
import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from sqlalchemy import select

from .agents.executor import ExecutorAgent
from .config import (
    RiskConfig,
    Settings,
    SymbolConfig,
    SymbolsConfig,
    get_risk_config,
    get_settings,
    get_symbols_config,
)
from .db import Order, Trade, add_event, session_scope
from .forced_entry import (
    MODE_NAME as FORCED_ENTRY_MODE,
    ORDER_COMMENT_PREFIX as FORCED_ORDER_COMMENT,
    strategy_mode_from_comment as forced_mode_from_comment,
)
from .indicators import atr as atr_series
from .market import MarketData
from .mt5_client import (
    RETCODE_DONE,
    RETCODE_DONE_PARTIAL,
    RETCODE_PLACED,
    MT5Client,
    MT5Error,
)
from .scalping import position_management_decision
from .schemas import ExecutionReport, RiskDecision, SymbolSpec, TradePlan
from .utils import db_now, pip_size, round_step, utcnow

log = logging.getLogger("ototrade.execution")

POST_TRADE_NOTE_UNAVAILABLE = "(review pasca-trade tidak tersedia)"

BUY = "BUY"
SELL = "SELL"


def _num(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _round_price(value: float, digits: int) -> float:
    return round(float(value), int(digits))


class ExecutionEngine:
    """Deterministic execution + position management.

    The LLM never calls order_send directly. This class is the only place that
    talks to the trading API, and it enforces the risk engine's volume.
    """

    def __init__(
        self,
        client: MT5Client,
        market: MarketData,
        settings: Settings | None = None,
        risk_cfg: RiskConfig | None = None,
        symbols_cfg: SymbolsConfig | None = None,
        executor: ExecutorAgent | None = None,
        notify: Callable[[str, str], None] | None = None,
    ) -> None:
        self.client = client
        self.market = market
        self.settings = settings or get_settings()
        self.cfg = risk_cfg or get_risk_config()
        self.symbols_cfg = symbols_cfg or get_symbols_config()
        self.executor = executor
        self.notify = notify
        self.hold_all = False

    # ------------------------------------------------------------------ utils
    def _notify(self, message: str, level: str = "info") -> None:
        low = (message or "").lower()
        keep = ("lot @" in low) or ("dipasang" in low) or ("closed" in low) or ("profit" in low) or ("ticket #" in low) or ("close " in low) or ("pnl" in low)
        if not keep:
            return
        try:
            from .telegram import TelegramNotifier
            tg = TelegramNotifier()
            if tg.enabled:
                tg.send(message, level=level)
        except Exception:  # noqa: BLE001
            pass

    def _symbol_cfg(self, symbol: str) -> SymbolConfig | None:
        return self.symbols_cfg.symbols.get(symbol)

    def _spec(self, symbol: str, market_ctx: dict | None = None) -> SymbolSpec:
        spec = None
        try:
            spec = self.client.symbol_spec(symbol)
        except Exception:  # noqa: BLE001
            spec = None
        if spec is not None:
            return spec
        raw = (market_ctx or {}).get("spec") or {}
        return SymbolSpec(**raw) if raw else SymbolSpec(symbol=symbol)

    def _is_paper(self) -> bool:
        return self.settings.execution_mode == "paper"

    def prices(self, symbol: str) -> tuple[float, float, str]:
        """Return (bid, ask, source). Falls back to last M15 close if tick is zero."""
        resolved = self.client.resolve_symbol(symbol) if self.client else None
        tick = self.client.tick(resolved) if resolved else {}
        bid = _num(tick.get("bid"))
        ask = _num(tick.get("ask"))
        if bid > 0 and ask > 0:
            return bid, ask, "tick"
        df = self.client.rates(symbol, "M15", 3) if self.client else None
        last = _num(df["close"].iloc[-1]) if df is not None and len(df) else 0.0
        if last <= 0:
            return 0.0, 0.0, "unavailable"
        spec = self._spec(symbol)
        spread = max(float(spec.spread), 1.0) * float(spec.point or 0.00001)
        return last, last + spread, "m15_close"

    def _atr_value(self, symbol: str, timeframe: str = "M5") -> float:
        try:
            df = self.market.rates(symbol, timeframe, 120, ttl=30)
            if df is None or len(df) < 20:
                return 0.0
            return float(atr_series(df).iloc[-1] or 0.0)
        except Exception:  # noqa: BLE001
            return 0.0

    def _profit(
        self, side: str, symbol: str, volume: float, entry: float, exit_price: float
    ) -> float:
        if volume <= 0 or entry <= 0 or exit_price <= 0:
            return 0.0
        try:
            value = self.client.calc_profit(side, symbol, volume, entry, exit_price)
            if value is not None:
                return float(value)
        except Exception:  # noqa: BLE001
            pass
        spec = self._spec(symbol)
        diff = (exit_price - entry) if side == BUY else (entry - exit_price)
        return diff * volume * float(spec.contract_size or 100000.0)

    def _norm_volume(self, volume: float, spec: SymbolSpec) -> float:
        step = float(spec.volume_step or 0.01)
        vmin = float(spec.volume_min or 0.01)
        vmax = float(spec.volume_max or 100.0)
        value = round_step(float(volume), step, "down")
        if value < vmin:
            return 0.0
        return min(value, vmax)

    # ------------------------------------------------------------------ execute
    def execute_plan(
        self,
        session,
        *,
        plan: TradePlan,
        risk: RiskDecision,
        market_ctx: dict,
        account: dict,
        decision_id: int | None = None,
        terminal: dict | None = None,
    ) -> ExecutionReport:
        symbol = plan.symbol or market_ctx.get("symbol", "")
        mode = self.settings.execution_mode
        strategy_mode = str(getattr(plan, "strategy_mode", "") or "")
        if not risk.approved or risk.lot <= 0:
            return ExecutionReport(
                status="rejected",
                symbol=symbol,
                side=plan.decision,
                message="Risk engine menolak rencana: " + "; ".join(risk.reasons or ["lot 0"]),
                mode=mode,
            )
        if not self.settings.auto_execute:
            return ExecutionReport(
                status="paused",
                symbol=symbol,
                side=plan.decision,
                message="AUTO_EXECUTE=false; sinyal dicatat tanpa eksekusi.",
                mode=mode,
            )
        if plan.decision not in (BUY, SELL):
            return ExecutionReport(
                status="skipped",
                symbol=symbol,
                side=plan.decision,
                message="Bukan sinyal entry.",
                mode=mode,
            )

        # Guard akun real (defense in depth): jalur non-paper tidak
        # pernah memanggil order_send ke akun REAL bila ALLOW_LIVE=false,
        # walau AUTO_EXECUTE=true. Paper tidak menyentuh MT5 sama sekali.
        if not self._is_paper():
            _acct = {}
            try:
                _snap = self.client.account_snapshot() if hasattr(self.client, "account_snapshot") else {}
                _acct = _snap.model_dump() if hasattr(_snap, "model_dump") else (dict(_snap) if isinstance(_snap, dict) else {})
            except Exception:  # noqa: BLE001
                _acct = {}
            _tmode = int(_acct.get("trade_mode", 0) or 0)
            if (_tmode == 2 and not self.settings.allow_live) or (mode == "live" and not self.settings.allow_live):
                _msg = (
                    "Akun REAL terdeteksi (trade_mode=2) dan ALLOW_LIVE=false: "
                    "order_send DITOLAK oleh ExecutionEngine."
                )
                log.warning("REAL ACCOUNT GUARD (execution): %s symbol=%s mode=%s", _msg, symbol, mode)
                return ExecutionReport(
                    status="rejected",
                    symbol=symbol,
                    side=plan.decision,
                    message=_msg,
                    mode=mode,
                    checks={"real_account_guard": False, "trade_mode": _tmode},
                )

        # Never stack a second position in the same symbol.
        # Tidak ada averaging / penambahan lot saat floating minus /
        # martingale: posisi kedua pada simbol yang sama selalu ditolak.
        existing = session.scalars(
            select(Trade).where(Trade.symbol == symbol, Trade.status == "open")
        ).first()
        if existing is not None:
            return ExecutionReport(
                status="rejected",
                symbol=symbol,
                side=plan.decision,
                message=f"Sudah ada posisi terbuka {symbol} (ticket {existing.ticket}).",
                mode=mode,
            )

        if terminal is None:
            terminal = self.client.terminal_info()
        if not self._is_paper():
            if not terminal.get("connected"):
                return ExecutionReport(
                    status="rejected",
                    symbol=symbol,
                    side=plan.decision,
                    message="Terminal MT5 tidak terhubung.",
                    mode=mode,
                )
            if not terminal.get("trade_allowed"):
                return ExecutionReport(
                    status="rejected",
                    symbol=symbol,
                    side=plan.decision,
                    message=(
                        "AutoTrading MT5 OFF (trade_allowed=false). "
                        "Aktifkan tombol Algo Trading di terminal lalu ulangi."
                    ),
                    mode=mode,
                    checks={"trade_allowed": False},
                )

        spec = self._spec(symbol, market_ctx)
        volume = self._norm_volume(float(risk.lot), spec)
        if volume <= 0:
            return ExecutionReport(
                status="rejected",
                symbol=symbol,
                side=plan.decision,
                message=f"Volume {risk.lot} di bawah minimum broker {spec.volume_min}.",
                mode=mode,
            )

        bid, ask, source = self.prices(symbol)
        if bid <= 0 or ask <= 0:
            return ExecutionReport(
                status="rejected",
                symbol=symbol,
                side=plan.decision,
                message="Harga bid/ask tidak valid; eksekusi dibatalkan.",
                mode=mode,
            )

        is_buy = plan.decision == BUY
        entry_type = plan.entry_type if plan.entry_type in ("market", "limit") else "market"
        planned_entry = _num(plan.entry_price)
        if entry_type == "limit" and planned_entry <= 0:
            entry_type = "market"

        if entry_type == "limit":
            if is_buy and planned_entry > ask:
                return ExecutionReport(
                    status="rejected",
                    symbol=symbol,
                    side=plan.decision,
                    message="BUY LIMIT di atas harga ask; order tidak masuk akal.",
                    mode=mode,
                )
            if not is_buy and planned_entry < bid:
                return ExecutionReport(
                    status="rejected",
                    symbol=symbol,
                    side=plan.decision,
                    message="SELL LIMIT di bawah harga bid; order tidak masuk akal.",
                    mode=mode,
                )

        price = ask if is_buy else bid
        if entry_type == "limit":
            price = planned_entry
        sl = _num(plan.stop_loss)
        tps = [float(tp.price) for tp in plan.take_profits if float(tp.price) > 0]
        if not sl or not tps:
            return ExecutionReport(
                status="rejected",
                symbol=symbol,
                side=plan.decision,
                message="SL/TP tidak lengkap.",
                mode=mode,
            )
        # Broker TP protects the final target; intermediate targets are managed here.
        broker_tp = max(tps) if is_buy else min(tps)
        if len(tps) == 1:
            broker_tp = tps[0]

        comment = f"OT-{plan.decision[:1]}-{int(utcnow().timestamp()) % 100000}"
        if strategy_mode == FORCED_ENTRY_MODE:
            # Penanda tak-tertukar di sisi broker untuk entry paksa demo.
            comment = f"{FORCED_ORDER_COMMENT}-{plan.decision[:1]}-{int(utcnow().timestamp()) % 100000}"
        magic = self.settings.mt5_magic
        expires_at = db_now() + timedelta(minutes=max(5, int(plan.validity_minutes or 60)))

        if entry_type == "limit" and not self._is_paper():
            try:
                result = self.client.pending_order(
                    symbol=symbol,
                    side=plan.decision,
                    volume=volume,
                    price=price,
                    sl=sl,
                    tp=broker_tp,
                    comment=comment,
                    magic=magic,
                    expiration_minutes=max(5, int(plan.validity_minutes or 60)),
                )
            except MT5Error as exc:
                return self._fail(session, symbol, plan, volume, price, sl, broker_tp, str(exc), decision_id)
            retcode = int(result.get("retcode") or 0)
            if retcode not in (RETCODE_PLACED, RETCODE_DONE):
                return self._fail(
                    session,
                    symbol,
                    plan,
                    volume,
                    price,
                    sl,
                    broker_tp,
                    f"Order pending ditolak: {result.get('comment')} ({retcode})",
                    decision_id,
                    retcode=retcode,
                )
            order = Order(
                decision_id=decision_id,
                ticket=int(result.get("order") or 0) or None,
                symbol=symbol,
                side=plan.decision,
                order_type="limit",
                volume=volume,
                price=price,
                sl=sl,
                tp=broker_tp,
                status="placed",
                retcode=retcode,
                message=str(result.get("comment") or ""),
                mode=mode,
                strategy_mode=strategy_mode,
                plan=plan.model_dump(),
                expires_at=expires_at,
            )
            session.add(order)
            add_event(
                session,
                "info",
                "execution",
                f"Limit {plan.decision} {symbol} {volume} @ {price} dipasang.",
                {"order_ticket": order.ticket},
            )
            self._notify(
                f"⏳ LIMIT {plan.decision} {symbol} {volume} lot @ {price:g}\n"
                f"SL {sl:g} | TP {broker_tp:g} | berlaku {int(plan.validity_minutes or 60)} menit",
                "info",
            )
            return ExecutionReport(
                status="pending",
                ticket=order.ticket,
                symbol=symbol,
                side=plan.decision,
                volume=volume,
                price=price,
                sl=sl,
                tp=broker_tp,
                message="Order limit dipasang.",
                mode=mode,
                checks={"entry_type": "limit", "price_source": source},
            )

        if entry_type == "limit":
            # Paper limit: arm the order, the monitor fills it when touched.
            order = Order(
                decision_id=decision_id,
                symbol=symbol,
                side=plan.decision,
                order_type="limit",
                volume=volume,
                price=price,
                sl=sl,
                tp=broker_tp,
                status="placed",
                message="paper limit",
                mode=mode,
                strategy_mode=strategy_mode,
                plan=plan.model_dump(),
                expires_at=expires_at,
            )
            session.add(order)
            session.flush()
            add_event(
                session,
                "info",
                "execution",
                f"[paper] Limit {plan.decision} {symbol} {volume} @ {price} di-arm.",
                {"order_id": order.id},
            )
            return ExecutionReport(
                status="pending",
                symbol=symbol,
                side=plan.decision,
                volume=volume,
                price=price,
                sl=sl,
                tp=broker_tp,
                message="Order limit paper menunggu harga.",
                mode="paper",
                checks={"entry_type": "limit", "price_source": source},
            )

        # ------------------------------------------------------------ market
        if self._is_paper():
            fill = self._open_trade_record(
                session,
                plan=plan,
                decision_id=decision_id,
                volume=volume,
                price=price,
                sl=sl,
                tp=broker_tp,
                mode="paper",
                ticket=None,
                order_id=None,
                risk_amount=risk.risk_amount,
                strategy_mode=strategy_mode,
            )
            order = Order(
                decision_id=decision_id,
                ticket=fill.ticket,
                symbol=symbol,
                side=plan.decision,
                order_type="market",
                volume=volume,
                price=price,
                sl=sl,
                tp=broker_tp,
                status="filled",
                retcode=None,
                message="paper fill",
                mode="paper",
                strategy_mode=strategy_mode,
                plan=plan.model_dump(),
            )
            session.add(order)
            session.flush()
            add_event(
                session,
                "trade",
                "execution",
                f"[paper] {plan.decision} {symbol} {volume} @ {price}",
                {"trade_id": fill.id, "ticket": fill.ticket},
            )
            self._notify(
                f"🟢 [PAPER] {plan.decision} {symbol} {volume} lot @ {price:g}\n"
                f"SL {sl:g} | TP {broker_tp:g} | risk ${risk.risk_amount:,.2f}",
                "trade",
            )
            return ExecutionReport(
                status="filled",
                ticket=fill.ticket,
                symbol=symbol,
                side=plan.decision,
                volume=volume,
                price=price,
                sl=sl,
                tp=broker_tp,
                message="Paper trade dibuka.",
                mode="paper",
                checks={"entry_type": "market", "price_source": source},
            )

        try:
            result = self.client.market_order(
                symbol=symbol,
                side=plan.decision,
                volume=volume,
                sl=sl,
                tp=broker_tp,
                comment=comment,
                magic=magic,
            )
        except MT5Error as exc:
            return self._fail(session, symbol, plan, volume, price, sl, broker_tp, str(exc), decision_id)

        retcode = int(result.get("retcode") or 0)
        if retcode not in (RETCODE_DONE, RETCODE_DONE_PARTIAL, RETCODE_PLACED):
            return self._fail(
                session,
                symbol,
                plan,
                volume,
                price,
                sl,
                broker_tp,
                f"Order ditolak: {result.get('comment')} ({retcode})",
                decision_id,
                retcode=retcode,
            )

        position = self._find_new_position(symbol, session, result)
        ticket = int(position.ticket) if position else int(result.get("order") or 0)
        entry_price = float(position.price_open) if position else float(result.get("price") or price)
        actual_sl = float(position.sl) if position else sl
        actual_tp = float(position.tp) if position else broker_tp

        # Verify server-side stops and fix them if the broker dropped/rounded them.
        if position is not None:
            drift_sl = abs(actual_sl - sl) > max(spec.point * 2, 1e-9) if sl else actual_sl > 0
            drift_tp = abs(actual_tp - broker_tp) > max(spec.point * 2, 1e-9) if broker_tp else actual_tp > 0
            if drift_sl or drift_tp:
                try:
                    self.client.modify_position(ticket, sl or actual_sl, broker_tp or actual_tp)
                    verify = {p.ticket: p for p in self.client.positions()}.get(ticket)
                    if verify:
                        actual_sl, actual_tp = verify.sl, verify.tp
                    add_event(
                        session,
                        "warning",
                        "execution",
                        f"SL/TP server-side dikoreksi untuk {symbol} #{ticket}.",
                        {"sl": actual_sl, "tp": actual_tp},
                    )
                except Exception as exc:  # noqa: BLE001
                    log.warning("Gagal koreksi SL/TP %s: %s", ticket, exc)

        trade = self._open_trade_record(
            session,
            plan=plan,
            decision_id=decision_id,
            volume=volume,
            price=entry_price,
            sl=actual_sl or sl,
            tp=broker_tp,
            mode=mode,
            ticket=ticket,
            order_id=None,
            risk_amount=risk.risk_amount,
            strategy_mode=strategy_mode,
        )
        order = Order(
            decision_id=decision_id,
            ticket=ticket,
            symbol=symbol,
            side=plan.decision,
            order_type="market",
            volume=volume,
            price=entry_price,
            sl=actual_sl,
            tp=actual_tp,
            status="filled",
            retcode=retcode,
            message=str(result.get("comment") or ""),
            mode=mode,
            strategy_mode=strategy_mode,
            plan=plan.model_dump(),
        )
        session.add(order)
        session.flush()
        trade.order_id = order.id
        add_event(
            session,
            "trade",
            "execution",
            f"{plan.decision} {symbol} {volume} @ {entry_price} (ticket {ticket})",
            {"trade_id": trade.id, "ticket": ticket, "retcode": retcode},
        )
        self._notify(
            f"🟢 {plan.decision} {symbol} {volume} lot @ {entry_price:g}\n"
            f"SL {actual_sl:g} | TP {actual_tp:g} | risk ${risk.risk_amount:,.2f}\n"
            f"Ticket #{ticket}",
            "trade",
        )
        return ExecutionReport(
            status="filled",
            ticket=ticket,
            symbol=symbol,
            side=plan.decision,
            volume=volume,
            price=entry_price,
            sl=actual_sl,
            tp=actual_tp,
            retcode=retcode,
            message="Order tereksekusi.",
            mode=mode,
            checks={
                "entry_type": "market",
                "price_source": source,
                "stops_verified": bool(actual_sl and actual_tp),
            },
        )

    def _fail(
        self,
        session,
        symbol: str,
        plan: TradePlan,
        volume: float,
        price: float,
        sl: float,
        tp: float,
        message: str,
        decision_id: int | None,
        retcode: int | None = None,
    ) -> ExecutionReport:
        order = Order(
            decision_id=decision_id,
            symbol=symbol,
            side=plan.decision,
            order_type=plan.entry_type,
            volume=volume,
            price=price,
            sl=sl,
            tp=tp,
            status="rejected",
            retcode=retcode,
            message=message[:2000],
            mode=self.settings.execution_mode,
            strategy_mode=str(getattr(plan, "strategy_mode", "") or ""),
            plan=plan.model_dump(),
        )
        session.add(order)
        add_event(session, "error", "execution", f"Eksekusi {symbol} gagal: {message}")
        self._notify(f"🔴 Order {symbol} gagal: {message}", "error")
        return ExecutionReport(
            status="rejected",
            symbol=symbol,
            side=plan.decision,
            volume=volume,
            price=price,
            sl=sl,
            tp=tp,
            retcode=retcode,
            message=message,
            mode=self.settings.execution_mode,
        )

    def _open_trade_record(
        self,
        session,
        *,
        plan: TradePlan,
        decision_id: int | None,
        volume: float,
        price: float,
        sl: float,
        tp: float,
        mode: str,
        ticket: int | None,
        order_id: int | None,
        risk_amount: float,
        strategy_mode: str = "",
    ) -> Trade:
        trade = Trade(
            ticket=ticket,
            order_id=order_id,
            decision_id=decision_id,
            symbol=plan.symbol,
            side=plan.decision,
            volume=volume,
            remaining_volume=volume,
            entry_price=price,
            sl=sl,
            tp=tp,
            status="open",
            mode=mode,
            strategy_mode=str(strategy_mode or getattr(plan, "strategy_mode", "") or ""),
            magic=self.settings.mt5_magic,
            plan=plan.model_dump(),
            risk_amount=float(risk_amount or 0.0),
            notes="",
        )
        session.add(trade)
        session.flush()
        if trade.ticket is None:
            trade.ticket = -int(trade.id)
        return trade

    def _find_new_position(self, symbol: str, session, result: dict):
        known = {
            int(t.ticket)
            for t in session.scalars(select(Trade).where(Trade.status == "open")).all()
            if t.ticket is not None
        }
        try:
            positions = self.client.positions(magic=self.settings.mt5_magic)
        except Exception:  # noqa: BLE001
            return None
        direct = int(result.get("order") or 0)
        for pos in positions:
            if pos.ticket == direct:
                return pos
        for pos in positions:
            if pos.symbol == symbol and pos.ticket not in known:
                return pos
        return None

    # ------------------------------------------------------------------ monitor
    def monitor(self, session) -> list[dict]:
        """Synchronise broker state and manage every open trade. Never raises."""
        actions: list[dict] = []
        try:
            actions.extend(self._check_pending_orders(session))
        except Exception:  # noqa: BLE001
            log.exception("Monitor pending orders gagal")
        try:
            actions.extend(self._sync_broker_positions(session))
        except Exception:  # noqa: BLE001
            log.exception("Sync posisi broker gagal")
        try:
            actions.extend(self._manage_trades(session))
        except Exception:  # noqa: BLE001
            log.exception("Manage trades gagal")
        return actions

    def _sync_broker_positions(self, session) -> list[dict]:
        if self._is_paper():
            return []
        actions: list[dict] = []
        # Strict read: never silently treat "None" as "no positions".
        try:
            broker_positions = self.client.positions(magic=self.settings.mt5_magic, strict=True)
        except Exception as exc:  # noqa: BLE001
            log.warning("Tidak bisa membaca posisi MT5 (skip sync): %s", exc)
            return actions
        by_ticket = {int(p.ticket): p for p in broker_positions}
        open_trades = session.scalars(
            select(Trade).where(Trade.status == "open", Trade.mode != "paper")
        ).all()
        for trade in open_trades:
            pos = by_ticket.get(int(trade.ticket or 0))
            if pos is None:
                # Verify by ticket once more (some brokers expose with a slight lag).
                try:
                    pos = self.client.position_by_ticket(int(trade.ticket or 0))
                except Exception:  # noqa: BLE001
                    pos = None
            if pos is None:
                age = (db_now() - (trade.opened_at or db_now())).total_seconds()
                # Grace period: never finalize a fresh trade on a transient empty read.
                if age < 90:
                    log.debug("Posisi #%s belum ditemukan, grace period (%.0fs).", trade.ticket, age)
                    continue
                closed = self._finalize_from_history(session, trade)
                if closed:
                    actions.append(closed)
                continue
            trade.remaining_volume = float(pos.volume)
            trade.sl = float(pos.sl)
            trade.tp = float(pos.tp) if pos.tp else trade.tp
            trade.notes = trade.notes or ""
        # Adopt orphan positions that carry our magic but no DB row.
        known = {int(t.ticket or 0) for t in open_trades}
        for pos in broker_positions:
            if int(pos.ticket) in known:
                continue
            # Snapshot sesi ini bisa saja sudah tua (trade row belum terlihat),
            # jadi cek ulang di sesi segar sebelum mengadopsi.
            existing = None
            try:
                with session_scope() as chk:
                    existing = chk.scalars(select(Trade).where(Trade.ticket == int(pos.ticket))).first()
                    if existing is not None:
                        chk.expunge(existing)
            except Exception:  # noqa: BLE001
                existing = None
            if existing is not None:
                if existing.status == "closed":
                    # Posisi masih live di broker -> buka kembali barisnya.
                    existing.status = "open"
                    existing.closed_at = None
                    session.merge(existing)
                    add_event(
                        session,
                        "warning",
                        "execution",
                        f"Posisi #{pos.ticket} dibuka kembali (row sempat closed).",
                    )
                known.add(int(pos.ticket))
                continue
            # Posisi terlalu baru -> baris trade mungkin belum ter-commit.
            try:
                pos_time = int(getattr(pos, "time", 0) or 0)
                pos_age = time.time() + self.client.server_offset_seconds() - pos_time
            except (TypeError, ValueError):
                pos_age = 9999
            if pos_age < 30:
                log.debug("Posisi #%s terlalu baru (%.0fs); tunda adopsi.", pos.ticket, pos_age)
                continue
            # Posisi entry paksa demo tetap dikenali dari comment broker,
            # supaya strategy_mode/guard tidak hilang saat diadopsi.
            adopted_mode = forced_mode_from_comment(getattr(pos, "comment", ""))
            adopted_plan = {}
            if adopted_mode:
                adopted_plan = {
                    "strategy_mode": adopted_mode,
                    "forced_demo": True,
                    "thesis": (
                        "[ENTRY PAKSA UJI - BUKAN SINYAL STRATEGI] "
                        "Posisi diadopsi dari terminal; EV gate dilewati di akun demo."
                    ),
                    "stop_loss": float(pos.sl or 0),
                    "take_profits": (
                        [{"price": float(pos.tp), "percent": 100.0}] if float(pos.tp or 0) else []
                    ),
                }
            trade = Trade(
                ticket=int(pos.ticket),
                symbol=self._canonical_symbol(pos.symbol),
                side=pos.side,
                volume=float(pos.volume),
                remaining_volume=float(pos.volume),
                entry_price=float(pos.price_open),
                sl=float(pos.sl),
                tp=float(pos.tp),
                status="open",
                mode=self.settings.execution_mode,
                magic=int(pos.magic),
                strategy_mode=adopted_mode,
                plan=adopted_plan,
                notes=(
                    "Diadopsi dari terminal: entry paksa demo (FORCED-DEMO)."
                    if adopted_mode
                    else "Diadopsi dari terminal saat rekonsiliasi."
                ),
            )
            session.add(trade)
            add_event(
                session,
                "warning",
                "execution",
                f"Posisi #{pos.ticket} {pos.symbol} diadopsi (tidak ada di database)"
                + (f" [{adopted_mode}]" if adopted_mode else "") + ".",
            )
            actions.append({"type": "adopt", "ticket": int(pos.ticket), "symbol": pos.symbol})
        return actions

    def _canonical_symbol(self, broker_symbol: str) -> str:
        for key in self.symbols_cfg.symbols:
            if broker_symbol == key or broker_symbol.startswith(key):
                return key
        return broker_symbol

    def _finalize_from_history(
        self,
        session,
        trade: Trade,
        *,
        reason_hint: str | None = None,
        allow_unknown: bool = True,
        wait: float = 1.5,
    ) -> dict | None:
        start = (trade.opened_at or db_now()) - timedelta(hours=6)
        end = db_now() + timedelta(hours=6)
        deals = []
        deadline = time.time() + wait
        while True:
            try:
                deals = self.client.history_deals(start, end) or []
            except Exception:  # noqa: BLE001
                deals = []
            related = [d for d in deals if int(d.get("position_id") or 0) == int(trade.ticket or 0)]
            if related or time.time() >= deadline:
                break
            time.sleep(0.3)
        if not related:
            if not allow_unknown:
                return None
            age = (db_now() - (trade.opened_at or db_now())).total_seconds()
            if age < 90:
                return None
            self._finalize(
                session,
                trade,
                exit_price=trade.entry_price,
                profit=0.0,
                reason=reason_hint or "closed_unknown",
                closed_at=db_now(),
            )
            return {"type": "closed", "ticket": trade.ticket, "reason": "closed_unknown"}
        out_deals = [d for d in related if int(d.get("entry") or 0) == 1] or related
        last = out_deals[-1]
        exit_price = float(last.get("price") or trade.entry_price)
        profit = sum(float(d.get("profit") or 0) for d in related)
        commission = sum(float(d.get("commission") or 0) for d in related)
        swap = sum(float(d.get("swap") or 0) for d in related)
        reason_code = int(last.get("reason") or 0)
        reason = {4: "sl", 5: "tp", 6: "stop_out"}.get(reason_code) or reason_hint or "closed"
        closed_at = db_now()
        if last.get("time"):
            try:
                off = int(self.client.server_offset_seconds() or 0)
                ts = int(last.get("time") or 0)
                closed_at = datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None) - timedelta(seconds=off)
                if closed_at > db_now():
                    closed_at = db_now()
                if closed_at < (trade.opened_at or db_now()):
                    closed_at = trade.opened_at or db_now()
            except Exception:  # noqa: BLE001
                closed_at = db_now()
        self._finalize(
            session,
            trade,
            exit_price=exit_price,
            profit=profit,
            commission=commission,
            swap=swap,
            reason=reason,
            closed_at=closed_at,
        )
        return {"type": "closed", "ticket": trade.ticket, "reason": reason, "profit": profit}

    def _check_pending_orders(self, session) -> list[dict]:
        actions: list[dict] = []
        now = db_now()
        orders = session.scalars(
            select(Order).where(Order.status == "placed").order_by(Order.created_at.asc())
        ).all()
        if not orders:
            return actions

        broker_orders = {}
        broker_positions: list = []
        if not self._is_paper():
            try:
                broker_orders = {
                    int(o.get("ticket") or 0): o
                    for o in self.client.orders(magic=self.settings.mt5_magic)
                }
                broker_positions = self.client.positions(magic=self.settings.mt5_magic)
            except Exception:  # noqa: BLE001
                return actions

        for order in orders:
            expired = order.expires_at is not None and order.expires_at <= now
            if self._is_paper():
                bid, ask, _ = self.prices(order.symbol)
                if bid <= 0:
                    continue
                triggered = (
                    order.side == BUY and ask <= order.price
                ) or (
                    order.side == SELL and bid >= order.price
                )
                if triggered:
                    plan = TradePlan.model_validate(order.plan or {})
                    trade = self._open_trade_record(
                        session,
                        plan=plan,
                        decision_id=order.decision_id,
                        volume=float(order.volume),
                        price=float(order.price),
                        sl=float(order.sl),
                        tp=float(order.tp),
                        mode="paper",
                        ticket=None,
                        order_id=order.id,
                        risk_amount=abs(
                            self._profit(
                                order.side,
                                order.symbol,
                                float(order.volume),
                                float(order.price),
                                float(order.sl),
                            )
                        ),
                        strategy_mode=str(order.strategy_mode or plan.strategy_mode or ""),
                    )
                    order.status = "filled"
                    order.ticket = trade.ticket
                    add_event(
                        session,
                        "trade",
                        "execution",
                        f"[paper] Limit {order.side} {order.symbol} fill @ {order.price}",
                    )
                    self._notify(
                        f"🟢 [PAPER] LIMIT fill {order.side} {order.symbol} "
                        f"{order.volume} @ {order.price:g}",
                        "trade",
                    )
                    actions.append({"type": "filled", "symbol": order.symbol})
                elif expired:
                    order.status = "expired"
                    add_event(session, "info", "execution", f"Limit {order.symbol} kedaluwarsa.")
                    actions.append({"type": "expired", "symbol": order.symbol})
                continue

            ticket = int(order.ticket or 0)
            if ticket and ticket in broker_orders:
                if expired:
                    self.client.cancel_order(ticket)
                    order.status = "expired"
                    actions.append({"type": "expired", "symbol": order.symbol})
                continue
            # Order disappeared from the broker: either filled or cancelled.
            filled_pos = next(
                (
                    p
                    for p in broker_positions
                    if self._canonical_symbol(p.symbol) == order.symbol
                ),
                None,
            )
            if filled_pos is not None:
                plan = TradePlan.model_validate(order.plan or {})
                trade = self._open_trade_record(
                    session,
                    plan=plan,
                    decision_id=order.decision_id,
                    volume=float(filled_pos.volume),
                    price=float(filled_pos.price_open),
                    sl=float(filled_pos.sl),
                    tp=float(filled_pos.tp),
                    mode=self.settings.execution_mode,
                    ticket=int(filled_pos.ticket),
                    order_id=order.id,
                    risk_amount=abs(
                        self._profit(
                            order.side,
                            order.symbol,
                            float(filled_pos.volume),
                            float(filled_pos.price_open),
                            float(order.sl),
                        )
                    ),
                    strategy_mode=str(order.strategy_mode or plan.strategy_mode or ""),
                )
                order.status = "filled"
                order.price = float(filled_pos.price_open)
                add_event(
                    session,
                    "trade",
                    "execution",
                    f"Limit {order.side} {order.symbol} fill @ {filled_pos.price_open} "
                    f"(ticket {filled_pos.ticket})",
                )
                self._notify(
                    f"🟢 LIMIT fill {order.side} {order.symbol} {trade.volume} "
                    f"@ {trade.entry_price:g} (#{trade.ticket})",
                    "trade",
                )
                actions.append({"type": "filled", "symbol": order.symbol})
            else:
                order.status = "cancelled"
                add_event(session, "info", "execution", f"Order {order.symbol} hilang/dibatalkan broker.")
                actions.append({"type": "cancelled", "symbol": order.symbol})
        return actions

    def _manage_trades(self, session) -> list[dict]:
        actions: list[dict] = []
        now = db_now()
        trades = session.scalars(select(Trade).where(Trade.status == "open")).all()
        if not trades:
            return actions
        weekend_close = self._weekend_close_due(now)
        for trade in trades:
            bid, ask, _ = self.prices(trade.symbol)
            if bid <= 0:
                continue
            price = bid if trade.side == BUY else ask
            atr_value = self._atr_value(trade.symbol)
            try:
                action = self._manage_one(session, trade, price, atr_value, now)
                if action:
                    actions.append(action)
            except Exception:  # noqa: BLE001
                log.exception("Manage trade %s gagal", trade.ticket)
            if weekend_close and trade.status == "open":
                closed = self.close_trade(session, trade, reason="weekend_close")
                if closed:
                    actions.append(closed)
        return actions

    def _weekend_close_due(self, now: datetime) -> bool:
        cutoff = str(self.cfg.get("close_before_weekend_utc", "20:45"))
        try:
            hh, mm = map(int, cutoff.split(":"))
        except ValueError:
            return False
        # Friday after cutoff, or Saturday/Sunday while positions linger.
        if now.weekday() == 4 and now.time() >= datetime.min.time().replace(hour=hh, minute=mm):
            return True
        return now.weekday() >= 5

    def _manage_one(
        self, session, trade: Trade, price: float, atr_value: float, now: datetime
    ) -> dict | None:
        # Held positions: freeze management (no BE/partial/trail/time-stop/invalidation).
        if getattr(trade, "held", False) or getattr(self, "hold_all", False):
            return None
        plan = trade.plan or {}
        management = plan.get("management") or {}
        entry = float(trade.entry_price or 0)
        sl = float(trade.sl or 0)
        is_buy = trade.side == BUY
        if entry <= 0:
            return None

        # Jarak risiko ASLI (dari SL awal plan) -- bukan SL berjalan,
        # agar progress_R tetap benar setelah BE/trailing menggeser SL.
        original_sl = _num(plan.get("stop_loss")) or sl
        risk_dist = abs(entry - original_sl) if original_sl else 0.0
        if risk_dist <= 0:
            return None
        progress_r = ((price - entry) if is_buy else (entry - price)) / risk_dist
        current_sl_r = ((sl - entry) if is_buy else (entry - sl)) / risk_dist if sl else -1.0

        # Invalidation: level struktur trigger dari plan.
        invalid_below = _num(plan.get("invalidate_below"))
        invalid_above = _num(plan.get("invalidate_above"))
        _struct = _num(plan.get("structure_level") or management.get("structure_level"))
        invalidation_hit = bool(
            (is_buy and invalid_below and price < invalid_below)
            or (is_buy and _struct and price < _struct)
            or (not is_buy and invalid_above and price > invalid_above)
            or (not is_buy and _struct and price > _struct)
        )
        if invalidation_hit:
            return self.close_trade(session, trade, reason="invalidation")

        def _mgmt(key, cfg_key, default):
            v = management.get(key)
            if v is None:
                v = self.cfg.get(cfg_key, default)
            try:
                return float(v)
            except (TypeError, ValueError):
                return float(default)

        be_at_r = _mgmt("breakeven_at_r", "be_at_r", 0.5)
        partial_at_r = _mgmt("partial_at_r", "tp1_r", 0.7)
        trail_after_r = _mgmt("trail_after_r", "trail_after_r", 1.0)
        trail_mult = _mgmt("trail_atr_mult", "trail_atr_mult", 1.1)
        time_stop = _mgmt("time_stop_minutes", "time_stop_minutes", 12)
        hard_time_stop = _mgmt("hard_time_stop_minutes", "hard_time_stop_minutes", 20)
        partial_pct = _mgmt("partial_tp_percent", "tp1_percent", 50)
        be_buffer_pips = _mgmt("be_buffer_pips", "be_buffer_pips", 0.5)
        be_buffer_price = be_buffer_pips * pip_size(trade.symbol)
        trail_distance_r = ((atr_value * trail_mult) / risk_dist) if atr_value > 0 else None

        dec = position_management_decision(
            progress_r=progress_r,
            age_minutes=(now - (trade.opened_at or now)).total_seconds() / 60.0,
            current_sl_r=current_sl_r,
            breakeven_done=bool(getattr(trade, "breakeven_done", False)),
            partial_done=bool(getattr(trade, "partial_done", False)),
            invalidation_hit=False,
            be_at_r=be_at_r,
            be_buffer_r=(be_buffer_price / risk_dist) if risk_dist > 0 else 0.0,
            partial_at_r=partial_at_r,
            trail_after_r=trail_after_r,
            trail_distance_r=trail_distance_r,
            time_stop_minutes=time_stop,
            hard_time_stop_minutes=hard_time_stop,
            partial_percent=partial_pct,
        )
        actions = dec.get("actions") or []

        # 1) BE di 0.5R + buffer (BE bukan loss)
        if "breakeven" in actions:
            be_sl = entry + be_buffer_price if is_buy else entry - be_buffer_price
            better = (is_buy and be_sl > float(trade.sl or 0)) or (not is_buy and be_sl < float(trade.sl or 0))
            if better and self._apply_sl(session, trade, be_sl):
                trade.breakeven_done = True
                add_event(session, "info", "execution", f"BE aktif {trade.symbol} #{trade.ticket} (SL {be_sl:.5f}).")
                self._notify(f"🔒 SL dipindah ke BE+buffer: {trade.symbol} #{trade.ticket}", "info")

        # 2) Partial 50% di 0.7R
        if dec.get("take_partial") and not getattr(trade, "partial_done", False):
            tp1_trigger_price = entry + partial_at_r * risk_dist if is_buy else entry - partial_at_r * risk_dist
            self._take_partial(session, trade, price, partial_pct, tp1_trigger_price)
            return {"type": "partial", "ticket": trade.ticket, "symbol": trade.symbol}

        # 3) Trailing setelah 1R, hanya maju
        if "trailing" in actions and atr_value > 0:
            new_sl_r = float(dec.get("new_sl_r", current_sl_r))
            candidate = entry + new_sl_r * risk_dist if is_buy else entry - new_sl_r * risk_dist
            cur = float(trade.sl or 0)
            better = (is_buy and candidate > cur) or (not is_buy and (cur == 0 or candidate < cur))
            if better and self._apply_sl(session, trade, candidate):
                add_event(
                    session,
                    "info",
                    "execution",
                    f"Trailing SL {trade.symbol} #{trade.ticket} -> {candidate:.5f}",
                )

        # 4) Time stop 12 menit (progress < 0.35R) & hard stop 20 menit
        if dec.get("close_reason") in ("time_stop", "hard_time_stop"):
            return self.close_trade(session, trade, reason=str(dec["close_reason"]))

        # 5) Paper exits (demo exits are handled by the broker + history).
        if trade.mode == "paper":
            tp = float(trade.tp or 0)
            cur_sl = float(trade.sl or 0)
            hit_sl = cur_sl > 0 and ((is_buy and price <= cur_sl) or (not is_buy and price >= cur_sl))
            hit_tp = tp > 0 and ((is_buy and price >= tp) or (not is_buy and price <= tp))
            if hit_sl:
                return self.close_trade(session, trade, reason="sl", exit_price=cur_sl)
            if hit_tp:
                return self.close_trade(session, trade, reason="tp", exit_price=tp)
        return None

    def _apply_sl(self, session, trade: Trade, new_sl: float) -> bool:
        spec = self._spec(trade.symbol)
        new_sl = _round_price(new_sl, spec.digits) if spec else new_sl
        if trade.mode == "paper":
            trade.sl = new_sl
            return True
        try:
            result = self.client.modify_position(
                int(trade.ticket or 0), new_sl, float(trade.tp or 0)
            )
            ok = int(result.get("retcode") or 0) == RETCODE_DONE
            if ok:
                trade.sl = new_sl
            else:
                add_event(
                    session,
                    "warning",
                    "execution",
                    f"Modify SL {trade.symbol} gagal: {result.get('comment')}",
                )
            return ok
        except Exception as exc:  # noqa: BLE001
            log.warning("Modify SL %s gagal: %s", trade.ticket, exc)
            return False

    def _take_partial(self, session, trade: Trade, price: float, percent: float, tp1: float) -> None:
        initial = float(trade.volume or 0)
        remaining = float(trade.remaining_volume or initial)
        spec = self._spec(trade.symbol)
        step = float(spec.volume_step or 0.01)
        vmin = float(spec.volume_min or 0.01)
        target = round_step(initial * max(1.0, min(100.0, percent)) / 100.0, step, "down")
        target = min(target, max(0.0, remaining - vmin))
        if target < vmin:
            trade.partial_done = True
            return
        if trade.mode == "paper":
            realized = self._profit(trade.side, trade.symbol, target, trade.entry_price, price)
            trade.profit = float(trade.profit or 0) + realized
            trade.remaining_volume = round(remaining - target, 2)
            trade.partial_done = True
            trade.breakeven_done = True
            # Move the stop to breakeven+buffer after banking partial.
            _buf = 0.5 * pip_size(trade.symbol)
            trade.sl = float(trade.entry_price) + _buf if trade.side == BUY else float(trade.entry_price) - _buf
            if len((trade.plan or {}).get("take_profits") or []) >= 3:
                trade.tp = float((trade.plan or {})["take_profits"][1].get("price") or trade.tp)
            add_event(
                session,
                "trade",
                "execution",
                f"[paper] Partial TP {trade.symbol} {target} lot @ {price} (+${realized:,.2f})",
            )
            self._notify(
                f"💰 [PAPER] Partial TP {trade.symbol} {target} lot @ {price:g} (+${realized:,.2f})",
                "trade",
            )
            return
        try:
            result = self.client.close_position(
                int(trade.ticket or 0), volume=target, comment="OT partial TP"
            )
            if int(result.get("retcode") or 0) not in (RETCODE_DONE, RETCODE_DONE_PARTIAL):
                add_event(
                    session,
                    "warning",
                    "execution",
                    f"Partial close {trade.symbol} gagal: {result.get('comment')}",
                )
                return
            realized = self._profit(trade.side, trade.symbol, target, trade.entry_price, price)
            trade.profit = float(trade.profit or 0) + realized
            trade.remaining_volume = round(remaining - target, 2)
            trade.partial_done = True
            trade.breakeven_done = True
            try:
                _buf = 0.5 * pip_size(trade.symbol)
                _be_sl = float(trade.entry_price) + _buf if trade.side == BUY else float(trade.entry_price) - _buf
                self.client.modify_position(int(trade.ticket or 0), _be_sl, float(trade.tp or 0))
                trade.sl = _be_sl
            except Exception:  # noqa: BLE001
                pass
            add_event(
                session,
                "trade",
                "execution",
                f"Partial TP {trade.symbol} {target} lot @ {price} (+${realized:,.2f})",
            )
            self._notify(
                f"💰 Partial TP {trade.symbol} {target} lot @ {price:g} (+${realized:,.2f})",
                "trade",
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("Partial close %s gagal: %s", trade.ticket, exc)

    # ------------------------------------------------------------------ close
    def close_trade(
        self,
        session,
        trade: Trade,
        *,
        reason: str = "manual",
        exit_price: float | None = None,
        volume: float | None = None,
    ) -> dict | None:
        if trade.status != "open":
            return None
        bid, ask, _ = self.prices(trade.symbol)
        price = exit_price or (bid if trade.side == BUY else ask)
        close_volume = float(volume or trade.remaining_volume or trade.volume)
        if trade.mode == "paper":
            realized = self._profit(trade.side, trade.symbol, close_volume, trade.entry_price, price)
            profit = float(trade.profit or 0) + realized
            return self._finalize(
                session, trade, exit_price=price, profit=profit, reason=reason, closed_at=db_now()
            )
        try:
            result = self.client.close_position(
                int(trade.ticket or 0),
                volume=close_volume if volume else None,
                comment=f"OT {reason}"[:31],
            )
        except Exception as exc:  # noqa: BLE001
            add_event(session, "error", "execution", f"Close {trade.symbol} gagal: {exc}")
            return None
        if int(result.get("retcode") or 0) not in (RETCODE_DONE, RETCODE_DONE_PARTIAL):
            add_event(
                session,
                "error",
                "execution",
                f"Close {trade.symbol} ditolak: {result.get('comment')}",
            )
            return None
        # Partial close: keep the trade open, accumulate realized PnL.
        if volume and volume < float(trade.remaining_volume or trade.volume):
            trade.remaining_volume = round(float(trade.remaining_volume) - volume, 2)
            add_event(session, "trade", "execution", f"Close partial {trade.symbol} {volume} lot.")
            return {"type": "partial_close", "ticket": trade.ticket, "symbol": trade.symbol}
        # Full close: reconcile the true PnL from broker deal history (commission + swap included).
        finalized = self._finalize_from_history(
            session, trade, reason_hint=reason, allow_unknown=False, wait=1.2
        )
        if finalized:
            return finalized
        # History lag: fall back to a price-based estimate (never silently write 0).
        estimate = float(trade.profit or 0) + self._profit(
            trade.side, trade.symbol, close_volume, trade.entry_price, price
        )
        return self._finalize(
            session,
            trade,
            exit_price=price,
            profit=estimate,
            reason=reason,
            closed_at=db_now(),
        )

    def _finalize(
        self,
        session,
        trade: Trade,
        *,
        exit_price: float,
        profit: float,
        reason: str,
        closed_at: datetime,
        commission: float = 0.0,
        swap: float = 0.0,
    ) -> dict:
        trade.exit_price = float(exit_price or trade.entry_price)
        trade.profit = round(float(profit or 0), 2)
        trade.commission = float(commission or 0)
        trade.swap = float(swap or 0)
        trade.close_reason = reason
        trade.status = "closed"
        trade.closed_at = closed_at
        risk_amount = float(trade.risk_amount or 0)
        if risk_amount > 0:
            trade.r_multiple = round(trade.profit / risk_amount, 2)
        session.add(trade)
        # Record trade memory / skill for future learning.
        # Trade dari mode uji (demo_permissive / demo_force_entry) SENGAJA
        # tidak dimasukkan ke memori pelajaran: hasilnya bukan bukti edge dan
        # tidak boleh menggeser skor/cooldown simbol di pipeline produksi.
        _strategy_mode = str(getattr(trade, "strategy_mode", "") or "")
        _permissive_trade = _strategy_mode in ("demo_permissive", FORCED_ENTRY_MODE)
        if _permissive_trade:
            add_event(
                session,
                "info",
                "learning",
                f"Trade #{trade.ticket} {trade.symbol} dari mode uji {_strategy_mode}: "
                "tidak dimasukkan ke memori pelajaran.",
            )
        else:
            try:
                from .db import Decision, TradeMemory
                from .learning import pattern_tag
                from .utils import session_name
                # Konteks entry: ambil kandidat/skor dari keputusan terkait.
                cand: dict = {}
                if trade.decision_id:
                    dec = session.get(Decision, trade.decision_id)
                    if dec is not None and isinstance(dec.payload, dict):
                        cand = dec.payload.get("candidate") or {}
                entry_hour = (trade.opened_at or closed_at)
                ctx = dict(trade.plan or {})
                ctx.update(
                    {
                        "candidate_score": cand.get("score"),
                        "candidate_reasons": (cand.get("reasons") or [])[:8],
                        "candidate_direction": cand.get("direction"),
                        "entry_session": session_name(entry_hour) if entry_hour else "",
                        "entry_hour_utc": entry_hour.hour if entry_hour else None,
                        "held": bool(getattr(trade, "held", False)),
                        "risk_amount": float(trade.risk_amount or 0),
                    }
                )
                ptag = pattern_tag(cand.get("reasons")) or str((trade.plan or {}).get("pattern") or "")
                tm = TradeMemory(
                    symbol=trade.symbol,
                    side=trade.side,
                    entry_price=float(trade.entry_price or 0),
                    sl=float(trade.sl or 0),
                    tp=float(trade.tp or 0),
                    profit=float(trade.profit or 0),
                    r_multiple=float(trade.r_multiple or 0),
                    result="win" if (trade.profit or 0) > 0 else "loss",
                    close_reason=reason,
                    trend=str(cand.get("h4_trend") or cand.get("h1_trend") or ""),
                    pattern=ptag,
                    context=ctx,
                    lesson=f"{reason}: PnL {trade.profit:,.2f} | skor entry {cand.get('score', '-')} | pola {ptag}",
                )
                session.add(tm)
                # Loop pembelajaran: refresh knowledge berikutnya langsung jalan
                # (dipanggil tiap transaksi tertutup, tanpa menunggu jadwal).
                from .learning import mark_dirty
                mark_dirty()
            except Exception:
                pass
        add_event(
            session,
            "trade",
            "execution",
            f"CLOSE {trade.symbol} {trade.side} #{trade.ticket} -> {reason} "
            f"PnL ${trade.profit:,.2f} ({trade.r_multiple:+.2f}R)",
            {"trade_id": trade.id},
        )
        emoji = "✅" if trade.profit >= 0 else "❌"
        self._notify(
            f"CLOSE {trade.symbol} {trade.side} #{trade.ticket}\n"
            f"Reason: {reason} | PnL: ${trade.profit:,.2f} ({trade.r_multiple:+.2f}R)\n"
            f"Saldo total: ${self.client.account_snapshot().balance:,.2f}",
            "trade",
        )
        return {
            "type": "closed",
            "ticket": trade.ticket,
            "symbol": trade.symbol,
            "reason": reason,
            "profit": trade.profit,
            "r": trade.r_multiple,
        }

    def close_all(self, session, reason: str = "kill_switch") -> list[dict]:
        closed: list[dict] = []
        # Source of truth: broker positions with our magic.
        broker_positions = []
        try:
            broker_positions = self.client.positions(magic=self.settings.mt5_magic, strict=False)
        except Exception:  # noqa: BLE001
            broker_positions = []
        db_trades = {
            int(t.ticket or 0): t
            for t in session.scalars(select(Trade).where(Trade.status == "open")).all()
        }

        for pos in broker_positions:
            ticket = int(pos.ticket)
            trade = db_trades.get(ticket)
            try:
                result = self.client.close_position(ticket, comment=f"OT {reason}"[:31])
                ok = int(result.get("retcode") or 0) in (RETCODE_DONE, RETCODE_DONE_PARTIAL)
            except Exception as exc:  # noqa: BLE001
                log.warning("Close posisi #%s gagal: %s", ticket, exc)
                add_event(session, "error", "execution", f"Close #{ticket} gagal: {exc}")
                ok = False
            if ok:
                if trade is not None:
                    try:
                        self._finalize_from_history(session, trade, reason_hint=reason) or self._finalize(
                            session,
                            trade,
                            exit_price=float(pos.price_current or trade.entry_price),
                            profit=float(pos.profit or 0.0),
                            reason=reason,
                            closed_at=db_now(),
                        )
                    except Exception:  # noqa: BLE001
                        self._finalize(
                            session,
                            trade,
                            exit_price=float(pos.price_current or trade.entry_price),
                            profit=float(pos.profit or 0.0),
                            reason=reason,
                            closed_at=db_now(),
                        )
                closed.append({"type": "closed", "ticket": ticket, "symbol": pos.symbol, "ok": True})
            else:
                closed.append({"type": "close_failed", "ticket": ticket, "symbol": pos.symbol, "ok": False})

        # Stale DB open trades without a broker position: finalize as closed.
        for ticket, trade in db_trades.items():
            if any(p.ticket == ticket for p in broker_positions):
                continue
            try:
                self._finalize_from_history(session, trade) or self._finalize(
                    session,
                    trade,
                    exit_price=trade.entry_price,
                    profit=0.0,
                    reason=reason,
                    closed_at=db_now(),
                )
            except Exception:  # noqa: BLE001
                pass
            closed.append({"type": "closed", "ticket": ticket, "symbol": trade.symbol, "ok": True, "stale": True})

        # Cancel pending orders (paper + broker).
        for order in session.scalars(select(Order).where(Order.status == "placed")).all():
            if order.mode != "paper" and order.ticket:
                try:
                    self.client.cancel_order(int(order.ticket))
                except Exception:  # noqa: BLE001
                    pass
            order.status = "cancelled"
        if closed:
            self._notify(f"🛑 {reason}: {len(closed)} posisi/order ditutup.", "warning")
        return closed

    # ------------------------------------------------------------------ notes
    def write_post_trade_notes(self, session, limit: int = 2) -> int:
        if self.executor is None:
            return 0
        trades = session.scalars(
            select(Trade)
            .where(Trade.status == "closed", Trade.notes == "")
            .order_by(Trade.closed_at.desc())
            .limit(limit)
        ).all()
        written = 0
        for trade in trades:
            note = self.executor.post_trade_note(
                session,
                symbol=trade.symbol,
                plan=trade.plan or {},
                trade={
                    "side": trade.side,
                    "volume": trade.volume,
                    "entry": trade.entry_price,
                    "exit": trade.exit_price,
                    "profit": trade.profit,
                    "r_multiple": trade.r_multiple,
                    "close_reason": trade.close_reason,
                    "opened_at": trade.opened_at.isoformat() if trade.opened_at else None,
                    "closed_at": trade.closed_at.isoformat() if trade.closed_at else None,
                },
            )
            if note:
                trade.notes = note
                written += 1
            else:
                # Tandai agar job 10 menit tidak mengulang trade yang sama
                # terus-menerus (memboroskan kuota LLM) saat respons kosong.
                trade.notes = POST_TRADE_NOTE_UNAVAILABLE
        return written
