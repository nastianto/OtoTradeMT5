from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from typing import Generator

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    create_engine,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .config import get_settings
from .utils import db_now

settings = get_settings()

engine = create_engine(
    settings.db_url,
    connect_args={"check_same_thread": False, "timeout": 120},
    pool_pre_ping=True,
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=120000")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent: Mapped[str] = mapped_column(String(32), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True, default="")
    model: Mapped[str] = mapped_column(String(128), default="")
    status: Mapped[str] = mapped_column(String(32), default="ok")
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    reasoning_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost: Mapped[float] = mapped_column(Float, default=0.0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    request_text: Mapped[str] = mapped_column(Text, default="")
    response_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=db_now, index=True)


class Brief(Base):
    __tablename__ = "briefs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(16), default="H1")
    bias: Mapped[str] = mapped_column(String(16), default="neutral")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    regime: Mapped[str] = mapped_column(String(32), default="unknown")
    narrative: Mapped[str] = mapped_column(Text, default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=db_now, index=True)


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    brief_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    decision: Mapped[str] = mapped_column(String(16), default="NO_TRADE")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    thesis: Mapped[str] = mapped_column(Text, default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    risk_approved: Mapped[bool] = mapped_column(default=False)
    risk_reasons: Mapped[list] = mapped_column(JSON, default=list)
    risk_lot: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=db_now, index=True)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    decision_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    ticket: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8), default="")
    order_type: Mapped[str] = mapped_column(String(32), default="market")
    volume: Mapped[float] = mapped_column(Float, default=0.0)
    price: Mapped[float] = mapped_column(Float, default=0.0)
    sl: Mapped[float] = mapped_column(Float, default=0.0)
    tp: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    retcode: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message: Mapped[str] = mapped_column(Text, default="")
    mode: Mapped[str] = mapped_column(String(16), default="paper")
    strategy_mode: Mapped[str] = mapped_column(String(32), default="")
    plan: Mapped[dict] = mapped_column(JSON, default=dict)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=db_now, index=True)


class Trade(Base):
    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    order_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    decision_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8), default="")
    volume: Mapped[float] = mapped_column(Float, default=0.0)
    remaining_volume: Mapped[float] = mapped_column(Float, default=0.0)
    entry_price: Mapped[float] = mapped_column(Float, default=0.0)
    exit_price: Mapped[float] = mapped_column(Float, default=0.0)
    sl: Mapped[float] = mapped_column(Float, default=0.0)
    tp: Mapped[float] = mapped_column(Float, default=0.0)
    profit: Mapped[float] = mapped_column(Float, default=0.0)
    commission: Mapped[float] = mapped_column(Float, default=0.0)
    swap: Mapped[float] = mapped_column(Float, default=0.0)
    risk_amount: Mapped[float] = mapped_column(Float, default=0.0)
    r_multiple: Mapped[float] = mapped_column(Float, default=0.0)
    close_reason: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(24), default="open", index=True)
    mode: Mapped[str] = mapped_column(String(16), default="paper")
    strategy_mode: Mapped[str] = mapped_column(String(32), default="")
    magic: Mapped[int] = mapped_column(Integer, default=0)
    plan: Mapped[dict] = mapped_column(JSON, default=dict)
    notes: Mapped[str] = mapped_column(Text, default="")
    partial_done: Mapped[bool] = mapped_column(default=False)
    breakeven_done: Mapped[bool] = mapped_column(default=False)
    held: Mapped[bool] = mapped_column(default=False)
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=db_now, index=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class TradeMemory(Base):
    __tablename__ = "trade_memory"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8), default="")
    entry_price: Mapped[float] = mapped_column(Float, default=0.0)
    sl: Mapped[float] = mapped_column(Float, default=0.0)
    tp: Mapped[float] = mapped_column(Float, default=0.0)
    profit: Mapped[float] = mapped_column(Float, default=0.0)
    r_multiple: Mapped[float] = mapped_column(Float, default=0.0)
    result: Mapped[str] = mapped_column(String(8), default="")  # win/loss
    close_reason: Mapped[str] = mapped_column(String(64), default="")
    trend: Mapped[str] = mapped_column(String(32), default="")
    pattern: Mapped[str] = mapped_column(String(64), default="")
    context: Mapped[dict] = mapped_column(JSON, default=dict)
    lesson: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=db_now, index=True)


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    level: Mapped[str] = mapped_column(String(16), default="info", index=True)
    source: Mapped[str] = mapped_column(String(32), default="app", index=True)
    message: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=db_now, index=True)


class EquitySnapshot(Base):
    __tablename__ = "equity_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    balance: Mapped[float] = mapped_column(Float, default=0.0)
    equity: Mapped[float] = mapped_column(Float, default=0.0)
    margin: Mapped[float] = mapped_column(Float, default=0.0)
    free_margin: Mapped[float] = mapped_column(Float, default=0.0)
    margin_level: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=db_now, index=True)


class NewsItem(Base):
    __tablename__ = "news_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(64), default="")
    title: Mapped[str] = mapped_column(Text, default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str] = mapped_column(Text, default="")
    currencies: Mapped[list] = mapped_column(JSON, default=list)
    impact: Mapped[str] = mapped_column(String(16), default="low")
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=db_now, index=True)


class CalendarEvent(Base):
    __tablename__ = "calendar_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(Text, default="")
    country: Mapped[str] = mapped_column(String(16), default="")
    impact: Mapped[str] = mapped_column(String(16), default="low")
    event_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    actual: Mapped[str] = mapped_column(String(64), default="")
    forecast: Mapped[str] = mapped_column(String(64), default="")
    previous: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=db_now)


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=db_now, onupdate=db_now)


Index("ix_trades_symbol_status", Trade.symbol, Trade.status)
Index("ix_decisions_symbol_created", Decision.symbol, Decision.created_at)
Index("ix_equity_created", EquitySnapshot.created_at)


def init_db() -> None:
    Base.metadata.create_all(engine)
    # Lightweight migration: add missing columns to existing tables.
    try:
        with engine.connect() as conn:
            cols = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(trade_memory)").fetchall()]
            if "context" not in cols:
                conn.exec_driver_sql("ALTER TABLE trade_memory ADD COLUMN context TEXT DEFAULT '{}'")
                conn.commit()
            tcols = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(trades)").fetchall()]
            if "held" not in tcols:
                conn.exec_driver_sql("ALTER TABLE trades ADD COLUMN held BOOLEAN DEFAULT 0")
                conn.commit()
            if "strategy_mode" not in tcols:
                conn.exec_driver_sql("ALTER TABLE trades ADD COLUMN strategy_mode VARCHAR(32) DEFAULT ''")
                conn.commit()
            ocols = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(orders)").fetchall()]
            if "strategy_mode" not in ocols:
                conn.exec_driver_sql("ALTER TABLE orders ADD COLUMN strategy_mode VARCHAR(32) DEFAULT ''")
                conn.commit()
    except Exception:  # noqa: BLE001
        pass


@contextmanager
def session_scope() -> Generator:
    session = SessionLocal()
    try:
        yield session
        for _ in range(5):
            try:
                session.commit()
                break
            except Exception as exc:
                if "locked" in str(exc).lower():
                    import time
                    time.sleep(0.5)
                    continue
                raise
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def add_event(session, level: str, source: str, message: str, data: dict | None = None) -> Event:
    event = Event(level=level, source=source, message=message, data=data or {})
    session.add(event)
    return event


def get_setting(session, key: str, default=None):
    row = session.get(Setting, key)
    return row.value.get("value") if row else default


def set_setting(session, key: str, value) -> None:
    row = session.get(Setting, key)
    if row is None:
        row = Setting(key=key, value={"value": value})
        session.add(row)
    else:
        row.value = {"value": value}
