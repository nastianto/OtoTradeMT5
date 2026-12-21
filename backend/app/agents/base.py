from __future__ import annotations

import logging
from typing import Any

from pydantic import ValidationError

from ..config import AgentConfig
from ..db import AgentRun
from ..llm import LLMClient, LLMResult
from ..schemas import MarketBrief, TradePlan
from ..utils import hash_text, json_dumps, truncate, utc_iso

log = logging.getLogger("ototrade.agents")


def clamp01(value: Any, default: float = 0.0) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return default


def _f(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _pick(data: dict, *keys: str) -> Any:
    """Return the first present, non-empty value among alias keys."""
    for key in keys:
        value = data.get(key)
        if value is not None and value != "" and value != [] and value != {}:
            return value
    return None


_CONFIDENCE_WORDS = {
    "very low": 0.15,
    "low": 0.3,
    "medium": 0.5,
    "moderate": 0.55,
    "high": 0.75,
    "very high": 0.85,
}

_BIAS_ALIASES = {
    "bull": "bullish",
    "long": "bullish",
    "buy": "bullish",
    "bullish bias": "bullish",
    "bear": "bearish",
    "short": "bearish",
    "sell": "bearish",
    "bearish bias": "bearish",
    "range": "neutral",
    "flat": "neutral",
    "sideways": "neutral",
    "mixed": "neutral",
    "unknown": "neutral",
}


class BaseAgent:
    def __init__(self, key: str, config: AgentConfig, llm: LLMClient) -> None:
        self.key = key
        self.config = config
        self.llm = llm

    # ------------------------------------------------------------------ record
    def record(
        self,
        session,
        *,
        symbol: str,
        result: LLMResult | None,
        status: str = "ok",
        error: str = "",
        request_text: str = "",
        response_text: str = "",
    ) -> AgentRun:
        usage = (result.usage if result else {}) or {}
        cost = usage.get("cost")
        if cost is None:
            cost = (usage.get("opencode") or {}).get("allowance", 0) or 0
        run = AgentRun(
            agent=self.key,
            symbol=symbol,
            model=(result.model if result else self.config.model),
            status=status,
            input_tokens=int(usage.get("input_tokens", 0) or 0),
            output_tokens=int(usage.get("output_tokens", 0) or 0),
            reasoning_tokens=int((usage.get("output_tokens_details") or {}).get("reasoning_tokens", 0) or 0),
            cost=float(cost or 0),
            duration_ms=int(result.duration_ms if result else 0),
            error=error[:4000],
            request_text=truncate(request_text, 60_000),
            response_text=truncate(response_text or (result.text if result else ""), 60_000),
        )
        session.add(run)
        return run

    # ------------------------------------------------------------------ sanitisers
    def clean_brief(self, data: dict, symbol: str) -> MarketBrief:
        data = dict(data or {})
        # Models occasionally invent key names (bias_, confidence_, multi_timeframe,
        # patterns_recent, ...). Normalise trailing underscores and map aliases back
        # onto the schema before validation so a good brief is not discarded just
        # because of a label mismatch.
        normalised: dict = {}
        for key, value in data.items():
            name = str(key).strip()
            if not name.endswith("_"):
                normalised.setdefault(name, value)
        for key, value in data.items():
            normalised.setdefault(str(key).strip().rstrip("_"), value)
        aliases = {
            "bias": ("bias", "market_bias", "directional_bias", "trend_bias", "outlook"),
            "confidence": ("confidence", "confidence_score", "bias_confidence", "conf", "conviction"),
            "regime": ("regime", "market_regime", "state"),
            "narrative": ("narrative", "narrative_id", "narrative_text", "summary", "analysis"),
            "timeframes": ("timeframes", "multi_timeframe", "tf_analysis", "mtf"),
            "key_levels": ("key_levels", "levels", "levels_map"),
            "structure": ("structure", "market_structure"),
            "indicators": ("indicators", "technical_indicators"),
            "candles": ("candles", "patterns_recent", "patterns", "candle_patterns"),
            "fundamentals": ("fundamentals", "fundamental", "macro"),
            "scenarios": ("scenarios", "scenario", "outlook_scenarios"),
            "sources": ("sources", "source"),
        }
        for target, keys in aliases.items():
            value = _pick(normalised, *keys)
            if value is not None:
                data[target] = value
        data["symbol"] = symbol
        data.setdefault("as_of", utc_iso())
        bias = str(data.get("bias", "neutral")).lower().strip()
        if bias in _BIAS_ALIASES:
            bias = _BIAS_ALIASES[bias]
        elif "bull" in bias:
            bias = "bullish"
        elif "bear" in bias:
            bias = "bearish"
        elif any(word in bias for word in ("neutral", "range", "sideways", "flat")):
            bias = "neutral"
        if bias not in ("bullish", "bearish", "neutral"):
            bias = "neutral"
        data["bias"] = bias
        confidence = data.get("confidence")
        if confidence is None:
            level = str(data.get("confidence_level") or "").lower().strip()
            confidence = _CONFIDENCE_WORDS.get(level, 0.0)
        elif isinstance(confidence, str):
            raw_conf = confidence.lower().strip()
            try:
                value = float(raw_conf.rstrip("%"))
                confidence = value / 100 if raw_conf.endswith("%") else value
            except ValueError:
                confidence = _CONFIDENCE_WORDS.get(raw_conf, 0.0)
        data["confidence"] = clamp01(confidence, 0.0)
        for key in ("timeframes", "key_levels", "structure", "indicators", "fundamentals"):
            if not isinstance(data.get(key), dict):
                data[key] = {}
        for key in ("candles", "scenarios", "sources"):
            if not isinstance(data.get(key), list):
                data[key] = []
        # key_levels must be {name: [float, ...]}; models sometimes emit ranges
        # ("4082-4146") or scalars, which would fail validation for the whole brief.
        # If the model split them into supports_/resistances_, reassemble them.
        if not data["key_levels"]:
            supports = _pick(normalised, "supports", "support")
            resistances = _pick(normalised, "resistances", "resistance")
            if supports is not None or resistances is not None:
                data["key_levels"] = {
                    "supports": supports or [],
                    "resistances": resistances or [],
                }
        clean_levels: dict[str, list[float]] = {}
        for name, values in (data.get("key_levels") or {}).items():
            if isinstance(values, dict):
                continue
            if not isinstance(values, (list, tuple)):
                values = [values]
            numbers = [num for num in (_f(item) for item in values) if num is not None]
            if numbers:
                clean_levels[str(name)] = numbers
        data["key_levels"] = clean_levels
        # Some models return the macro block as separate top-level fields.
        if not data["fundamentals"]:
            macro = {
                "bias_reason": normalised.get("bias_reason") or "",
                "news_summary": normalised.get("news_summary") or "",
                "risk_events": normalised.get("risk_events") or [],
                "dxy": normalised.get("dxy") or {},
                "invalidation": normalised.get("invalidation") or {},
            }
            data["fundamentals"] = {k: v for k, v in macro.items() if v}
        # Keep only scenario objects.
        clean_scenarios = []
        for item in data["scenarios"]:
            if isinstance(item, dict):
                clean_scenarios.append(item)
        data["scenarios"] = clean_scenarios
        try:
            return MarketBrief.model_validate(data)
        except ValidationError as exc:
            log.warning("MarketBrief validation error: %s", exc)
            data["bias"] = "neutral"
            data["confidence"] = min(0.3, data["confidence"])
            return MarketBrief.model_validate(data)

    def clean_plan(self, data: dict, symbol: str, context: dict | None = None) -> TradePlan:
        data = dict(data or {})
        data["symbol"] = symbol
        # Penanda mode uji tidak boleh datang dari output LLM; orchestrator
        # menetapkannya sendiri hanya saat mode demo_permissive benar-benar aktif.
        data["strategy_mode"] = ""
        decision = str(data.get("decision", "NO_TRADE")).upper().strip()
        decision = {"LONG": "BUY", "SHORT": "SELL", "HOLD": "WAIT", "NONE": "NO_TRADE",
                    "BUY_LIMIT": "BUY", "SELL_LIMIT": "SELL"}.get(decision, decision)
        if decision not in ("BUY", "SELL", "WAIT", "NO_TRADE"):
            decision = "NO_TRADE"
        data["decision"] = decision
        data["confidence"] = clamp01(data.get("confidence"), 0.0)
        entry_type = str(data.get("entry_type", "market")).lower().strip()
        data["entry_type"] = entry_type if entry_type in ("market", "limit") else "market"
        data["entry_price"] = _f(data.get("entry_price"))
        data["stop_loss"] = _f(data.get("stop_loss"))
        zone = data.get("entry_zone") or []
        if isinstance(zone, (int, float)):
            zone = [float(zone)]
        data["entry_zone"] = [float(x) for x in zone if _f(x) is not None][:2]
        tps = data.get("take_profits") or []
        clean_tps: list[dict] = []
        for idx, item in enumerate(tps):
            if isinstance(item, (int, float)):
                clean_tps.append({"price": float(item), "percent": 50.0 if idx == 0 else 50.0})
            elif isinstance(item, dict):
                price = _f(item.get("price") or item.get("tp"))
                if price is not None:
                    clean_tps.append({"price": price, "percent": _f(item.get("percent")) or 50.0})
        data["take_profits"] = clean_tps
        if not isinstance(data.get("management"), dict):
            data["management"] = {}
        # Reject incomplete directional plans early; risk engine will also check.
        if decision in ("BUY", "SELL"):
            if not data["stop_loss"] or not clean_tps:
                data["decision"] = "NO_TRADE"
                data["rationale"] = (
                    (data.get("rationale") or "") + " [dibatalkan: SL/TP tidak lengkap]"
                ).strip()
        try:
            plan = TradePlan.model_validate(data)
        except ValidationError as exc:
            log.warning("TradePlan validation error: %s", exc)
            data["decision"] = "NO_TRADE"
            plan = TradePlan.model_validate(data)
        return plan

    @staticmethod
    def prompt_payload(value: Any, limit: int = 45_000) -> str:
        text = json_dumps(value, indent=1)
        if len(text) > limit:
            text = text[: limit - 40] + "\n... [dipotong karena batas konteks]"
        return text

    @staticmethod
    def payload_hash(value: Any) -> str:
        return hash_text(json_dumps(value))
