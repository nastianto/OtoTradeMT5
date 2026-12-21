from __future__ import annotations

import logging
from datetime import datetime, time as dtime
from typing import Any

from .config import RiskConfig, Settings, SymbolsConfig
from .mt5_client import MT5Client
from .scalping import (
    detect_account_kind,
    estimate_ev_r,
    grade_from_score,
    passes_ev_gate,
    pip_value_per_lot_from_tick,
    size_position_from_tick,
    weighted_avg_win_r,
)
from .schemas import RiskDecision, TradePlan
from .utils import pct_points, pip_size, parse_iso, price_to_pips, round_step, utcnow

log = logging.getLogger("ototrade.risk")


class RiskEngine:
    def __init__(
        self,
        mt5: MT5Client,
        settings: Settings,
        risk_cfg: RiskConfig,
        symbols_cfg: SymbolsConfig,
    ) -> None:
        self.mt5 = mt5
        self.settings = settings
        self.cfg = risk_cfg
        self.symbols_cfg = symbols_cfg

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _pos_get(pos: Any, key: str, default=None):
        if isinstance(pos, dict):
            return pos.get(key, default)
        return getattr(pos, key, default)

    def _cluster(self, symbol: str) -> str:
        cfg = self.symbols_cfg.symbols.get(symbol)
        return cfg.cluster if cfg else "USD"

    def _cluster_counts(self, positions: list[Any]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for pos in positions:
            symbol = str(self._pos_get(pos, "symbol", "") or "")
            base = symbol
            for key, cfg in self.symbols_cfg.symbols.items():
                if symbol == key or symbol.startswith(key) or key in symbol:
                    base = key
                    break
            cluster = self._cluster(base)
            counts[cluster] = counts.get(cluster, 0) + 1
        return counts

    def _symbol_position_count(self, symbol: str, positions: list[Any]) -> int:
        count = 0
        for pos in positions:
            pos_symbol = str(self._pos_get(pos, "symbol", "") or "")
            if pos_symbol == symbol or pos_symbol.startswith(symbol):
                count += 1
        return count

    # ------------------------------------------------------------------ evaluate
    def evaluate(
        self,
        *,
        plan: TradePlan,
        market_ctx: dict,
        account: dict,
        open_positions: list[Any],
        stats: dict,
        news_ctx: dict,
        terminal: dict,
        min_confidence: float = 0.55,
    ) -> RiskDecision:
        checks: dict[str, bool] = {}
        reasons: list[str] = []
        warnings: list[str] = []

        def mark(name: str, ok: bool, reason: str | None = None, warn: bool = False, hard: bool = True) -> None:
            checks[name] = (ok if hard else True)
            if not ok and reason:
                if warn or not hard:
                    warnings.append(reason)
                else:
                    reasons.append(reason)

        symbol = plan.symbol
        cfg = self.symbols_cfg.symbols.get(symbol)
        resolved = market_ctx.get("resolved") or symbol
        price = float(market_ctx.get("price") or 0.0)
        spread = float(market_ctx.get("spread_points") or 0.0)
        mode = self.settings.execution_mode
        now = utcnow()

        # Mode / account safety ------------------------------------------------
        # Guard akun real: berlaku untuk mode yang bisa mengirim order
        # nyata (demo/live) walau AUTO_EXECUTE=true.
        # account.trade_mode == 2 adalah akun REAL MT5.
        # Mode paper dikecualikan secara eksplisit: ExecutionEngine paper
        # tidak pernah memanggil order_send (hanya catatan simulasi DB),
        # sehingga forward-test paper tetap bisa jalan saat terminal
        # login ke akun real. Demo/live tetap terblokir penuh.
        trade_mode = int(account.get("trade_mode", 0) or 0)
        real_blocked = trade_mode == 2 and not self.settings.allow_live
        if mode == "paper":
            mark("real_account_guard", True)
            mark("mode_allowed", True)
            if real_blocked:
                warnings.append(
                    "Akun REAL terdeteksi (trade_mode=2) tetapi mode paper: "
                    "hanya simulasi lokal, tidak ada order_send ke akun real."
                )
        elif real_blocked:
            msg = (
                "Akun REAL terdeteksi (trade_mode=2) dan ALLOW_LIVE=false: "
                "eksekusi DITOLAK. Guard ini berlaku walau AUTO_EXECUTE=true."
            )
            log.warning("REAL ACCOUNT GUARD: %s account=%s/%s mode=%s", msg, account.get("login"), account.get("server"), mode)
            mark("real_account_guard", False, msg)
            mark("mode_allowed", False, msg)
        elif mode == "live" and not self.settings.allow_live:
            mark("real_account_guard", True)
            mark("mode_allowed", False, "Mode live belum diizinkan (ALLOW_LIVE=false).")
        else:
            mark("real_account_guard", True)
            mark("mode_allowed", True)

        mark("symbol", cfg is not None, f"Simbol {symbol} tidak dikonfigurasi.")
        if cfg is None:
            return RiskDecision(approved=False, reasons=reasons, checks=checks, plan=plan)

        if plan.decision not in ("BUY", "SELL"):
            mark("decision", False, f"Keputusan {plan.decision} bukan entry.")
        else:
            mark("decision", True)

        mark(
            "confidence",
            plan.confidence >= min_confidence,
            f"Confidence {plan.confidence:.2f} < {min_confidence:.2f}.",
            hard=False,
        )

        # Market context --------------------------------------------------------
        mark("price", price > 0, "Harga tidak valid / tidak tersedia.")
        # Tahap 1: gerbang lingkungan (paused/kill switch dari orchestrator)
        if market_ctx.get("paused"):
            mark("not_paused", False, "paused: engine sedang paused (tahap 1).")
        elif "paused" in market_ctx:
            mark("not_paused", True)
        if market_ctx.get("kill_switch"):
            mark("not_kill_switch", False, "kill_switch aktif (tahap 1).")
        elif "kill_switch" in market_ctx:
            mark("not_kill_switch", True)
        _grade_hint = str(getattr(plan, "grade", "") or "").upper()
        if not _grade_hint and getattr(plan, "quality_score", None) is not None:
            _grade_hint = grade_from_score(float(plan.quality_score or 0))
        _session_name = str(market_ctx.get("session") or "").lower()
        _qs_mode = None
        if str(getattr(plan, "strategy_mode", "") or "") == "quick_scalp":
            # Quick scalp: sesi dinilai per simbol (quick_scalp.session_focus).
            # Sesi buka = lolos; luar sesi hanya untuk plan "sinyal kuat"
            # (pattern *_offsession, sudah melewati syarat ketat); rollover = tolak.
            try:
                from .quick_scalp import params_from_config, session_focus, session_windows_from_config
                from .utils import utcnow as _utcnow

                _cfg_s = self.symbols_cfg.symbols.get(plan.symbol)
                _qs_mode = session_focus(
                    list(getattr(_cfg_s, "sessions", None) or []) or None,
                    _utcnow(),
                    windows=session_windows_from_config(self.cfg),
                    params=params_from_config(self.cfg),
                )["mode"]
            except Exception:  # noqa: BLE001
                _qs_mode = None
        if _qs_mode is not None:
            _off_plan = str(getattr(plan, "pattern", "") or "").endswith("_offsession")
            if _qs_mode == "in":
                mark("session", True)
            elif _qs_mode == "off" and _off_plan:
                mark("session", True)
                warnings.append("Entry quick scalp DI LUAR SESI pasar simbol: kehati-hatian ekstra.")
            elif _qs_mode == "rollover":
                mark("session", False, "Jam rollover broker: tidak ada entry quick scalp.")
            else:
                mark("session", False, "Di luar sesi pasar simbol: hanya screening (butuh sinyal kuat).")
        elif not market_ctx.get("session_ok", False):
            mark("session", False, f"Di luar sesi yang diizinkan ({market_ctx.get('session')}).")
        elif _session_name == "asian" and _grade_hint != "A":
            mark("session", False, "Sesi asian hanya untuk grade A (tahap 1).")
        else:
            mark("session", True)
        # ATR regime M5 (tahap 1): ratio terhadap SMA20 ATR M5
        if "atr_regime_ratio" in market_ctx or "atr_ratio" in market_ctx:
            _atr_ratio = market_ctx.get("atr_regime_ratio", market_ctx.get("atr_ratio"))
            if _atr_ratio is None:
                mark("atr_regime", False, "atr_regime_unknown: rasio ATR M5 tidak tersedia (tahap 1).")
            else:
                _lo = float(self.cfg.get("min_atr_regime", 0.8))
                _hi = float(self.cfg.get("max_atr_regime", 1.6))
                mark(
                    "atr_regime",
                    _lo <= float(_atr_ratio) <= _hi,
                    f"ATR regime ratio {float(_atr_ratio):.2f} di luar [{_lo}, {_hi}] (tahap 1).",
                )
        else:
            warnings.append("atr_regime ratio tidak tersedia di market_ctx (hanya warning untuk konteks non-live).")
        # Tick age (tahap 1): < 60 detik bila tick tersedia
        _tick_age = market_ctx.get("tick_age_seconds")
        if _tick_age is not None:
            mark(
                "tick_age",
                float(_tick_age) < 60,
                f"tick_age {float(_tick_age):.0f} detik >= 60 detik (tahap 1).",
            )

        if mode != "paper":
            mark(
                "terminal_connected",
                bool(terminal.get("connected")),
                "Terminal MT5 tidak terhubung.",
            )
            mark(
                "terminal_trade_allowed",
                bool(terminal.get("trade_allowed")),
                "AutoTrading MT5 OFF. Aktifkan tombol Algo Trading di terminal.",
            )

            tick = market_ctx.get("tick") or {}
            tick_epoch = int(tick.get("time", 0) or 0)
            server_epoch = now.timestamp() + int(market_ctx.get("server_offset_seconds", 0) or 0)
            if tick_epoch and abs(server_epoch - tick_epoch) > 900:
                warnings.append("Tick terakhir > 15 menit; pasar mungkin tutup atau data stale.")

        max_spread = float(cfg.max_spread_points) * float(self.cfg.get("max_spread_multiplier", 1.2))
        mark(
            "spread",
            spread <= max_spread,
            f"Spread {spread:.1f} poin > batas {max_spread:.1f} poin.",
        )

        if news_ctx.get("blackout", {}).get("active"):
            blackout = news_ctx["blackout"]
            mark("news", False, f"News blackout: {blackout.get('reason')} ({blackout.get('minutes')} menit).")
        else:
            mark("news", True)

        # Frequency / exposure --------------------------------------------------
        mark(
            "trades_today",
            int(stats.get("trades_today", 0)) < self.cfg.max_trades_per_day,
            f"Batas {self.cfg.max_trades_per_day} trade/hari tercapai.",
        )
        mark(
            "losses_today",
            int(stats.get("losses_today", 0)) < int(self.cfg.get("max_losses_per_day", 2)),
            f"Batas {self.cfg.get('max_losses_per_day', 2)} loss/hari tercapai (PnL hari ini ${float(stats.get('closed_pnl_today', 0) or 0):.2f}).",
        )
        mark(
            "open_positions",
            len(open_positions) < self.cfg.max_open_positions,
            f"Batas {self.cfg.max_open_positions} posisi terbuka tercapai.",
        )
        mark(
            "per_symbol",
            self._symbol_position_count(symbol, open_positions) < self.cfg.max_positions_per_symbol,
            f"Sudah ada posisi terbuka di {symbol}.",
        )
        cluster = self._cluster(symbol)
        cluster_counts = self._cluster_counts(open_positions)
        mark(
            "correlation",
            cluster_counts.get(cluster, 0) < self.cfg.max_correlated_positions,
            f"Batas eksposur cluster {cluster} tercapai ({cluster_counts.get(cluster, 0)}).",
        )

        if now.weekday() >= 5:
            mark("weekend", True)
        elif now.weekday() == 4:
            cutoff = str(
                self.cfg.get("friday_cutoff_utc")
                or self.cfg.get("no_new_trades_after_friday_utc", "18:30")
            )
            hh, mm = map(int, cutoff.split(":"))
            mark(
                "weekend",
                now.time() < dtime(hh, mm),
                f"Jumat setelah {cutoff} UTC; tidak ada entry baru.",
            )
        else:
            mark("weekend", True)

        # Cooldown / losses -----------------------------------------------------
        last_loss = parse_iso(stats.get("last_loss_time"))
        if last_loss:
            minutes = (now - last_loss).total_seconds() / 60
            cooldown = float(self.cfg.get("cooldown_after_loss_minutes", 15))
            mark(
                "cooldown",
                minutes >= cooldown,
                f"Cooldown setelah loss: {minutes:.0f} < {cooldown:.0f} menit.",
            )
        else:
            minutes = None
            mark("cooldown", True)

        consec = int(stats.get("consecutive_losses", 0) or 0)
        if consec >= 3:
            mark("consecutive_losses", False, f"{consec} loss beruntun: STOP hari ini (3 loss).")
        elif consec >= 2:
            # 2 loss -> pause 90 menit sejak loss terakhir; sesudah itu boleh lagi.
            if minutes is not None and minutes >= 90:
                mark("consecutive_losses", True)
            else:
                mark(
                    "consecutive_losses",
                    False,
                    f"{consec} loss beruntun: pause 90 menit sejak loss terakhir ({0 if minutes is None else minutes:.0f} menit).",
                )
        else:
            mark("consecutive_losses", True)

        daily_loss_limit_pts = pct_points(float(self.cfg.max_daily_loss_pct))
        mark(
            "daily_loss",
            float(stats.get("daily_loss_pct", 0) or 0) < daily_loss_limit_pts,
            f"Daily loss {stats.get('daily_loss_pct')}% >= batas {daily_loss_limit_pts:.2f}%.",
        )
        # Kunci profit harian: max_daily_profit_pct (fraksi equity)
        _start_bal = float(stats.get("start_balance_today", 0) or 0)
        _pnl_today = float(stats.get("closed_pnl_today", 0) or 0)
        _profit_limit_pts = pct_points(float(self.cfg.max_daily_profit_pct))
        if _start_bal > 0 and _pnl_today > 0:
            _pnl_pts = _pnl_today / _start_bal * 100.0
            mark(
                "daily_profit_lock",
                _pnl_pts < _profit_limit_pts,
                f"Profit hari ini {_pnl_pts:.2f}% mencapai kunci {_profit_limit_pts:.2f}%: berhenti hari ini.",
            )
        mark(
            "drawdown",
            float(stats.get("max_drawdown_pct", 0) or 0) < pct_points(float(self.cfg.kill_switch_drawdown_pct)),
            f"Drawdown {stats.get('max_drawdown_pct')}% melewati kill switch {pct_points(float(self.cfg.kill_switch_drawdown_pct)):.2f}%.",
        )

        # Plan geometry ---------------------------------------------------------
        ev_r: float | None = None
        grade = "C"
        quality_score_val: float | None = getattr(plan, "quality_score", None)
        if plan.decision in ("BUY", "SELL"):
            entry = float(plan.entry_price or price)
            sl = float(plan.stop_loss or 0)
            tp_prices = [float(tp.price) for tp in plan.take_profits if float(tp.price or 0) > 0]
            tp_final = (max(tp_prices) if plan.decision == "BUY" else min(tp_prices)) if tp_prices else 0.0
            sl_dist = abs(entry - sl)
            sl_pips = price_to_pips(symbol, sl_dist)
            rr = abs(tp_final - entry) / sl_dist if sl_dist > 0 and tp_final else 0.0

            mark(
                "levels",
                (plan.decision == "BUY" and sl < entry < tp_final)
                or (plan.decision == "SELL" and sl > entry > tp_final),
                "Level entry/SL/TP tidak konsisten dengan arah.",
            )
            min_sl = float(getattr(cfg, "min_sl_pips", None) or self.cfg.min_sl_pips)
            max_sl = float(getattr(cfg, "max_sl_pips", None) or self.cfg.max_sl_pips)
            # Profil quick scalp: geometri sendiri (TP kecil < SL, RR < 1).
            from .quick_scalp import PROFILE_NAME as _QS_NAME
            from .quick_scalp import params_from_config as _qs_params

            is_qs = str(getattr(plan, "strategy_mode", "") or "") == _QS_NAME
            _qs = _qs_params(self.cfg) if is_qs else {}
            if is_qs:
                min_sl = float(_qs["min_sl_pips"])
                max_sl = float(_qs["max_sl_pips"])
                # SL quick scalp = 1.2x ATR M5. Batas pip tetap hanya cocok untuk
                # pair forex; emas/perak/indeks punya skala pip berbeda (XAU 1 pip =
                # 0.1), jadi batas atas mengikuti ATR (maks 2x ATR M5) dan sizing
                # persen-equity + batas keras 3% tetap membatasi risiko uang.
                _pip_sz = pip_size(symbol)
                if _pip_sz not in (0.0001, 0.01) or "XAG" in symbol.upper():
                    _atr_m5 = float(market_ctx.get("atr_m5") or 0.0)
                    if _atr_m5 > 0 and _pip_sz > 0:
                        max_sl = max(max_sl, 2.0 * _atr_m5 / _pip_sz)
            mark(
                "sl_distance",
                min_sl <= sl_pips <= max_sl,
                f"SL {sl_pips:.1f} pips di luar rentang {min_sl}-{max_sl}.",
            )
            # RR memakai TP final; min_rr adalah yang PALING KETAT dari
            # simbol dan global (keduanya minimal 1.4 di config baru).
            min_rr = max(float(cfg.min_rr), float(self.cfg.get("min_rr", 1.4) or 1.4))
            if is_qs:
                min_rr = float(_qs["min_rr"])
            mark("rr", rr >= min_rr - 1e-9, f"RR {rr:.2f} < minimum {min_rr:.2f}.")

            # --- Tahap 6 (bagian geometri): kelipatan spread ---
            _spec0 = market_ctx.get("spec") or {}
            _point = float(market_ctx.get("point") or _spec0.get("point") or 0.0)
            _pip = pip_size(symbol)
            spread_pips = (float(spread) * _point / _pip) if (_point > 0 and _pip > 0 and spread) else 0.0
            if spread_pips > 0:
                mark(
                    "sl_spread_multiple",
                    sl_pips >= float(self.cfg.get("min_sl_spread_multiple", 2.2)) * spread_pips,
                    f"SL {sl_pips:.1f} pip < {self.cfg.get('min_sl_spread_multiple', 2.2)}x spread {spread_pips:.2f} pip (tahap 6).",
                )
                _tp_pips = rr * sl_pips
                _min_tp_mult = float(_qs["min_tp_spread_multiple"]) if is_qs else float(self.cfg.get("min_tp_spread_multiple", 4.0))
                mark(
                    "tp_spread_multiple",
                    _tp_pips >= _min_tp_mult * spread_pips,
                    f"Target {_tp_pips:.1f} pip < {_min_tp_mult:g}x spread {spread_pips:.2f} pip (tahap 6).",
                )

            # --- Grade dari skor kualitas (tahap 5) ---
            _cand = market_ctx.get("candidate") or {}
            _ctx_score = market_ctx.get("quality_score", market_ctx.get("candidate_score"))
            if _ctx_score is None and isinstance(_cand, dict):
                _ctx_score = _cand.get("score")
            plan_grade = str(getattr(plan, "grade", "") or "").upper()
            if plan_grade in ("A", "B", "C"):
                grade = plan_grade
            elif quality_score_val is not None:
                grade = grade_from_score(float(quality_score_val))
            elif _ctx_score is not None:
                quality_score_val = float(_ctx_score)
                grade = grade_from_score(float(_ctx_score))
            elif isinstance(_cand, dict) and _cand.get("grade"):
                grade = str(_cand.get("grade")).upper()
            else:
                grade = ""
            if grade == "" or grade == "C":
                mark(
                    "grade",
                    False,
                    f"Grade {'tidak diketahui' if grade == '' else 'C'}: skor kualitas < 60 atau tidak ada (tahap 5).",
                )
            else:
                mark("grade", True)

            # --- Tahap 6 (bagian EV): EV > 0.05R wajib ---
            _mem = market_ctx.get("memory") or market_ctx.get("ev_inputs") or {}
            _p_win = getattr(plan, "p_win_hist", None)
            if _p_win is None:
                _p_win = market_ctx.get("p_win_hist", _mem.get("p_win_hist", _mem.get("win_rate")))
            _samples = int(_mem.get("samples", _mem.get("n", 0)) or 0)
            # Sampel historis < 20 (atau tidak diketahui) -> prior 0.50,
            # kecuali plan secara eksplisit membawa p_win_hist dari
            # tabel memory yang sudah tervalidasi pemanggil.
            if getattr(plan, "p_win_hist", None) is not None:
                _p_win_f = float(plan.p_win_hist)
            elif _samples >= 20 and _p_win is not None:
                _p_win_f = float(_p_win)
            else:
                _p_win_f = 0.50
            _avg_win = getattr(plan, "avg_win_r", None)
            if _avg_win is None:
                _tprs = [
                    (abs(float(tp.price) - entry) / sl_dist, float(getattr(tp, "percent", 50.0) or 50.0))
                    for tp in plan.take_profits
                    if sl_dist > 0 and float(tp.price or 0) > 0
                ]
                _avg_win = weighted_avg_win_r(_tprs) if _tprs else rr
            _avg_loss = getattr(plan, "avg_loss_r", None)
            if _avg_loss is None:
                _avg_loss = market_ctx.get("avg_loss_r", _mem.get("avg_loss_r", 1.0))
            _cost_r = getattr(plan, "cost_r", None)
            if _cost_r is None:
                _cost_r = market_ctx.get("cost_r", _mem.get("cost_r"))
            if _cost_r is None:
                _cost_r = (spread_pips / sl_pips) if sl_pips > 0 else 0.10
            ev_r = round(estimate_ev_r(_p_win_f, float(_avg_win or 0.0), float(_avg_loss or 1.0), float(_cost_r or 0.0)), 6)
            _min_ev = float(self.cfg.min_ev_r)
            # Quick scalp belum terbukti EV positif: di demo/paper gerbang EV
            # hanya peringatan (uji forward), di live tetap menolak.
            _ev_hard = not (is_qs and mode in ("demo", "paper"))
            mark(
                "ev_gate",
                passes_ev_gate(ev_r, _min_ev),
                f"EV {ev_r:+.3f}R <= minimum {_min_ev:.2f}R (p={_p_win_f:.2f} avgWin={float(_avg_win or 0):.2f}R avgLoss={float(_avg_loss or 1.0):.2f}R cost={float(_cost_r or 0):.3f}R) (tahap 6)."
                + ("" if _ev_hard else " [quick scalp demo: peringatan saja]"),
                hard=_ev_hard,
            )
            if getattr(plan, "expected_ev_r", None) is None:
                plan.expected_ev_r = ev_r
            mark(
                "validity",
                5 <= int(plan.validity_minutes) <= 1440,
                "validity_minutes harus 5-1440.",
            )
            spec = market_ctx.get("spec") or {}
            stops_level = int(spec.get("stops_level", 0) or 0)
            min_stop = stops_level * float(spec.get("point", 0.00001) or 0.00001)
            if min_stop > 0 and sl_dist < min_stop:
                mark("broker_stops", False, f"Jarak SL < broker stops level ({stops_level} poin).")
            else:
                mark("broker_stops", True)

            if plan.entry_type == "limit" and plan.entry_price:
                if plan.decision == "BUY" and price and price < plan.entry_price:
                    warnings.append("Harga sudah di bawah limit BUY; order bisa langsung fill.")
                if plan.decision == "SELL" and price and price > plan.entry_price:
                    warnings.append("Harga sudah di atas limit SELL; order bisa langsung fill.")

            # Sizing ------------------------------------------------------------
            lot = 0.0
            risk_amount = 0.0
            actual_risk_pct = 0.0
            # Jenis akun & nilai pip terukur dari broker untuk laporan/API.
            _spec_sizing = market_ctx.get("spec") or {}
            pip_value_per_lot_val = pip_value_per_lot_from_tick(
                _spec_sizing.get("trade_tick_value", _spec_sizing.get("tick_value")),
                _spec_sizing.get("trade_tick_size", _spec_sizing.get("tick_size", _spec_sizing.get("point"))),
                pip_size(symbol),
            )
            account_kind = detect_account_kind(account.get("currency"), pip_value_per_lot_val)
            account_currency = str(account.get("currency") or "")
            if not reasons:
                lot, risk_amount, actual_risk_pct, size_warnings = self._size(
                    plan=plan,
                    symbol=symbol,
                    resolved=resolved,
                    entry=entry,
                    sl=sl,
                    equity=float(account.get("equity") or 0),
                    margin_free=float(account.get("margin_free") or 0),
                    spec=_spec_sizing,
                    cfg=cfg,
                    account_currency=account.get("currency"),
                )
                warnings.extend(size_warnings)
                if lot <= 0:
                    _codes = ("min_lot_risk_too_high", "tick_value_unavailable", "grade_unknown",
                              "grade_c_no_trade", "risk_above_hard_cap", "risk_pct_zero")
                    _why = next((w for w in size_warnings if any(c in w for c in _codes)), None)
                    if _why is None:
                        _why = size_warnings[0] if size_warnings else "Sizing gagal: lot 0 atau risiko tidak valid."
                    mark("sizing", False, _why)
                else:
                    mark("sizing", True)
                    mark(
                        "margin",
                        True,
                        None,
                    )
                    plan.risk_pct = round(actual_risk_pct, 3)
                    plan.rr = round(rr, 2)
                checks["rr_value"] = rr >= min_rr - 1e-9
            else:
                checks["sizing"] = False

            approved = all(checks.values()) and not reasons
            return RiskDecision(
                approved=approved,
                reasons=reasons,
                warnings=warnings,
                lot=lot,
                risk_amount=round(risk_amount, 2),
                risk_pct=round(actual_risk_pct, 3),
                grade=grade or "",
                quality_score=quality_score_val,
                expected_ev_r=ev_r,
                account_kind=account_kind,
                account_currency=account_currency,
                pip_value_per_lot=pip_value_per_lot_val,
                rr=round(rr, 2),
                plan=plan,
                checks=checks,
            )

        return RiskDecision(approved=False, reasons=reasons or ["Bukan entry"], warnings=warnings, checks=checks, plan=plan)

    # ------------------------------------------------------------------ sizing
    def _size(
        self,
        *,
        plan: TradePlan,
        symbol: str,
        resolved: str,
        entry: float,
        sl: float,
        equity: float,
        margin_free: float,
        spec: dict,
        cfg,
        account_currency: str | None = None,
    ) -> tuple[float, float, float, list[str]]:
        """Sizing persen-equity dengan ladder grade A/B/C.

        Uang per pip per lot DIUKUR dari broker lewat symbol_info:
        ``trade_tick_value * (pip_size / trade_tick_size)``.
        Tidak ada nilai pip hardcoded (mis. 0.10 USD). Bila tick
        value/size tidak tersedia atau tidak valid, sizing
        fail-closed: lot 0 dengan reason ``tick_value_unavailable``.

        Jenis akun (cent/standard) dideteksi dari mata uang akun
        (account_info.currency, mis. USC), bukan nama server.
        Equity dan pip value selalu dalam satuan mata uang akun
        yang sama, sehingga rasio risiko konsisten pada akun
        standar (USD) maupun cent (USC).

        Mengembalikan (lot, risk_amount, actual_risk_pct_POINTS,
        warnings). Bila lot minimum broker memaksa risiko >
        max_risk_pct_hard (3%), trade DITOLAK (lot 0, reason
        min_lot_risk_too_high) -- tidak ada fallback diam-diam.
        """
        if equity <= 0:
            return 0.0, 0.0, 0.0, ["Equity tidak tersedia."]
        distance = abs(entry - sl)
        if distance <= 0:
            return 0.0, 0.0, 0.0, ["Jarak SL nol."]
        sl_pips = price_to_pips(symbol, distance)
        if sl_pips <= 0:
            return 0.0, 0.0, 0.0, ["Jarak SL dalam pips tidak valid."]

        # Nilai pip dari broker (bukan tebakan). Kunci spec boleh
        # bernama tick_value/tick_size (SymbolSpec) atau
        # trade_tick_value/trade_tick_size (symbol_info mentah).
        trade_tick_value = spec.get("trade_tick_value", spec.get("tick_value"))
        trade_tick_size = spec.get("trade_tick_size", spec.get("tick_size"))
        if trade_tick_size is None:
            trade_tick_size = spec.get("point")

        # Grade dibaca dari plan.grade / plan.quality_score /
        # plan.risk_pct (dinormalisasi) -- jalur kompatibilitas.
        grade = str(getattr(plan, "grade", "") or "").upper()
        direct_risk_pct: float | None = None
        if grade not in ("A", "B", "C"):
            if getattr(plan, "quality_score", None) is not None:
                grade = grade_from_score(float(plan.quality_score or 0))
            elif getattr(plan, "risk_pct", None) is not None:
                from .scalping import normalize_risk_pct

                _rp = normalize_risk_pct(float(plan.risk_pct or 0.0))
                _ladder = self.cfg.risk_pct_by_grade
                if abs(_rp - float(_ladder.get("A", 0.015))) < 1e-12:
                    grade = "A"
                elif abs(_rp - float(_ladder.get("B", 0.0075))) < 1e-12:
                    grade = "B"
                elif _rp <= 0:
                    grade = "C"
                else:
                    grade = ""
                    direct_risk_pct = _rp
            else:
                grade = ""

        # Quick scalp: batas risiko per trade terpisah (risk.yaml
        # quick_scalp.risk_pct, fraksi equity). Ekspektasi riset profil ini
        # masih negatif, jadi lot sengaja dijaga kecil -- lebih kecil dari
        # tangga grade. Nilai 0 / tidak diisi = ikut tangga grade.
        if str(getattr(plan, "strategy_mode", "") or "") == "quick_scalp":
            try:
                _qs_cap = float((self.cfg.get("quick_scalp", {}) or {}).get("risk_pct", 0) or 0)
            except (TypeError, ValueError, AttributeError):
                _qs_cap = 0.0
            if _qs_cap > 0:
                from .scalping import normalize_risk_pct as _norm_rp

                _base = float(self.cfg.risk_pct_by_grade.get(grade, 0.0)) if grade else float(direct_risk_pct or 0.0)
                _cap = _norm_rp(_qs_cap)
                if str(getattr(plan, "pattern", "") or "").endswith("_offsession"):
                    # Entry luar sesi: kehati-hatian ekstra -> risiko diperkecil.
                    try:
                        _frac = float((self.cfg.get("quick_scalp", {}) or {}).get("off_risk_fraction", 0.5) or 0.5)
                    except (TypeError, ValueError, AttributeError):
                        _frac = 0.5
                    _cap = _cap * max(0.0, min(1.0, _frac))
                # Grade C / risiko 0 tetap NO TRADE; selain itu pakai yang lebih kecil.
                if _base > 0 and _cap < _base:
                    direct_risk_pct = _cap
                    grade = ""
        result = size_position_from_tick(
            equity=float(equity),
            sl_pips=sl_pips,
            trade_tick_value=trade_tick_value,
            trade_tick_size=trade_tick_size,
            pip_size_price=pip_size(symbol),
            volume_min=float(spec.get("volume_min") or 0.01),
            volume_step=float(spec.get("volume_step") or 0.01),
            volume_max=float(spec.get("volume_max") or 100.0),
            grade=grade or None,
            risk_pct=direct_risk_pct,
            risk_pct_by_grade=self.cfg.risk_pct_by_grade,
            max_risk_pct_hard=float(self.cfg.max_risk_pct_hard),
            account_currency=account_currency,
            # Override lot-minimum HANYA simulasi paper (config
            # paper_allow_min_lot) agar forward-test tetap jalan pada
            # saldo kecil; demo/live selalu hard cap 3% tanpa override.
            allow_min_lot_override=bool(
                self.settings.execution_mode == "paper"
                and self.cfg.get("paper_allow_min_lot", False)
            ),
        )
        if not grade and direct_risk_pct is None and result.reason == "risk_pct_zero":
            result.warnings = [
                "Grade/score kualitas tidak tersedia: sizing ditolak (grade_unknown)."
            ] + list(result.warnings)
            result.reason = "grade_unknown"
        if result.pip_value_per_lot is None:
            # Fail-closed: tick value/size broker tidak tersedia.
            return 0.0, 0.0, 0.0, list(result.warnings)
        loss_per_lot = sl_pips * float(result.pip_value_per_lot)
        return self._finish_size(result, plan, resolved, entry, float(equity), margin_free, spec, loss_per_lot)

    def _finish_size(self, result, plan, resolved, entry, equity, margin_free, spec, loss_per_lot):
        """Terapkan batas margin di atas hasil sizing murni.

        Pengurangan lot karena margin yang turun di bawah minimum
        broker berubah menjadi penolakan (bukan lot minimum paksa).
        """
        if not result.accepted:
            return 0.0, 0.0, 0.0, list(result.warnings) or [result.reason or "Sizing ditolak."]
        lot = float(result.lot)
        warnings = list(result.warnings)
        step = float(spec.get("volume_step") or 0.01)
        vmin = float(spec.get("volume_min") or 0.01)
        margin_free = float(margin_free or 0.0)
        for _ in range(20):
            if lot < vmin:
                break
            margin = None
            try:
                margin = self.mt5.calc_margin(plan.decision, resolved, lot, entry)
            except Exception:  # noqa: BLE001
                margin = None
            if margin is None or margin_free <= 0 or float(margin) <= margin_free * 0.80:
                break
            lot = round_step(lot - step, step, "down")
            warnings.append("Lot dikurangi karena batas margin akun.")
        if lot < vmin:
            return 0.0, 0.0, 0.0, warnings + [
                f"Lot setelah penyesuaian margin {lot:.4f} < minimum {vmin}: trade ditolak."
            ]
        actual_risk = loss_per_lot * lot
        # actual_risk_pct dikembalikan dalam POIN persen (kompatibilitas
        # tampilan lama); fraksi equity = poin / 100.
        actual_pct_points = (actual_risk / float(equity) * 100.0) if float(equity or 0) > 0 else 0.0
        return lot, round(actual_risk, 6), round(actual_pct_points, 6), warnings
