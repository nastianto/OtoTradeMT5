"""CLI replikasi backtest hipotetis (>=300 trade).

Jalankan:
  .\\.venv\\Scripts\\python.exe scripts\\backtest_replication.py --trades 400

Bila folder data/ berisi CSV OHLC, CSV dipakai untuk replay
sederhana. Bila tidak ada (kondisi saat ini), dipakai simulasi
hipotetis nol-drift yang dilabeli secara eksplisit -- bukan
klaim replay data pasar nyata. Seed tidak diubah-ubah sampai
hasil bagus.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.backtest import DEFAULT_SEED, find_data_csvs, replay_close_csv, simulate_hypothetical_trades  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Replikasi backtest hipotetis OtoTrade MT5")
    ap.add_argument("--trades", type=int, default=400)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--equity", type=float, default=11.26)
    ap.add_argument("--output", default="docs/BACKTEST_REPORT.md")
    args = ap.parse_args()

    csvs = find_data_csvs(ROOT / "data")
    if csvs:
        result = replay_close_csv(csvs[0], max_trades=args.trades)
        result["csv_files_found"] = [str(p) for p in csvs]
    else:
        result = simulate_hypothetical_trades(
            n_trades=max(300, int(args.trades)),
            seed=int(args.seed),
            equity=float(args.equity),
        )
        result["csv_files_found"] = []

    out = ROOT / args.output
    out.parent.mkdir(parents=True, exist_ok=True)
    verdict = (
        "EV setelah biaya POSITIF pada simulasi nol-drift ini perlu diperlakukan "
        "hati-hati (bukan bukti edge pasar nyata)."
        if float(result.get("ev_r_after_cost", 0.0)) > 0
        else "EV setelah biaya TIDAK positif: JANGAN aktifkan trading apa pun. "
        "Pertahankan paused/paper dan usulkan penyesuaian sebelum sampel baru."
    )
    md = f"""# Laporan Backtest Hipotetis - OtoTrade MT5

Mode: `{result.get('mode')}` | Seed: {result.get('seed')} | Biaya: {result.get('cost_r')}R/trade

{result.get('assumptions', 'Replay CSV OHLC dari folder data/.')}

## Angka

| Metrik | Nilai |
|---|---|
| Jumlah trade hipotetis | {result.get('n_trades')} |
| Win rate | {float(result.get('win_rate', 0)) * 100:.2f}% ({result.get('wins')} win / {result.get('losses')} loss) |
| Avg R setelah biaya | {result.get('avg_r_after_cost')}R |
| EV per trade setelah biaya | {result.get('ev_r_after_cost')}R |
| Avg R kotor sebelum biaya | {result.get('avg_r_gross_before_cost')}R |
| Total R setelah biaya | {result.get('total_r_after_cost')}R |
| Max drawdown | {result.get('max_drawdown_r')}R ({result.get('max_drawdown_pct_at_grade_b_risk')}% pada risiko grade B 0.75%) |
| BE tercapai | {result.get('breakeven_done_count')} trade |
| Partial tercapai | {result.get('partial_done_count')} trade |
| Penolakan sizing pada equity uji ${args.equity} | {json.dumps(result.get('sizing_rejections_at_tested_equity', {}), sort_keys=True)} |
| Skenario sizing per jenis akun | {json.dumps(result.get('sizing_scenarios', []), sort_keys=True)} |

Alasan keluar: {json.dumps(result.get('exit_reasons', {}), sort_keys=True)}

## Kesimpulan

{verdict}

Batasan: simulasi nol-drift berasumsi setup sudah lolos tahap 1-5
dan tidak membuktikan keunggulan apa pun terhadap pasar nyata.
Backtest bukan jaminan masa depan; slippage dan spread broker
bisa lebih buruk. Bot tetap paused sampai owner memutuskan sendiri.

## JSON mentah

```json
{json.dumps(result, indent=2, sort_keys=True)}
```
"""
    out.write_text(md, encoding="utf-8")
    print(json.dumps(result, indent=2, sort_keys=True))
    print(f"Report written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
