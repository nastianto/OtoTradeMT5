# Laporan Backtest Hipotetis - OtoTrade MT5

Mode: `hypothetical_zero_drift_random_walk` | Seed: 20261206 | Biaya: 0.1R/trade

Setup hipotetis diasumsikan sudah lolos tahap 1-5; path harga random walk nol-drift (tidak ada edge yang diasumsikan); manajemen BE/partial/trailing/time-stop sesuai spec; biaya spread 0.10R per trade; sizing dibandingkan pada skenario standar USD 11.26 vs cent USC 1126.

## Angka

| Metrik | Nilai |
|---|---|
| Jumlah trade hipotetis | 400 |
| Win rate | 39.50% (158 win / 242 loss) |
| Avg R setelah biaya | -0.111562R |
| EV per trade setelah biaya | -0.111562R |
| Avg R kotor sebelum biaya | -0.011562R |
| Total R setelah biaya | -44.6248R |
| Max drawdown | 46.6336R (34.9752% pada risiko grade B 0.75%) |
| BE tercapai | 111 trade |
| Partial tercapai | 75 trade |
| Penolakan sizing pada equity uji $11.26 | {"min_lot_risk_too_high": 400} |
| Skenario sizing per jenis akun | [{"accepted": 0, "account_kind": "standard", "checked": 400, "currency": "USD", "equity": 11.26, "name": "standard_usd", "pip_value_per_lot": 10.0, "rejected_total": 400, "rejections": {"min_lot_risk_too_high": 400}}, {"accepted": 400, "account_kind": "cent", "checked": 400, "currency": "USC", "equity": 1126.0, "name": "cent_usc", "pip_value_per_lot": 10.0, "rejected_total": 0, "rejections": {}}] |

Alasan keluar: {"hard_time_stop": 44, "sl_or_be_exit": 36, "time_stop": 315, "tp_final": 5}

## Kesimpulan

EV setelah biaya TIDAK positif: JANGAN aktifkan trading apa pun. Pertahankan paused/paper dan usulkan penyesuaian sebelum sampel baru.

Batasan: simulasi nol-drift berasumsi setup sudah lolos tahap 1-5
dan tidak membuktikan keunggulan apa pun terhadap pasar nyata.
Backtest bukan jaminan masa depan; slippage dan spread broker
bisa lebih buruk. Bot tetap paused sampai owner memutuskan sendiri.

## JSON mentah

```json
{
  "assumptions": "Setup hipotetis diasumsikan sudah lolos tahap 1-5; path harga random walk nol-drift (tidak ada edge yang diasumsikan); manajemen BE/partial/trailing/time-stop sesuai spec; biaya spread 0.10R per trade; sizing dibandingkan pada skenario standar USD 11.26 vs cent USC 1126.",
  "avg_r_after_cost": -0.111562,
  "avg_r_gross_before_cost": -0.011562,
  "breakeven_done_count": 111,
  "cost_r": 0.1,
  "csv_files_found": [],
  "drift_r_per_minute": 0.0,
  "ev_r_after_cost": -0.111562,
  "exit_reasons": {
    "hard_time_stop": 44,
    "sl_or_be_exit": 36,
    "time_stop": 315,
    "tp_final": 5
  },
  "losses": 242,
  "max_drawdown_pct_at_grade_b_risk": 34.9752,
  "max_drawdown_peak_trade": 10,
  "max_drawdown_r": 46.6336,
  "max_drawdown_trough_trade": 392,
  "mode": "hypothetical_zero_drift_random_walk",
  "n_trades": 400,
  "partial_done_count": 75,
  "pip_value_assumption": "Skenario hipotetis menyatakan pip_value_per_lot eksplisit per skenario (standar 10 USD/lot/pip; cent 10 USC/lot/pip). Live sizing mengukur dari trade_tick_value/trade_tick_size broker dan fail-closed bila kosong.",
  "seed": 20261206,
  "sizing_checked": 400,
  "sizing_rejections_at_tested_equity": {
    "min_lot_risk_too_high": 400
  },
  "sizing_scenarios": [
    {
      "accepted": 0,
      "account_kind": "standard",
      "checked": 400,
      "currency": "USD",
      "equity": 11.26,
      "name": "standard_usd",
      "pip_value_per_lot": 10.0,
      "rejected_total": 400,
      "rejections": {
        "min_lot_risk_too_high": 400
      }
    },
    {
      "accepted": 400,
      "account_kind": "cent",
      "checked": 400,
      "currency": "USC",
      "equity": 1126.0,
      "name": "cent_usc",
      "pip_value_per_lot": 10.0,
      "rejected_total": 0,
      "rejections": {}
    }
  ],
  "step_std_r": 0.15,
  "tested_equity_usd": 11.26,
  "total_r_after_cost": -44.6248,
  "win_rate": 0.395,
  "wins": 158
}
```
