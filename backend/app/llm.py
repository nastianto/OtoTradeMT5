from __future__ import annotations

import json
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from .config import DATA_DIR, get_settings
from .utils import hash_text, json_dumps, utc_iso

log = logging.getLogger("ototrade.llm")


class LLMError(RuntimeError):
    pass


class LLMBudgetExceeded(LLMError):
    pass


@dataclass
class LLMResult:
    text: str
    data: dict[str, Any] | None
    model: str
    usage: dict[str, Any] = field(default_factory=dict)
    duration_ms: int = 0
    raw: dict[str, Any] = field(default_factory=dict)


def extract_output_text(payload: dict) -> str:
    if not payload:
        return ""
    if isinstance(payload.get("output_text"), str):
        return payload["output_text"]
    parts: list[str] = []
    for item in payload.get("output", []) or []:
        if item.get("type") == "message":
            for content in item.get("content", []) or []:
                if content.get("type") == "output_text":
                    parts.append(content.get("text", ""))
        elif item.get("type") == "output_text":
            parts.append(item.get("text", ""))
    return "\n".join(p for p in parts if p).strip()


_SMART_QUOTES = {
    "\u201c": '"',
    "\u201d": '"',
    "\u2018": "'",
    "\u2019": "'",
}


def _normalise_quotes(text: str) -> str:
    for src, dst in _SMART_QUOTES.items():
        text = text.replace(src, dst)
    return text


def _strip_trailing_commas(text: str) -> str:
    """Remove commas that directly precede a closing brace/bracket."""
    return re.sub(r",(\s*[}\]])", r"\1", text)


def _extract_object(text: str) -> str:
    """Return the first balanced top-level {...} block, or the tail if truncated."""
    start = text.find("{")
    if start < 0:
        return ""
    depth = 0
    in_string = False
    escape = False
    for idx in range(start, len(text)):
        ch = text[idx]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : idx + 1]
    return text[start:]


def _close_json(text: str) -> str:
    """Best-effort close of a truncated JSON payload (strings + brackets)."""
    stack: list[str] = []
    in_string = False
    escape = False
    for ch in text:
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch in "{[":
            stack.append(ch)
        elif ch in "}]":
            if stack:
                stack.pop()
    out = text.rstrip()
    if in_string:
        if out.endswith("\\"):
            out = out[:-1]
        out += '"'
    out = re.sub(r"[,:\s]+$", "", out)
    for opener in reversed(stack):
        out += "}" if opener == "{" else "]"
    return out


def _last_separator(text: str) -> int:
    """Index of the last comma that sits outside a JSON string."""
    in_string = False
    escape = False
    last = -1
    for idx, ch in enumerate(text):
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == ",":
            last = idx
    return last


def _trim_variants(text: str, max_cuts: int = 12) -> list[str]:
    """Drop trailing incomplete fields until the prefix becomes parseable."""
    out: list[str] = []
    current = text
    for _ in range(max_cuts):
        cut = _last_separator(current)
        if cut <= 0:
            break
        current = current[:cut]
        out.append(_close_json(current))
    return out


def parse_json_text(text: str) -> dict[str, Any]:
    """Parse a JSON object from LLM output, tolerating common model defects.

    Handles markdown fences, prose around the object, trailing commas, smart
    quotes and truncated output (missing closing quote/brackets).
    """
    text = (text or "").strip()
    if not text:
        raise ValueError("Respons kosong")
    # strip markdown fences
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S | re.I)
    if fence:
        text = fence.group(1).strip()

    sources = [text]
    extracted = _extract_object(text)
    if extracted and extracted != text:
        sources.append(extracted)

    variants: list[str] = []
    for base in sources:
        for candidate in (
            base,
            _strip_trailing_commas(base),
            _normalise_quotes(base),
            _strip_trailing_commas(_normalise_quotes(base)),
        ):
            if candidate not in variants:
                variants.append(candidate)

    for base in list(variants):
        closed = _close_json(base)
        if closed not in variants:
            variants.append(closed)

    for base in list(variants):
        for trimmed in _trim_variants(_strip_trailing_commas(base)):
            if trimmed not in variants:
                variants.append(trimmed)

    last_error: Exception | None = None
    for candidate in variants:
        try:
            value = json.loads(candidate)
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = exc
            continue
        if not isinstance(value, dict):
            last_error = ValueError("JSON bukan object")
            continue
        return value
    raise ValueError(f"JSON tidak dapat diparse: {last_error}")


class LLMClient:
    """OpenCode Responses API client with retries, fallbacks and audit logging."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._lock = threading.Lock()
        self._day: date | None = None
        self._calls_today = 0
        self._input_tokens_today = 0
        self._output_tokens_today = 0
        self._cost_today = 0.0
        self.session_id = self.settings.opencode_session_id or (
            "ototrade-" + hash_text(self.settings.opencode_api_key)[:20]
        )
        self._client = httpx.Client(
            timeout=httpx.Timeout(180.0, connect=20.0),
            headers={
                "user-agent": self.settings.opencode_user_agent,
                "authorization": f"Bearer {self.settings.opencode_api_key}",
                "x-opencode-session": self.session_id,
            },
        )

    # ------------------------------------------------------------------ budget
    def _roll_day(self) -> None:
        today = date.today()
        if self._day != today:
            self._day = today
            self._calls_today = 0
            self._input_tokens_today = 0
            self._output_tokens_today = 0
            self._cost_today = 0.0

    def reset_today(self) -> None:
        with self._lock:
            self._day = date.today()
            self._calls_today = 0
            self._input_tokens_today = 0
            self._output_tokens_today = 0
            self._cost_today = 0.0

    def budget_status(self) -> dict:
        with self._lock:
            self._roll_day()
            return {
                "calls_today": self._calls_today,
                "max_calls_per_day": self.settings.max_llm_calls_per_day,
                "input_tokens_today": self._input_tokens_today,
                "output_tokens_today": self._output_tokens_today,
                "cost_today": self._cost_today,
            }

    def _reserve_call(self) -> None:
        with self._lock:
            self._roll_day()
            if self._calls_today >= self.settings.max_llm_calls_per_day:
                raise LLMBudgetExceeded(
                    f"Batas LLM harian tercapai ({self.settings.max_llm_calls_per_day})"
                )
            self._calls_today += 1

    def _record_usage(self, usage: dict) -> None:
        with self._lock:
            self._input_tokens_today += int(usage.get("input_tokens", 0) or 0)
            self._output_tokens_today += int(usage.get("output_tokens", 0) or 0)
            cost = usage.get("cost")
            if cost is None:
                cost = (usage.get("opencode") or {}).get("allowance", 0) or 0
            try:
                self._cost_today += float(cost or 0)
            except (TypeError, ValueError):
                pass

    # ------------------------------------------------------------------ http
    def _post(self, payload: dict, timeout: int = 180) -> dict:
        url = f"{self.settings.opencode_base_url.rstrip('/')}/responses"
        last_error: Exception | None = None
        for attempt in range(4):
            try:
                response = self._client.post(url, json=payload, timeout=timeout)
                if response.status_code == 200:
                    return response.json()
                body = response.text[:1000]
                if response.status_code == 429 and "usage limit" in body.lower():
                    raise LLMError(f"HTTP {response.status_code}: {body}")
                if response.status_code in (429, 500, 502, 503, 504):
                    last_error = LLMError(f"HTTP {response.status_code}: {body}")
                    time.sleep(1.5 * (2**attempt))
                    continue
                raise LLMError(f"HTTP {response.status_code}: {body}")
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                time.sleep(1.5 * (2**attempt))
        raise LLMError(f"LLM request gagal setelah retry: {last_error}")

    def _payload(
        self,
        model: str,
        system: str,
        user: str,
        *,
        schema: dict | None,
        images: list[bytes] | None,
        temperature: float,
        max_output_tokens: int,
    ) -> dict:
        content: list[dict[str, Any]] = [{"type": "input_text", "text": user}]
        for idx, image in enumerate(images or []):
            import base64

            content.append(
                {
                    "type": "input_image",
                    "image_url": f"data:image/png;base64,{base64.b64encode(image).decode()}",
                }
            )
        payload: dict[str, Any] = {
            "model": model,
            "input": [{"role": "user", "content": content}],
            "max_output_tokens": max(16, int(max_output_tokens)),
        }
        if system:
            payload["instructions"] = system
        if temperature is not None:
            payload["temperature"] = float(temperature)
        if schema:
            payload["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": "result",
                    "schema": schema,
                    "strict": False,
                }
            }
        return payload

    # ------------------------------------------------------------------ public
    def call_json(
        self,
        *,
        agent: str,
        model: str,
        system: str,
        user: str,
        schema: dict | None = None,
        images: list[bytes] | None = None,
        temperature: float = 0.2,
        max_output_tokens: int = 4000,
        fallbacks: list[str] | None = None,
        timeout: int = 150,
    ) -> LLMResult:
        self._reserve_call()
        models = [model, *(fallbacks or [])]
        last_error: Exception | None = None
        started = time.time()
        for candidate in models:
            candidate_images = images
            payload = self._payload(
                candidate,
                system,
                user,
                schema=schema,
                images=candidate_images,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )
            try:
                raw = self._post(payload, timeout=timeout)
            except LLMError as exc:
                # Text-only models reject image input with a 400. Retry the same
                # candidate without the chart instead of burning the fallback.
                if images and "text input only" in str(exc).lower():
                    log.info("Model %s text-only; ulangi tanpa gambar", candidate)
                    candidate_images = None
                    payload = self._payload(
                        candidate,
                        system,
                        user,
                        schema=schema,
                        images=None,
                        temperature=temperature,
                        max_output_tokens=max_output_tokens,
                    )
                    try:
                        raw = self._post(payload, timeout=timeout)
                    except LLMError as exc2:
                        last_error = exc2
                        log.warning("LLM %s gagal (%s), coba fallback", candidate, exc2)
                        continue
                elif "response_format" in str(exc).lower() or "structured" in str(exc).lower():
                    # Model doesn't support json_schema; retry in text mode.
                    log.info("Model %s tidak mendukung response_format; ulangi mode teks", candidate)
                    payload = self._payload(
                        candidate,
                        system,
                        user,
                        schema=None,
                        images=candidate_images,
                        temperature=temperature,
                        max_output_tokens=max_output_tokens,
                    )
                    try:
                        raw = self._post(payload, timeout=timeout)
                    except LLMError as exc2:
                        last_error = exc2
                        log.warning("LLM %s gagal (%s), coba fallback", candidate, exc2)
                        continue
                else:
                    last_error = exc
                    log.warning("LLM %s gagal (%s), coba fallback", candidate, exc)
                    continue
            text = extract_output_text(raw)
            usage = raw.get("usage") or {}
            self._record_usage(usage)
            duration = int((time.time() - started) * 1000)
            data = None
            if schema is not None:
                if not text.strip():
                    # Reasoning consumed the whole budget; repair call would also
                    # return nothing, so move straight to the next fallback.
                    self._write_log(agent, candidate, payload, raw, text)
                    last_error = LLMError(f"Respons kosong dari {candidate}")
                    log.warning(
                        "LLM %s mengembalikan teks kosong (max_output_tokens=%s), coba fallback",
                        candidate,
                        max_output_tokens,
                    )
                    continue
                try:
                    data = parse_json_text(text)
                except Exception as exc:  # noqa: BLE001
                    log.warning("JSON invalid dari %s: %s", candidate, exc)
                    # One repair attempt without schema (some models add prose).
                    try:
                        repair_user = (
                            f"{user}\n\nRespons sebelumnya tidak valid: {exc}.\n"
                            "Kembalikan HANYA objek JSON valid sesuai schema, tanpa markdown."
                        )
                        raw2 = self._post(
                            self._payload(
                                candidate,
                                system,
                                repair_user,
                                schema=schema,
                                images=candidate_images,
                                temperature=temperature,
                                max_output_tokens=max_output_tokens,
                            ),
                            timeout=timeout,
                        )
                        text2 = extract_output_text(raw2)
                        if not text2.strip():
                            raise LLMError(f"Repair kosong dari {candidate}")
                        data = parse_json_text(text2)
                        raw = raw2
                        text = text2
                        self._record_usage(raw2.get("usage") or {})
                        duration = int((time.time() - started) * 1000)
                    except Exception as exc2:  # noqa: BLE001
                        self._write_log(agent, candidate, payload, raw, text)
                        last_error = exc2
                        continue
            self._write_log(agent, candidate, payload, raw, text)
            return LLMResult(
                text=text,
                data=data,
                model=candidate,
                usage=usage,
                duration_ms=duration,
                raw=raw,
            )
        raise LLMError(f"Semua model gagal untuk {agent}: {last_error}")

    def call_text(
        self,
        *,
        agent: str,
        model: str,
        system: str,
        user: str,
        temperature: float = 0.2,
        max_output_tokens: int = 1200,
        fallbacks: list[str] | None = None,
        timeout: int = 120,
    ) -> LLMResult:
        self._reserve_call()
        last_error: Exception | None = None
        started = time.time()
        for candidate in [model, *(fallbacks or [])]:
            payload = self._payload(
                candidate,
                system,
                user,
                schema=None,
                images=None,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )
            try:
                raw = self._post(payload, timeout=timeout)
            except LLMError as exc:
                last_error = exc
                continue
            text = extract_output_text(raw)
            usage = raw.get("usage") or {}
            self._record_usage(usage)
            self._write_log(agent, candidate, payload, raw, text)
            return LLMResult(
                text=text,
                data=None,
                model=candidate,
                usage=usage,
                duration_ms=int((time.time() - started) * 1000),
                raw=raw,
            )
        raise LLMError(f"Semua model gagal untuk {agent}: {last_error}")

    def _write_log(self, agent: str, model: str, request: dict, response: dict, text: str) -> None:
        try:
            stamp = utc_iso().replace(":", "-").replace(".", "-")
            path = DATA_DIR / "llm_logs" / f"{stamp}-{agent}.json"
            path.write_text(
                json_dumps(
                    {
                        "agent": agent,
                        "model": model,
                        "request": request,
                        "response": response,
                        "text": text,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        except Exception:  # noqa: BLE001
            log.exception("Gagal menulis log LLM")
