from __future__ import annotations

import logging

from ..db import Brief
from ..llm import LLMClient, LLMError
from ..schemas import MarketBrief
from .base import BaseAgent
from .prompts import RESEARCH_SYSTEM

log = logging.getLogger("ototrade.agent.research")

# Compact, explicit schema. The auto-generated pydantic schema uses $defs/anyOf and
# some OpenCode models respond to it by inventing key names (bias_, narrative_id).
# Keeping the shape flat and literal makes structured output far more reliable.
RESEARCH_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "bias": {"type": "string", "enum": ["bullish", "bearish", "neutral"]},
        "confidence": {"type": "number"},
        "regime": {"type": "string"},
        "narrative": {"type": "string"},
        "timeframes": {
            "type": "object",
            "properties": {
                "D1": {"type": "string"},
                "H4": {"type": "string"},
                "H1": {"type": "string"},
                "M15": {"type": "string"},
            },
        },
        "key_levels": {
            "type": "object",
            "properties": {
                "supports": {"type": "array", "items": {"type": "number"}},
                "resistances": {"type": "array", "items": {"type": "number"}},
            },
        },
        "structure": {
            "type": "object",
            "properties": {
                "trend": {"type": "string"},
                "market_structure": {"type": "string"},
                "momentum": {"type": "string"},
                "volatility": {"type": "string"},
            },
        },
        "candles": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "timeframe": {"type": "string"},
                    "pattern": {"type": "string"},
                    "direction": {"type": "string"},
                    "note": {"type": "string"},
                },
            },
        },
        "fundamentals": {
            "type": "object",
            "properties": {
                "usd_bias": {"type": "string"},
                "news_risk": {"type": "string"},
                "calendar_risk": {"type": "string"},
                "macro_note": {"type": "string"},
            },
        },
        "scenarios": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "trigger": {"type": "string"},
                    "direction": {"type": "string"},
                    "invalidation": {"type": "string"},
                    "target": {"type": "string"},
                    "probability": {"type": "number"},
                },
            },
        },
        "sources": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["bias", "confidence", "regime", "narrative", "key_levels", "scenarios"],
    "additionalProperties": False,
}


class ResearchAgent(BaseAgent):
    def run(
        self,
        session,
        *,
        symbol: str,
        market_ctx: dict,
        news_ctx: dict,
        chart_images: list[bytes] | None = None,
        trigger: str = "scheduled",
    ) -> tuple[MarketBrief, Brief]:
        ctx = dict(market_ctx)
        ctx.pop("raw", None)
        ctx["news"] = news_ctx
        ctx["trigger"] = trigger
        user = (
            "Analisa simbol berikut dan kembalikan MarketBrief JSON.\n\n"
            "DATA (JSON):\n"
            f"{self.prompt_payload(ctx)}\n\n"
            "Panduan: gunakan struktur multi-timeframe (D1/H4/H1/M15), konfluensi level, "
            "pola candle terakhir, ATR/ADX, RSI/MACD, berita & kalender, dan DXY. "
            "Tentukan bias, regime, key levels, serta 2-3 skenario dengan probabilitas. "
            "Jika tidak ada edge jelas, bias=neutral dan confidence rendah. "
            "Narrative dalam bahasa Indonesia.\n\n"
            "WAJIB memakai key persis berikut (tanpa variasi, tanpa tambahan): "
            "bias, confidence, regime, narrative, timeframes{D1,H4,H1,M15}, "
            "key_levels{supports,resistances}, structure{trend,market_structure,momentum,volatility}, "
            "candles[{timeframe,pattern,direction,note}], "
            "fundamentals{usd_bias,news_risk,calendar_risk,macro_note}, "
            "scenarios[{trigger,direction,invalidation,target,probability}], sources[]."
        )
        images = chart_images if (self.config.vision and chart_images) else None
        try:
            result = self.llm.call_json(
                agent="research",
                model=self.config.model,
                system=RESEARCH_SYSTEM,
                user=user,
                schema=RESEARCH_SCHEMA,
                images=images,
                temperature=self.config.temperature,
                max_output_tokens=self.config.max_output_tokens,
                fallbacks=self.config.fallbacks,
                timeout=self.config.timeout_seconds,
            )
            brief = self.clean_brief(result.data or {}, symbol)
            if not brief.narrative:
                brief.narrative = (
                    f"Bias {brief.bias} dengan confidence {brief.confidence:.2f}. "
                    f"Regime {brief.regime}. Sumber: MT5 OHLC, berita RSS, kalender ekonomi."
                )
            if not brief.sources:
                brief.sources = ["MT5 OHLC", "RSS news", "ForexFactory calendar", "DXY proxy"]
            row = Brief(
                symbol=symbol,
                timeframe="H1",
                bias=brief.bias,
                confidence=brief.confidence,
                regime=brief.regime,
                narrative=brief.narrative,
                payload=brief.model_dump(),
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
                "Brief %s: bias=%s conf=%.2f regime=%s",
                symbol,
                brief.bias,
                brief.confidence,
                brief.regime,
            )
            return brief, row
        except (LLMError, Exception) as exc:  # noqa: BLE001
            log.exception("Research agent gagal untuk %s", symbol)
            brief = MarketBrief(
                symbol=symbol,
                bias="neutral",
                confidence=0.0,
                regime="unknown",
                narrative=f"Riset gagal: {exc}. Tidak ada sinyal; pipeline berhenti.",
                sources=["error"],
            )
            row = Brief(
                symbol=symbol,
                timeframe="H1",
                bias="neutral",
                confidence=0.0,
                regime="unknown",
                narrative=brief.narrative,
                payload=brief.model_dump(),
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
            return brief, row
