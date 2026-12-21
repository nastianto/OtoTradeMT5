# Uji Riset Terisolasi: Strategi Tren H1 (Pullback EMA)

> **DIGANTIKAN (21 Des 2026):** diulang pada data panjang dengan 4.019 setup (M5) dan 8.686 setup (M15, 4,3 tahun): 10 dari 10 sel tetap rugi setelah biaya. Lihat `docs/analisis_trend_orb_long.md`.

Run: 2026-12-06T17:02:36.049521+00:00 | Data: H1 20000 + M5/M1 50000 bar per simbol aktif (13 simbol: EURUSD, GBPUSD, USDJPY, XAUUSD, AUDUSD, USDCAD, NZDUSD, EURJPY, GBPJPY, XAGUSD, US500, US30, DE40).

> **PERINGATAN MULTIPLE TESTING:** grid ini menguji 10 sel (RR 1.5/2.0/3.0 × time stop 2/4/8 jam + trailing). Sel terbaik apa pun hanya **hipotesis untuk uji forward**, bukan bukti. Tidak ada pemenang yang dipilih dan config live tidak diubah berdasarkan laporan ini.

## Hipotesis terpreregistrasi (dibekukan sebelum dijalankan)

- Bias H1 BUY: close > EMA50 H1 dan EMA20 > EMA50 dan (struktur HH+HL 20 bar H1 terakhir atau ADX H1 > 20); SELL kebalikannya. Struktur halves: high/low separuh kedua vs separuh pertama.
- Pullback: bar M5 menyentuh zona EMA20–EMA50 H1 (BUY: low ≤ EMA20 dan ≥ EMA50−0.25·ATR_H1; SELL cermin), lalu bar M5 berikutnya/se-lanjut close searah tren dan menembus high/low bar sebelumnya.
- Anti-chase: |entry − EMA20 H1| ≤ 1.5·ATR H1. Entry pada open bar M1 berikutnya.
- Stop: di balik swing ekstrem M5 20 bar terakhir (low BUY / high SELL), jarak minimal 0.8·ATR H1 (dilebarkan) dan maksimal 1.5·ATR H1 (di luar itu setup ditolak).
- Sesi London/New York saja; spread dari kolom spread historis bar M5; tanpa averaging (satu sampel per simbol selama jendela 8 jam). News blackout 30 menit **tidak dapat direplay historis** dari sumber yang tersedia — diperlakukan lolos, sehingga jumlah trade adalah batas atas.
- Grid: RR 1.5/2.0/3.0 × time stop 2/4/8 jam (SL tetap 1R, keluar close horizon) plus trailing ATR 2× setelah 1R (tanpa TP tetap, time stop luar 8 jam). SL didahulukan bila sama-sama kena dalam satu bar M1.
- Biaya = spread_pips/sl_pips; uji ketahanan memakai biaya dua kali lipat.

## Cakupan data

| Simbol | TF | Diminta | Aktual | Pertama | Terakhir | Sumber |
|---|---|---|---|---|---|---|
| EURUSD | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| EURUSD | M5 | 50000 | 50000 | 2026-03-26T18:40:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| EURUSD | M1 | 50000 | 50000 | 2026-10-15T17:34:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| GBPUSD | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| GBPUSD | M5 | 50000 | 50000 | 2026-03-26T18:35:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| GBPUSD | M1 | 50000 | 50000 | 2026-10-15T17:29:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| USDJPY | H1 | 20000 | 20000 | 2023-07-28T04:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| USDJPY | M5 | 50000 | 50000 | 2026-03-26T18:35:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| USDJPY | M1 | 50000 | 50000 | 2026-10-15T17:31:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| XAUUSD | H1 | 20000 | 20000 | 2023-07-19T23:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| XAUUSD | M5 | 50000 | 50000 | 2026-03-24T05:50:00+00:00 | 2026-12-04T23:50:00+00:00 | cache |
| XAUUSD | M1 | 50000 | 50000 | 2026-10-15T08:45:00+00:00 | 2026-12-04T23:54:00+00:00 | cache |
| AUDUSD | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| AUDUSD | M5 | 50000 | 50000 | 2026-03-26T18:30:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| AUDUSD | M1 | 50000 | 50000 | 2026-10-15T17:37:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| USDCAD | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| USDCAD | M5 | 50000 | 50000 | 2026-03-26T18:35:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| USDCAD | M1 | 50000 | 50000 | 2026-10-15T17:32:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| NZDUSD | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| NZDUSD | M5 | 50000 | 50000 | 2026-03-26T18:40:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| NZDUSD | M1 | 50000 | 50000 | 2026-10-15T17:20:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| EURJPY | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| EURJPY | M5 | 50000 | 50000 | 2026-03-26T18:30:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| EURJPY | M1 | 50000 | 50000 | 2026-10-15T17:32:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| GBPJPY | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| GBPJPY | M5 | 50000 | 50000 | 2026-03-26T18:30:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| GBPJPY | M1 | 50000 | 50000 | 2026-10-15T17:40:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| XAGUSD | H1 | 20000 | 20000 | 2023-07-19T23:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| XAGUSD | M5 | 50000 | 50000 | 2026-03-24T05:50:00+00:00 | 2026-12-04T23:50:00+00:00 | cache |
| XAGUSD | M1 | 50000 | 50000 | 2026-10-15T08:45:00+00:00 | 2026-12-04T23:54:00+00:00 | cache |
| US500 | H1 | 20000 | 20000 | 2023-07-18T01:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| US500 | M5 | 50000 | 50000 | 2026-03-25T10:15:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| US500 | M1 | 50000 | 50000 | 2026-10-15T10:16:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| US30 | H1 | 20000 | 20000 | 2023-07-18T01:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| US30 | M5 | 50000 | 50000 | 2026-03-25T10:20:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| US30 | M1 | 50000 | 50000 | 2026-10-15T10:12:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| DE40 | H1 | 20000 | 20000 | 2023-06-30T22:00:00+00:00 | 2026-12-04T23:00:00+00:00 | pulled |
| DE40 | M5 | 50000 | 50000 | 2026-03-20T17:45:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| DE40 | M1 | 50000 | 50000 | 2026-10-15T10:12:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |

Total setup unik: **438** | Bar M5 dipindai: 650000 | Warmup dilewati: 260 | Sentuhan pending: 45651 | Overlap dilewati: 6139

| Penolakan | Jumlah |
|---|---|
| anti_chase | 4763 |
| stop_too_far | 38 |

## Hasil per sel

| Sel | n | Win rate | EV setelah biaya | EV biaya 2× | Max DD (R) | Total R | Alasan keluar |
|---|---|---|---|---|---|---|---|
| RR1.5_TS2h | 438 | 46.4% | -0.054827 | -0.122526 | 47.948206 | -24.0144 | {"neither": 190, "sl": 164, "tp": 84} |
| RR1.5_TS4h | 437 | 43.5% | -0.044155 | -0.111907 | 50.624244 | -19.2959 | {"neither": 100, "sl": 208, "tp": 129} |
| RR1.5_TS8h | 437 | 42.3% | -0.048864 | -0.116616 | 46.465038 | -21.3536 | {"neither": 33, "sl": 243, "tp": 161} |
| RR2_TS2h | 438 | 45.4% | -0.04852 | -0.116219 | 47.290825 | -21.2517 | {"neither": 222, "sl": 168, "tp": 48} |
| RR2_TS4h | 437 | 39.6% | -0.06933 | -0.137082 | 59.185721 | -30.2972 | {"neither": 136, "sl": 218, "tp": 83} |
| RR2_TS8h | 437 | 35.9% | -0.094969 | -0.16272 | 66.370535 | -41.5013 | {"neither": 53, "sl": 268, "tp": 116} |
| RR3_TS2h | 438 | 45.2% | -0.039401 | -0.1071 | 45.318015 | -17.2577 | {"neither": 254, "sl": 168, "tp": 16} |
| RR3_TS4h | 437 | 38.2% | -0.055714 | -0.123466 | 57.475588 | -24.347 | {"neither": 180, "sl": 221, "tp": 36} |
| RR3_TS8h | 437 | 33.2% | -0.05508 | -0.122832 | 70.807722 | -24.0702 | {"neither": 89, "sl": 279, "tp": 69} |
| TRAIL_ATR2_TS8h | 437 | 32.3% | -0.04903 | -0.116781 | 70.657339 | -21.4259 | {"neither": 121, "sl": 244, "trailing_exit": 72} |

## Breakdown per simbol (per sel)

### RR1.5_TS2h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 36 | 44.4% | -0.039443 | -1.4199 |
| GBPUSD | 33 | 63.6% | 0.190334 | 6.281 |
| USDJPY | 34 | 52.9% | 0.101746 | 3.4594 |
| XAUUSD | 32 | 43.8% | 0.000818 | 0.0262 |
| AUDUSD | 36 | 41.7% | 0.010605 | 0.3818 |
| USDCAD | 28 | 46.4% | -0.102562 | -2.8717 |
| NZDUSD | 37 | 48.6% | -0.181175 | -6.7035 |
| EURJPY | 31 | 38.7% | -0.165124 | -5.1189 |
| GBPJPY | 34 | 52.9% | 0.096074 | 3.2665 |
| XAGUSD | 33 | 48.5% | -0.048317 | -1.5945 |
| US500 | 34 | 50.0% | -0.107914 | -3.6691 |
| US30 | 32 | 43.8% | -0.06952 | -2.2246 |
| DE40 | 38 | 28.9% | -0.36387 | -13.8271 |

### RR1.5_TS4h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 35 | 51.4% | 0.146973 | 5.1441 |
| GBPUSD | 33 | 45.5% | 0.058324 | 1.9247 |
| USDJPY | 34 | 55.9% | 0.209459 | 7.1216 |
| XAUUSD | 32 | 40.6% | -0.142804 | -4.5697 |
| AUDUSD | 36 | 44.4% | 0.083366 | 3.0012 |
| USDCAD | 28 | 42.9% | -0.027578 | -0.7722 |
| NZDUSD | 37 | 46.0% | -0.167885 | -6.2117 |
| EURJPY | 31 | 41.9% | -0.159851 | -4.9554 |
| GBPJPY | 34 | 52.9% | 0.12795 | 4.3503 |
| XAGUSD | 33 | 42.4% | -0.102897 | -3.3956 |
| US500 | 34 | 41.2% | -0.066326 | -2.2551 |
| US30 | 32 | 34.4% | -0.16226 | -5.1923 |
| DE40 | 38 | 26.3% | -0.354889 | -13.4858 |

### RR1.5_TS8h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 35 | 45.7% | 0.067317 | 2.3561 |
| GBPUSD | 33 | 45.5% | 0.100386 | 3.3127 |
| USDJPY | 34 | 55.9% | 0.215331 | 7.3213 |
| XAUUSD | 32 | 37.5% | -0.147982 | -4.7354 |
| AUDUSD | 36 | 50.0% | 0.172955 | 6.2264 |
| USDCAD | 28 | 42.9% | -0.041015 | -1.1484 |
| NZDUSD | 37 | 35.1% | -0.297038 | -10.9904 |
| EURJPY | 31 | 32.3% | -0.285621 | -8.8543 |
| GBPJPY | 34 | 50.0% | 0.202579 | 6.8877 |
| XAGUSD | 33 | 42.4% | -0.104798 | -3.4583 |
| US500 | 34 | 41.2% | -0.038711 | -1.3162 |
| US30 | 32 | 40.6% | -0.119002 | -3.8081 |
| DE40 | 38 | 31.6% | -0.345966 | -13.1467 |

### RR2_TS2h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 36 | 44.4% | -0.067565 | -2.4323 |
| GBPUSD | 33 | 63.6% | 0.189996 | 6.2699 |
| USDJPY | 34 | 50.0% | 0.04901 | 1.6663 |
| XAUUSD | 32 | 40.6% | -0.021286 | -0.6812 |
| AUDUSD | 36 | 41.7% | 0.121295 | 4.3666 |
| USDCAD | 28 | 46.4% | -0.054835 | -1.5354 |
| NZDUSD | 37 | 46.0% | -0.232864 | -8.616 |
| EURJPY | 31 | 38.7% | -0.146306 | -4.5355 |
| GBPJPY | 34 | 52.9% | 0.157924 | 5.3694 |
| XAGUSD | 33 | 45.5% | -0.136943 | -4.5191 |
| US500 | 34 | 50.0% | -0.123822 | -4.2099 |
| US30 | 32 | 43.8% | -0.034656 | -1.109 |
| DE40 | 38 | 28.9% | -0.296989 | -11.2856 |

### RR2_TS4h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 35 | 40.0% | -0.06659 | -2.3307 |
| GBPUSD | 33 | 42.4% | 0.019996 | 0.6599 |
| USDJPY | 34 | 47.1% | 0.048376 | 1.6448 |
| XAUUSD | 32 | 37.5% | -0.166589 | -5.3308 |
| AUDUSD | 36 | 41.7% | 0.187897 | 6.7643 |
| USDCAD | 28 | 39.3% | -0.018805 | -0.5265 |
| NZDUSD | 37 | 43.2% | -0.231387 | -8.5613 |
| EURJPY | 31 | 38.7% | -0.175316 | -5.4348 |
| GBPJPY | 34 | 52.9% | 0.24483 | 8.3242 |
| XAGUSD | 33 | 36.4% | -0.185806 | -6.1316 |
| US500 | 34 | 41.2% | -0.044767 | -1.5221 |
| US30 | 32 | 31.2% | -0.155151 | -4.9648 |
| DE40 | 38 | 23.7% | -0.339152 | -12.8878 |

### RR2_TS8h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 35 | 40.0% | -0.065776 | -2.3022 |
| GBPUSD | 33 | 27.3% | -0.205457 | -6.7801 |
| USDJPY | 34 | 44.1% | -0.000162 | -0.0055 |
| XAUUSD | 32 | 34.4% | -0.085482 | -2.7354 |
| AUDUSD | 36 | 44.4% | 0.179722 | 6.47 |
| USDCAD | 28 | 35.7% | -0.041015 | -1.1484 |
| NZDUSD | 37 | 29.7% | -0.342574 | -12.6752 |
| EURJPY | 31 | 29.0% | -0.324019 | -10.0446 |
| GBPJPY | 34 | 47.1% | 0.300838 | 10.2285 |
| XAGUSD | 33 | 36.4% | -0.173861 | -5.7374 |
| US500 | 34 | 38.2% | 0.06423 | 2.1838 |
| US30 | 32 | 34.4% | -0.134627 | -4.3081 |
| DE40 | 38 | 26.3% | -0.38544 | -14.6467 |

### RR3_TS2h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 36 | 44.4% | -0.075546 | -2.7196 |
| GBPUSD | 33 | 63.6% | 0.251949 | 8.3143 |
| USDJPY | 34 | 50.0% | 0.054289 | 1.8458 |
| XAUUSD | 32 | 40.6% | 0.04244 | 1.3581 |
| AUDUSD | 36 | 41.7% | 0.083387 | 3.0019 |
| USDCAD | 28 | 46.4% | -0.053588 | -1.5005 |
| NZDUSD | 37 | 46.0% | -0.257964 | -9.5447 |
| EURJPY | 31 | 38.7% | -0.086 | -2.666 |
| GBPJPY | 34 | 52.9% | 0.133426 | 4.5365 |
| XAGUSD | 33 | 45.5% | -0.088622 | -2.9245 |
| US500 | 34 | 50.0% | -0.092164 | -3.1336 |
| US30 | 32 | 43.8% | -0.00885 | -0.2832 |
| DE40 | 38 | 26.3% | -0.356376 | -13.5423 |

### RR3_TS4h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 35 | 34.3% | -0.242063 | -8.4722 |
| GBPUSD | 33 | 42.4% | 0.020872 | 0.6888 |
| USDJPY | 34 | 47.1% | 0.079899 | 2.7166 |
| XAUUSD | 32 | 37.5% | -0.11254 | -3.6013 |
| AUDUSD | 36 | 41.7% | 0.14968 | 5.3885 |
| USDCAD | 28 | 35.7% | -0.010628 | -0.2976 |
| NZDUSD | 37 | 43.2% | -0.226215 | -8.3699 |
| EURJPY | 31 | 38.7% | -0.019761 | -0.6126 |
| GBPJPY | 34 | 50.0% | 0.256992 | 8.7377 |
| XAGUSD | 33 | 36.4% | -0.105871 | -3.4937 |
| US500 | 34 | 41.2% | -0.005305 | -0.1804 |
| US30 | 32 | 28.1% | -0.186347 | -5.9631 |
| DE40 | 38 | 21.1% | -0.28652 | -10.8878 |

### RR3_TS8h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 35 | 37.1% | -0.051666 | -1.8083 |
| GBPUSD | 33 | 27.3% | -0.188168 | -6.2095 |
| USDJPY | 34 | 44.1% | 0.127299 | 4.3282 |
| XAUUSD | 32 | 34.4% | -0.056279 | -1.8009 |
| AUDUSD | 36 | 38.9% | 0.17803 | 6.4091 |
| USDCAD | 28 | 32.1% | 0.107111 | 2.9991 |
| NZDUSD | 37 | 27.0% | -0.39606 | -14.6542 |
| EURJPY | 31 | 29.0% | -0.16575 | -5.1382 |
| GBPJPY | 34 | 41.2% | 0.32435 | 11.0279 |
| XAGUSD | 33 | 33.3% | -0.169878 | -5.606 |
| US500 | 34 | 35.3% | 0.074552 | 2.5348 |
| US30 | 32 | 28.1% | -0.140788 | -4.5052 |
| DE40 | 38 | 23.7% | -0.306492 | -11.6467 |

### TRAIL_ATR2_TS8h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 35 | 28.6% | -0.336458 | -11.776 |
| GBPUSD | 33 | 27.3% | -0.066641 | -2.1992 |
| USDJPY | 34 | 44.1% | -0.080524 | -2.7378 |
| XAUUSD | 32 | 34.4% | -0.169463 | -5.4228 |
| AUDUSD | 36 | 41.7% | 0.094285 | 3.3943 |
| USDCAD | 28 | 32.1% | 0.098192 | 2.7494 |
| NZDUSD | 37 | 29.7% | -0.322615 | -11.9367 |
| EURJPY | 31 | 29.0% | -0.008932 | -0.2769 |
| GBPJPY | 34 | 41.2% | 0.203081 | 6.9048 |
| XAGUSD | 33 | 33.3% | 0.049124 | 1.6211 |
| US500 | 34 | 32.4% | 0.076263 | 2.5929 |
| US30 | 32 | 21.9% | -0.189455 | -6.0626 |
| DE40 | 38 | 23.7% | 0.04536 | 1.7237 |

## Rekomendasi berbasis angka

Seluruh sel grid memiliki EV negatif setelah biaya: **secara angka, strategi tren H1 sebagaimana dirumuskan tidak layak dilanjutkan apa adanya.** Tidak ada config live yang diubah; bot tetap paused/paper dan keputusan berhenti/arah-baru ada pada owner.

## Caveat

- News blackout 30 menit tidak direplay (tidak ada kalender historis); frekuensi dan hasil adalah batas atas optimistis pada dimensi itu.
- Definisi swing memakai ekstrem 20 bar M5 (interpretasi tertulis di hipotesis); swing H1 akan menghasilkan sampel berbeda.
- Varian trailing diasumsikan tanpa TP tetap dan time stop luar 8 jam (hipotesis asli tidak menentukan TP/time-stop-nya).
- Urutan intrabar SL/TP dalam satu bar M1 tidak diketahui: dipakai SL-dulu yang konservatif.
- Satu jendela data; regime lain bisa berbeda. Sampel antar-sel tumpang tindih penuh (setup yang sama).

## JSON mentah

```json
{
  "cells": {
    "RR1.5_TS2h": {
      "ev_r_after_cost": -0.054827,
      "ev_r_double_cost": -0.122526,
      "ev_r_gross": 0.012871,
      "exit_reasons": {
        "neither": 190,
        "sl": 164,
        "tp": 84
      },
      "max_drawdown_r": 47.948206,
      "n": 438,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.010605,
          "n": 36,
          "total_r": 0.3818,
          "win_rate": 0.4167
        },
        "DE40": {
          "ev_r": -0.36387,
          "n": 38,
          "total_r": -13.8271,
          "win_rate": 0.2895
        },
        "EURJPY": {
          "ev_r": -0.165124,
          "n": 31,
          "total_r": -5.1189,
          "win_rate": 0.3871
        },
        "EURUSD": {
          "ev_r": -0.039443,
          "n": 36,
          "total_r": -1.4199,
          "win_rate": 0.4444
        },
        "GBPJPY": {
          "ev_r": 0.096074,
          "n": 34,
          "total_r": 3.2665,
          "win_rate": 0.5294
        },
        "GBPUSD": {
          "ev_r": 0.190334,
          "n": 33,
          "total_r": 6.281,
          "win_rate": 0.6364
        },
        "NZDUSD": {
          "ev_r": -0.181175,
          "n": 37,
          "total_r": -6.7035,
          "win_rate": 0.4865
        },
        "US30": {
          "ev_r": -0.06952,
          "n": 32,
          "total_r": -2.2246,
          "win_rate": 0.4375
        },
        "US500": {
          "ev_r": -0.107914,
          "n": 34,
          "total_r": -3.6691,
          "win_rate": 0.5
        },
        "USDCAD": {
          "ev_r": -0.102562,
          "n": 28,
          "total_r": -2.8717,
          "win_rate": 0.4643
        },
        "USDJPY": {
          "ev_r": 0.101746,
          "n": 34,
          "total_r": 3.4594,
          "win_rate": 0.5294
        },
        "XAGUSD": {
          "ev_r": -0.048317,
          "n": 33,
          "total_r": -1.5945,
          "win_rate": 0.4848
        },
        "XAUUSD": {
          "ev_r": 0.000818,
          "n": 32,
          "total_r": 0.0262,
          "win_rate": 0.4375
        }
      },
      "total_r": -24.0144,
      "win_rate": 0.4635
    },
    "RR1.5_TS4h": {
      "ev_r_after_cost": -0.044155,
      "ev_r_double_cost": -0.111907,
      "ev_r_gross": 0.023596,
      "exit_reasons": {
        "neither": 100,
        "sl": 208,
        "tp": 129
      },
      "max_drawdown_r": 50.624244,
      "n": 437,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.083366,
          "n": 36,
          "total_r": 3.0012,
          "win_rate": 0.4444
        },
        "DE40": {
          "ev_r": -0.354889,
          "n": 38,
          "total_r": -13.4858,
          "win_rate": 0.2632
        },
        "EURJPY": {
          "ev_r": -0.159851,
          "n": 31,
          "total_r": -4.9554,
          "win_rate": 0.4194
        },
        "EURUSD": {
          "ev_r": 0.146973,
          "n": 35,
          "total_r": 5.1441,
          "win_rate": 0.5143
        },
        "GBPJPY": {
          "ev_r": 0.12795,
          "n": 34,
          "total_r": 4.3503,
          "win_rate": 0.5294
        },
        "GBPUSD": {
          "ev_r": 0.058324,
          "n": 33,
          "total_r": 1.9247,
          "win_rate": 0.4545
        },
        "NZDUSD": {
          "ev_r": -0.167885,
          "n": 37,
          "total_r": -6.2117,
          "win_rate": 0.4595
        },
        "US30": {
          "ev_r": -0.16226,
          "n": 32,
          "total_r": -5.1923,
          "win_rate": 0.3438
        },
        "US500": {
          "ev_r": -0.066326,
          "n": 34,
          "total_r": -2.2551,
          "win_rate": 0.4118
        },
        "USDCAD": {
          "ev_r": -0.027578,
          "n": 28,
          "total_r": -0.7722,
          "win_rate": 0.4286
        },
        "USDJPY": {
          "ev_r": 0.209459,
          "n": 34,
          "total_r": 7.1216,
          "win_rate": 0.5588
        },
        "XAGUSD": {
          "ev_r": -0.102897,
          "n": 33,
          "total_r": -3.3956,
          "win_rate": 0.4242
        },
        "XAUUSD": {
          "ev_r": -0.142804,
          "n": 32,
          "total_r": -4.5697,
          "win_rate": 0.4062
        }
      },
      "total_r": -19.2959,
      "win_rate": 0.4348
    },
    "RR1.5_TS8h": {
      "ev_r_after_cost": -0.048864,
      "ev_r_double_cost": -0.116616,
      "ev_r_gross": 0.018888,
      "exit_reasons": {
        "neither": 33,
        "sl": 243,
        "tp": 161
      },
      "max_drawdown_r": 46.465038,
      "n": 437,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.172955,
          "n": 36,
          "total_r": 6.2264,
          "win_rate": 0.5
        },
        "DE40": {
          "ev_r": -0.345966,
          "n": 38,
          "total_r": -13.1467,
          "win_rate": 0.3158
        },
        "EURJPY": {
          "ev_r": -0.285621,
          "n": 31,
          "total_r": -8.8543,
          "win_rate": 0.3226
        },
        "EURUSD": {
          "ev_r": 0.067317,
          "n": 35,
          "total_r": 2.3561,
          "win_rate": 0.4571
        },
        "GBPJPY": {
          "ev_r": 0.202579,
          "n": 34,
          "total_r": 6.8877,
          "win_rate": 0.5
        },
        "GBPUSD": {
          "ev_r": 0.100386,
          "n": 33,
          "total_r": 3.3127,
          "win_rate": 0.4545
        },
        "NZDUSD": {
          "ev_r": -0.297038,
          "n": 37,
          "total_r": -10.9904,
          "win_rate": 0.3514
        },
        "US30": {
          "ev_r": -0.119002,
          "n": 32,
          "total_r": -3.8081,
          "win_rate": 0.4062
        },
        "US500": {
          "ev_r": -0.038711,
          "n": 34,
          "total_r": -1.3162,
          "win_rate": 0.4118
        },
        "USDCAD": {
          "ev_r": -0.041015,
          "n": 28,
          "total_r": -1.1484,
          "win_rate": 0.4286
        },
        "USDJPY": {
          "ev_r": 0.215331,
          "n": 34,
          "total_r": 7.3213,
          "win_rate": 0.5588
        },
        "XAGUSD": {
          "ev_r": -0.104798,
          "n": 33,
          "total_r": -3.4583,
          "win_rate": 0.4242
        },
        "XAUUSD": {
          "ev_r": -0.147982,
          "n": 32,
          "total_r": -4.7354,
          "win_rate": 0.375
        }
      },
      "total_r": -21.3536,
      "win_rate": 0.4233
    },
    "RR2_TS2h": {
      "ev_r_after_cost": -0.04852,
      "ev_r_double_cost": -0.116219,
      "ev_r_gross": 0.019179,
      "exit_reasons": {
        "neither": 222,
        "sl": 168,
        "tp": 48
      },
      "max_drawdown_r": 47.290825,
      "n": 438,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.121295,
          "n": 36,
          "total_r": 4.3666,
          "win_rate": 0.4167
        },
        "DE40": {
          "ev_r": -0.296989,
          "n": 38,
          "total_r": -11.2856,
          "win_rate": 0.2895
        },
        "EURJPY": {
          "ev_r": -0.146306,
          "n": 31,
          "total_r": -4.5355,
          "win_rate": 0.3871
        },
        "EURUSD": {
          "ev_r": -0.067565,
          "n": 36,
          "total_r": -2.4323,
          "win_rate": 0.4444
        },
        "GBPJPY": {
          "ev_r": 0.157924,
          "n": 34,
          "total_r": 5.3694,
          "win_rate": 0.5294
        },
        "GBPUSD": {
          "ev_r": 0.189996,
          "n": 33,
          "total_r": 6.2699,
          "win_rate": 0.6364
        },
        "NZDUSD": {
          "ev_r": -0.232864,
          "n": 37,
          "total_r": -8.616,
          "win_rate": 0.4595
        },
        "US30": {
          "ev_r": -0.034656,
          "n": 32,
          "total_r": -1.109,
          "win_rate": 0.4375
        },
        "US500": {
          "ev_r": -0.123822,
          "n": 34,
          "total_r": -4.2099,
          "win_rate": 0.5
        },
        "USDCAD": {
          "ev_r": -0.054835,
          "n": 28,
          "total_r": -1.5354,
          "win_rate": 0.4643
        },
        "USDJPY": {
          "ev_r": 0.04901,
          "n": 34,
          "total_r": 1.6663,
          "win_rate": 0.5
        },
        "XAGUSD": {
          "ev_r": -0.136943,
          "n": 33,
          "total_r": -4.5191,
          "win_rate": 0.4545
        },
        "XAUUSD": {
          "ev_r": -0.021286,
          "n": 32,
          "total_r": -0.6812,
          "win_rate": 0.4062
        }
      },
      "total_r": -21.2517,
      "win_rate": 0.4543
    },
    "RR2_TS4h": {
      "ev_r_after_cost": -0.06933,
      "ev_r_double_cost": -0.137082,
      "ev_r_gross": -0.001578,
      "exit_reasons": {
        "neither": 136,
        "sl": 218,
        "tp": 83
      },
      "max_drawdown_r": 59.185721,
      "n": 437,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.187897,
          "n": 36,
          "total_r": 6.7643,
          "win_rate": 0.4167
        },
        "DE40": {
          "ev_r": -0.339152,
          "n": 38,
          "total_r": -12.8878,
          "win_rate": 0.2368
        },
        "EURJPY": {
          "ev_r": -0.175316,
          "n": 31,
          "total_r": -5.4348,
          "win_rate": 0.3871
        },
        "EURUSD": {
          "ev_r": -0.06659,
          "n": 35,
          "total_r": -2.3307,
          "win_rate": 0.4
        },
        "GBPJPY": {
          "ev_r": 0.24483,
          "n": 34,
          "total_r": 8.3242,
          "win_rate": 0.5294
        },
        "GBPUSD": {
          "ev_r": 0.019996,
          "n": 33,
          "total_r": 0.6599,
          "win_rate": 0.4242
        },
        "NZDUSD": {
          "ev_r": -0.231387,
          "n": 37,
          "total_r": -8.5613,
          "win_rate": 0.4324
        },
        "US30": {
          "ev_r": -0.155151,
          "n": 32,
          "total_r": -4.9648,
          "win_rate": 0.3125
        },
        "US500": {
          "ev_r": -0.044767,
          "n": 34,
          "total_r": -1.5221,
          "win_rate": 0.4118
        },
        "USDCAD": {
          "ev_r": -0.018805,
          "n": 28,
          "total_r": -0.5265,
          "win_rate": 0.3929
        },
        "USDJPY": {
          "ev_r": 0.048376,
          "n": 34,
          "total_r": 1.6448,
          "win_rate": 0.4706
        },
        "XAGUSD": {
          "ev_r": -0.185806,
          "n": 33,
          "total_r": -6.1316,
          "win_rate": 0.3636
        },
        "XAUUSD": {
          "ev_r": -0.166589,
          "n": 32,
          "total_r": -5.3308,
          "win_rate": 0.375
        }
      },
      "total_r": -30.2972,
      "win_rate": 0.3959
    },
    "RR2_TS8h": {
      "ev_r_after_cost": -0.094969,
      "ev_r_double_cost": -0.16272,
      "ev_r_gross": -0.027217,
      "exit_reasons": {
        "neither": 53,
        "sl": 268,
        "tp": 116
      },
      "max_drawdown_r": 66.370535,
      "n": 437,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.179722,
          "n": 36,
          "total_r": 6.47,
          "win_rate": 0.4444
        },
        "DE40": {
          "ev_r": -0.38544,
          "n": 38,
          "total_r": -14.6467,
          "win_rate": 0.2632
        },
        "EURJPY": {
          "ev_r": -0.324019,
          "n": 31,
          "total_r": -10.0446,
          "win_rate": 0.2903
        },
        "EURUSD": {
          "ev_r": -0.065776,
          "n": 35,
          "total_r": -2.3022,
          "win_rate": 0.4
        },
        "GBPJPY": {
          "ev_r": 0.300838,
          "n": 34,
          "total_r": 10.2285,
          "win_rate": 0.4706
        },
        "GBPUSD": {
          "ev_r": -0.205457,
          "n": 33,
          "total_r": -6.7801,
          "win_rate": 0.2727
        },
        "NZDUSD": {
          "ev_r": -0.342574,
          "n": 37,
          "total_r": -12.6752,
          "win_rate": 0.2973
        },
        "US30": {
          "ev_r": -0.134627,
          "n": 32,
          "total_r": -4.3081,
          "win_rate": 0.3438
        },
        "US500": {
          "ev_r": 0.06423,
          "n": 34,
          "total_r": 2.1838,
          "win_rate": 0.3824
        },
        "USDCAD": {
          "ev_r": -0.041015,
          "n": 28,
          "total_r": -1.1484,
          "win_rate": 0.3571
        },
        "USDJPY": {
          "ev_r": -0.000162,
          "n": 34,
          "total_r": -0.0055,
          "win_rate": 0.4412
        },
        "XAGUSD": {
          "ev_r": -0.173861,
          "n": 33,
          "total_r": -5.7374,
          "win_rate": 0.3636
        },
        "XAUUSD": {
          "ev_r": -0.085482,
          "n": 32,
          "total_r": -2.7354,
          "win_rate": 0.3438
        }
      },
      "total_r": -41.5013,
      "win_rate": 0.3593
    },
    "RR3_TS2h": {
      "ev_r_after_cost": -0.039401,
      "ev_r_double_cost": -0.1071,
      "ev_r_gross": 0.028298,
      "exit_reasons": {
        "neither": 254,
        "sl": 168,
        "tp": 16
      },
      "max_drawdown_r": 45.318015,
      "n": 438,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.083387,
          "n": 36,
          "total_r": 3.0019,
          "win_rate": 0.4167
        },
        "DE40": {
          "ev_r": -0.356376,
          "n": 38,
          "total_r": -13.5423,
          "win_rate": 0.2632
        },
        "EURJPY": {
          "ev_r": -0.086,
          "n": 31,
          "total_r": -2.666,
          "win_rate": 0.3871
        },
        "EURUSD": {
          "ev_r": -0.075546,
          "n": 36,
          "total_r": -2.7196,
          "win_rate": 0.4444
        },
        "GBPJPY": {
          "ev_r": 0.133426,
          "n": 34,
          "total_r": 4.5365,
          "win_rate": 0.5294
        },
        "GBPUSD": {
          "ev_r": 0.251949,
          "n": 33,
          "total_r": 8.3143,
          "win_rate": 0.6364
        },
        "NZDUSD": {
          "ev_r": -0.257964,
          "n": 37,
          "total_r": -9.5447,
          "win_rate": 0.4595
        },
        "US30": {
          "ev_r": -0.00885,
          "n": 32,
          "total_r": -0.2832,
          "win_rate": 0.4375
        },
        "US500": {
          "ev_r": -0.092164,
          "n": 34,
          "total_r": -3.1336,
          "win_rate": 0.5
        },
        "USDCAD": {
          "ev_r": -0.053588,
          "n": 28,
          "total_r": -1.5005,
          "win_rate": 0.4643
        },
        "USDJPY": {
          "ev_r": 0.054289,
          "n": 34,
          "total_r": 1.8458,
          "win_rate": 0.5
        },
        "XAGUSD": {
          "ev_r": -0.088622,
          "n": 33,
          "total_r": -2.9245,
          "win_rate": 0.4545
        },
        "XAUUSD": {
          "ev_r": 0.04244,
          "n": 32,
          "total_r": 1.3581,
          "win_rate": 0.4062
        }
      },
      "total_r": -17.2577,
      "win_rate": 0.4521
    },
    "RR3_TS4h": {
      "ev_r_after_cost": -0.055714,
      "ev_r_double_cost": -0.123466,
      "ev_r_gross": 0.012038,
      "exit_reasons": {
        "neither": 180,
        "sl": 221,
        "tp": 36
      },
      "max_drawdown_r": 57.475588,
      "n": 437,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.14968,
          "n": 36,
          "total_r": 5.3885,
          "win_rate": 0.4167
        },
        "DE40": {
          "ev_r": -0.28652,
          "n": 38,
          "total_r": -10.8878,
          "win_rate": 0.2105
        },
        "EURJPY": {
          "ev_r": -0.019761,
          "n": 31,
          "total_r": -0.6126,
          "win_rate": 0.3871
        },
        "EURUSD": {
          "ev_r": -0.242063,
          "n": 35,
          "total_r": -8.4722,
          "win_rate": 0.3429
        },
        "GBPJPY": {
          "ev_r": 0.256992,
          "n": 34,
          "total_r": 8.7377,
          "win_rate": 0.5
        },
        "GBPUSD": {
          "ev_r": 0.020872,
          "n": 33,
          "total_r": 0.6888,
          "win_rate": 0.4242
        },
        "NZDUSD": {
          "ev_r": -0.226215,
          "n": 37,
          "total_r": -8.3699,
          "win_rate": 0.4324
        },
        "US30": {
          "ev_r": -0.186347,
          "n": 32,
          "total_r": -5.9631,
          "win_rate": 0.2812
        },
        "US500": {
          "ev_r": -0.005305,
          "n": 34,
          "total_r": -0.1804,
          "win_rate": 0.4118
        },
        "USDCAD": {
          "ev_r": -0.010628,
          "n": 28,
          "total_r": -0.2976,
          "win_rate": 0.3571
        },
        "USDJPY": {
          "ev_r": 0.079899,
          "n": 34,
          "total_r": 2.7166,
          "win_rate": 0.4706
        },
        "XAGUSD": {
          "ev_r": -0.105871,
          "n": 33,
          "total_r": -3.4937,
          "win_rate": 0.3636
        },
        "XAUUSD": {
          "ev_r": -0.11254,
          "n": 32,
          "total_r": -3.6013,
          "win_rate": 0.375
        }
      },
      "total_r": -24.347,
      "win_rate": 0.3822
    },
    "RR3_TS8h": {
      "ev_r_after_cost": -0.05508,
      "ev_r_double_cost": -0.122832,
      "ev_r_gross": 0.012671,
      "exit_reasons": {
        "neither": 89,
        "sl": 279,
        "tp": 69
      },
      "max_drawdown_r": 70.807722,
      "n": 437,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.17803,
          "n": 36,
          "total_r": 6.4091,
          "win_rate": 0.3889
        },
        "DE40": {
          "ev_r": -0.306492,
          "n": 38,
          "total_r": -11.6467,
          "win_rate": 0.2368
        },
        "EURJPY": {
          "ev_r": -0.16575,
          "n": 31,
          "total_r": -5.1382,
          "win_rate": 0.2903
        },
        "EURUSD": {
          "ev_r": -0.051666,
          "n": 35,
          "total_r": -1.8083,
          "win_rate": 0.3714
        },
        "GBPJPY": {
          "ev_r": 0.32435,
          "n": 34,
          "total_r": 11.0279,
          "win_rate": 0.4118
        },
        "GBPUSD": {
          "ev_r": -0.188168,
          "n": 33,
          "total_r": -6.2095,
          "win_rate": 0.2727
        },
        "NZDUSD": {
          "ev_r": -0.39606,
          "n": 37,
          "total_r": -14.6542,
          "win_rate": 0.2703
        },
        "US30": {
          "ev_r": -0.140788,
          "n": 32,
          "total_r": -4.5052,
          "win_rate": 0.2812
        },
        "US500": {
          "ev_r": 0.074552,
          "n": 34,
          "total_r": 2.5348,
          "win_rate": 0.3529
        },
        "USDCAD": {
          "ev_r": 0.107111,
          "n": 28,
          "total_r": 2.9991,
          "win_rate": 0.3214
        },
        "USDJPY": {
          "ev_r": 0.127299,
          "n": 34,
          "total_r": 4.3282,
          "win_rate": 0.4412
        },
        "XAGUSD": {
          "ev_r": -0.169878,
          "n": 33,
          "total_r": -5.606,
          "win_rate": 0.3333
        },
        "XAUUSD": {
          "ev_r": -0.056279,
          "n": 32,
          "total_r": -1.8009,
          "win_rate": 0.3438
        }
      },
      "total_r": -24.0702,
      "win_rate": 0.3318
    },
    "TRAIL_ATR2_TS8h": {
      "ev_r_after_cost": -0.04903,
      "ev_r_double_cost": -0.116781,
      "ev_r_gross": 0.018722,
      "exit_reasons": {
        "neither": 121,
        "sl": 244,
        "trailing_exit": 72
      },
      "max_drawdown_r": 70.657339,
      "n": 437,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.094285,
          "n": 36,
          "total_r": 3.3943,
          "win_rate": 0.4167
        },
        "DE40": {
          "ev_r": 0.04536,
          "n": 38,
          "total_r": 1.7237,
          "win_rate": 0.2368
        },
        "EURJPY": {
          "ev_r": -0.008932,
          "n": 31,
          "total_r": -0.2769,
          "win_rate": 0.2903
        },
        "EURUSD": {
          "ev_r": -0.336458,
          "n": 35,
          "total_r": -11.776,
          "win_rate": 0.2857
        },
        "GBPJPY": {
          "ev_r": 0.203081,
          "n": 34,
          "total_r": 6.9048,
          "win_rate": 0.4118
        },
        "GBPUSD": {
          "ev_r": -0.066641,
          "n": 33,
          "total_r": -2.1992,
          "win_rate": 0.2727
        },
        "NZDUSD": {
          "ev_r": -0.322615,
          "n": 37,
          "total_r": -11.9367,
          "win_rate": 0.2973
        },
        "US30": {
          "ev_r": -0.189455,
          "n": 32,
          "total_r": -6.0626,
          "win_rate": 0.2188
        },
        "US500": {
          "ev_r": 0.076263,
          "n": 34,
          "total_r": 2.5929,
          "win_rate": 0.3235
        },
        "USDCAD": {
          "ev_r": 0.098192,
          "n": 28,
          "total_r": 2.7494,
          "win_rate": 0.3214
        },
        "USDJPY": {
          "ev_r": -0.080524,
          "n": 34,
          "total_r": -2.7378,
          "win_rate": 0.4412
        },
        "XAGUSD": {
          "ev_r": 0.049124,
          "n": 33,
          "total_r": 1.6211,
          "win_rate": 0.3333
        },
        "XAUUSD": {
          "ev_r": -0.169463,
          "n": 32,
          "total_r": -5.4228,
          "win_rate": 0.3438
        }
      },
      "total_r": -21.4259,
      "win_rate": 0.3227
    }
  },
  "coverage": [
    {
      "actual": 20000,
      "first": "2023-07-28T02:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "EURUSD",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:40:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "EURUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:34:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "EURUSD",
      "tf": "M1"
    },
    {
      "actual": 20000,
      "first": "2023-07-28T02:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "GBPUSD",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:35:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "GBPUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:29:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "GBPUSD",
      "tf": "M1"
    },
    {
      "actual": 20000,
      "first": "2023-07-28T04:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "USDJPY",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:35:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "USDJPY",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:31:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "USDJPY",
      "tf": "M1"
    },
    {
      "actual": 20000,
      "first": "2023-07-19T23:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "XAUUSD",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-24T05:50:00+00:00",
      "last": "2026-12-04T23:50:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "XAUUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T08:45:00+00:00",
      "last": "2026-12-04T23:54:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "XAUUSD",
      "tf": "M1"
    },
    {
      "actual": 20000,
      "first": "2023-07-28T02:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "AUDUSD",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:30:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "AUDUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:37:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "AUDUSD",
      "tf": "M1"
    },
    {
      "actual": 20000,
      "first": "2023-07-28T02:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "USDCAD",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:35:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "USDCAD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:32:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "USDCAD",
      "tf": "M1"
    },
    {
      "actual": 20000,
      "first": "2023-07-28T02:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "NZDUSD",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:40:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "NZDUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:20:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "NZDUSD",
      "tf": "M1"
    },
    {
      "actual": 20000,
      "first": "2023-07-28T02:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "EURJPY",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:30:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "EURJPY",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:32:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "EURJPY",
      "tf": "M1"
    },
    {
      "actual": 20000,
      "first": "2023-07-28T02:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "GBPJPY",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:30:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "GBPJPY",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:40:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "GBPJPY",
      "tf": "M1"
    },
    {
      "actual": 20000,
      "first": "2023-07-19T23:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "XAGUSD",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-24T05:50:00+00:00",
      "last": "2026-12-04T23:50:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "XAGUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T08:45:00+00:00",
      "last": "2026-12-04T23:54:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "XAGUSD",
      "tf": "M1"
    },
    {
      "actual": 20000,
      "first": "2023-07-18T01:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "US500",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-25T10:15:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "US500",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T10:16:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "US500",
      "tf": "M1"
    },
    {
      "actual": 20000,
      "first": "2023-07-18T01:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "US30",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-25T10:20:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "US30",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T10:12:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "US30",
      "tf": "M1"
    },
    {
      "actual": 20000,
      "first": "2023-06-30T22:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "pulled",
      "symbol": "DE40",
      "tf": "H1"
    },
    {
      "actual": 50000,
      "first": "2026-03-20T17:45:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "DE40",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T10:12:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "source": "cache",
      "symbol": "DE40",
      "tf": "M1"
    }
  ],
  "funnel": {
    "m5_bars_scanned": 650000,
    "overlap_skipped": 6139,
    "pending_touches": 45651,
    "warmup_skipped": 260
  },
  "inconclusive_lt100": false,
  "rejections": {
    "anti_chase": 4763,
    "stop_too_far": 38
  },
  "total_setups": 438
}
```
