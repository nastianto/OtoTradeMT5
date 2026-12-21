from __future__ import annotations

import logging
from typing import Any

from ..config import get_risk_config, get_symbols_config
from ..db import Decision
from ..llm import LLMClient, LLMError
from ..schemas import TradePlan, model_schema
from ..utils import pip_size
from .base import BaseAgent
from .prompts import HUNTER_SYSTEM

log = logging.getLogger("ototrade.agent.hunter")



# Default manajemen posisi (sama dengan nilai lama yang di-hardcode). Nilai
# aktual dibaca dari config/risk.yaml agar perubahan dari dashboard berlaku.
_MGMT_DEFAULTS = {
    "breakeven_at_r": ("be_at_r", 0.5),
    "be_buffer_pips": ("be_buffer_pips", 0.5),
    "partial_at_r": ("tp1_r", 0.7),
    "partial_tp_percent": ("tp1_percent", 50.0),
    "trail_atr_mult": ("trail_atr_mult", 1.1),
    "trail_after_r": ("trail_after_r", 1.0),
    "time_stop_minutes": ("time_stop_minutes", 12),
    "hard_time_stop_minutes": ("hard_time_stop_minutes", 20),
}


def _management_from_config() -> dict[str, float]:
    try:
        cfg = get_risk_config()
    except Exception:  # noqa: BLE001
        cfg = None
    out: dict[str, float] = {}
    for key, (cfg_key, default) in _MGMT_DEFAULTS.items():
        value = cfg.get(cfg_key, default) if cfg is not None else default
        try:
            out[key] = float(value)
        except (TypeError, ValueError):
            out[key] = float(default)
    # Partial harus 1..99% agar kedua TP punya porsi.
    out["partial_tp_percent"] = min(max(out["partial_tp_percent"], 1.0), 99.0)
    return out

class HunterAgent(BaseAgent):
    def run(self, session, *, symbol, brief_payload, market_ctx, news_ctx, candidate, brief_id=None, account=None, positions=None, risk_limits=None, demo_permissive=False):
        price = float(market_ctx.get("price") or 0)
        payload = {
            "symbol": symbol,
            "current_price": price,
            "spread_points": market_ctx.get("spread_points"),
            "session": market_ctx.get("session"),
            "session_ok": market_ctx.get("session_ok"),
            "atr_m5": market_ctx.get("atr_m5"),
            "atr_h1": market_ctx.get("atr_h1"),
            "supports": market_ctx.get("supports"),
            "resistances": market_ctx.get("resistances"),
            "macro_brief": brief_payload,
            "candidate": candidate,
            "trade_memory": (candidate or {}).get("memory_lesson", ""),
            "trade_memory_stats": (candidate or {}).get("memory_stats", {}),
            "news": news_ctx,
        }
        user = (
            "Buat micro-setup scalp untuk simbol berikut.\n\n"
            "DATA (JSON):\n" + self.prompt_payload(payload) + "\n\n"
            "Ingat: target kecil, stop ketat, EV >= 0. Kembalikan entry, sl, tp, rr."
        )
        plan = None
        # LLM-first disabled for reliability/speed; use deterministic plan directly.
        if (candidate or {}).get("quick_scalp"):
            det = self._quick_scalp_plan(symbol, market_ctx, candidate)
        else:
            det = self._deterministic_plan(
                symbol, market_ctx, candidate, account=account, demo_permissive=demo_permissive
            )
        if det is not None:
            plan = det
        if plan is None:
            # Deterministic-only: no LLM call to save tokens/latency.
            plan = TradePlan(symbol=symbol, decision="NO_TRADE", confidence=0.0, thesis="Hunter: tidak ada kandidat BUY/SELL yang valid.")

        if plan is None:
            plan = TradePlan(symbol=symbol, decision="NO_TRADE", confidence=0.0, thesis="Hunter: no plan")
        if plan.rr is None or plan.rr <= 0:
            entry = plan.entry_price or price
            if entry and plan.stop_loss and plan.take_profits:
                risk = abs(entry - plan.stop_loss)
                reward = abs(plan.take_profits[0].price - entry)
                plan.rr = round(reward / risk, 2) if risk > 0 else 0.0

        payload = plan.model_dump()
        payload["source"] = "deterministic"
        payload["candidate"] = candidate
        row = Decision(symbol=symbol, decision=plan.decision, confidence=plan.confidence, thesis=plan.thesis, payload=payload, risk_approved=False, risk_reasons=[], risk_lot=0.0)
        session.add(row)
        return plan, row

    def _quick_scalp_plan(self, symbol, market_ctx, candidate):
        """Rencana profil quick scalp: TP kecil diambil penuh, SL dikunci ke profit cepat."""
        from ..quick_scalp import (
            OFF_SESSION_PATTERN,
            PROFILE_NAME,
            RESEARCH_STATS,
            build_levels,
            management_for,
            params_from_config,
        )

        sig = (candidate or {}).get("quick_scalp") or {}
        direction = sig.get("direction")
        if direction not in ("BUY", "SELL"):
            return None
        bid = float(market_ctx.get("bid") or market_ctx.get("price") or 0)
        ask = float(market_ctx.get("ask") or 0) or bid
        entry = ask if direction == "BUY" else bid
        tp_dist = float(sig.get("tp_dist") or 0)
        sl_dist = float(sig.get("sl_dist") or 0)
        if entry <= 0 or tp_dist <= 0 or sl_dist <= 0:
            return None
        params = params_from_config(get_risk_config())
        pip = pip_size(symbol)
        sl, tp = build_levels(direction, entry, tp_dist, sl_dist)
        off = bool(sig.get("off_session"))
        mgmt = management_for(params, tp_dist=tp_dist, sl_dist=sl_dist, pip=pip, off_session=off)
        tp_pips = tp_dist / pip if pip else 0.0
        sl_pips = sl_dist / pip if pip else 0.0
        hard_min = int(params["off_hard_time_stop_minutes"] if off else params["hard_time_stop_minutes"])
        thesis = (
            ("[LUAR SESI - kehati-hatian ekstra: risiko diperkecil, posisi lebih singkat] " if off else "")
            + f"Quick scalp {direction}: {sig.get('reason') or 'pullback searah trend M5'}. "
            f"Target kecil {tp_pips:.1f} pip, SL {sl_pips:.1f} pip; profit dikunci saat "
            f"{params['lock_at_tp_fraction'] * 100:.0f}% target tercapai, ditutup maks "
            f"{hard_min} menit."
        )
        return TradePlan(
            symbol=symbol,
            decision=direction,
            confidence=0.6,
            thesis=thesis,
            entry_type="market",
            entry_price=round(entry, 6),
            stop_loss=round(sl, 6),
            take_profits=[{"price": round(tp, 6), "percent": 100.0}],
            grade="B",
            quality_score=float((candidate or {}).get("score") or 60.0),
            pattern=str(sig.get("pattern") or (OFF_SESSION_PATTERN if off else "quick_scalp_pullback")),
            rr=round(tp_dist / sl_dist, 2),
            # EV dari riset backtest (angka bersih setelah spread -> cost 0).
            p_win_hist=RESEARCH_STATS["p_win"],
            avg_win_r=RESEARCH_STATS["avg_win_r"],
            avg_loss_r=RESEARCH_STATS["avg_loss_r"],
            cost_r=0.0,
            validity_minutes=5,
            management=mgmt,
            strategy_mode=PROFILE_NAME,
            rationale="Profil quick scalp (risk.yaml strategy_profile). Lihat backend/app/quick_scalp.py.",
        )

    def _deterministic_plan(self, symbol, market_ctx, candidate, account=None, demo_permissive=False):
        price = float(market_ctx.get("price") or 0)
        if price <= 0:
            return None
        direction = (candidate or {}).get("direction", "none")
        if direction not in ("BUY", "SELL"):
            return None

        try:
            sc = float((candidate or {}).get("score") or 0)
        except (TypeError, ValueError):
            sc = 0.0
        # Ambang skor mode uji (default produksi tetap 60 lewat grade C).
        min_score = 45.0 if demo_permissive else 60.0

        # Trade memory: simbol dengan bukti kerugian kuat ditahan agar tidak rugi lagi.
        mem = (candidate or {}).get("memory_stats") or {}
        mem_n = int(mem.get("n") or 0)
        mem_wr = float(mem.get("win_rate") or 0)
        mem_lesson = str((candidate or {}).get("memory_lesson") or "")
        if mem_n >= 6 and mem_wr <= 0.40:
            log.info("Hunter %s: NO-TRADE (memory block: n=%d wr=%.0f%%)", symbol, mem_n, mem_wr*100)
            return None

        # --- Skill scalping-anti-lost: gate pra-entry (indikator/struktur) ---
        spread = float(market_ctx.get("spread_points") or 0)
        session_ok = bool(market_ctx.get("session_ok"))
        atr_m5 = float(market_ctx.get("atr_m5") or 0)
        atr_h1 = float(market_ctx.get("atr_h1") or 0)
        if atr_m5 <= 0:
            atr_m5 = atr_h1 if atr_h1 > 0 else price * 0.0005
        if atr_h1 <= 0:
            atr_h1 = atr_m5
        if not session_ok:
            log.info("Hunter %s: NO-TRADE (session_ok=False, session=%s)", symbol, market_ctx.get("session"))
            return None
        sym_cfg = get_symbols_config().symbols.get(symbol)
        max_spread = float(getattr(sym_cfg, "max_spread_points", 3.0) or 3.0)
        if spread > max_spread * 1.2:
            log.info("Hunter %s: NO-TRADE (spread %.1f > %.1f)", symbol, spread, max_spread * 1.2)
            return None

        features = market_ctx.get("features") or {}
        h1 = features.get("H1", {}) or {}
        m5 = features.get("M5", {}) or {}
        m1 = features.get("M1", {}) or {}
        h1_trend = (h1.get("trend") or {})
        m5_trend = (m5.get("trend") or {})
        h1_ema20 = float(h1_trend.get("ema20") or h1_trend.get("ema_20") or 0)
        h1_ema50 = float(h1_trend.get("ema50") or h1_trend.get("ema_50") or 0)
        h1_rsi = float(h1.get("rsi14") or h1_trend.get("rsi14") or 50)
        m5_ema20 = float(m5_trend.get("ema20") or m5_trend.get("ema_20") or 0)
        m5_rsi = float(m5.get("rsi14") or m5_trend.get("rsi14") or 50)
        m5_close = float(m5.get("price") or price)
        m1_williams = float(m1.get("william_r") or -50)

        # --- Formula 6 tahap: tahap 2 (bias H1), 3 (confirm M5), 4 (trigger M1) ---
        from ..scalping import evaluate_stage2, evaluate_stage3, evaluate_stage4, grade_from_score

        supports = market_ctx.get("supports") or []
        resistances = market_ctx.get("resistances") or []

        h1_for_bias = dict(h1)
        if not h1_for_bias.get("price") and not h1_for_bias.get("close"):
            h1_for_bias["price"] = price
        bias_dir, bias_reason = evaluate_stage2(h1_for_bias)
        if bias_dir != direction:
            log.info("Hunter %s: NO-TRADE (tahap2 H1: %s)", symbol, bias_reason)
            return None

        ok_m5, reason_m5 = evaluate_stage3(m5, direction)
        if not ok_m5:
            log.info("Hunter %s: NO-TRADE (tahap3 M5: %s)", symbol, reason_m5)
            return None

        structure_level = None
        if direction == "BUY" and supports and float(supports[0]) < price:
            structure_level = float(supports[0])
        elif direction == "SELL" and resistances and float(resistances[0]) > price:
            structure_level = float(resistances[0])

        ok_m1, reason_m1, pattern_tag_m1 = evaluate_stage4(
            m1,
            direction,
            entry_price=price,
            structure_level=structure_level,
            atr_m5=atr_m5 if atr_m5 > 0 else None,
        )
        stage4_optional = False
        if not ok_m1:
            # Mode uji eksplisit: tahap 4 opsional bila H1/M5 sudah searah
            # (tahap 2 & 3 lolos di atas) dan skor kandidat >= 45.
            if demo_permissive and sc >= min_score:
                stage4_optional = True
                log.info(
                    "Hunter %s: DEMO_PERMISSIVE lanjut tanpa trigger M1 (%s), skor %.0f",
                    symbol,
                    reason_m1,
                    sc,
                )
            else:
                log.info("Hunter %s: NO-TRADE (tahap4 M1: %s)", symbol, reason_m1)
                return None

        # Anti-chase (juga bagian tahap 4): entry tidak jauh dari struktur
        if direction == "BUY":
            struct_low = structure_level if structure_level else (price - atr_m5 * 1.2)
            if atr_m5 > 0 and struct_low > 0 and (price - struct_low) > 1.2 * atr_m5:
                log.info("Hunter %s: NO-TRADE (anti-chase BUY: price=%.4f struct_low=%.4f atr=%.4f)", symbol, price, struct_low, atr_m5)
                return None
        else:
            struct_high = structure_level if structure_level else (price + atr_m5 * 1.2)
            if atr_m5 > 0 and struct_high > 0 and (struct_high - price) > 1.2 * atr_m5:
                log.info("Hunter %s: NO-TRADE (anti-chase SELL: price=%.4f struct_high=%.4f atr=%.4f)", symbol, price, struct_high, atr_m5)
                return None

        # Confidence & grade (tahap 5): default skor < 60 = grade C = NO TRADE.
        grade = str((candidate or {}).get("grade") or grade_from_score(sc)).upper()
        if demo_permissive:
            if sc < min_score:
                log.info("Hunter %s: NO-TRADE (mode uji skor %.0f < %.0f)", symbol, sc, min_score)
                return None
        elif grade == "C" or sc < 60:
            log.info("Hunter %s: NO-TRADE (tahap5 score %.0f grade %s)", symbol, sc, grade)
            return None
        confidence = 0.62 if grade == "A" else 0.52
        if mem_n >= 4:
            if mem_wr >= 0.60:
                confidence = min(0.68, confidence + 0.05)
            elif mem_wr <= 0.45:
                confidence = max(0.45, confidence - 0.07)

        pip = pip_size(symbol)
        min_pips = float((getattr(sym_cfg, "min_sl_pips", None) if sym_cfg else None) or 5.0)
        max_pips = float((getattr(sym_cfg, "max_sl_pips", None) if sym_cfg else None) or 9.0)
        # SL dari struktur (prev low/high) dengan buffer, dibatasi min/max pips
        if direction == "BUY":
            struct_sl = (supports[0] - 2 * pip) if (supports and supports[0] < price) else (price - atr_m5 * 1.2)
            sl_dist = price - struct_sl
        else:
            struct_sl = (resistances[0] + 2 * pip) if (resistances and resistances[0] > price) else (price + atr_m5 * 1.2)
            sl_dist = struct_sl - price
        sl_dist = max(min_pips * pip, min(sl_dist, max_pips * pip))

        # Gerbang biaya (tahap 6, versi Hunter): SL >= 2.2x spread,
        # target final >= 4x spread. Bila tidak bisa dipenuhi dalam
        # rentang SL yang diizinkan -> NO TRADE, bukan dipaksa.
        _point = float(market_ctx.get("point") or (market_ctx.get("spec") or {}).get("point") or 0.0)
        spread_pips_h = (float(spread) * _point / pip) if (_point > 0 and pip > 0) else 0.0
        if spread_pips_h > 0:
            min_sl_by_spread = 2.2 * spread_pips_h * pip
            if sl_dist < min_sl_by_spread:
                sl_dist = min_sl_by_spread
            if sl_dist > max_pips * pip:
                log.info("Hunter %s: NO-TRADE (SL perlu %.1f pip demi spread, > max %.1f)", symbol, sl_dist / pip if pip else 0, max_pips)
                return None

        # TP bertingkat: TP1 0.7R (50%), TP final >= 1.4R (50%).
        tp_mult = 1.4
        if mem_n >= 4 and mem_wr >= 0.60:
            tp_mult = 1.6
        min_rr_sym = float(getattr(sym_cfg, "min_rr", 1.4) or 1.4)
        tp_mult = max(tp_mult, min_rr_sym, 1.4)
        if direction == "BUY":
            sl = price - sl_dist
            tp = price + sl_dist * tp_mult
            if resistances and resistances[0] > price:
                room_r = (float(resistances[0]) - price) / sl_dist if sl_dist > 0 else 0.0
                if room_r < tp_mult:
                    log.info("Hunter %s: NO-TRADE (ruang ke resistance %.2fR < %.2fR)", symbol, room_r, tp_mult)
                    return None
        else:
            sl = price + sl_dist
            tp = price - sl_dist * tp_mult
            if supports and supports[0] < price:
                room_r = (price - float(supports[0])) / sl_dist if sl_dist > 0 else 0.0
                if room_r < tp_mult:
                    log.info("Hunter %s: NO-TRADE (ruang ke support %.2fR < %.2fR)", symbol, room_r, tp_mult)
                    return None
        if spread_pips_h > 0 and abs(tp - price) < 4.0 * spread_pips_h * pip:
            log.info("Hunter %s: NO-TRADE (target < 4x spread)", symbol)
            return None
        mgmt = _management_from_config()
        tp1_r = mgmt["partial_at_r"]
        tp1_pct = mgmt["partial_tp_percent"]
        tp1_price = price + tp1_r * sl_dist if direction == "BUY" else price - tp1_r * sl_dist

        thesis = "Setup scalping 6 tahap (H1 bias + M5 confirm + M1 trigger + skor " + f"{sc:.0f} grade {grade}" + " + struktur SL/TP), berbasis indikator."
        if stage4_optional:
            thesis = (
                "[DEMO PERMISSIVE - MODE UJI, BUKAN STRATEGI TERVALIDASI] "
                "Trigger M1 tidak ada; tahap 4 dilewati karena skor >= 45 dan H1/M5 searah. "
                + thesis
            )
        if mem_lesson:
            thesis += " Pelajaran memory: " + mem_lesson[:180]
        return TradePlan(
            symbol=symbol,
            decision=direction,
            confidence=confidence,
            thesis=thesis,
            entry_type="market",
            entry_price=price,
            stop_loss=round(sl, 6),
            take_profits=[
                {"price": round(tp1_price, 6), "percent": tp1_pct},
                {"price": round(tp, 6), "percent": 100.0 - tp1_pct},
            ],
            grade=grade,
            quality_score=sc,
            pattern=str((candidate or {}).get("pattern") or pattern_tag_m1 or ""),
            invalidate_below=round(float(structure_level), 6) if (direction == "BUY" and structure_level) else None,
            invalidate_above=round(float(structure_level), 6) if (direction == "SELL" and structure_level) else None,
            rr=round(abs(tp - price) / abs(sl - price), 2) if abs(sl - price) > 0 else 1.0,
            validity_minutes=5,
            management=mgmt,
            strategy_mode="demo_permissive" if demo_permissive else "",
            rationale=(
                "Mode uji demo_permissive: gate kualitas dilonggarkan, bukan strategi tervalidasi."
                if demo_permissive
                else ""
            ),
        )