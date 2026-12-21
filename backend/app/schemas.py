from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class TakeProfit(StrictModel):
    price: float
    percent: float = 50.0


class ManagementPlan(StrictModel):
    breakeven_at_r: float = 0.5
    be_buffer_pips: float = 0.5
    partial_tp_percent: float = 50.0
    partial_at_r: float = 0.7
    trail_atr_mult: float = 1.1
    trail_after_r: float = 1.0
    time_stop_minutes: int = 12
    hard_time_stop_minutes: int = 20


class Scenario(StrictModel):
    trigger: str = ""
    direction: str = "neutral"
    invalidation: str = ""
    target: str = ""
    probability: float = 0.0


class MarketBrief(StrictModel):
    symbol: str = ""
    as_of: str = ""
    bias: Literal["bullish", "bearish", "neutral"] = "neutral"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    regime: str = "unknown"
    narrative: str = ""
    timeframes: dict[str, Any] = Field(default_factory=dict)
    key_levels: dict[str, list[float]] = Field(default_factory=dict)
    structure: dict[str, Any] = Field(default_factory=dict)
    indicators: dict[str, Any] = Field(default_factory=dict)
    candles: list[dict[str, Any]] = Field(default_factory=list)
    fundamentals: dict[str, Any] = Field(default_factory=dict)
    scenarios: list[Scenario] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)


class TradePlan(StrictModel):
    symbol: str = ""
    decision: Literal["BUY", "SELL", "WAIT", "NO_TRADE"] = "NO_TRADE"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    thesis: str = ""
    entry_type: Literal["market", "limit"] = "market"
    entry_price: float | None = None
    entry_zone: list[float] = Field(default_factory=list)
    stop_loss: float | None = None
    take_profits: list[TakeProfit] = Field(default_factory=list)
    risk_pct: float | None = None
    # Formula scalping 6 tahap (docs/SCALPING_FORMULA.md)
    grade: str | None = None
    quality_score: float | None = None
    pattern: str = ""
    expected_ev_r: float | None = None
    p_win_hist: float | None = None
    avg_win_r: float | None = None
    avg_loss_r: float | None = None
    cost_r: float | None = None
    rr: float | None = None
    validity_minutes: int = 60
    invalidate_below: float | None = None
    invalidate_above: float | None = None
    management: ManagementPlan = Field(default_factory=ManagementPlan)
    rationale: str = ""
    # Penanda asal rencana. "" = produksi normal; "demo_permissive" = mode uji.
    strategy_mode: str = ""


class RiskDecision(StrictModel):
    approved: bool = False
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    lot: float = 0.0
    risk_amount: float = 0.0
    risk_pct: float = 0.0
    grade: str = ""
    quality_score: float | None = None
    expected_ev_r: float | None = None
    account_kind: str = ""  # "cent" | "standard" | "unknown"
    account_currency: str = ""
    pip_value_per_lot: float | None = None
    rr: float = 0.0
    plan: TradePlan | None = None
    checks: dict[str, bool] = Field(default_factory=dict)


class ExecutionReport(StrictModel):
    status: str = "error"
    ticket: int | None = None
    symbol: str = ""
    side: str = ""
    volume: float = 0.0
    price: float = 0.0
    sl: float = 0.0
    tp: float = 0.0
    retcode: int | None = None
    message: str = ""
    checks: dict[str, Any] = Field(default_factory=dict)
    mode: str = "paper"


class AccountSnapshot(StrictModel):
    login: int = 0
    server: str = ""
    currency: str = "USD"
    balance: float = 0.0
    equity: float = 0.0
    margin: float = 0.0
    margin_free: float = 0.0
    margin_level: float = 0.0
    leverage: int = 0
    trade_mode: int = 0
    trade_allowed: bool = False
    connected: bool = False
    name: str = ""

    @property
    def account_kind(self) -> str:
        """'cent' bila currency akun cent (mis. USC), dari account_info."""
        from .scalping import detect_account_kind

        return detect_account_kind(self.currency)


class SymbolSpec(StrictModel):
    symbol: str = ""
    name: str = ""
    digits: int = 5
    point: float = 0.00001
    tick_size: float = 0.00001
    tick_value: float = 0.0
    volume_min: float = 0.01
    volume_max: float = 100.0
    volume_step: float = 0.01
    stops_level: int = 0
    freeze_level: int = 0
    filling_mode: int = 0
    spread: int = 0
    trade_mode: int = 0
    contract_size: float = 100000.0
    currency_profit: str = "USD"
    currency_margin: str = "USD"
    session_deals: dict[str, Any] = Field(default_factory=dict)
    description: str = ""


class PositionView(StrictModel):
    ticket: int = 0
    symbol: str = ""
    side: str = ""
    volume: float = 0.0
    price_open: float = 0.0
    price_current: float = 0.0
    sl: float = 0.0
    tp: float = 0.0
    profit: float = 0.0
    swap: float = 0.0
    commission: float = 0.0
    magic: int = 0
    comment: str = ""
    time: str = ""
    mode: str = "demo"
    # Diisi orchestrator dari record Trade bila posisi ini lahir dari mode uji.
    strategy_mode: str = ""


class Stats(StrictModel):
    balance: float = 0.0
    equity: float = 0.0
    open_pnl: float = 0.0
    closed_pnl_today: float = 0.0
    trades_today: int = 0
    wins_today: int = 0
    losses_today: int = 0
    win_rate: float = 0.0
    avg_r: float = 0.0
    max_drawdown_pct: float = 0.0
    daily_loss_pct: float = 0.0
    total_trades: int = 0
    total_wins: int = 0
    total_losses: int = 0
    profit_factor: float = 0.0


class AgentUsage(StrictModel):
    agent: str = ""
    calls_today: int = 0
    input_tokens_today: int = 0
    output_tokens_today: int = 0
    cost_today: float = 0.0
    last_model: str = ""
    last_run: str = ""


def model_schema(model_cls: type[BaseModel]) -> dict:
    schema = model_cls.model_json_schema()
    schema.pop("title", None)
    return schema
