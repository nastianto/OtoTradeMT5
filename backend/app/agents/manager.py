from __future__ import annotations

import logging
from typing import Any

from ..db import Decision
from ..llm import LLMClient, LLMError
from ..schemas import TradePlan, model_schema
from .base import BaseAgent
from .prompts import MANAGER_SYSTEM

log = logging.getLogger("ototrade.agent.manager")


class ManagerAgent(BaseAgent):
    def run(
        self,
        session,
        *,
        symbol: str,
        brief_payload: dict,
        brief_id: int | None,
        market_ctx: dict,
        account: dict,
        positions: list[dict],
        risk_limits: dict,
        news_ctx: dict,
    ) -> tuple[TradePlan, Decision]:
        price = market_ctx.get("price")
        payload = {
            "symbol": symbol,
            "current_price": price,
            "spread_points": market_ctx.get("spread_points"),
            "session": market_ctx.get("session"),
            "session_ok": market_ctx.get("session_ok"),
            "atr_h1": market_ctx.get("atr_h1"),
            "supports": market_ctx.get("supports"),
            "resistances": market_ctx.get("resistances"),
            "agent1_brief": brief_payload,
            "trade_memory": (market_ctx or {}).get("trade_memory", ""),
            "account": account,
            "open_positions": positions,
            "risk_limits": risk_limits,
            "news": news_ctx,
        }
        user = (
            "Validasi brief Agent 1 dan buat keputusan eksekusi.\n\n"
            "DATA (JSON):\n"
            f"{self.prompt_payload(payload)}\n\n"
            "Ingat: patuhi risk_limits. Jika tidak ada setup berkualitas, pilih NO_TRADE. "
            "Sertakan entry, stop_loss, take_profits, rr, validity_minutes, "
            "invalidate_below/above, dan management. Thesis/rationale dalam bahasa Indonesia."
        )
        try:
            result = self.llm.call_json(
                agent="manager",
                model=self.config.model,
                system=MANAGER_SYSTEM,
                user=user,
                schema=model_schema(TradePlan),
                temperature=self.config.temperature,
                max_output_tokens=self.config.max_output_tokens,
                fallbacks=self.config.fallbacks,
                timeout=self.config.timeout_seconds,
            )
            plan = self.clean_plan(result.data or {}, symbol, market_ctx)
            plan.symbol = symbol
            if plan.rr is None or plan.rr <= 0:
                plan.rr = _compute_rr(plan, price)
            row = Decision(
                brief_id=brief_id,
                symbol=symbol,
                decision=plan.decision,
                confidence=plan.confidence,
                thesis=plan.thesis,
                payload=plan.model_dump(),
                risk_approved=False,
                risk_reasons=[],
                risk_lot=0.0,
            )
            session.add(row)
            self.record(
                session,
                symbol=symbol,
                result=result,
                request_text=user,
                response_text=result.text,
            )
            log.info(
                "Decision %s: %s conf=%.2f rr=%s",
                symbol,
                plan.decision,
                plan.confidence,
                plan.rr,
            )
            return plan, row
        except (LLMError, Exception) as exc:  # noqa: BLE001
            log.exception("Manager agent gagal untuk %s", symbol)
            plan = TradePlan(
                symbol=symbol,
                decision="NO_TRADE",
                confidence=0.0,
                thesis=f"Manajer gagal memproses: {exc}",
                rationale="Tidak ada trade karena error LLM.",
            )
            row = Decision(
                brief_id=brief_id,
                symbol=symbol,
                decision="NO_TRADE",
                confidence=0.0,
                thesis=plan.thesis,
                payload=plan.model_dump(),
                risk_approved=False,
                risk_reasons=["llm_error"],
                risk_lot=0.0,
            )
            session.add(row)
            self.record(
                session,
                symbol=symbol,
                result=None,
                status="error",
                error=str(exc),
                request_text=user,
            )
            return plan, row


def _compute_rr(plan: TradePlan, current_price: Any) -> float:
    entry = plan.entry_price or (float(current_price) if current_price else None)
    if not entry or not plan.stop_loss or not plan.take_profits:
        return 0.0
    risk = abs(float(entry) - float(plan.stop_loss))
    reward = abs(float(plan.take_profits[0].price) - float(entry))
    if risk <= 0:
        return 0.0
    return round(reward / risk, 2)
