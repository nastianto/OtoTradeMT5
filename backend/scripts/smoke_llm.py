"""Smoke-test the three OpenCode models without touching MT5.

Run:
    .venv\\Scripts\\python.exe backend\\scripts\\smoke_llm.py
    .venv\\Scripts\\python.exe backend\\scripts\\smoke_llm.py --telegram
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import get_agents_config  # noqa: E402
from app.llm import LLMClient  # noqa: E402
from app.telegram import TelegramNotifier  # noqa: E402
from app.utils import utc_iso  # noqa: E402

SCHEMA = {
    "type": "object",
    "properties": {
        "agent": {"type": "string"},
        "ok": {"type": "boolean"},
        "note": {"type": "string"},
    },
    "required": ["agent", "ok", "note"],
    "additionalProperties": False,
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--telegram", action="store_true", help="Kirim pesan tes Telegram")
    args = parser.parse_args()

    cfg = get_agents_config()
    llm = LLMClient()
    failures = 0
    print("=" * 74)
    print("OTOTRADE MT5 - LLM SMOKE TEST", utc_iso())
    print("=" * 74)
    for key in ("research", "manager", "executor"):
        agent = cfg.agents["research" if key == "research" else key]
        print(f"\n[{key}] model={agent.model} fallbacks={agent.fallbacks}")
        try:
            result = llm.call_json(
                agent=key,
                model=agent.model,
                system="You are a connectivity test. Answer with JSON only.",
                user=f'Return {{"agent":"{key}","ok":true,"note":"<one short sentence>"}}.',
                schema=SCHEMA,
                temperature=0.0,
                max_output_tokens=200,
                fallbacks=agent.fallbacks,
                timeout=120,
            )
            data = result.data or {}
            print(f"  -> model={result.model} duration={result.duration_ms}ms")
            print(f"  -> usage={result.usage}")
            print(f"  -> data={data}")
            if not data.get("ok"):
                failures += 1
                print("  !! model did not return ok=true")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"  !! FAILED: {exc}")

    print("\nBudget:", llm.budget_status())

    if args.telegram:
        tg = TelegramNotifier()
        print("\nTelegram health:", tg.health())
        print("Telegram test sent:", tg.send("✅ OtoTrade MT5 smoke test OK " + utc_iso()))

    print("\n" + "=" * 74)
    print("RESULT:", "OK" if failures == 0 else f"{failures} agent(s) failed")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
