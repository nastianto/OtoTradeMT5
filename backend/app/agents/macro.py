from __future__ import annotations

import logging

from ..db import Brief
from ..llm import LLMClient, LLMError
from ..schemas import MarketBrief
from .base import BaseAgent
from .prompts import MACRO_SYSTEM

log = logging.getLogger("ototrade.agent.macro")

MACRO_SCHEMA = {
    "type": "object",
    "properties": {
        "bias": {"type": "string", "enum": ["bullish", "bearish", "neutral"]},
        "confidence": {"type": "number"},
        "regime": {"type": "string"},
        "narrative": {"type": "string"},
        "timeframes": {"type": "object", "properties": {"D1": {"type": "string"}, "H4": {"type": "string"}, "H1": {"type": "string"}}},
        "key_levels": {"type": "object", "properties": {"supports": {"type": "array", "items": {"type": "number"}}, "resistances": {"type": "array", "items": {"type": "number"}}}},
        "structure": {"type": "object", "properties": {"trend": {"type": "string"}, "momentum": {"type": "string"}, "volatility": {"type": "string"}}},
        "fundamentals": {"type": "object", "properties": {"usd_bias": {"type": "string"}, "news_risk": {"type": "string"}, "calendar_risk": {"type": "string"}, "macro_note": {"type": "string"}}},
        "scenarios": {"type": "array", "items": {"type": "object", "properties": {"trigger": {"type": "string"}, "direction": {"type": "string"}, "invalidation": {"type": "string"}, "target": {"type": "string"}, "probability": {"type": "number"}}}},
        "sources": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["bias", "confidence", "regime", "narrative", "key_levels"],
    "additionalProperties": False,
}


class MacroAgent(BaseAgent):
    def run(self, session, *, symbol, market_ctx, news_ctx, trigger="scheduled"):
        ctx = dict(market_ctx)
        ctx.pop("raw", None)
        ctx["news"] = news_ctx
        ctx["trigger"] = trigger
        user = (
            "Buat konteks makro/regime ringkas untuk simbol berikut.\n\n"
            "DATA (JSON):\n" + self.prompt_payload(ctx) + "\n\n"
            "Kembalikan bias D1/H4, regime, key levels, volatilitas, news risk. "
            "Narrative singkat dalam bahasa Indonesia."
        )
        try:
            result = self.llm.call_json(
                agent="macro",
                model=self.config.model,
                system=MACRO_SYSTEM,
                user=user,
                schema=MACRO_SCHEMA,
                temperature=self.config.temperature,
                max_output_tokens=self.config.max_output_tokens,
                fallbacks=self.config.fallbacks,
                timeout=self.config.timeout_seconds,
            )
            brief = self.clean_brief(result.data or {}, symbol)
            if not brief.narrative:
                brief.narrative = f"Bias {brief.bias} conf {brief.confidence:.2f}. Regime {brief.regime}."
            if not brief.sources:
                brief.sources = ["MT5 OHLC", "RSS news", "calendar"]
            row = Brief(symbol=symbol, timeframe="H4", bias=brief.bias, confidence=brief.confidence, regime=brief.regime, narrative=brief.narrative, payload=brief.model_dump())
            session.add(row)
            self.record(session, symbol=symbol, result=result, request_text=user, response_text=result.text)
            return brief, row
        except (LLMError, Exception) as exc:
            log.exception("Macro agent gagal untuk %s", symbol)
            t4 = (market_ctx.get("trend_h4") or {}).get("trend", "unknown") if isinstance(market_ctx.get("trend_h4"), dict) else "unknown"
            t1 = (market_ctx.get("trend_h1") or {}).get("trend", "unknown") if isinstance(market_ctx.get("trend_h1"), dict) else "unknown"
            if "bullish" in (t4, t1) and "bearish" not in (t4, t1):
                bias = "bullish"
            elif "bearish" in (t4, t1) and "bullish" not in (t4, t1):
                bias = "bearish"
            else:
                bias = "bullish" if (market_ctx.get("price") or 0) > 0 and False else "neutral"
            conf = 0.4 if (t4 == t1 and t4 in ("bullish", "bearish")) else 0.25
            regime = "trend" if (t4 == t1 and t4 in ("bullish", "bearish")) else "range"
            brief = MarketBrief(symbol=symbol, bias=bias, confidence=conf, regime=regime, narrative=f"Macro deterministik (LLM unavailable). H4={t4}, H1={t1}.", sources=["deterministic-fallback"])
            row = Brief(symbol=symbol, timeframe="H4", bias=brief.bias, confidence=brief.confidence, regime=brief.regime, narrative=brief.narrative, payload=brief.model_dump())
            session.add(row)
            self.record(session, symbol=symbol, result=None, status="error", error=str(exc), request_text=user)
            return brief, row
