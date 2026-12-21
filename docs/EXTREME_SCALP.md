# Extreme Scalp (FADE di ekstrem M1, emas)

Mesin sinyal tambahan untuk profil `quick_scalp`: `backend/app/extreme_scalp.py`.
**Mati secara default** (`risk.yaml -> quick_scalp.ex_enabled: 0`). Belum ada bukti edge.

## Cara kerja
Hanya XAUUSD, hanya bar M1 yang sudah tutup, hanya saat ranging (ADX M5 < 22).

| Kondisi | SELL | BUY |
|---|---|---|
| Ekstrem | high >= high 20 bar sebelumnya | low <= low 20 bar sebelumnya |
| Bollinger(20, 2) | high di atas band atas | low di bawah band bawah |
| RSI(7) | > 80 | < 20 |
| Penolakan | candle tutup kembali di bawah level high | tutup kembali di atas level low |
| Wick | wick atas >= 50% range | wick bawah >= 50% range |
| Anti-momentum | < 3 candle besar searah (body > 1.5 ATR) dalam 5 bar | idem |

Keluar: SL = ujung wick +/- 3 pip (skip bila > 25 pip, min 8 pip). TP = 0.8 x ATR M1,
dijepit 10-20 pip, dipendekkan ke tengah Bollinger bila lebih dekat. Break-even dan
time-stop memakai `quick_scalp.management_for` (set `time_stop_minutes: 7`,
`hard_time_stop_minutes: 10` bila dipakai). TP harus >= 4x spread.

## Cara menyalakan (demo/paper saja)
1. Backtest dulu: `.\.venv\Scripts\python.exe scripts\extreme_scalp_backtest.py --csv XAUUSD_M1.csv --all --spread-pips 2.5`
   dan syaratkan profit factor > 1.3 setelah spread.
2. Di `config/risk.yaml` blok `quick_scalp`: `ex_enabled: 1`. Restart backend.
3. `EXECUTION_MODE=paper`, `ALLOW_LIVE=false` tetap. Gerbang EV risk engine tetap berlaku.

## Batasan
- Statistik EV yang dipakai gerbang risk engine masih `quick_scalp.RESEARCH_STATS`
  (negatif). Itu sengaja konservatif: belum ada riset untuk mesin ini.
- Impas butuh winrate sekitar 70% pada TP 12 / SL 20 pip dengan spread 2.5 pip.
- Mode SAR (stop-and-reverse) tidak ada di mesin ini. Versi SAR/AUTO ada di
  `scripts/GoldScalper_Hybrid.mq5` (EA MQL5, belum dikompilasi) dan di
  `scripts/extreme_scalp_backtest.py`.
- Backtest per candle, bukan per tick; slippage tidak dimodelkan.
- Tes: `tests/test_extreme_scalp.py` (data sintetis, memverifikasi logika, bukan profitabilitas).
