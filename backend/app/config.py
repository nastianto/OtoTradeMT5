from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

import os
import sys as _sys
if getattr(_sys, "frozen", False):
    ROOT = Path(_sys._MEIPASS)
    DATA_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "OtoTradeMT5"
else:
    ROOT = Path(__file__).resolve().parents[2]
    DATA_DIR = ROOT / "data"
CONFIG_DIR = ROOT / "config"
FRONTEND_DIST = ROOT / "frontend" / "dist"

DATA_DIR.mkdir(parents=True, exist_ok=True)
(DATA_DIR / "logs").mkdir(parents=True, exist_ok=True)
(DATA_DIR / "charts").mkdir(parents=True, exist_ok=True)
(DATA_DIR / "llm_logs").mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    _ENV = DATA_DIR / ".env" if getattr(_sys, "frozen", False) else ROOT / ".env"
    model_config = SettingsConfigDict(
        env_file=str(_ENV),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    mt5_terminal_path: str = r"C:\Program Files\MetaTrader 5\terminal64.exe"
    mt5_magic: int = 20261106
    mt5_deviation: int = 10

    execution_mode: Literal["paper", "demo", "live"] = "paper"
    auto_execute: bool = False
    allow_live: bool = False
    start_paused: bool = True
    # Cegah laptop/PC sleep selama server berjalan (Windows).
    keep_awake: bool = True
    # Mode uji "demo permissive" (default OFF). Bisa juga diaktifkan dari
    # pipeline.demo_permissive di config/agents.yaml; env DEMO_PERMISSIVE=1
    # menang. Selalu ditolak bila akun MT5 adalah akun REAL (trade_mode=2).
    demo_permissive: bool = False
    # Jalur entry paksa khusus uji demo (default OFF). Hanya berlaku bila
    # EXECUTION_MODE=demo; EV gate dilewati HANYA di akun demo.
    demo_force_entry: bool = False

    host: str = "127.0.0.1"
    port: int = 8010
    log_level: str = "INFO"

    opencode_api_key: str = ""
    opencode_base_url: str = "https://opencode.ai/inference/openai/v1"
    opencode_user_agent: str = "OtoTradeMT5/1.0"
    opencode_session_id: str = ""

    # MODEL_* di .env tidak dipakai lagi: model per agen ada di config/agents.yaml.

    telegram_enabled: bool = False
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    max_llm_calls_per_day: int = 300
    news_refresh_minutes: int = 10
    chart_enabled: bool = True
    paper_starting_balance: float = 100_000.0

    @property
    def db_path(self) -> Path:
        return DATA_DIR / "ototrade.db"

    @property
    def db_url(self) -> str:
        return f"sqlite:///{self.db_path.as_posix()}"

    @property
    def is_live(self) -> bool:
        return self.execution_mode == "live"

    @property
    def is_paper(self) -> bool:
        return self.execution_mode == "paper"


class SymbolConfig(BaseModel):
    aliases: list[str] = Field(default_factory=list)
    enabled: bool = True
    max_spread_points: int = 20
    min_rr: float = 1.4
    # Risiko per trade TIDAK lagi per simbol: dipakai risk_pct_by_grade
    # (ladder grade A/B/C) di config/risk.yaml.
    sessions: list[str] = Field(default_factory=lambda: ["london", "newyork"])
    cluster: str = "USD"
    notes: str = ""
    min_sl_pips: float | None = None
    max_sl_pips: float | None = None


class SymbolsConfig(BaseModel):
    symbols: dict[str, SymbolConfig]
    timeframes: dict[str, str] = Field(default_factory=dict)


class SessionWindow(BaseModel):
    start_utc: str
    end_utc: str


class RiskConfig(BaseModel):
    # risk.yaml boleh mendefinisikan kunci risiko flat di level atas
    # (sesuai spec) DAN/ATAU di bawah blok ``risk:`` (bentuk lama).
    # Blok ``risk:`` menang bila keduanya ada; nilai harus konsisten.
    model_config = {"extra": "allow"}

    risk: dict = Field(default_factory=dict)
    sessions: dict[str, SessionWindow] = Field(default_factory=dict)

    def get(self, key: str, default=None):
        if key in (self.risk or {}):
            return self.risk.get(key, default)
        extra = getattr(self, "__pydantic_extra__", None) or {}
        if key in extra:
            return extra.get(key, default)
        return default

    # --- model risiko baru: persen equity (fraksi, mis. 0.015 = 1.5%) ---
    @property
    def risk_pct_by_grade(self) -> dict:
        raw = self.get("risk_pct_by_grade", {}) or {}
        out: dict[str, float] = {}
        if isinstance(raw, dict):
            for grade, value in raw.items():
                try:
                    out[str(grade).upper()] = float(value)
                except (TypeError, ValueError):
                    continue
        out.setdefault("A", 0.015)
        out.setdefault("B", 0.0075)
        out.setdefault("C", 0.0)
        return out

    def risk_pct_for_grade(self, grade: str | None) -> float:
        if not grade:
            return 0.0
        return float(self.risk_pct_by_grade.get(str(grade).upper(), 0.0) or 0.0)

    @property
    def max_risk_pct_hard(self) -> float:
        return float(self.get("max_risk_pct_hard", 0.03))

    @property
    def max_daily_loss_pct(self) -> float:
        # Fraksi equity (0.03 = 3%). Kode lama membandingkan dengan
        # nilai persen dari stats (mis. 3.0) -- lihat helper pct_points.
        return float(self.get("max_daily_loss_pct", 0.03))

    @property
    def max_daily_profit_pct(self) -> float:
        return float(self.get("max_daily_profit_pct", 0.04))

    @property
    def kill_switch_drawdown_pct(self) -> float:
        return float(self.get("kill_switch_drawdown_pct", 0.10))

    @property
    def max_open_positions(self) -> int:
        return int(self.get("max_open_positions", 2))

    @property
    def max_positions_per_symbol(self) -> int:
        return int(self.get("max_positions_per_symbol", 1))

    @property
    def max_correlated_positions(self) -> int:
        return int(self.get("max_correlated_positions", 1))

    @property
    def min_rr(self) -> float:
        return float(self.get("min_rr", 1.5))

    @property
    def max_sl_pips(self) -> float:
        return float(self.get("max_sl_pips", 80))

    @property
    def min_sl_pips(self) -> float:
        return float(self.get("min_sl_pips", 5))

    @property
    def max_trades_per_day(self) -> int:
        return int(self.get("max_trades_per_day", 6))

    @property
    def max_llm_calls_per_day(self) -> int:
        return int(self.get("max_llm_calls_per_day", 300))

    @property
    def min_expectancy_r(self) -> float:
        # Gerbang ekonomi baru: EV > 0.05R (spec tahap 6).
        return float(self.get("min_expectancy_r", self.get("min_ev_r", 0.05)))

    @property
    def min_ev_r(self) -> float:
        return float(self.get("min_ev_r", 0.05))

    @property
    def context_cache_minutes(self) -> int:
        return int(self.get("context_cache_minutes", 30))


class AgentConfig(BaseModel):
    name: str
    model: str
    fallbacks: list[str] = Field(default_factory=list)
    temperature: float = 0.2
    max_output_tokens: int = 4000
    vision: bool = False
    timeout_seconds: int = 150


class PipelineConfig(BaseModel):
    research_on_h1_close: bool = True
    research_on_candidate: bool = True
    min_candidate_score: int = 60
    min_brief_confidence: float = 0.45
    min_manager_confidence: float = 0.45
    max_decisions_per_day: int = 40
    symbol_cooldown_minutes: int = 5
    candidate_cooldown_minutes: int = 3
    chart_bars: int = 140
    send_chart_to_llm: bool = True
    context_cache_minutes: int = 30
    scan_interval_seconds: int = 15
    manager_marginal_window: int = 20
    macro_cache_minutes: int = 30
    # --- Mode uji eksplisit (BUKAN strategi tervalidasi) -------------------
    # Saat aktif (dan akun MT5 DEMO), gate kualitas strategi dilonggarkan.
    # Default false = perilaku produksi tidak berubah sama sekali.
    demo_permissive: bool = False
    demo_permissive_min_candidate_score: int = 45
    demo_permissive_min_confidence: float = 0.30
    demo_permissive_max_open_positions: int = 3
    demo_permissive_max_positions_per_symbol: int = 1


class AgentsConfig(BaseModel):
    agents: dict[str, AgentConfig]
    pipeline: PipelineConfig = Field(default_factory=PipelineConfig)


def _load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


@lru_cache(maxsize=1)
def get_symbols_config() -> SymbolsConfig:
    return SymbolsConfig(**_load_yaml(CONFIG_DIR / "symbols.yaml"))


def save_agents_config(data: dict) -> None:
    existing = _load_yaml(CONFIG_DIR / "agents.yaml") if (CONFIG_DIR / "agents.yaml").exists() else {}
    # Merge per agen (bukan ganti seluruh blok) agar field yang tidak dikirim
    # dashboard (mis. timeout_seconds) tidak hilang.
    agents = {k: dict(v or {}) for k, v in (existing.get("agents") or {}).items()}
    for key, value in (data.get("agents") or {}).items():
        agents[key] = {**agents.get(key, {}), **(value or {})}
    merged = {
        "agents": agents,
        "pipeline": {**(existing.get("pipeline") or {}), **(data.get("pipeline") or {})},
    }
    (CONFIG_DIR / "agents.yaml").write_text(
        yaml.safe_dump(merged, sort_keys=False, allow_unicode=True, default_flow_style=False),
        encoding="utf-8",
    )
    get_agents_config.cache_clear()


def save_risk_config(data: dict) -> None:
    existing = _load_yaml(CONFIG_DIR / "risk.yaml") if (CONFIG_DIR / "risk.yaml").exists() else {}
    merged = {
        "risk": {**(existing.get("risk") or {}), **(data.get("risk") or {})},
        "sessions": {**(existing.get("sessions") or {}), **(data.get("sessions") or {})},
    }
    (CONFIG_DIR / "risk.yaml").write_text(
        yaml.safe_dump(merged, sort_keys=False, allow_unicode=True, default_flow_style=False),
        encoding="utf-8",
    )
    get_risk_config.cache_clear()


def save_symbols_config(data: dict) -> None:
    (CONFIG_DIR / "symbols.yaml").write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True, default_flow_style=False),
        encoding="utf-8",
    )
    get_symbols_config.cache_clear()


def clear_config_cache() -> None:
    get_settings.cache_clear()
    get_agents_config.cache_clear()
    get_risk_config.cache_clear()
    get_symbols_config.cache_clear()


@lru_cache(maxsize=1)
def get_risk_config() -> RiskConfig:
    return RiskConfig(**_load_yaml(CONFIG_DIR / "risk.yaml"))


@lru_cache(maxsize=1)
def get_agents_config() -> AgentsConfig:
    cfg = AgentsConfig(**_load_yaml(CONFIG_DIR / "agents.yaml"))
    # Model agen hanya dari YAML (bisa diedit dari dashboard); env MODEL_*
    # tidak lagi dipakai.
    return cfg


def target_symbols() -> list[str]:
    return [s for s, cfg in get_symbols_config().symbols.items() if cfg.enabled]
