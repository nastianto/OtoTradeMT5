from __future__ import annotations

import logging
from typing import Any

from ..llm import LLMClient
from .base import BaseAgent
from .prompts import EXECUTOR_SYSTEM, POST_TRADE_SYSTEM

log = logging.getLogger("ototrade.agent.executor")


VERDICT_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["proceed", "wait", "abort"]},
        "reason": {"type": "string"},
        "notes": {"type": "string"},
    },
    "required": ["action", "reason"],
    "additionalProperties": False,
}


class ExecutorAgent(BaseAgent):
    """Agent 3.

    The executor is advisory only: it reviews pre-trade conditions and writes
    post-trade reviews. It never receives order-send authority.
    """

    def review_pretrade(
        self,
        session,
        *,
        symbol: str,
        plan: dict,
        checks: dict,
        market_ctx: dict,
        account: dict,
        terminal: dict,
    ) -> dict[str, Any]:
        payload = {
            "symbol": symbol,
            "plan": plan,
            "deterministic_checks": checks,
            "price": market_ctx.get("price"),
            "bid": market_ctx.get("bid"),
            "ask": market_ctx.get("ask"),
            "spread_points": market_ctx.get("spread_points"),
            "session": market_ctx.get("session"),
            "tick": market_ctx.get("tick"),
            "account": account,
            "terminal": terminal,
        }
        user = (
            "Review kondisi pra-eksekusi berikut dan beri verdict.\n\n"
            f"DATA (JSON):\n{self.prompt_payload(payload)}\n\n"
            "Kembalikan JSON: action (proceed|wait|abort), reason, notes. "
            "Ingat: kamu tidak mengeksekusi order dan tidak boleh mengubah SL/TP."
        )
        # Deterministic (advisory) verdict: no LLM call to save tokens/latency.
        deterministic_ok = all(bool(v) for v in (checks or {}).values()) if checks else False
        if deterministic_ok:
            verdict = {"action": "proceed", "reason": "Deterministic checks hijau.", "notes": "Executor advisory (deterministic).", "model": "deterministic", "error": False}
            log.info("Executor verdict %s: proceed (deterministic)", symbol)
            return verdict
        # Aborted only if a hard check failed; soft warnings -> proceed.
        failed = [k for k, v in (checks or {}).items() if not bool(v)]
        if failed:
            return {"action": "abort", "reason": "Checks gagal: " + ", ".join(failed), "notes": "", "model": "deterministic", "error": False}
        return {"action": "proceed", "reason": "Deterministic checks hijau.", "notes": "", "model": "deterministic", "error": False}

    def post_trade_note(
        self,
        session,
        *,
        symbol: str,
        plan: dict,
        trade: dict,
    ) -> str:
        payload = {"symbol": symbol, "plan": plan, "trade": trade}
        user = (
            "Tulis review singkat pasca-trade (2-4 kalimat, bahasa Indonesia).\n\n"
            f"DATA (JSON):\n{self.prompt_payload(payload, limit=12_000)}"
        )
        try:
            result = self.llm.call_text(
                agent="executor",
                model=self.config.model,
                system=POST_TRADE_SYSTEM,
                user=user,
                temperature=0.3,
                max_output_tokens=400,
                fallbacks=self.config.fallbacks,
                timeout=self.config.timeout_seconds,
            )
            self.record(
                session,
                symbol=symbol,
                result=result,
                request_text=user,
                response_text=result.text,
            )
            return result.text.strip()[:2000]
        except Exception as exc:  # noqa: BLE001
            log.warning("Post-trade note gagal untuk %s: %s", symbol, exc)
            self.record(
                session,
                symbol=symbol,
                result=None,
                status="error",
                error=str(exc),
                request_text=user,
            )
            return ""
