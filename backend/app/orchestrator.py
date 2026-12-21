from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import func, select

from .agents.executor import ExecutorAgent
from .agents.hunter import HunterAgent
from .agents.macro import MacroAgent
from .agents.manager import ManagerAgent
from .config import (
    clear_config_cache,
    get_agents_config,
    get_risk_config,
    get_settings,
    get_symbols_config,
    target_symbols,
)
from .demo_permissive import (
    MODE_NAME as DEMO_PERMISSIVE_MODE,
    guard as demo_permissive_guard,
    requested as demo_permissive_requested,
)
from . import forced_entry as forced
from .db import (
    AgentRun,
    Brief,
    Decision,
    EquitySnapshot,
    Event,
    Order,
    Trade,
    add_event,
    get_setting,
    init_db,
    session_scope,
    set_setting,
)
from .execution import ExecutionEngine
from .indicators import candidate_score
from .llm import LLMBudgetExceeded, LLMClient
from .market import MarketData
from .mt5_client import MT5Client, MT5Error
from .news import NewsService
from .risk import RiskEngine
from .schemas import RiskDecision, TradePlan
from .stats import compute_stats
from .telegram import TelegramNotifier
from .utils import db_now, json_safe, utc_iso, utcnow

log = logging.getLogger("ototrade.orchestrator")

HELP_TEXT = (
    "🤖 OtoTrade MT5\n"
    "/status - ringkasan akun & mesin\n"
    "/positions - posisi terbuka\n"
    "/pause - hentikan entry baru\n"
    "/resume - lanjutkan trading\n"
    "/scan - paksa analisa semua simbol\n"
    "/news - berita terbaru\n"
    "/models - pemakaian model AI\n"
    "/closeall confirm - tutup semua posisi\n"
    "/kill - kill switch (tutup semua & berhenti)\n"
    "/unkill - reset kill switch\n"
    "/resetlimit confirm - reset limit harian (trades/decisions/LLM)\n"
    "/help - bantuan"
)


class Orchestrator:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.agents_cfg = get_agents_config()
        self.risk_cfg = get_risk_config()
        self.symbols_cfg = get_symbols_config()

        self.client = MT5Client()
        self.market = MarketData(self.client)
        self.news = NewsService()
        self.llm = LLMClient()
        self.telegram = TelegramNotifier()
        self.risk = RiskEngine(self.client, self.settings, self.risk_cfg, self.symbols_cfg)

        self.macro = MacroAgent("macro", self.agents_cfg.agents["macro"], self.llm)
        self.hunter = HunterAgent("hunter", self.agents_cfg.agents["hunter"], self.llm)
        self.manager = ManagerAgent("manager", self.agents_cfg.agents["manager"], self.llm)
        self.executor = ExecutorAgent("executor", self.agents_cfg.agents["executor"], self.llm)
        self.execution = ExecutionEngine(
            self.client,
            self.market,
            settings=self.settings,
            risk_cfg=self.risk_cfg,
            symbols_cfg=self.symbols_cfg,
            executor=self.executor,
            notify=self._notify,
        )
        self._macro_cache = getattr(self, "_macro_cache", {})

        self.scheduler = BackgroundScheduler(
            timezone="UTC",
            job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 30},
        )
        self.paused = bool(self.settings.start_paused)
        self.kill_switch = False
        self.hold_all = False
        self.daily_reset_at = None
        self.last_error = ""
        self.last_scan: datetime | None = None
        self.last_monitor: datetime | None = None
        self.last_pipeline: dict[str, str] = {}
        self._symbol_last: dict[str, datetime] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._pipeline_lock = threading.Lock()
        self._scan_lock = threading.Lock()
        self._scan_running = False
        self._macro_cache: dict[str, dict] = {}
        self._manager_cache: dict[str, dict] = {}
        self._macro_llm_disabled_until = None
        self._state_lock = threading.Lock()
        self._cmd_lock = threading.Lock()   # eksekusi perintah Telegram berurutan
        self._started = False
        self._demo_permissive_last_reason = ""
        self._demo_force_entry_last_reason = ""
        # Kandidat dari scan terakhir untuk jalur entry paksa demo.
        self._scan_candidates: dict[str, dict] = {}

    # ------------------------------------------------------------------ setup
    def init(self) -> None:
        init_db()
        if bool(getattr(self.settings, "start_paused", True)):
            # START_PAUSED=true selalu mulai paused, walau state DB
            # tersimpan dari sesi sebelumnya menyatakan resumed.
            self.paused = True
        else:
            self.paused = bool(get_setting_global("paused", self.paused))
        self.kill_switch = bool(get_setting_global("kill_switch", False))
        self.hold_all = bool(get_setting_global("hold_all", False))
        _ra = get_setting_global("daily_reset_at", None)
        if _ra:
            try:
                self.daily_reset_at = datetime.fromisoformat(str(_ra))
            except Exception:  # noqa: BLE001
                self.daily_reset_at = None
        try:
            self.execution.hold_all = self.hold_all
        except Exception:  # noqa: BLE001
            pass
        try:
            self.client.connect()
        except Exception as exc:  # noqa: BLE001
            self.last_error = f"MT5 connect gagal: {exc}"
            log.error(self.last_error)

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self.scheduler.add_job(
            self._job_monitor, "interval", seconds=3, id="monitor", next_run_time=utcnow()
        )
        self.scheduler.add_job(self._job_equity, "interval", seconds=60, id="equity")
        self.scheduler.add_job(
            self._job_scan, "interval",
            seconds=max(10, int(getattr(self.agents_cfg.pipeline, "scan_interval_seconds", 20) or 20)),
            id="scan", next_run_time=utcnow() + timedelta(seconds=15),
        )
        self.scheduler.add_job(self._job_h1, "interval", minutes=5, id="h1_research")
        # Quick scalp: cek sinyal M1 ringan tiap 15 detik (sinyal hanya berlaku 1 bar,
        # sedangkan scan penuh 13 simbol bisa makan beberapa menit).
        self.scheduler.add_job(
            self._job_quick_scalp, "interval", seconds=15, id="quick_scalp",
            next_run_time=utcnow() + timedelta(seconds=20), max_instances=1, coalesce=True,
        )
        self.scheduler.add_job(
            self._job_news, "interval", minutes=max(3, int(self.settings.news_refresh_minutes)),
            id="news", next_run_time=utcnow() + timedelta(seconds=5),
        )
        self.scheduler.add_job(self._job_notes, "interval", minutes=10, id="notes")
        self.scheduler.add_job(self._job_daily_review, "cron", hour=21, minute=0, id="daily_review")
        self.scheduler.add_job(self._job_housekeeping, "interval", hours=1, id="housekeeping")
        # Loop pembelajaran: update knowledge dari tiap transaksi (jaring pengaman).
        self.scheduler.add_job(self._job_knowledge, "interval", minutes=5, id="knowledge")
        if self.telegram.enabled:
            self.scheduler.add_job(
                self._job_telegram, "interval", seconds=4, id="telegram", next_run_time=utcnow()
            )
            # Realtime: long-poll thread eksekusi perintah seketika saat dikirim
            # (job 4 detik di atas tetap ada sebagai jaring pengaman).
            self.telegram.start_listener(self._handle_telegram_command)
        self.scheduler.start()
        add_event_global("info", "orchestrator", f"Engine start (mode={self.settings.execution_mode}, paused={self.paused}).")
        if self.telegram.enabled:
            self._notify_auto(
                f"🤖 OtoTrade MT5 aktif\nMode: {self.settings.execution_mode.upper()} | "
                f"Auto: {'ON' if self.settings.auto_execute else 'OFF'} | "
                f"Paused: {'YA' if self.paused else 'TIDAK'}\nKetik /help untuk perintah.",
                "info",
            )

    def shutdown(self) -> None:
        try:
            self.telegram.stop_listener()
        except Exception:  # noqa: BLE001
            pass
        try:
            if self._started:
                self.scheduler.shutdown(wait=False)
                self._started = False
        except Exception:  # noqa: BLE001
            pass
        try:
            self.client.shutdown()
        except Exception:  # noqa: BLE001
            pass

    def reload_config(self) -> None:
        clear_config_cache()
        self.agents_cfg = get_agents_config()
        self.risk_cfg = get_risk_config()
        self.symbols_cfg = get_symbols_config()
        self.macro = MacroAgent("macro", self.agents_cfg.agents["macro"], self.llm)
        self.hunter = HunterAgent("hunter", self.agents_cfg.agents["hunter"], self.llm)
        self.manager = ManagerAgent("manager", self.agents_cfg.agents["manager"], self.llm)
        self.executor = ExecutorAgent("executor", self.agents_cfg.agents["executor"], self.llm)
        self.execution = ExecutionEngine(
            self.client,
            self.market,
            settings=self.settings,
            risk_cfg=self.risk_cfg,
            symbols_cfg=self.symbols_cfg,
            executor=self.executor,
            notify=self._notify,
        )
        self._macro_cache = getattr(self, "_macro_cache", {})
        self.risk = RiskEngine(self.client, self.settings, self.risk_cfg, self.symbols_cfg)
        self.execution.hold_all = self.hold_all
        add_event_global("info", "config", "Konfigurasi dimuat ulang dari file.")

    # ------------------------------------------------------------------ state
    def _persist(self) -> None:
        try:
            with session_scope() as session:
                set_setting(session, "paused", self.paused)
                set_setting(session, "kill_switch", self.kill_switch)
                set_setting(session, "hold_all", self.hold_all)
                set_setting(session, "daily_reset_at", self.daily_reset_at.isoformat() if self.daily_reset_at else None)
        except Exception:  # noqa: BLE001
            log.exception("Gagal menyimpan state")

    @property
    def can_trade(self) -> bool:
        return not self.paused and not self.kill_switch

    # ------------------------------------------------------ demo permissive
    def demo_permissive_state(self, account: dict | None = None) -> dict:
        """Status mode uji demo_permissive untuk akun saat ini.

        Guard akun REAL dilakukan di sini: mode hanya aktif bila
        trade_mode != 2. Penolakan dicatat sebagai event error sekali
        per alasan (tidak spam tiap scan).
        """
        if account is None:
            account = self.client.account_snapshot().model_dump()
        pipeline = self.agents_cfg.pipeline
        is_requested = demo_permissive_requested(settings=self.settings, pipeline=pipeline)
        state = demo_permissive_guard(
            is_requested=is_requested,
            trade_mode=int(account.get("trade_mode", 0) or 0),
            connected=bool(account.get("connected")),
            execution_mode=self.settings.execution_mode,
        )
        if state.get("requested") and not state.get("active"):
            reason = str(state.get("reason") or "")
            if reason and reason != self._demo_permissive_last_reason:
                log.error(reason)
                add_event_global("error", "pipeline", reason)
                self._demo_permissive_last_reason = reason
        else:
            self._demo_permissive_last_reason = ""
        state.update(
            {
                "mode": DEMO_PERMISSIVE_MODE,
                "label": "MODE UJI DEMO_PERMISSIVE (bukan strategi tervalidasi)",
                "min_candidate_score": int(pipeline.demo_permissive_min_candidate_score),
                "min_brief_confidence": float(pipeline.demo_permissive_min_confidence),
                "min_manager_confidence": float(pipeline.demo_permissive_min_confidence),
                "max_open_positions": int(pipeline.demo_permissive_max_open_positions),
                "max_positions_per_symbol": int(pipeline.demo_permissive_max_positions_per_symbol),
            }
        )
        return state

    @staticmethod
    def _tag_demo_permissive(plan, decision_row) -> None:
        """Beri penanda tak-tertukar pada plan + payload keputusan."""
        try:
            plan.strategy_mode = DEMO_PERMISSIVE_MODE
        except Exception:  # noqa: BLE001
            pass
        if str(getattr(plan, "decision", "")) in ("BUY", "SELL"):
            thesis = str(getattr(plan, "thesis", "") or "")
            if "[DEMO PERMISSIVE]" not in thesis:
                plan.thesis = "[DEMO PERMISSIVE - MODE UJI, BUKAN STRATEGI TERVALIDASI] " + thesis
        if decision_row is not None:
            payload = dict(getattr(decision_row, "payload", None) or {})
            payload["mode"] = DEMO_PERMISSIVE_MODE
            payload["demo_permissive"] = True
            payload["strategy_mode"] = DEMO_PERMISSIVE_MODE
            decision_row.payload = payload

    # ------------------------------------------------------ forced demo entry
    def _count_open_forced_trades(self) -> int:
        try:
            with session_scope() as session:
                return int(
                    session.scalar(
                        select(func.count(Trade.id)).where(
                            Trade.status == "open",
                            Trade.strategy_mode == forced.MODE_NAME,
                        )
                    )
                    or 0
                )
        except Exception:  # noqa: BLE001
            log.exception("Gagal menghitung posisi entry paksa")
            return 0

    def demo_force_entry_state(self, account: dict | None = None) -> dict:
        """Status jalur entry paksa demo (flag, guard akun, posisi terpakai)."""
        if account is None:
            account = self.client.account_snapshot().model_dump()
        is_requested = forced.requested(self.settings)
        state = forced.guard(
            is_requested=is_requested,
            trade_mode=int(account.get("trade_mode", 0) or 0),
            connected=bool(account.get("connected")),
        )
        if state.get("requested") and not state.get("active"):
            reason = str(state.get("reason") or "")
            if reason and reason != self._demo_force_entry_last_reason:
                log.warning(reason)
                add_event_global("warning", "forced_entry", reason)
                self._demo_force_entry_last_reason = reason
        else:
            self._demo_force_entry_last_reason = ""
        open_forced = self._count_open_forced_trades()
        state.update(
            {
                "open_forced": open_forced,
                "used": open_forced >= forced.MAX_FORCED_POSITIONS,
                "max_forced_positions": forced.MAX_FORCED_POSITIONS,
                "order_comment": forced.ORDER_COMMENT_PREFIX,
                "max_risk_pct": forced.MAX_RISK_PCT,
                "label": "ENTRY PAKSA UJI (EV gate dilewati, bukan sinyal strategi)",
            }
        )
        return state

    def pause(self, reason: str = "manual") -> None:
        with self._state_lock:
            self.paused = True
        self._persist()
        add_event_global("warning", "orchestrator", f"Trading dipause ({reason}).")
        self._notify_auto(f"⏸ Trading dipause ({reason}). Posisi tetap dipantau.", "warning")

    def resume(self) -> None:
        with self._state_lock:
            self.paused = False
            self.kill_switch = False
        self._persist()
        add_event_global("info", "orchestrator", "Trading dilanjutkan.")
        self._notify_auto("▶️ Trading dilanjutkan.", "info")

    def hold_trade(self, ticket: int, held: bool) -> dict:
        with session_scope() as session:
            t = session.scalars(select(Trade).where(Trade.ticket == int(ticket), Trade.status == "open")).first()
            if t is None:
                raise ValueError(f"Posisi #{ticket} tidak ditemukan atau sudah tertutup.")
            t.held = bool(held)
            add_event(session, "info", "execution", f"{'Hold' if held else 'Release'} posisi #{ticket} {t.symbol}.")
        self._notify_auto(f"{'⏸ HOLD' if held else '▶️ RELEASE'} posisi #{ticket}", "info")
        return {"ticket": int(ticket), "held": bool(held)}

    def hold_all_trades(self, held: bool) -> None:
        with self._state_lock:
            self.hold_all = bool(held)
        self.execution.hold_all = bool(held)
        self._persist()
        # Apply to existing open trades too.
        try:
            with session_scope() as session:
                for t in session.scalars(select(Trade).where(Trade.status == "open")).all():
                    t.held = bool(held)
        except Exception:  # noqa: BLE001
            pass
        add_event_global("info", "orchestrator", f"Hold {'aktif' if held else 'dilepas'} untuk semua posisi.")
        self._notify_auto(f"{'⏸ HOLD ALL' if held else '▶️ RELEASE ALL'} posisi.", "info")

    def reset_daily_limits(self) -> dict:
        with self._state_lock:
            self.daily_reset_at = db_now()
        try:
            self.llm.reset_today()
        except Exception:  # noqa: BLE001
            pass
        self._persist()
        add_event_global("info", "orchestrator", "Limit harian direset ke 0 (trades/decisions/LLM).")
        self._notify_auto("✅ Limit harian direset ke 0.", "info")
        return {"reset_at": self.daily_reset_at.isoformat(), "ok": True}

    def _trigger_kill(self, reason: str) -> None:
        with self._state_lock:
            if self.kill_switch:
                return
            self.kill_switch = True
            self.paused = True
        self._persist()
        self._notify_auto(f"🛑 KILL SWITCH: {reason}", "error")
        add_event_global("error", "risk", f"Kill switch aktif: {reason}")
        try:
            with session_scope() as session:
                self.execution.close_all(session, reason="kill_switch")
        except Exception:  # noqa: BLE001
            log.exception("Kill switch close_all gagal")

    # ------------------------------------------------------------------ jobs
    def _job_monitor(self) -> None:
        # Loop pembelajaran: update knowledge dari transaksi yang baru tertutup,
        # lalu invalidasi cache Manager agar scan berikut pakai knowledge terbaru.
        try:
            from . import learning
            st = learning.maybe_refresh()
            if st and st.get("new_trades"):
                self._manager_cache.clear()
        except Exception:  # noqa: BLE001
            log.exception("Knowledge refresh gagal")
        try:
            with session_scope() as session:
                self.execution.monitor(session)
            self.last_monitor = utcnow()
        except Exception as exc:  # noqa: BLE001
            self.last_error = f"monitor: {exc}"
            log.exception("Monitor job gagal")

    def _job_equity(self) -> None:
        try:
            acct = self.client.account_snapshot()
            if not acct.connected and self.settings.execution_mode != "paper":
                return
            pause_reason = ""
            kill_reason = ""
            with session_scope() as session:
                session.add(
                    EquitySnapshot(
                        balance=acct.balance,
                        equity=acct.equity,
                        margin=acct.margin,
                        free_margin=acct.margin_free,
                        margin_level=acct.margin_level,
                    )
                )
                stats = compute_stats(
                    acct.model_dump(),
                    session,
                    self.client.positions(magic=self.settings.mt5_magic),
                    reset_at=self.daily_reset_at,
                )
                from .utils import pct_points as _pct_points

                if self.can_trade and stats["daily_loss_pct"] >= _pct_points(float(self.risk_cfg.max_daily_loss_pct)):
                    pause_reason = f"daily loss {stats['daily_loss_pct']:.1f}%"
                if stats["max_drawdown_pct"] >= _pct_points(float(self.risk_cfg.kill_switch_drawdown_pct)):
                    kill_reason = f"drawdown {stats['max_drawdown_pct']:.1f}%"
            if pause_reason:
                self.pause(pause_reason)
            if kill_reason:
                self._trigger_kill(kill_reason)
        except Exception:  # noqa: BLE001
            log.exception("Equity job gagal")

    def _job_news(self) -> None:
        try:
            self.news.refresh(force=True)
        except Exception:  # noqa: BLE001
            log.exception("News job gagal")

    def _job_scan(self) -> None:
        self.scan_all("scan")

    def _job_quick_scalp(self) -> None:
        """Pra-cek sinyal quick scalp (hanya rates M1/M5) lalu jalankan pipeline penuh bila ada sinyal baru."""
        from .quick_scalp import compute_features as _qs_features
        from .quick_scalp import evaluate_signal as _qs_signal
        from .quick_scalp import params_from_config as _qs_params
        from .quick_scalp import profile_active as _qs_profile_active

        if not self.can_trade or not _qs_profile_active(self.risk_cfg):
            return
        params = _qs_params(self.risk_cfg)
        seen = self.__dict__.setdefault("_qs_last_signal_bar", {})
        for symbol in target_symbols():
            if not self.can_trade:
                break
            try:
                if not self.client.market_open(symbol):
                    continue
                focus = self._qs_focus(symbol)
                mode = focus["mode"]
                if mode == "off":
                    _ok_off, _why_off = self._qs_off_session_allowed()
                    if not _ok_off:
                        self.last_pipeline[symbol] = ("screening luar sesi: " + _why_off)[:160]
                        continue
                feat = _qs_features(
                    self.market.rates(symbol, "M1", 120, ttl=10),
                    self.market.rates(symbol, "M5", 260, ttl=30),
                    now=utcnow(),
                    symbol=symbol,
                    params=params,
                )
                spec = self.client.symbol_spec(symbol)
                resolved = self.client.resolve_symbol(symbol) or symbol
                tick = self.client.tick(resolved)
                bid = float(tick.get("bid") or 0)
                ask = float(tick.get("ask") or 0)
                spread_price = (ask - bid) if (ask > 0 and bid > 0) else float(getattr(spec, "spread", 0) or 0) * float(getattr(spec, "point", 0) or 0)
                sig = _qs_signal(
                    feat, spread_price=spread_price, params=params, session_mode=mode,
                    max_spread_price=self._qs_max_spread_price(symbol, spec),
                )
                if sig.get("direction") not in ("BUY", "SELL"):
                    self.last_pipeline[symbol] = self._qs_status_text(focus, sig.get("reason"))
                    continue
                if seen.get(symbol) == sig.get("signal_bar_time"):
                    continue
                log.info("Quick scalp %s [%s]: sinyal %s (%s)", symbol, mode, sig["direction"], sig.get("reason"))
                self.analyze_symbol(symbol, trigger="quick_scalp_off" if mode == "off" else "quick_scalp")
            except Exception:  # noqa: BLE001
                log.exception("Quick scalp check %s gagal", symbol)

    def _job_h1(self) -> None:
        self.scan_all("h1")

    # ------------------------------------------------------------ fokus sesi
    def _qs_profile_on(self) -> bool:
        from .quick_scalp import profile_active

        try:
            return profile_active(self.risk_cfg) and not bool(self.demo_permissive_state().get("active"))
        except Exception:  # noqa: BLE001
            return profile_active(self.risk_cfg)

    def _qs_focus(self, symbol: str, now=None) -> dict:
        """Sesi pasar simbol (symbols.yaml sessions + jam risk.yaml sessions)."""
        from .quick_scalp import params_from_config, session_focus, session_windows_from_config

        cfg = self.symbols_cfg.symbols.get(symbol)
        return session_focus(
            list(getattr(cfg, "sessions", None) or []) or None,
            now or utcnow(),
            windows=session_windows_from_config(self.risk_cfg),
            params=params_from_config(self.risk_cfg),
        )

    def _qs_status_text(self, focus: dict, reason) -> str:
        from .quick_scalp import session_label, session_windows_from_config

        mode = focus.get("mode")
        head = {
            "in": "quick scalp (sesi buka: " + ", ".join(focus.get("open_sessions") or []) + ")",
            "off": "screening luar sesi",
            "rollover": "rollover",
        }.get(mode, "quick scalp")
        text = f"{head}: {reason or 'tidak ada setup'}"
        if mode != "in":
            text += f" | sesi simbol: {session_label(focus, session_windows_from_config(self.risk_cfg))}"
        return text[:240]

    def _qs_max_spread_price(self, symbol: str, spec=None) -> float:
        cfg = self.symbols_cfg.symbols.get(symbol)
        point = float(getattr(spec, "point", 0) or 0)
        if spec is None:
            try:
                spec = self.client.symbol_spec(symbol)
                point = float(getattr(spec, "point", 0) or 0)
            except Exception:  # noqa: BLE001
                point = 0.0
        return float(getattr(cfg, "max_spread_points", 0) or 0) * point

    def _qs_off_session_allowed(self) -> tuple[bool, str]:
        """Batas kehati-hatian entry luar sesi: posisi terbuka & jumlah per hari."""
        from .quick_scalp import OFF_SESSION_PATTERN, params_from_config

        p = params_from_config(self.risk_cfg)
        if not int(p["off_session_enabled"]):
            return False, "entry luar sesi dimatikan (quick_scalp.off_session_enabled=0)"
        start = db_day_start()
        if self.daily_reset_at is not None and self.daily_reset_at > start:
            start = self.daily_reset_at
        try:
            with session_scope() as session:
                rows = session.scalars(
                    select(Trade).where((Trade.status == "open") | (Trade.opened_at >= start))
                ).all()
                off = [t for t in rows if isinstance(t.plan, dict) and t.plan.get("pattern") == OFF_SESSION_PATTERN]
                open_off = sum(1 for t in off if t.status == "open")
                today_off = sum(1 for t in off if t.opened_at and t.opened_at >= start)
        except Exception:  # noqa: BLE001
            return False, "gagal membaca trade luar sesi"
        if open_off >= int(p["off_max_open"]):
            return False, f"sudah {open_off} posisi luar sesi terbuka (maks {int(p['off_max_open'])})"
        if today_off >= int(p["off_max_trades_per_day"]):
            return False, f"kuota luar sesi hari ini habis ({today_off}/{int(p['off_max_trades_per_day'])})"
        return True, ""

    def _job_notes(self) -> None:
        try:
            with session_scope() as session:
                self.execution.write_post_trade_notes(session, limit=2)
        except Exception:  # noqa: BLE001
            log.exception("Notes job gagal")

    def _job_knowledge(self) -> None:
        """Jaring pengaman: knowledge tetap ter-update walau monitor melewatkan."""
        try:
            from . import learning
            if learning.maybe_refresh(min_interval=0.0):
                self._manager_cache.clear()
        except Exception:  # noqa: BLE001
            log.exception("Knowledge job gagal")

    def _job_daily_review(self) -> None:
        try:
            acct = self.client.account_snapshot().model_dump()
            with session_scope() as session:
                stats = compute_stats(acct, session, self.client.positions(magic=self.settings.mt5_magic))
                closed = session.scalars(
                    select(Trade)
                    .where(Trade.status == "closed", Trade.closed_at >= db_day_start())
                    .order_by(Trade.closed_at.desc())
                ).all()
                lines = [
                    "📊 Daily review OtoTrade MT5",
                    f"Balance: ${stats['balance']:,.2f} | Equity: ${stats['equity']:,.2f}",
                    f"PnL hari ini: ${stats['closed_pnl_today']:,.2f} "
                    f"({stats['trades_today']} trade, W{stats['wins_today']}/L{stats['losses_today']})",
                    f"Win rate total: {stats['win_rate']}% | PF: {stats['profit_factor']} | Avg R: {stats['avg_r']}",
                ]
                for trade in closed[:6]:
                    lines.append(
                        f"• {trade.symbol} {trade.side} {trade.r_multiple:+.2f}R "
                        f"(${trade.profit:,.2f}) - {trade.close_reason}"
                    )
                add_event(
                    session,
                    "info",
                    "orchestrator",
                    "Daily review dibuat.",
                    {"stats": stats, "closed": len(closed)},
                )
                set_setting(session, "last_daily_review", utc_iso())
            self._notify_auto("\n".join(lines), "info")
        except Exception:  # noqa: BLE001
            log.exception("Daily review gagal")

    def _job_housekeeping(self) -> None:
        try:
            self.market.cleanup_charts()
            with session_scope() as session:
                cutoff = db_now() - timedelta(days=1)
                for model in (Decision, Brief, Event):
                    old = session.scalars(select(model).where(model.created_at < cutoff)).all() if hasattr(model, "created_at") else []
                    for row in old:
                        session.delete(row)
                cutoff2 = db_now() - timedelta(days=90)
                old2 = session.scalars(select(EquitySnapshot).where(EquitySnapshot.created_at < cutoff2)).all()
                for row in old2:
                    session.delete(row)
        except Exception:  # noqa: BLE001
            log.exception("Housekeeping gagal")

    # ------------------------------------------------------------------ telegram
    def _notify(self, text: str, level: str = "info") -> None:
        try:
            self.telegram.send(text, level)
        except Exception:  # noqa: BLE001
            pass

    def _notify_auto(self, text: str, level: str = "info") -> None:
        """Kirim notifikasi otomatis ke Telegram (bukan no-op).

        Deduplikasi sederhana: teks identik (200 char pertama) yang
        sama dalam 60 detik terakhir dilewati. Rate limit global:
        pesan biasa minimal 1.5 detik antar-kirim; level warning/
        error melewati rate limit (tetapi tetap melewati dedup).
        """
        import hashlib
        import time as _time

        try:
            tg = getattr(self, "telegram", None)
            if tg is None or not getattr(tg, "enabled", False):
                return
            key = hashlib.sha256((text or "")[:200].encode("utf-8", errors="ignore")).hexdigest()
            now = _time.monotonic()
            seen: dict = getattr(self, "_notify_auto_seen", None)
            if seen is None:
                seen = {}
                self._notify_auto_seen = seen
            last_seen = float(seen.get(key, 0.0) or 0.0)
            if now - last_seen < 60:
                return
            if level not in ("warning", "error"):
                last_sent = float(getattr(self, "_notify_auto_last_at", 0.0) or 0.0)
                if now - last_sent < 1.5:
                    return
            seen[key] = now
            if len(seen) > 200:
                cutoff = now - 300
                self._notify_auto_seen = {k: v for k, v in seen.items() if v >= cutoff}
            self._notify_auto_last_at = now
            tg.send(text, level)
        except Exception:  # noqa: BLE001
            log.exception("_notify_auto gagal")

    def _job_telegram(self) -> None:
        # Listener realtime (long-poll) yang menangani; job ini jaring pengaman
        # saja supaya tidak berebut lock dengan long-poll hingga 30 detik.
        if self.telegram.listener_alive:
            return
        try:
            for command in self.telegram.poll():
                self.handle_command(command.get("text", ""))
        except Exception:  # noqa: BLE001
            log.exception("Telegram poll gagal")

    def _handle_telegram_command(self, text: str) -> None:
        """Callback listener realtime: eksekusi seketika, antrean berurutan."""
        if not text:
            return
        with self._cmd_lock:
            try:
                self.handle_command(text)
            except Exception:  # noqa: BLE001
                log.exception("Eksekusi perintah Telegram gagal")

    def handle_command(self, text: str) -> str:
        cmd = (text or "").strip().lower()
        if not cmd.startswith("/"):
            return ""
        parts = cmd.split()
        base = parts[0].split("@")[0]
        if base in ("/start", "/help"):
            self._notify(HELP_TEXT, "info")
            return HELP_TEXT
        if base == "/status":
            msg = self.status_text()
            self._notify(msg, "info")
            return msg
        if base == "/positions":
            msg = self.positions_text()
            self._notify(msg, "info")
            return msg
        if base == "/pause":
            self.pause("telegram")
            return "paused"
        if base == "/resume":
            self.resume()
            return "resumed"
        if base == "/scan":
            threading.Thread(target=self.scan_all, args=("manual", True), daemon=True).start()
            self._notify("🔍 Scan manual dijalankan.", "info")
            return "scan"
        if base == "/news":
            msg = self.news_text()
            self._notify(msg, "info")
            return msg
        if base == "/models":
            msg = self.usage_text()
            self._notify(msg, "info")
            return msg
        if base in ("/resetlimit", "/reset"):
            if len(parts) > 1 and parts[1] == "confirm":
                result = self.reset_daily_limits()
                stamp = str(result.get("reset_at") or "")[:19].replace("T", " ")
                msg = "✅ Limit harian direset ke 0 (trades/decisions/LLM)."
                if stamp:
                    msg += f"\nBerlaku sejak: {stamp} UTC"
                self._notify(msg, "info")
                return "reset_limit"
            self._notify(
                "⚠️ Kirim `/resetlimit confirm` untuk mereset limit harian "
                "(trades/decisions/LLM).",
                "warning",
            )
            return "confirm"
        if base == "/closeall":
            if len(parts) > 1 and parts[1] == "confirm":
                def _close() -> None:
                    with session_scope() as session:
                        self.execution.close_all(session, reason="telegram_closeall")
                threading.Thread(target=_close, daemon=True).start()
                return "closing"
            self._notify("⚠️ Kirim `/closeall confirm` untuk menutup semua posisi.", "warning")
            return "confirm"
        if base == "/kill":
            threading.Thread(target=self._trigger_kill, args=("telegram command",), daemon=True).start()
            return "kill"
        if base == "/unkill":
            self.resume()
            return "unkill"
        self._notify("Perintah tidak dikenal. /help untuk daftar.", "info")
        return "unknown"

    # ------------------------------------------------------------------ texts
    def status_text(self) -> str:
        status = self.status()
        acct = status["account"]
        stats = status["stats"]
        health = status["terminal"]
        lines = [
            "🤖 OtoTrade MT5 - Status",
            f"Mode: {status['mode']} | Auto: {'ON' if status['auto_execute'] else 'OFF'} | "
            f"Paused: {'YA' if status['paused'] else 'TIDAK'} | Kill: {'YA' if status['kill_switch'] else 'TIDAK'}",
            f"Terminal: {'connected' if health.get('connected') else 'DISCONNECTED'} | "
            f"AutoTrading: {'ON' if health.get('trade_allowed') else 'OFF'}",
            f"Account: {acct.get('login')} @ {acct.get('server')}",
            f"Balance: ${acct.get('balance', 0):,.2f} | Equity: ${acct.get('equity', 0):,.2f}",
            f"Open PnL: ${stats.get('open_pnl', 0):,.2f} | Today: ${stats.get('closed_pnl_today', 0):,.2f}",
            f"Open positions: {status.get('open_trades', 0)} | Trades today: {stats.get('trades_today', 0)}",
            f"LLM calls today: {status['llm'].get('calls_today')}/{status['llm'].get('max_calls_per_day')}",
        ]
        if (status.get("demo_permissive") or {}).get("active"):
            lines.insert(
                1,
                "⚠️ MODE UJI demo_permissive AKTIF (stage4 opsional, skor min 45) - "
                "BUKAN strategi tervalidasi.",
            )
        if (status.get("demo_force_entry") or {}).get("active"):
            lines.insert(
                1,
                "🚨 ENTRY PAKSA UJI AKTIF (EV gate dilewati di akun demo) - BUKAN sinyal strategi.",
            )
        if status.get("last_error"):
            lines.append(f"Last error: {status['last_error']}")
        return "\n".join(lines)

    def positions_text(self) -> str:
        positions = self.client.positions(magic=self.settings.mt5_magic, strict=False)
        if not positions:
            return "Tidak ada posisi terbuka."
        lines = ["📌 Posisi terbuka:"]
        for p in positions:
            lines.append(
                f"• #{p.ticket} {p.side} {p.symbol} {p.volume} @ {p.price_open:g} "
                f"SL {p.sl:g} TP {p.tp:g} PnL ${p.profit:,.2f}"
            )
        return "\n".join(lines)

    def news_text(self) -> str:
        items = self.news.recent_news(limit=6)
        if not items:
            return "Belum ada berita."
        lines = ["📰 Berita terbaru:"]
        for item in items:
            lines.append(f"• [{item.get('source')}] {item.get('title')}")
        return "\n".join(lines)

    def usage_text(self) -> str:
        with session_scope() as session:
            usage = agent_usage(session)
        lines = ["🧠 Pemakaian model hari ini:"]
        for row in usage:
            lines.append(
                f"• {row['agent']}: {row['calls_today']} calls, "
                f"{row['input_tokens_today'] + row['output_tokens_today']:,} tokens, "
                f"${row['cost_today']:.4f} ({row['last_model']})"
            )
        return "\n".join(lines)

    # ------------------------------------------------------------------ scan
    def scan_all(self, trigger: str = "scan", force: bool = False) -> list[dict]:
        if not self.can_trade:
            return []
        if not self._scan_lock.acquire(blocking=False):
            log.info("Scan skipped: previous scan still running.")
            return []
        try:
            self._scan_running = True
            self._scan_candidates = {}
            results: list[dict] = []
            for symbol in target_symbols():
                if not self.can_trade:
                    break
                try:
                    if not self.client.market_open(symbol):
                        add_event_global("info", "orchestrator", f"{symbol}: market closed, skip scan.")
                        continue
                    if not force and self._qs_profile_on():
                        _focus = self._qs_focus(symbol)
                        if _focus["mode"] != "in":
                            # Luar sesi/rollover: tidak ada analisa mendalam; job
                            # quick scalp (15 dtk) tetap melakukan screening ringan.
                            continue
                    result = self.analyze_symbol(symbol, trigger=trigger, force=force)
                    if result:
                        results.append(result)
                except LLMBudgetExceeded as exc:
                    self.last_error = str(exc)
                    add_event_global("warning", "llm", str(exc))
                    break
                except Exception as exc:  # noqa: BLE001
                    self.last_error = f"{symbol}: {exc}"
                    log.exception("Pipeline %s gagal", symbol)
                    add_event_global("error", "orchestrator", f"Pipeline {symbol} error: {exc}")
            if self.can_trade:
                try:
                    forced_result = self._try_forced_demo_entry()
                    if forced_result:
                        results.append(forced_result)
                except Exception:  # noqa: BLE001
                    log.exception("Jalur entry paksa demo gagal")
            self.last_scan = utcnow()
            return results
        finally:
            self._scan_running = False
            self._scan_candidates = {}
            self._scan_lock.release()

    def _try_forced_demo_entry(self) -> dict | None:
        """Satu posisi paksa demo dari kandidat terbaik scan terakhir.

        Hanya jalan bila EXECUTION_MODE=demo + DEMO_FORCE_ENTRY=1 + akun
        bukan REAL. Melewati EV gate strategi, tetapi tetap menghormati
        lot minimum, SL/TP valid, dan batas risiko 3% equity.
        """
        account = self.client.account_snapshot().model_dump()
        state = self.demo_force_entry_state(account)
        if not state.get("active"):
            return None
        if int(state.get("open_forced") or 0) >= forced.MAX_FORCED_POSITIONS:
            log.info(
                "DEMO FORCE ENTRY: sudah ada %s posisi entry paksa terbuka; tidak membuat yang kedua.",
                state.get("open_forced"),
            )
            return None
        # Defense in depth: posisi FORCED-DEMO yang ada di broker walau DB
        # belum mencatatnya tetap menahan entry kedua.
        try:
            broker_positions = self.client.positions(magic=self.settings.mt5_magic, strict=False)
        except Exception:  # noqa: BLE001
            broker_positions = []
        if any(
            str(getattr(p, "comment", "") or "").upper().startswith(forced.ORDER_COMMENT_PREFIX)
            for p in broker_positions
        ):
            log.info("DEMO FORCE ENTRY: posisi FORCED-DEMO sudah ada di broker; skip.")
            return None
        if not self._scan_candidates:
            return None
        with session_scope() as session:
            open_symbols = {
                str(t.symbol)
                for t in session.scalars(select(Trade).where(Trade.status == "open")).all()
            }
        ranked = sorted(
            self._scan_candidates.items(),
            key=lambda kv: float((kv[1].get("candidate") or {}).get("score") or 0),
            reverse=True,
        )
        equity = float(account.get("equity") or 0)
        for symbol, item in ranked:
            candidate = item.get("candidate") or {}
            ctx = item.get("ctx") or {}
            direction = str(candidate.get("direction") or "").upper()
            if direction not in ("BUY", "SELL") or symbol in open_symbols:
                continue
            if any(str(getattr(p, "symbol", "")).startswith(symbol) for p in broker_positions):
                continue
            spec = self.client.symbol_spec(symbol)
            if spec is None:
                continue
            bid, ask, _source = self.execution.prices(symbol)
            price = ask if direction == "BUY" else bid
            if price <= 0:
                continue
            plan, why = forced.build_forced_plan(
                symbol=symbol,
                candidate=candidate,
                market_ctx=ctx,
                price=price,
                spec=spec,
            )
            if plan is None:
                log.warning("DEMO FORCE ENTRY %s ditolak: %s", symbol, why)
                continue
            volume = float(spec.volume_min or 0.01)
            ok, loss, risk_why = forced.check_forced_risk(
                volume=volume,
                sl_distance=abs(float(plan.entry_price or 0) - float(plan.stop_loss or 0)),
                symbol=symbol,
                spec=spec,
                equity=equity,
            )
            if not ok:
                log.warning("DEMO FORCE ENTRY %s ditolak: %s", symbol, risk_why)
                add_event_global(
                    "warning",
                    "forced_entry",
                    f"ENTRY PAKSA UJI {symbol} ditolak: {risk_why}",
                )
                continue

            log.warning(
                "DEMO FORCE ENTRY %s %s %.2f lot: EV gate DILEWATI karena DEMO_FORCE_ENTRY=1 "
                "(akun demo, trade_mode=%s). Ini BUKAN sinyal strategi dan bukan bukti edge.",
                symbol,
                plan.decision,
                volume,
                account.get("trade_mode"),
            )
            exec_ctx = dict(ctx)
            exec_ctx.update({"symbol": symbol, "price": price})
            with session_scope() as session:
                decision = Decision(
                    symbol=symbol,
                    decision=plan.decision,
                    confidence=float(plan.confidence or 0.0),
                    thesis=plan.thesis,
                    payload={
                        "source": forced.MODE_NAME,
                        "mode": forced.MODE_NAME,
                        "strategy_mode": forced.MODE_NAME,
                        "forced_demo": True,
                        "ev_gate_bypassed": True,
                        "not_a_strategy_signal": True,
                        "candidate": candidate,
                        "plan": plan.model_dump(),
                    },
                    risk_approved=False,
                    risk_reasons=["demo_force_entry: EV gate dilewati (demo only)"],
                    risk_lot=volume,
                )
                session.add(decision)
                session.flush()
                risk = RiskDecision(
                    approved=True,
                    reasons=[],
                    warnings=["demo_force_entry: EV gate dilewati (demo only)"],
                    lot=volume,
                    risk_amount=round(loss, 2),
                    risk_pct=round((loss / equity * 100.0) if equity > 0 else 0.0, 4),
                    grade=str(plan.grade or ""),
                    quality_score=plan.quality_score,
                    checks={"forced_demo_entry": True, "account_is_demo": True},
                    plan=plan,
                )
                report = self.execution.execute_plan(
                    session,
                    plan=plan,
                    risk=risk,
                    market_ctx=exec_ctx,
                    account=account,
                    decision_id=decision.id,
                    terminal=self.client.terminal_info(),
                )
                filled = report.status in ("filled", "pending")
                decision.risk_approved = filled
                decision.risk_lot = float(report.volume or volume)
                add_event(
                    session,
                    "trade" if filled else "warning",
                    "forced_entry",
                    f"ENTRY PAKSA UJI {symbol} {plan.decision} {volume} lot: "
                    f"{report.status} - {report.message}",
                    {
                        "forced_demo": True,
                        "strategy_mode": forced.MODE_NAME,
                        "ev_gate_bypassed": True,
                        "report": report.model_dump(),
                    },
                )
            result = {
                "symbol": symbol,
                "status": report.status,
                "forced": True,
                "strategy_mode": forced.MODE_NAME,
                "decision_id": decision.id,
                "report": report.model_dump(),
            }
            if filled:
                return result
        return None

    def analyze_symbol(
        self, symbol: str, trigger: str = "scan", force: bool = False
    ) -> dict | None:
        if not self.can_trade:
            return None
        lock = self._locks.setdefault(symbol, threading.Lock())
        if not lock.acquire(blocking=False):
            return None
        try:
            return self._analyze_locked(symbol, trigger, force)
        finally:
            lock.release()

    def _analyze_locked(self, symbol: str, trigger: str, force: bool) -> dict | None:
        if not force and not self.client.market_open(symbol):
            return {"symbol": symbol, "status": "market_closed"}
        now = utcnow()
        cooldown = (
            int(self.agents_cfg.pipeline.candidate_cooldown_minutes)
            if trigger in ("scan", "manual")
            else int(self.agents_cfg.pipeline.symbol_cooldown_minutes)
        )
        last = self._symbol_last.get(symbol)
        # Quick scalp: sinyal sudah didedup per bar M1, jadi jeda scan tidak dipakai
        # (jeda 3-5 menit akan melewatkan hampir semua sinyal 1 bar).
        if not force and not trigger.startswith("quick_scalp") and last and (now - last).total_seconds() < cooldown * 60:
            return None

        # Skip symbols that already have an open position: management handles them.
        with session_scope() as session:
            open_trade = session.scalars(
                select(Trade).where(Trade.symbol == symbol, Trade.status == "open")
            ).first()
            if open_trade is not None:
                return {"symbol": symbol, "status": "skipped_open_position"}
        self._symbol_last[symbol] = now
        return self._run_pipeline(symbol, trigger, force)

    def _run_pipeline(self, symbol: str, trigger: str, force: bool) -> dict | None:
        cfg = self.symbols_cfg.symbols.get(symbol)
        if cfg is None:
            return None
        account = self.client.account_snapshot().model_dump()
        if not account.get("connected") and self.settings.execution_mode != "paper":
            return {"symbol": symbol, "status": "mt5_disconnected"}
        # Mode uji demo_permissive: guard akun REAL + ambang efektif.
        dp = self.demo_permissive_state(account)
        dp_active = bool(dp.get("active"))
        pipeline_cfg = self.agents_cfg.pipeline
        min_score = int(
            pipeline_cfg.demo_permissive_min_candidate_score if dp_active else pipeline_cfg.min_candidate_score
        )
        min_brief = float(
            pipeline_cfg.demo_permissive_min_confidence if dp_active else pipeline_cfg.min_brief_confidence
        )
        min_manager_conf = float(
            pipeline_cfg.demo_permissive_min_confidence if dp_active else pipeline_cfg.min_manager_confidence
        )
        try:
            positions = [p.model_dump() for p in self.client.positions(magic=self.settings.mt5_magic, strict=True)]
        except Exception as exc:  # noqa: BLE001
            log.warning("Tidak bisa membaca posisi MT5 di %s: %s", symbol, exc)
            return {"symbol": symbol, "status": "positions_unavailable"}

        if dp_active:
            # Batas keras mode uji: maksimal 3 posisi terbuka bersamaan
            # (config risk.yaml yang lebih ketat tetap menang) dan 1 per simbol.
            with session_scope() as session:
                open_db = session.scalar(
                    select(func.count(Trade.id)).where(Trade.status == "open")
                ) or 0
            open_total = max(len(positions), int(open_db))
            max_open = int(pipeline_cfg.demo_permissive_max_open_positions)
            if open_total >= max_open:
                add_event_global(
                    "warning",
                    "pipeline",
                    f"{symbol}: mode uji demo_permissive menahan entry "
                    f"({open_total}/{max_open} posisi terbuka).",
                )
                return {"symbol": symbol, "status": "demo_permissive_max_positions", "open": open_total}


        with session_scope() as session:
            stats = compute_stats(account, session, positions, reset_at=self.daily_reset_at)
            from .utils import pct_points as _pct_points2

            if stats["daily_loss_pct"] >= _pct_points2(float(self.risk_cfg.max_daily_loss_pct)):
                return {"symbol": symbol, "status": "daily_loss_limit"}
            _dec_start = db_day_start()
            if self.daily_reset_at is not None and self.daily_reset_at > _dec_start:
                _dec_start = self.daily_reset_at
            decisions_today = session.scalar(
                select(func.count(Decision.id)).where(
                    Decision.created_at >= _dec_start,
                    Decision.decision.in_(("BUY", "SELL")),
                )
            ) or 0
            if decisions_today >= int(self.agents_cfg.pipeline.max_decisions_per_day):
                add_event_global("warning", "orchestrator", f"Decision cap tercapai ({decisions_today}/{self.agents_cfg.pipeline.max_decisions_per_day}); scan {symbol} dilewati.")
                return {"symbol": symbol, "status": "decision_cap"}

        ctx = self.market.snapshot_for_llm(symbol)
        if ctx.get("error"):
            return {"symbol": symbol, "status": ctx["error"]}
        from .quick_scalp import profile_active as _qs_profile_active0

        _qs_on = _qs_profile_active0(self.risk_cfg) and not dp_active
        _qs_focus = self._qs_focus(symbol) if _qs_on else None
        if _qs_on:
            # Profil quick scalp: fokus sesi per simbol. Luar sesi hanya lewat
            # jalur screening (trigger quick_scalp_off) dengan sinyal kuat.
            if not force and _qs_focus["mode"] == "rollover":
                return {"symbol": symbol, "status": "rollover"}
            if not force and _qs_focus["mode"] == "off" and trigger != "quick_scalp_off":
                return {"symbol": symbol, "status": "outside_session_screening_only"}
        elif not force and not ctx.get("session_ok"):
            return {"symbol": symbol, "status": "outside_session"}

        features = ctx.get("features") or {}
        score = candidate_score(
            features,
            spread_points=float(ctx.get("spread_points") or 0),
            max_spread_points=float(cfg.max_spread_points),
            session_ok=bool(ctx.get("session_ok")),
            price=float(ctx.get("price") or 0),
            demo_permissive=dp_active,
        )
        # Trade memory: belajar dari trade sebelumnya (bonus/penalti skor + cooldown loss-streak).
        mem_note = ""
        try:
            from .learning import adjust_score as _mem_adjust
            mem = _mem_adjust(symbol, score)
            if mem["notes"]:
                score["score"] = mem["score"]
                score["reasons"] = list(score.get("reasons") or []) + mem["notes"]
                mem_note = "; ".join(mem["notes"])
                log.info("Trade memory %s: %+d -> %d (%s)", symbol, mem["delta"], mem["score"], mem_note)
            if mem.get("cooldown") and not force:
                add_event_global("warning", "learning", mem["cooldown"])
                return {"symbol": symbol, "status": "memory_cooldown", "reason": mem["cooldown"]}
            # Simpan pelajaran ke kandidat agar Hunter/Macro ikut membacanya.
            score["memory_lesson"] = mem.get("lesson") or ""
            score["memory_stats"] = mem.get("stats") or {}
            ctx["trade_memory"] = score["memory_lesson"]
            ctx["trade_memory_stats"] = score["memory_stats"]
        except Exception:
            log.exception("Trade memory gagal diterapkan untuk %s", symbol)
        if dp_active:
            score["demo_permissive"] = True
            score["mode"] = DEMO_PERMISSIVE_MODE
            _marker = "MODE UJI demo_permissive aktif: gate kualitas strategi dilonggarkan, bukan strategi tervalidasi."
            if _marker not in (score.get("reasons") or []):
                score["reasons"] = list(score.get("reasons") or []) + [_marker]
        if str(score.get("direction") or "").upper() in ("BUY", "SELL"):
            # Disimpan untuk jalur entry paksa demo (kandidat terbaik scan ini).
            self._scan_candidates[symbol] = {
                "candidate": dict(score),
                "ctx": ctx,
                "at": utcnow(),
            }
        # Profil quick scalp: sinyal pullback M1 searah trend M5 menggantikan
        # gerbang skor kandidat (lihat backend/app/quick_scalp.py).
        from .quick_scalp import evaluate_signal as _qs_signal
        from .quick_scalp import params_from_config as _qs_params
        from .quick_scalp import profile_active as _qs_profile_active

        qs_active = _qs_profile_active(self.risk_cfg) and not dp_active
        if qs_active:
            _spread_price = float(ctx.get("spread_points") or 0) * float(ctx.get("point") or 0)
            _mode = (_qs_focus or {}).get("mode", "in")
            if force and _mode != "in":
                _mode = "in"
            if _mode == "off":
                _ok_off, _why_off = self._qs_off_session_allowed()
                if not _ok_off:
                    self.last_pipeline[symbol] = ("screening luar sesi: " + _why_off)[:160]
                    return {"symbol": symbol, "status": "off_session_limit", "reason": _why_off}
            qs_sig = _qs_signal(
                features.get("quick_scalp"),
                spread_price=_spread_price,
                params=_qs_params(self.risk_cfg),
                session_mode=_mode,
                max_spread_price=float(cfg.max_spread_points) * float(ctx.get("point") or 0),
            )
            if qs_sig.get("direction") not in ("BUY", "SELL"):
                # Terlihat di /api/status -> pipelines (diagnosa kenapa belum entry).
                self.last_pipeline[symbol] = self._qs_status_text(_qs_focus or {"mode": "in"}, qs_sig.get("reason"))
                return {"symbol": symbol, "status": "no_quick_scalp_signal", "reason": qs_sig.get("reason")}
            if qs_sig.get("off_session"):
                add_event_global(
                    "warning", "pipeline",
                    f"{symbol}: sinyal KUAT di luar sesi pasar -> entry dengan kehati-hatian ekstra "
                    "(risiko 50%, maks 10 menit, batas posisi & kuota harian luar sesi).",
                )
            _qs_seen = self.__dict__.setdefault("_qs_last_signal_bar", {})
            _bar = qs_sig.get("signal_bar_time")
            if _bar and _qs_seen.get(symbol) == _bar and not force:
                return {"symbol": symbol, "status": "quick_scalp_signal_used", "bar": _bar}
            _qs_seen[symbol] = _bar
            score["quick_scalp"] = qs_sig
            score["direction"] = qs_sig["direction"]
            score["reasons"] = list(score.get("reasons") or []) + ["quick scalp: " + str(qs_sig.get("reason"))]
        elif trigger in ("scan", "h1") and not force and score["score"] < min_score:
            return {"symbol": symbol, "status": "no_candidate", "score": score["score"], "direction": score["direction"]}

        news_ctx = self.news.context(
            symbol,
            within_minutes=int(float(self.risk_cfg.get("news_blackout_minutes", 20) or 20)),
        )

        # Macro context: Agent 1 (Macro & Regime) with cache.
        cache_minutes = int(getattr(self.agents_cfg.pipeline, "context_cache_minutes", 30) or 30)
        cached = self._macro_cache.get(symbol)
        now = utcnow()
        brief = None
        brief_row = None
        llm_disabled = getattr(self, "_macro_llm_disabled_until", None)
        if qs_active:
            # Quick scalp butuh cepat: konteks makro deterministik dari trend H1/H4
            # (tanpa menunggu LLM). Brief tetap dicatat untuk dashboard.
            from .schemas import MarketBrief
            from .db import Brief

            _feat = ctx.get("features") or {}
            t4 = ((_feat.get("H4") or {}).get("trend") or {}).get("trend", "unknown")
            t1 = ((_feat.get("H1") or {}).get("trend") or {}).get("trend", "unknown")
            brief = MarketBrief(
                symbol=symbol,
                bias="bullish" if score["direction"] == "BUY" else "bearish",
                confidence=0.5,
                regime="quick_scalp",
                narrative=(
                    f"Quick scalp {score['direction']}: trend M5 searah, pullback M1 terkonfirmasi. "
                    f"Konteks H4={t4}, H1={t1}."
                ),
                key_levels={"supports": ctx.get("supports") or [], "resistances": ctx.get("resistances") or []},
                sources=["quick_scalp"],
            )
            try:
                with session_scope() as _sess:
                    _sess.add(Brief(symbol=symbol, timeframe="M5", bias=brief.bias, confidence=brief.confidence, regime=brief.regime, narrative=brief.narrative, payload=brief.model_dump()))
            except Exception:  # noqa: BLE001
                pass
        elif cached and (now - cached["at"]).total_seconds() < cache_minutes * 60:
            brief = cached["brief"]
        elif llm_disabled and now < llm_disabled:
            # LLM recently failed; use deterministic fallback without waiting.
            from .schemas import MarketBrief
            t4 = ((ctx.get("trend_h4") or {}) if isinstance(ctx.get("trend_h4"), dict) else {}).get("trend", "unknown")
            t1 = ((ctx.get("trend_h1") or {}) if isinstance(ctx.get("trend_h1"), dict) else {}).get("trend", "unknown")
            bias = "bullish" if (t4 == "bullish" or t1 == "bullish") and "bearish" not in (t4, t1) else ("bearish" if "bearish" in (t4, t1) and "bullish" not in (t4, t1) else ("bullish" if score.get("direction") == "BUY" else "bearish" if score.get("direction") == "SELL" else "neutral"))
            brief = MarketBrief(symbol=symbol, bias=bias, confidence=0.3, regime="scalp", narrative="Macro deterministik (LLM cooldown).", key_levels={"supports": ctx.get("supports") or [], "resistances": ctx.get("resistances") or []}, sources=["deterministic"])
            # persist
            try:
                with session_scope() as _sess:
                    from .db import Brief
                    _sess.add(Brief(symbol=symbol, timeframe="H4", bias=brief.bias, confidence=brief.confidence, regime=brief.regime, narrative=brief.narrative, payload=brief.model_dump()))
            except Exception:  # noqa: BLE001
                pass
        else:
            try:
                macro_ctx = {
                    "symbol": symbol,
                    "price": ctx.get("price"),
                    "spread_points": ctx.get("spread_points"),
                    "session": ctx.get("session"),
                    "session_ok": ctx.get("session_ok"),
                    "atr_m5": ctx.get("atr_m5"),
                    "atr_h1": ctx.get("atr_h1"),
                    "supports": ctx.get("supports"),
                    "resistances": ctx.get("resistances"),
                    "trend_h1": (ctx.get("features") or {}).get("H1", {}).get("trend"),
                    "trend_h4": (ctx.get("features") or {}).get("H4", {}).get("trend"),
                    "trade_memory": score.get("memory_lesson", ""),
                    "trade_memory_stats": score.get("memory_stats", {}),
                }
                with session_scope() as _sess:
                    brief, brief_row = self.macro.run(
                        _sess,
                        symbol=symbol,
                        market_ctx=macro_ctx,
                        news_ctx=news_ctx,
                        trigger=trigger,
                    )
                self._macro_cache[symbol] = {"brief": brief, "at": now}
            except Exception as exc:  # noqa: BLE001
                log.exception("Macro agent gagal untuk %s", symbol)
                self._macro_llm_disabled_until = utcnow() + timedelta(minutes=10)
                from .schemas import MarketBrief
                from .db import Brief
                t4 = ((ctx.get("trend_h4") or {}) if isinstance(ctx.get("trend_h4"), dict) else {}).get("trend", "unknown")
                t1 = ((ctx.get("trend_h1") or {}) if isinstance(ctx.get("trend_h1"), dict) else {}).get("trend", "unknown")
                if "bullish" in (t4, t1) and "bearish" not in (t4, t1):
                    bias = "bullish"
                elif "bearish" in (t4, t1) and "bullish" not in (t4, t1):
                    bias = "bearish"
                else:
                    bias = "bullish" if score.get("direction") == "BUY" else ("bearish" if score.get("direction") == "SELL" else "neutral")
                atr = float(ctx.get("atr_h1") or ctx.get("atr_m5") or 0)
                conf = 0.45 if (t4 in ("bullish","bearish") and t4 == t1) else 0.25
                regime = "trend" if (t4 == t1 and t4 in ("bullish","bearish")) else "range"
                brief = MarketBrief(
                    symbol=symbol,
                    bias=bias,
                    confidence=conf,
                    regime=regime,
                    narrative=f"Macro deterministik (LLM unavailable). H4={t4}, H1={t1}, ATR={atr:.5g}.",
                    key_levels={"supports": ctx.get("supports") or [], "resistances": ctx.get("resistances") or []},
                    sources=["deterministic-fallback"],
                )
                try:
                    with session_scope() as _sess:
                        row = Brief(symbol=symbol, timeframe="H4", bias=brief.bias, confidence=brief.confidence, regime=brief.regime, narrative=brief.narrative, payload=brief.model_dump())
                        _sess.add(row)
                except Exception:  # noqa: BLE001
                    pass
                # do not cache failure; retry next scan
        if brief is None:
            from .schemas import MarketBrief
            brief = MarketBrief(
                symbol=symbol,
                bias="bullish" if score.get("direction") == "BUY" else ("bearish" if score.get("direction") == "SELL" else "neutral"),
                confidence=0.25,
                regime="scalp",
                narrative="Konteks deterministik berbasis kandidat.",
                key_levels={"supports": ctx.get("supports") or [], "resistances": ctx.get("resistances") or []},
                sources=["deterministic"],
            )

        if brief.bias in ("bullish", "bearish") and brief.confidence >= 0.15:
            self._notify_auto(
                "Agent 1 Macro - " + symbol + "\n"
                "Bias: " + brief.bias.upper() + " (conf " + format(brief.confidence, ".2f") + ")\n"
                "Regime: " + brief.regime + "\n"
                "S: " + (", ".join(f"{x:.5g}" for x in (brief.key_levels.get("supports") or [])[:3]) or "-") + "\n"
                "R: " + (", ".join(f"{x:.5g}" for x in (brief.key_levels.get("resistances") or [])[:3]) or "-") + "\n"
                + (brief.narrative or "")[:280],
                "info",
            )
        if brief.bias == "neutral" and brief.confidence < min_brief and score["score"] < min_score:
            return {"symbol": symbol, "status": "low_brief_confidence", "brief": brief.model_dump(), "score": score}

        daily_pnl = float(stats.get("closed_pnl_today", 0) or 0)
        risk_limits = dict(self.risk_cfg.risk)
        risk_limits.update({
            "symbol_max_spread_points": cfg.max_spread_points,
            "symbol_min_rr": cfg.min_rr,
            "risk_pct_by_grade": self.risk_cfg.risk_pct_by_grade,
            "max_risk_pct_hard": self.risk_cfg.max_risk_pct_hard,
            "max_daily_profit_pct": self.risk_cfg.max_daily_profit_pct,
            "daily_closed_pnl_usd": daily_pnl,
            "min_ev_r": self.risk_cfg.min_ev_r,
        })

        with session_scope() as session:
            plan, decision_row = self.hunter.run(
                session,
                symbol=symbol,
                brief_payload=brief.model_dump(),
                brief_id=None,
                market_ctx=ctx,
                account=account,
                positions=positions,
                risk_limits=risk_limits,
                news_ctx=news_ctx,
                candidate=score,
                demo_permissive=dp_active,
            )
            session.flush()
            if dp_active:
                self._tag_demo_permissive(plan, decision_row)
            self.last_pipeline[symbol] = "hunter " + plan.decision + " " + format(plan.confidence, ".2f")
            self._notify_auto(
                "Agent 2 Hunter - " + symbol + "\n"
                "Keputusan: " + plan.decision + " (conf " + format(plan.confidence, ".2f") + ")\n"
                "Thesis: " + (plan.thesis[:260] or "-") + "\n"
                "Entry: " + plan.entry_type + " " + str(plan.entry_price) + " | SL " + str(plan.stop_loss) + " | "
                "TP " + str([tp.price for tp in plan.take_profits]) + "\n"
                "RR: " + str(plan.rr) + " | Validity: " + str(plan.validity_minutes) + " min",
                "info",
            )
            if plan.decision not in ("BUY", "SELL"):
                add_event(session, "info", "pipeline", symbol + ": " + plan.decision + " (" + format(plan.confidence, ".2f") + ") - " + plan.thesis[:160])
                return {"symbol": symbol, "status": "no_trade", "plan": plan.model_dump(), "decision_id": decision_row.id}

            # Agent 3 manager validation (hybrid: LLM only for marginal/low-confidence cases)
            marginal_window = int(getattr(self.agents_cfg.pipeline, "manager_marginal_window", 20) or 20)
            need_manager = (score["score"] < min_score + marginal_window) or (plan.confidence < min_manager_conf + 0.15)
            if qs_active:
                # Quick scalp: validasi cukup oleh risk engine deterministik (tanpa jeda LLM).
                need_manager = False
            # cache check
            cache = self._manager_cache.get(symbol)
            if need_manager and cache and (utcnow() - cache["at"]).total_seconds() < 600:
                plan2 = cache["plan"]
                decision_row2 = decision_row
                need_manager = False
            if need_manager:
                plan2, decision_row2 = self.manager.run(
                    session,
                    symbol=symbol,
                    brief_payload=plan.model_dump(),
                    brief_id=decision_row.id,
                    market_ctx=ctx,
                    account=account,
                    positions=positions,
                    risk_limits=risk_limits,
                    news_ctx=news_ctx,
                )
                session.flush()
                if dp_active:
                    self._tag_demo_permissive(plan2, decision_row2)
                if plan2.decision in ("BUY", "SELL"):
                    self._manager_cache[symbol] = {"plan": plan2, "at": utcnow()}
            else:
                plan2 = plan
                decision_row2 = decision_row
            if plan2.decision in ("BUY", "SELL"):
                plan = plan2
                decision_row = decision_row2
            if dp_active:
                self._tag_demo_permissive(plan, decision_row)
            elif plan.strategy_mode != "quick_scalp":
                plan.strategy_mode = ""
            self.last_pipeline[symbol] = "manager " + plan.decision + " " + format(plan.confidence, ".2f")
            self._notify_auto(
                "Agent 3 Manager - " + symbol + "\n"
                "Keputusan: " + plan.decision + " (conf " + format(plan.confidence, ".2f") + ")\n"
                "Thesis: " + (plan.thesis[:260] or "-") + "\n"
                "Entry: " + plan.entry_type + " " + str(plan.entry_price) + " | SL " + str(plan.stop_loss) + " | "
                "TP " + str([tp.price for tp in plan.take_profits]) + "\n"
                "RR: " + str(plan.rr) + " | Validity: " + str(plan.validity_minutes) + " min",
                "info",
            )
            if plan.decision not in ("BUY", "SELL"):
                add_event(session, "info", "pipeline", symbol + ": " + plan.decision + " (" + format(plan.confidence, ".2f") + ") - " + plan.thesis[:160])
                return {"symbol": symbol, "status": "no_trade", "plan": plan.model_dump(), "decision_id": decision_row.id}
            if plan.confidence < min_manager_conf and plan.confidence > 0:
                add_event(session, "info", "pipeline", symbol + ": confidence " + format(plan.confidence, ".2f") + " < manager minimum.")
                return {"symbol": symbol, "status": "low_manager_confidence"}

            # Konteks tahap 1/5/6 untuk RiskEngine: paused/kill switch,
            # skor kualitas + grade kandidat, dan memory untuk EV gate.
            from .scalping import grade_from_score as _grade_from_score

            _score_val = float(score.get("score") or 0)
            _grade_val = str(score.get("grade") or _grade_from_score(_score_val)).upper()
            if not getattr(plan, "grade", None):
                plan.grade = _grade_val
            if getattr(plan, "quality_score", None) is None:
                plan.quality_score = _score_val
            _mem_stats = score.get("memory_stats") or {}
            ctx["paused"] = self.paused
            ctx["kill_switch"] = self.kill_switch
            ctx["quality_score"] = _score_val
            ctx["candidate_score"] = _score_val
            ctx["candidate"] = {"score": _score_val, "grade": _grade_val, "components": score.get("components") or {}}
            ctx["memory"] = {
                "samples": int(_mem_stats.get("n") or 0),
                "win_rate": _mem_stats.get("win_rate"),
                "avg_r": _mem_stats.get("avg_r"),
            }

            risk = self.risk.evaluate(
                plan=plan,
                market_ctx=ctx,
                account=account,
                open_positions=positions,
                stats=stats,
                news_ctx=news_ctx,
                terminal=self.client.terminal_info(),
                min_confidence=min_manager_conf,
            )
            decision_row.risk_approved = risk.approved
            decision_row.risk_reasons = risk.reasons
            decision_row.risk_lot = risk.lot
            session.flush()

            if not risk.approved:
                self.last_pipeline[symbol] = "risk rejected: " + ", ".join(risk.reasons)[:120]
                add_event(session, "warning", "risk", symbol + " " + plan.decision + " ditolak risiko: " + "; ".join(risk.reasons), {"checks": risk.checks})
                self._notify_auto("⚠️ Sinyal " + plan.decision + " " + symbol + " ditolak risk engine\n• " + "\n• ".join(risk.reasons[:4]), "warning")
                return {"symbol": symbol, "status": "risk_rejected", "risk": risk.model_dump(), "decision_id": decision_row.id}

            verdict = self.executor.review_pretrade(
                session,
                symbol=symbol,
                plan=plan.model_dump(),
                checks=risk.checks,
                market_ctx=ctx,
                account=account,
                terminal=self.client.terminal_info(),
            )
            if verdict.get("action") != "proceed":
                add_event(session, "warning", "executor", symbol + ": executor " + str(verdict.get("action")) + " - " + str(verdict.get("reason")))
                self._notify_auto("⏳ Executor " + str(verdict.get("action")) + " untuk " + symbol + ": " + str(verdict.get("reason")), "warning")
                return {"symbol": symbol, "status": "executor_" + str(verdict.get("action")), "verdict": verdict, "decision_id": decision_row.id}

            report = self.execution.execute_plan(
                session,
                plan=plan,
                risk=risk,
                market_ctx=ctx,
                account=account,
                decision_id=decision_row.id,
                terminal=self.client.terminal_info(),
            )
            self.last_pipeline[symbol] = "execution " + report.status
            add_event(session, "trade" if report.status in ("filled", "pending") else "warning", "pipeline", symbol + ": " + report.status + " - " + report.message, report.model_dump())
            return {"symbol": symbol, "status": report.status, "report": report.model_dump(), "risk": risk.model_dump(), "plan": plan.model_dump(), "decision_id": decision_row.id}
        # end session

    # ------------------------------------------------------------------ views
    def status(self) -> dict:
        acct = self.client.account_snapshot().model_dump()
        from .scalping import detect_account_kind as _detect_kind

        _account_kind = _detect_kind(acct.get("currency"))
        terminal = self.client.terminal_info()
        try:
            positions = self.client.positions(magic=self.settings.mt5_magic, strict=True)
        except Exception:  # noqa: BLE001
            positions = []
        with session_scope() as session:
            stats = compute_stats(acct, session, positions, reset_at=self.daily_reset_at)
            open_trades = session.scalar(
                select(func.count(Trade.id)).where(Trade.status == "open")
            ) or 0
            events = session.scalars(
                select(Event).order_by(Event.created_at.desc()).limit(1)
            ).first()
        return {
            "mode": self.settings.execution_mode,
            "execution_mode": self.settings.execution_mode,
            "allow_live": bool(self.settings.allow_live),
            "start_paused": bool(self.settings.start_paused),
            "account_trade_mode": acct.get("trade_mode"),
            "account_server": acct.get("server"),
            "account_currency": acct.get("currency"),
            "account_kind": _account_kind,
            "real_account_guard_active": bool(
                int(acct.get("trade_mode", 0) or 0) == 2
                and not self.settings.allow_live
                and self.settings.execution_mode != "paper"
            ),
            "auto_execute": self.settings.auto_execute,
            "paused": self.paused,
            "kill_switch": self.kill_switch,
            "hold_all": self.hold_all,
            "can_trade": self.can_trade,
            "demo_permissive": self.demo_permissive_state(acct),
            "demo_force_entry": self.demo_force_entry_state(acct),
            "terminal": {
                "connected": bool(terminal.get("connected")),
                "trade_allowed": bool(terminal.get("trade_allowed")),
                "build": terminal.get("build"),
                "server_offset_seconds": self.client.server_offset_seconds(),
                "server_time": self.client.server_now().isoformat(),
            },
            "account": acct,
            "stats": stats,
            "open_trades": int(open_trades),
            "llm": self.llm.budget_status(),
            "last_scan": utc_iso(self.last_scan) if self.last_scan else None,
            "last_monitor": utc_iso(self.last_monitor) if self.last_monitor else None,
            "last_error": self.last_error,
            "last_event": json_safe(events.created_at.isoformat()) if events else None,
            "pipelines": self.last_pipeline,
            "scheduler_running": bool(self.scheduler.running),
            "news": self.news.status(),
            "telegram": {"enabled": self.telegram.enabled},
        }

    def positions(self) -> list[dict]:
        items = [p.model_dump() for p in self.client.positions(magic=self.settings.mt5_magic)]
        # Tempelkan penanda mode uji dari record Trade (posisi MT5 sendiri
        # tidak menyimpan metadata strategi).
        try:
            with session_scope() as session:
                tags = {
                    int(t.ticket): str(t.strategy_mode or "")
                    for t in session.scalars(select(Trade).where(Trade.status == "open")).all()
                    if t.ticket
                }
        except Exception:  # noqa: BLE001
            tags = {}
        for item in items:
            item["strategy_mode"] = tags.get(int(item.get("ticket") or 0), "")
        return items

    def trades(self, limit: int = 100) -> list[dict]:
        with session_scope() as session:
            rows = session.scalars(
                select(Trade).order_by(Trade.opened_at.desc()).limit(limit)
            ).all()
            return [_trade_dict(t) for t in rows]

    def decisions(self, limit: int = 50) -> list[dict]:
        with session_scope() as session:
            rows = session.scalars(
                select(Decision).order_by(Decision.created_at.desc()).limit(limit)
            ).all()
            return [
                {
                    "id": d.id,
                    "symbol": d.symbol,
                    "decision": d.decision,
                    "confidence": d.confidence,
                    "thesis": d.thesis,
                    "risk_approved": d.risk_approved,
                    "risk_reasons": d.risk_reasons,
                    "risk_lot": d.risk_lot,
                    "payload": d.payload,
                    "created_at": utc_iso(d.created_at),
                }
                for d in rows
            ]

    def briefs(self, limit: int = 30) -> list[dict]:
        with session_scope() as session:
            rows = session.scalars(
                select(Brief).order_by(Brief.created_at.desc()).limit(limit)
            ).all()
            return [
                {
                    "id": b.id,
                    "symbol": b.symbol,
                    "bias": b.bias,
                    "confidence": b.confidence,
                    "regime": b.regime,
                    "narrative": b.narrative,
                    "payload": b.payload,
                    "created_at": utc_iso(b.created_at),
                }
                for b in rows
            ]

    def events(self, limit: int = 100, level: str | None = None) -> list[dict]:
        with session_scope() as session:
            stmt = select(Event).order_by(Event.created_at.desc()).limit(limit)
            if level:
                stmt = select(Event).where(Event.level == level).order_by(Event.created_at.desc()).limit(limit)
            rows = session.scalars(stmt).all()
            return [
                {
                    "id": e.id,
                    "level": e.level,
                    "source": e.source,
                    "message": e.message,
                    "data": e.data,
                    "created_at": utc_iso(e.created_at),
                }
                for e in rows
            ]

    def orders(self, limit: int = 50) -> list[dict]:
        with session_scope() as session:
            rows = session.scalars(
                select(Order).order_by(Order.created_at.desc()).limit(limit)
            ).all()
            return [
                {
                    "id": o.id,
                    "ticket": o.ticket,
                    "symbol": o.symbol,
                    "side": o.side,
                    "order_type": o.order_type,
                    "volume": o.volume,
                    "price": o.price,
                    "sl": o.sl,
                    "tp": o.tp,
                    "status": o.status,
                    "retcode": o.retcode,
                    "message": o.message,
                    "mode": o.mode,
                    "strategy_mode": str(getattr(o, "strategy_mode", "") or ""),
                    "created_at": utc_iso(o.created_at),
                }
                for o in rows
            ]

    def equity_curve(self, limit: int = 288) -> list[dict]:
        with session_scope() as session:
            rows = session.scalars(
                select(EquitySnapshot).order_by(EquitySnapshot.created_at.desc()).limit(limit)
            ).all()
            return [
                {
                    "equity": r.equity,
                    "balance": r.balance,
                    "created_at": utc_iso(r.created_at),
                }
                for r in reversed(rows)
            ]

    def symbol_detail(self, symbol: str) -> dict:
        ctx = self.market.snapshot_for_llm(symbol)
        details = {
            "symbol": symbol,
            "snapshot": ctx,
        }
        path, image = self.market.render_chart(symbol, "M15", bars=120)
        if path is not None:
            details["chart"] = f"/api/chart/{path.name}"
        return details

    def news_payload(self) -> dict:
        return {
            "items": self.news.recent_news(limit=25),
            "calendar": self.news.upcoming_events(hours=48, impacts=["high", "medium"]),
            "status": self.news.status(),
        }

    def usage(self) -> list[dict]:
        with session_scope() as session:
            return agent_usage(session)

    def health(self) -> dict:
        return {
            "mt5": self.client.health(),
            "telegram": self.telegram.health() if self.telegram.enabled else {"enabled": False},
            "scheduler": bool(self.scheduler.running),
            "llm": self.llm.budget_status(),
            "mode": self.settings.execution_mode,
        }

    def test_telegram(self) -> bool:
        return self.telegram.test_message()

    def manual_scan(self, symbol: str | None = None) -> list[dict]:
        if symbol:
            result = self.analyze_symbol(symbol, trigger="manual", force=True)
            return [result] if result else []
        return self.scan_all("manual", force=True)


# ---------------------------------------------------------------------- helpers
def db_day_start() -> datetime:
    now = db_now()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def get_setting_global(key: str, default=None):
    try:
        with session_scope() as session:
            return get_setting(session, key, default)
    except Exception:  # noqa: BLE001
        return default


def add_event_global(level: str, source: str, message: str, data: dict | None = None) -> None:
    try:
        with session_scope() as session:
            add_event(session, level, source, message, data)
    except Exception:  # noqa: BLE001
        log.exception("Gagal menyimpan event")


def agent_usage(session) -> list[dict]:
    start = db_day_start()
    rows = session.scalars(select(AgentRun).where(AgentRun.created_at >= start)).all()
    grouped: dict[str, dict] = {}
    for run in rows:
        item = grouped.setdefault(
            run.agent,
            {
                "agent": run.agent,
                "calls_today": 0,
                "input_tokens_today": 0,
                "output_tokens_today": 0,
                "cost_today": 0.0,
                "last_model": "",
                "last_run": "",
            },
        )
        item["calls_today"] += 1
        item["input_tokens_today"] += int(run.input_tokens or 0)
        item["output_tokens_today"] += int(run.output_tokens or 0)
        item["cost_today"] += float(run.cost or 0)
        if not item["last_run"] or (run.created_at and run.created_at.isoformat() > item["last_run"]):
            item["last_run"] = run.created_at.isoformat() if run.created_at else ""
            item["last_model"] = run.model
    for agent_key in ("research", "manager", "executor"):
        grouped.setdefault(
            agent_key,
            {
                "agent": agent_key,
                "calls_today": 0,
                "input_tokens_today": 0,
                "output_tokens_today": 0,
                "cost_today": 0.0,
                "last_model": "",
                "last_run": "",
            },
        )
    return [grouped[k] for k in ("research", "manager", "executor") if k in grouped]


def _trade_dict(t: Trade) -> dict:
    return {
        "id": t.id,
        "ticket": t.ticket,
        "symbol": t.symbol,
        "side": t.side,
        "volume": t.volume,
        "remaining_volume": t.remaining_volume,
        "entry_price": t.entry_price,
        "exit_price": t.exit_price,
        "sl": t.sl,
        "tp": t.tp,
        "profit": t.profit,
        "commission": t.commission,
        "swap": t.swap,
        "risk_amount": t.risk_amount,
        "r_multiple": t.r_multiple,
        "close_reason": t.close_reason,
        "status": t.status,
        "mode": t.mode,
        "strategy_mode": str(getattr(t, "strategy_mode", "") or ""),
        "plan": t.plan,
        "notes": t.notes,
        "partial_done": t.partial_done,
        "breakeven_done": t.breakeven_done,
    "held": bool(getattr(t, "held", False)),
        "opened_at": utc_iso(t.opened_at),
        "closed_at": utc_iso(t.closed_at) if t.closed_at else None,
    }
