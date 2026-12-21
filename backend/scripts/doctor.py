"""Phase 0 health check: verify MT5 connectivity and symbol specs.

Run:
    .venv\\Scripts\\python.exe backend\\scripts\\doctor.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import DATA_DIR, target_symbols  # noqa: E402
from app.mt5_client import MT5Client, mt5  # noqa: E402
from app.utils import json_safe, utc_iso  # noqa: E402


def main() -> int:
    client = MT5Client()
    report: dict = {"generated_at": utc_iso(), "symbols": {}}
    try:
        client.connect()
    except Exception as exc:  # noqa: BLE001
        print(f"FATAL: {exc}")
        return 1

    report["version"] = json_safe(mt5.version()) if mt5 else None
    report["health"] = client.health()
    report["account"] = client.account_snapshot().model_dump()
    report["terminal"] = client.terminal_info()

    ok_all = True
    for symbol in target_symbols():
        resolved = client.resolve_symbol(symbol)
        entry: dict = {"requested": symbol, "resolved": resolved}
        if not resolved:
            entry["error"] = "symbol not found"
            ok_all = False
            report["symbols"][symbol] = entry
            continue

        spec = client.symbol_spec(symbol)
        tick = client.tick(resolved)
        entry["spec"] = spec.model_dump() if spec else None
        entry["tick"] = tick
        entry["spread_points"] = client.spread_points(resolved)
        entry["rates"] = {}
        for tf, count in (("D1", 120), ("H4", 200), ("H1", 200), ("M15", 200)):
            df = client.rates(symbol, tf, count)
            entry["rates"][tf] = {
                "rows": int(len(df)),
                "last": utc_iso(df.index[-1].to_pydatetime()) if len(df) else None,
            }
        if spec and tick:
            volume = spec.volume_min
            entry["margin_min_lot"] = client.calc_margin(
                "BUY", resolved, volume, float(tick["ask"])
            )
            entry["profit_1lot_10pips"] = client.calc_profit(
                "BUY", resolved, 1.0, float(tick["ask"]), float(tick["ask"]) + 0.0010
            )
            # order_check only validates, it does not send.
            price = float(tick["ask"])
            sl = price - 0.0020
            tp = price + 0.0040
            if spec.stops_level:
                min_d = spec.stops_level * spec.point
                if price - sl < min_d:
                    sl = price - min_d * 2
                if tp - price < min_d:
                    tp = price + min_d * 2
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": resolved,
                "volume": volume,
                "type": mt5.ORDER_TYPE_BUY,
                "price": price,
                "sl": round(sl, spec.digits),
                "tp": round(tp, spec.digits),
                "deviation": 10,
                "magic": 20261106,
                "comment": "doctor check",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            entry["order_check"] = client.order_check(request)
        report["symbols"][symbol] = entry

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out = DATA_DIR / "doctor_report.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    print("=" * 78)
    print("OTOTRADE MT5 - DOCTOR REPORT")
    print("=" * 78)
    print(f"Health       : {report['health']}")
    acc = report["account"]
    print(f"Account      : {acc.get('login')} / {acc.get('server')} / {acc.get('currency')}")
    print(f"Balance      : {acc.get('balance')}  Equity: {acc.get('equity')}")
    print(f"Trade allowed: {acc.get('trade_allowed')}  Mode: {acc.get('trade_mode')}")
    print("-" * 78)
    for symbol, entry in report["symbols"].items():
        if entry.get("error"):
            print(f"{symbol:10s} ERROR {entry['error']}")
            continue
        spec = entry.get("spec") or {}
        tick = entry.get("tick") or {}
        print(
            f"{symbol:10s} -> {entry['resolved']:12s} digits={spec.get('digits')} "
            f"point={spec.get('point')} spread={entry.get('spread_points')} "
            f"stops={spec.get('stops_level')} fill={spec.get('filling_mode')} "
            f"bid={tick.get('bid')} ask={tick.get('ask')}"
        )
        print(
            f"           vol min/step/max={spec.get('volume_min')}/{spec.get('volume_step')}/"
            f"{spec.get('volume_max')} margin_min={entry.get('margin_min_lot')} "
            f"rates={ {k: v['rows'] for k, v in entry.get('rates', {}).items()} }"
        )
        oc = entry.get("order_check") or {}
        print(f"           order_check retcode={oc.get('retcode')} margin={oc.get('margin')} comment={oc.get('comment')}")
    print("-" * 78)
    print(f"Report disimpan: {out}")
    return 0 if ok_all else 2


if __name__ == "__main__":
    raise SystemExit(main())
