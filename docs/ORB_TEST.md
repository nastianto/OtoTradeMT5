# Uji Riset Terisolasi: Opening Range Breakout (ORB) per Sesi + Kelayakan Uji Berita

> **DIGANTIKAN (21 Des 2026):** uji ini hanya efektif memakai ±50 hari data M1 dan satu offset UTC tunggal. Diulang pada data M5 17 bulan / M15 4,3 tahun, waktu sadar DST, 13 simbol: **semua sel rugi setelah biaya**, termasuk sel ORB60_RR3_TS4h yang tampak positif di sini (kebetulan sampel kecil). Lihat `docs/analisis_trend_orb_long.md`.

Run: 2026-12-06T17:09:28.471099+00:00 | Data: H1 20000 + M5/M1 50000 bar per simbol aktif (13 simbol).

> **PERINGATAN MULTIPLE TESTING:** grid ini menguji 18 sel (lebar 15/30/60 × RR 1/2/3 × time stop sesi/4 jam) yang tidak independen. Sel positif mana pun hanya **hipotesis untuk uji forward**, bukan bukti edge. Tidak ada pemenang yang dipilih dan config live tidak diubah.

## BAGIAN 1 — Definisi ORB terpreregistrasi

- Sesi: London mulai 07:00 UTC (akhir 16:00), New York mulai 13:00 UTC (akhir 21:00).
- Opening range per simbol/hari/lebar (15/30/60 menit): high–low bar M1 pada menit-menit pertama sesi itu.
- Entry: breakout pertama yang lolos — candle M5 close melewati batas OR + buffer 0.2×ATR M5; entry pada open bar M1 berikutnya. Satu trade per simbol/sesi/hari; tidak ada re-entry setelah stop.
- Filter lebar OR: lewati bila >1.5×ATR H1 atau <0.2×ATR H1 (ATR H1 terakhir selesai sebelum sesi).
- Stop di sisi berlawanan OR + buffer yang sama; jarak entry-stop harus 0.5–2.0×ATR M5, selain itu lewati.
- Grid: lebar {15,30,60} × RR {1,2,3} × time stop {akhir sesi, 4 jam}; SL tetap 1R oleh konstruksi, SL didahulukan bila SL dan TP sama-sama kena dalam satu bar M1. Biaya dari spread historis per bar M5.

## Cakupan data

| Simbol | TF | Diminta | Aktual | Pertama | Terakhir | Sumber |
|---|---|---|---|---|---|---|
| EURUSD | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| EURUSD | M5 | 50000 | 50000 | 2026-03-26T18:40:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| EURUSD | M1 | 50000 | 50000 | 2026-10-15T17:34:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| GBPUSD | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| GBPUSD | M5 | 50000 | 50000 | 2026-03-26T18:35:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| GBPUSD | M1 | 50000 | 50000 | 2026-10-15T17:29:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| USDJPY | H1 | 20000 | 20000 | 2023-07-28T04:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| USDJPY | M5 | 50000 | 50000 | 2026-03-26T18:35:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| USDJPY | M1 | 50000 | 50000 | 2026-10-15T17:31:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| XAUUSD | H1 | 20000 | 20000 | 2023-07-19T23:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| XAUUSD | M5 | 50000 | 50000 | 2026-03-24T05:50:00+00:00 | 2026-12-04T23:50:00+00:00 | cache |
| XAUUSD | M1 | 50000 | 50000 | 2026-10-15T08:45:00+00:00 | 2026-12-04T23:54:00+00:00 | cache |
| AUDUSD | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| AUDUSD | M5 | 50000 | 50000 | 2026-03-26T18:30:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| AUDUSD | M1 | 50000 | 50000 | 2026-10-15T17:37:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| USDCAD | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| USDCAD | M5 | 50000 | 50000 | 2026-03-26T18:35:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| USDCAD | M1 | 50000 | 50000 | 2026-10-15T17:32:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| NZDUSD | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| NZDUSD | M5 | 50000 | 50000 | 2026-03-26T18:40:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| NZDUSD | M1 | 50000 | 50000 | 2026-10-15T17:20:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| EURJPY | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| EURJPY | M5 | 50000 | 50000 | 2026-03-26T18:30:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| EURJPY | M1 | 50000 | 50000 | 2026-10-15T17:32:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| GBPJPY | H1 | 20000 | 20000 | 2023-07-28T02:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| GBPJPY | M5 | 50000 | 50000 | 2026-03-26T18:30:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| GBPJPY | M1 | 50000 | 50000 | 2026-10-15T17:40:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| XAGUSD | H1 | 20000 | 20000 | 2023-07-19T23:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| XAGUSD | M5 | 50000 | 50000 | 2026-03-24T05:50:00+00:00 | 2026-12-04T23:50:00+00:00 | cache |
| XAGUSD | M1 | 50000 | 50000 | 2026-10-15T08:45:00+00:00 | 2026-12-04T23:54:00+00:00 | cache |
| US500 | H1 | 20000 | 20000 | 2023-07-18T01:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| US500 | M5 | 50000 | 50000 | 2026-03-25T10:15:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| US500 | M1 | 50000 | 50000 | 2026-10-15T10:16:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| US30 | H1 | 20000 | 20000 | 2023-07-18T01:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| US30 | M5 | 50000 | 50000 | 2026-03-25T10:20:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| US30 | M1 | 50000 | 50000 | 2026-10-15T10:12:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| DE40 | H1 | 20000 | 20000 | 2023-06-30T22:00:00+00:00 | 2026-12-04T23:00:00+00:00 | cache |
| DE40 | M5 | 50000 | 50000 | 2026-03-20T17:45:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| DE40 | M1 | 50000 | 50000 | 2026-10-15T10:12:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |

## Hasil ORB per sel

Total setup unik: **1023** | Hari-sesi dipindai: 1326 | Range tidak lengkap: 1155 | Warmup: 0

| Penolakan | Jumlah |
|---|---|
| no_breakout_passing_stop | 1667 |
| incomplete_opening_range | 1155 |
| range_width_filter | 133 |

| Sel | n | Win rate | EV setelah biaya | EV biaya 2× | Max DD (R) | Total R | Alasan keluar |
|---|---|---|---|---|---|---|---|
| ORB15_RR1_SESS | 577 | 49.7% | -0.11965 | -0.23396 | 70.002472 | -69.0379 | {"sl": 285, "time_exit": 11, "tp": 281} |
| ORB15_RR1_TS4h | 578 | 49.8% | -0.119607 | -0.233773 | 70.09749 | -69.1329 | {"sl": 287, "time_exit": 9, "tp": 282} |
| ORB15_RR2_SESS | 577 | 34.5% | -0.113736 | -0.228046 | 69.028756 | -65.6256 | {"sl": 370, "time_exit": 29, "tp": 178} |
| ORB15_RR2_TS4h | 578 | 34.9% | -0.106168 | -0.220334 | 64.362802 | -61.3653 | {"sl": 369, "time_exit": 30, "tp": 179} |
| ORB15_RR3_SESS | 577 | 28.2% | -0.094845 | -0.209155 | 59.846757 | -54.7255 | {"sl": 406, "time_exit": 44, "tp": 127} |
| ORB15_RR3_TS4h | 578 | 29.2% | -0.079434 | -0.1936 | 51.034301 | -45.913 | {"sl": 397, "time_exit": 58, "tp": 123} |
| ORB30_RR1_SESS | 334 | 48.2% | -0.141615 | -0.241391 | 49.226228 | -47.2995 | {"sl": 169, "time_exit": 11, "tp": 154} |
| ORB30_RR1_TS4h | 336 | 47.9% | -0.141572 | -0.241089 | 49.495023 | -47.5682 | {"sl": 172, "time_exit": 7, "tp": 157} |
| ORB30_RR2_SESS | 334 | 34.7% | -0.120862 | -0.220638 | 48.46786 | -40.3678 | {"sl": 211, "time_exit": 28, "tp": 95} |
| ORB30_RR2_TS4h | 336 | 33.6% | -0.121668 | -0.221185 | 51.733657 | -40.8804 | {"sl": 216, "time_exit": 23, "tp": 97} |
| ORB30_RR3_SESS | 334 | 31.4% | -0.033649 | -0.133425 | 36.04363 | -11.2389 | {"sl": 221, "time_exit": 45, "tp": 68} |
| ORB30_RR3_TS4h | 336 | 30.1% | -0.038453 | -0.13797 | 41.946257 | -12.9203 | {"sl": 225, "time_exit": 42, "tp": 69} |
| ORB60_RR1_SESS | 109 | 45.0% | -0.156615 | -0.232758 | 21.903585 | -17.0711 | {"sl": 55, "time_exit": 7, "tp": 47} |
| ORB60_RR1_TS4h | 109 | 45.9% | -0.160709 | -0.236852 | 21.614046 | -17.5173 | {"sl": 58, "time_exit": 2, "tp": 49} |
| ORB60_RR2_SESS | 109 | 36.7% | -0.018431 | -0.094574 | 20.425802 | -2.009 | {"sl": 63, "time_exit": 14, "tp": 32} |
| ORB60_RR2_TS4h | 109 | 38.5% | 0.02294 | -0.053203 | 17.272252 | 2.5004 | {"sl": 65, "time_exit": 10, "tp": 34} |
| ORB60_RR3_SESS | 109 | 34.9% | 0.041946 | -0.034197 | 16.306297 | 4.5721 | {"sl": 65, "time_exit": 27, "tp": 17} |
| ORB60_RR3_TS4h | 109 | 36.7% | 0.116761 | 0.040618 | 12.313671 | 12.7269 | {"sl": 67, "time_exit": 22, "tp": 20} |

## Breakdown per simbol (per sel)

### ORB15_RR1_SESS

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 46 | 52.2% | -0.095388 | -4.3878 |
| GBPUSD | 46 | 52.2% | -0.044704 | -2.0564 |
| USDJPY | 38 | 44.7% | -0.174858 | -6.6446 |
| XAUUSD | 38 | 52.6% | 0.055913 | 2.1247 |
| AUDUSD | 42 | 59.5% | 0.02146 | 0.9013 |
| USDCAD | 50 | 46.0% | -0.222469 | -11.1235 |
| NZDUSD | 45 | 42.2% | -0.361822 | -16.282 |
| EURJPY | 53 | 62.3% | 0.151073 | 8.0069 |
| GBPJPY | 45 | 57.8% | 0.045771 | 2.0597 |
| XAGUSD | 42 | 47.6% | -0.154799 | -6.5015 |
| US500 | 47 | 46.8% | -0.200363 | -9.4171 |
| US30 | 43 | 48.8% | -0.125155 | -5.3817 |
| DE40 | 42 | 30.9% | -0.484188 | -20.3359 |

### ORB15_RR1_TS4h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 46 | 52.2% | -0.097794 | -4.4985 |
| GBPUSD | 46 | 52.2% | -0.044704 | -2.0564 |
| USDJPY | 39 | 43.6% | -0.188213 | -7.3403 |
| XAUUSD | 38 | 55.3% | 0.10219 | 3.8832 |
| AUDUSD | 42 | 57.1% | -0.012848 | -0.5396 |
| USDCAD | 50 | 46.0% | -0.253639 | -12.6819 |
| NZDUSD | 45 | 42.2% | -0.361822 | -16.282 |
| EURJPY | 53 | 62.3% | 0.148461 | 7.8684 |
| GBPJPY | 45 | 57.8% | 0.045771 | 2.0597 |
| XAGUSD | 42 | 50.0% | -0.107621 | -4.5201 |
| US500 | 47 | 46.8% | -0.19804 | -9.3079 |
| US30 | 43 | 48.8% | -0.125155 | -5.3817 |
| DE40 | 42 | 30.9% | -0.484188 | -20.3359 |

### ORB15_RR2_SESS

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 46 | 37.0% | -0.072177 | -3.3201 |
| GBPUSD | 46 | 39.1% | 0.058323 | 2.6828 |
| USDJPY | 38 | 39.5% | 0.0883 | 3.3554 |
| XAUUSD | 38 | 42.1% | 0.178029 | 6.7651 |
| AUDUSD | 42 | 50.0% | 0.258183 | 10.8437 |
| USDCAD | 50 | 30.0% | -0.226856 | -11.3428 |
| NZDUSD | 45 | 22.2% | -0.556468 | -25.0411 |
| EURJPY | 53 | 41.5% | 0.067173 | 3.5602 |
| GBPJPY | 45 | 28.9% | -0.238389 | -10.7275 |
| XAGUSD | 42 | 33.3% | -0.118826 | -4.9907 |
| US500 | 47 | 31.9% | -0.248788 | -11.693 |
| US30 | 43 | 37.2% | -0.008876 | -0.3817 |
| DE40 | 42 | 16.7% | -0.603236 | -25.3359 |

### ORB15_RR2_TS4h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 46 | 37.0% | -0.078902 | -3.6295 |
| GBPUSD | 46 | 39.1% | 0.09266 | 4.2624 |
| USDJPY | 39 | 38.5% | 0.068197 | 2.6597 |
| XAUUSD | 38 | 44.7% | 0.237987 | 9.0435 |
| AUDUSD | 42 | 47.6% | 0.217691 | 9.143 |
| USDCAD | 50 | 30.0% | -0.253639 | -12.6819 |
| NZDUSD | 45 | 20.0% | -0.606267 | -27.282 |
| EURJPY | 53 | 41.5% | 0.065903 | 3.4928 |
| GBPJPY | 45 | 33.3% | -0.186964 | -8.4134 |
| XAGUSD | 42 | 38.1% | -0.031205 | -1.3106 |
| US500 | 47 | 31.9% | -0.232591 | -10.9318 |
| US30 | 43 | 37.2% | -0.008876 | -0.3817 |
| DE40 | 42 | 16.7% | -0.603236 | -25.3359 |

### ORB15_RR3_SESS

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 46 | 32.6% | 0.057054 | 2.6245 |
| GBPUSD | 46 | 28.3% | -0.066855 | -3.0753 |
| USDJPY | 38 | 36.8% | 0.226047 | 8.5898 |
| XAUUSD | 38 | 39.5% | 0.330441 | 12.5567 |
| AUDUSD | 42 | 40.5% | 0.305802 | 12.8437 |
| USDCAD | 50 | 20.0% | -0.379068 | -18.9534 |
| NZDUSD | 45 | 20.0% | -0.477587 | -21.4914 |
| EURJPY | 53 | 35.9% | 0.17826 | 9.4478 |
| GBPJPY | 45 | 22.2% | -0.275879 | -12.4146 |
| XAGUSD | 42 | 21.4% | -0.392563 | -16.4876 |
| US500 | 47 | 27.7% | -0.163543 | -7.6865 |
| US30 | 43 | 27.9% | -0.054494 | -2.3432 |
| DE40 | 42 | 16.7% | -0.436569 | -18.3359 |

### ORB15_RR3_TS4h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 46 | 32.6% | 0.03912 | 1.7995 |
| GBPUSD | 46 | 28.3% | -0.013775 | -0.6337 |
| USDJPY | 39 | 35.9% | 0.103027 | 4.0181 |
| XAUUSD | 38 | 42.1% | 0.445602 | 16.9329 |
| AUDUSD | 42 | 38.1% | 0.245479 | 10.3101 |
| USDCAD | 50 | 20.0% | -0.391319 | -19.5659 |
| NZDUSD | 45 | 17.8% | -0.524834 | -23.6175 |
| EURJPY | 53 | 37.7% | 0.234258 | 12.4157 |
| GBPJPY | 45 | 26.7% | -0.256014 | -11.5206 |
| XAGUSD | 42 | 28.6% | -0.141281 | -5.9338 |
| US500 | 47 | 27.7% | -0.173278 | -8.1441 |
| US30 | 43 | 30.2% | -0.0341 | -1.4663 |
| DE40 | 42 | 16.7% | -0.488271 | -20.5074 |

### ORB30_RR1_SESS

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 28 | 46.4% | -0.204265 | -5.7194 |
| GBPUSD | 23 | 34.8% | -0.379671 | -8.7324 |
| USDJPY | 19 | 57.9% | 0.137428 | 2.6111 |
| XAUUSD | 22 | 54.5% | 0.072293 | 1.5904 |
| AUDUSD | 20 | 60.0% | 0.105641 | 2.1128 |
| USDCAD | 36 | 47.2% | -0.208905 | -7.5206 |
| NZDUSD | 24 | 41.7% | -0.346342 | -8.3122 |
| EURJPY | 21 | 57.1% | 0.047036 | 0.9878 |
| GBPJPY | 23 | 60.9% | 0.076936 | 1.7695 |
| XAGUSD | 21 | 38.1% | -0.330904 | -6.949 |
| US500 | 34 | 52.9% | -0.076151 | -2.5891 |
| US30 | 31 | 54.8% | -0.002133 | -0.0661 |
| DE40 | 32 | 28.1% | -0.51507 | -16.4823 |

### ORB30_RR1_TS4h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 29 | 44.8% | -0.220385 | -6.3912 |
| GBPUSD | 23 | 34.8% | -0.379671 | -8.7324 |
| USDJPY | 19 | 57.9% | 0.195025 | 3.7055 |
| XAUUSD | 22 | 54.5% | 0.072293 | 1.5904 |
| AUDUSD | 20 | 60.0% | 0.071019 | 1.4204 |
| USDCAD | 36 | 47.2% | -0.208905 | -7.5206 |
| NZDUSD | 24 | 41.7% | -0.346342 | -8.3122 |
| EURJPY | 21 | 57.1% | 0.040445 | 0.8494 |
| GBPJPY | 23 | 60.9% | 0.112061 | 2.5774 |
| XAGUSD | 21 | 38.1% | -0.330904 | -6.949 |
| US500 | 35 | 51.4% | -0.093072 | -3.2575 |
| US30 | 31 | 54.8% | -0.002133 | -0.0661 |
| DE40 | 32 | 28.1% | -0.51507 | -16.4823 |

### ORB30_RR2_SESS

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 28 | 39.3% | 0.010021 | 0.2806 |
| GBPUSD | 23 | 26.1% | -0.347532 | -7.9932 |
| USDJPY | 19 | 47.4% | 0.317024 | 6.0235 |
| XAUUSD | 22 | 40.9% | 0.145778 | 3.2071 |
| AUDUSD | 20 | 35.0% | -0.045132 | -0.9026 |
| USDCAD | 36 | 30.6% | -0.240554 | -8.6599 |
| NZDUSD | 24 | 25.0% | -0.497371 | -11.9369 |
| EURJPY | 21 | 38.1% | -0.037753 | -0.7928 |
| GBPJPY | 23 | 30.4% | -0.27089 | -6.2305 |
| XAGUSD | 21 | 28.6% | -0.29317 | -6.1566 |
| US500 | 34 | 47.1% | 0.159093 | 5.4092 |
| US30 | 31 | 48.4% | 0.27118 | 8.4066 |
| DE40 | 32 | 15.6% | -0.656942 | -21.0221 |

### ORB30_RR2_TS4h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 29 | 34.5% | -0.082454 | -2.3912 |
| GBPUSD | 23 | 21.7% | -0.378123 | -8.6968 |
| USDJPY | 19 | 47.4% | 0.345552 | 6.5655 |
| XAUUSD | 22 | 40.9% | 0.164794 | 3.6255 |
| AUDUSD | 20 | 35.0% | -0.111115 | -2.2223 |
| USDCAD | 36 | 30.6% | -0.236683 | -8.5206 |
| NZDUSD | 24 | 25.0% | -0.489212 | -11.7411 |
| EURJPY | 21 | 33.3% | -0.097337 | -2.0441 |
| GBPJPY | 23 | 30.4% | -0.156435 | -3.598 |
| XAGUSD | 21 | 28.6% | -0.304364 | -6.3916 |
| US500 | 35 | 45.7% | 0.20177 | 7.062 |
| US30 | 31 | 48.4% | 0.254261 | 7.8821 |
| DE40 | 32 | 15.6% | -0.637803 | -20.4097 |

### ORB30_RR3_SESS

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 28 | 39.3% | 0.367164 | 10.2806 |
| GBPUSD | 23 | 21.7% | -0.304053 | -6.9932 |
| USDJPY | 19 | 47.4% | 0.431382 | 8.1963 |
| XAUUSD | 22 | 40.9% | 0.371187 | 8.1661 |
| AUDUSD | 20 | 35.0% | 0.205531 | 4.1106 |
| USDCAD | 36 | 27.8% | -0.151138 | -5.441 |
| NZDUSD | 24 | 20.8% | -0.455705 | -10.9369 |
| EURJPY | 21 | 28.6% | -0.140181 | -2.9438 |
| GBPJPY | 23 | 21.7% | -0.452587 | -10.4095 |
| XAGUSD | 21 | 28.6% | -0.102693 | -2.1566 |
| US500 | 34 | 44.1% | 0.232149 | 7.8931 |
| US30 | 31 | 38.7% | 0.194115 | 6.0176 |
| DE40 | 32 | 15.6% | -0.531942 | -17.0221 |

### ORB30_RR3_TS4h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 29 | 34.5% | 0.189083 | 5.4834 |
| GBPUSD | 23 | 17.4% | -0.334644 | -7.6968 |
| USDJPY | 19 | 42.1% | 0.428597 | 8.1433 |
| XAUUSD | 22 | 40.9% | 0.435754 | 9.5866 |
| AUDUSD | 20 | 35.0% | 0.188885 | 3.7777 |
| USDCAD | 36 | 27.8% | -0.094951 | -3.4183 |
| NZDUSD | 24 | 20.8% | -0.447546 | -10.7411 |
| EURJPY | 21 | 23.8% | -0.260976 | -5.4805 |
| GBPJPY | 23 | 21.7% | -0.319937 | -7.3586 |
| XAGUSD | 21 | 28.6% | -0.113888 | -2.3916 |
| US500 | 35 | 42.9% | 0.295968 | 10.3589 |
| US30 | 31 | 38.7% | 0.136332 | 4.2263 |
| DE40 | 32 | 15.6% | -0.544053 | -17.4097 |

### ORB60_RR1_SESS

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 8 | 50.0% | -0.145846 | -1.1668 |
| GBPUSD | 7 | 57.1% | 0.07667 | 0.5367 |
| USDJPY | 2 | 50.0% | 0.256051 | 0.5121 |
| XAUUSD | 8 | 25.0% | -0.517705 | -4.1416 |
| AUDUSD | 2 | 0.0% | -1.061087 | -2.1222 |
| USDCAD | 12 | 25.0% | -0.545518 | -6.5462 |
| NZDUSD | 3 | 66.7% | 0.528974 | 1.5869 |
| EURJPY | 8 | 37.5% | -0.31548 | -2.5238 |
| GBPJPY | 8 | 75.0% | 0.418192 | 3.3455 |
| XAGUSD | 8 | 25.0% | -0.586523 | -4.6922 |
| US500 | 13 | 76.9% | 0.42361 | 5.5069 |
| US30 | 15 | 40.0% | -0.261209 | -3.9181 |
| DE40 | 15 | 40.0% | -0.229887 | -3.4483 |

### ORB60_RR1_TS4h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 8 | 50.0% | -0.086645 | -0.6932 |
| GBPUSD | 7 | 57.1% | 0.07667 | 0.5367 |
| USDJPY | 2 | 100.0% | 0.533158 | 1.0663 |
| XAUUSD | 8 | 25.0% | -0.517705 | -4.1416 |
| AUDUSD | 2 | 0.0% | -1.061087 | -2.1222 |
| USDCAD | 12 | 25.0% | -0.630571 | -7.5669 |
| NZDUSD | 3 | 66.7% | 0.218432 | 0.6553 |
| EURJPY | 8 | 37.5% | -0.31548 | -2.5238 |
| GBPJPY | 8 | 75.0% | 0.495604 | 3.9648 |
| XAGUSD | 8 | 25.0% | -0.586523 | -4.6922 |
| US500 | 13 | 76.9% | 0.444406 | 5.7773 |
| US30 | 15 | 40.0% | -0.261209 | -3.9181 |
| DE40 | 15 | 40.0% | -0.257313 | -3.8597 |

### ORB60_RR2_SESS

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 8 | 37.5% | -0.145846 | -1.1668 |
| GBPUSD | 7 | 57.1% | 0.648099 | 4.5367 |
| USDJPY | 2 | 50.0% | 0.756051 | 1.5121 |
| XAUUSD | 8 | 12.5% | -0.728958 | -5.8317 |
| AUDUSD | 2 | 0.0% | -1.061087 | -2.1222 |
| USDCAD | 12 | 16.7% | -0.474051 | -5.6886 |
| NZDUSD | 3 | 33.3% | 0.195641 | 0.5869 |
| EURJPY | 8 | 37.5% | 0.05952 | 0.4762 |
| GBPJPY | 8 | 62.5% | 0.731258 | 5.8501 |
| XAGUSD | 8 | 12.5% | -0.711523 | -5.6922 |
| US500 | 13 | 61.5% | 0.500309 | 6.504 |
| US30 | 15 | 40.0% | 0.067647 | 1.0147 |
| DE40 | 15 | 33.3% | -0.132547 | -1.9882 |

### ORB60_RR2_TS4h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 8 | 50.0% | 0.217017 | 1.7361 |
| GBPUSD | 7 | 57.1% | 0.648099 | 4.5367 |
| USDJPY | 2 | 100.0% | 1.033158 | 2.0663 |
| XAUUSD | 8 | 12.5% | -0.707258 | -5.6581 |
| AUDUSD | 2 | 0.0% | -1.061087 | -2.1222 |
| USDCAD | 12 | 25.0% | -0.380571 | -4.5669 |
| NZDUSD | 3 | 33.3% | -0.114901 | -0.3447 |
| EURJPY | 8 | 37.5% | 0.05952 | 0.4762 |
| GBPJPY | 8 | 62.5% | 0.712025 | 5.6962 |
| XAGUSD | 8 | 12.5% | -0.711523 | -5.6922 |
| US500 | 13 | 53.8% | 0.561653 | 7.3015 |
| US30 | 15 | 40.0% | 0.091716 | 1.3757 |
| DE40 | 15 | 33.3% | -0.15362 | -2.3043 |

### ORB60_RR3_SESS

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 8 | 37.5% | -0.082477 | -0.6598 |
| GBPUSD | 7 | 42.9% | 0.648099 | 4.5367 |
| USDJPY | 2 | 50.0% | 1.256051 | 2.5121 |
| XAUUSD | 8 | 12.5% | -0.728958 | -5.8317 |
| AUDUSD | 2 | 0.0% | -1.061087 | -2.1222 |
| USDCAD | 12 | 16.7% | -0.407957 | -4.8955 |
| NZDUSD | 3 | 33.3% | 0.528974 | 1.5869 |
| EURJPY | 8 | 37.5% | 0.023038 | 0.1843 |
| GBPJPY | 8 | 62.5% | 1.040224 | 8.3218 |
| XAGUSD | 8 | 12.5% | -0.586523 | -4.6922 |
| US500 | 13 | 61.5% | 0.418742 | 5.4436 |
| US30 | 15 | 33.3% | 0.03915 | 0.5872 |
| DE40 | 15 | 33.3% | -0.026618 | -0.3993 |

### ORB60_RR3_TS4h

| Simbol | n | Win rate | EV (R/trade) | Total R |
|---|---|---|---|---|
| EURUSD | 8 | 50.0% | 0.260118 | 2.0809 |
| GBPUSD | 7 | 42.9% | 0.648099 | 4.5367 |
| USDJPY | 2 | 100.0% | 1.533158 | 3.0663 |
| XAUUSD | 8 | 12.5% | -0.707258 | -5.6581 |
| AUDUSD | 2 | 0.0% | -1.061087 | -2.1222 |
| USDCAD | 12 | 25.0% | -0.198899 | -2.3868 |
| NZDUSD | 3 | 33.3% | 0.218432 | 0.6553 |
| EURJPY | 8 | 37.5% | 0.013957 | 0.1117 |
| GBPJPY | 8 | 62.5% | 1.056369 | 8.451 |
| XAGUSD | 8 | 12.5% | -0.586523 | -4.6922 |
| US500 | 13 | 53.8% | 0.74261 | 9.6539 |
| US30 | 15 | 33.3% | 0.080946 | 1.2142 |
| DE40 | 15 | 33.3% | -0.145591 | -2.1839 |

## BAGIAN 2 — Kelayakan uji reaksi berita historis 2026

- Database lokal (`data/ototrade.db`, dibaca read-only): calendar_events=0; news_items=0.
- Rentang `calendar_events` di DB: [None, None]; hari high-impact 2026 di DB: 0.
- File kalender/berita di `data/`: tidak ada.
- Sumber modul news `thisweek` (https://nfs.faireconomy.media/ff_calendar_thisweek.json): status=200, jumlah=103, high-impact=23, rentang=['2026-12-06T19:35:00-05:00', '2026-12-11T14:15:00-05:00'], hari berbeda=6.
- Sumber modul news `nextweek_probe` (https://nfs.faireconomy.media/ff_calendar_nextweek.json): status=404, jumlah=-, high-impact=-, rentang=None, hari berbeda=-.
- Total hari berbeda high-impact 2026 yang benar-benar ditemukan pada sumber-sumber di atas: **5** (contoh awal: ['2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11']).

**Kesimpulan Bagian 2: uji reaksi berita TIDAK BISA dilakukan dengan data ini.** Sumber yang tersedia hanya kalender minggu berjalan (dan tabel DB lokal kosong), bukan arsip historis 2026. Tidak ada timestamp yang dikarang.

Data yang dibutuhkan untuk uji berita yang valid:

1. Arsip kalender ekonomi historis untuk seluruh jendela uji (2026) dengan timestamp terjadwal dalam UTC per event — bukan waktu publikasi artikel RSS dan bukan tanggal rilis aktual sesudahnya.
2. Per event: mata uang/negara, impact terjadwal (high/medium/low), judul seri, serta actual/forecast/previous bila reaksi terhadap kejutan ingin diuji.
3. Sumber arsip yang dapat diakses berulang (mis. ekspor kalender bulanan ForexFactory/Investing, arsip penyedia data berita terjadwal, atau rekaman kalender broker) dengan lisensi/catatan zona waktu yang jelas.
4. Definisi uji yang dibekukan sebelum melihat hasil (jendela reaksi, jarak dari timestamp, filter mata uang per simbol).

## Kesimpulan ORB

Ada sel positif secara deskriptif, tetapi dengan 18 sel yang diuji, sel terbaik hanya hipotesis untuk uji forward — bukan bukti dan bukan dasar memilih pemenang atau mengubah config live. Bot tetap paused/paper.

## Caveat ORB

- Satu jendela data yang sama dengan riset sebelumnya; regime lain bisa berbeda.
- Urutan intrabar SL/TP dalam satu bar M1 tidak diketahui: dipakai SL-dulu yang konservatif.
- Sampel London dan New York pada hari yang sama diperlakukan independen; tumpang tindih posisi antar-sesi tidak disimulasikan sebagai satu portofolio.
- News blackout tidak diterapkan pada riset ORB ini (tidak ada kalender historis — lihat Bagian 2).

## JSON mentah

```json
{
  "cells": {
    "ORB15_RR1_SESS": {
      "ev_r_after_cost": -0.11965,
      "ev_r_double_cost": -0.23396,
      "ev_r_gross": -0.00534,
      "exit_reasons": {
        "sl": 285,
        "time_exit": 11,
        "tp": 281
      },
      "max_drawdown_r": 70.002472,
      "n": 577,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.02146,
          "n": 42,
          "total_r": 0.9013,
          "win_rate": 0.5952
        },
        "DE40": {
          "ev_r": -0.484188,
          "n": 42,
          "total_r": -20.3359,
          "win_rate": 0.3095
        },
        "EURJPY": {
          "ev_r": 0.151073,
          "n": 53,
          "total_r": 8.0069,
          "win_rate": 0.6226
        },
        "EURUSD": {
          "ev_r": -0.095388,
          "n": 46,
          "total_r": -4.3878,
          "win_rate": 0.5217
        },
        "GBPJPY": {
          "ev_r": 0.045771,
          "n": 45,
          "total_r": 2.0597,
          "win_rate": 0.5778
        },
        "GBPUSD": {
          "ev_r": -0.044704,
          "n": 46,
          "total_r": -2.0564,
          "win_rate": 0.5217
        },
        "NZDUSD": {
          "ev_r": -0.361822,
          "n": 45,
          "total_r": -16.282,
          "win_rate": 0.4222
        },
        "US30": {
          "ev_r": -0.125155,
          "n": 43,
          "total_r": -5.3817,
          "win_rate": 0.4884
        },
        "US500": {
          "ev_r": -0.200363,
          "n": 47,
          "total_r": -9.4171,
          "win_rate": 0.4681
        },
        "USDCAD": {
          "ev_r": -0.222469,
          "n": 50,
          "total_r": -11.1235,
          "win_rate": 0.46
        },
        "USDJPY": {
          "ev_r": -0.174858,
          "n": 38,
          "total_r": -6.6446,
          "win_rate": 0.4474
        },
        "XAGUSD": {
          "ev_r": -0.154799,
          "n": 42,
          "total_r": -6.5015,
          "win_rate": 0.4762
        },
        "XAUUSD": {
          "ev_r": 0.055913,
          "n": 38,
          "total_r": 2.1247,
          "win_rate": 0.5263
        }
      },
      "total_r": -69.0379,
      "win_rate": 0.4974
    },
    "ORB15_RR1_TS4h": {
      "ev_r_after_cost": -0.119607,
      "ev_r_double_cost": -0.233773,
      "ev_r_gross": -0.005442,
      "exit_reasons": {
        "sl": 287,
        "time_exit": 9,
        "tp": 282
      },
      "max_drawdown_r": 70.09749,
      "n": 578,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": -0.012848,
          "n": 42,
          "total_r": -0.5396,
          "win_rate": 0.5714
        },
        "DE40": {
          "ev_r": -0.484188,
          "n": 42,
          "total_r": -20.3359,
          "win_rate": 0.3095
        },
        "EURJPY": {
          "ev_r": 0.148461,
          "n": 53,
          "total_r": 7.8684,
          "win_rate": 0.6226
        },
        "EURUSD": {
          "ev_r": -0.097794,
          "n": 46,
          "total_r": -4.4985,
          "win_rate": 0.5217
        },
        "GBPJPY": {
          "ev_r": 0.045771,
          "n": 45,
          "total_r": 2.0597,
          "win_rate": 0.5778
        },
        "GBPUSD": {
          "ev_r": -0.044704,
          "n": 46,
          "total_r": -2.0564,
          "win_rate": 0.5217
        },
        "NZDUSD": {
          "ev_r": -0.361822,
          "n": 45,
          "total_r": -16.282,
          "win_rate": 0.4222
        },
        "US30": {
          "ev_r": -0.125155,
          "n": 43,
          "total_r": -5.3817,
          "win_rate": 0.4884
        },
        "US500": {
          "ev_r": -0.19804,
          "n": 47,
          "total_r": -9.3079,
          "win_rate": 0.4681
        },
        "USDCAD": {
          "ev_r": -0.253639,
          "n": 50,
          "total_r": -12.6819,
          "win_rate": 0.46
        },
        "USDJPY": {
          "ev_r": -0.188213,
          "n": 39,
          "total_r": -7.3403,
          "win_rate": 0.4359
        },
        "XAGUSD": {
          "ev_r": -0.107621,
          "n": 42,
          "total_r": -4.5201,
          "win_rate": 0.5
        },
        "XAUUSD": {
          "ev_r": 0.10219,
          "n": 38,
          "total_r": 3.8832,
          "win_rate": 0.5526
        }
      },
      "total_r": -69.1329,
      "win_rate": 0.4983
    },
    "ORB15_RR2_SESS": {
      "ev_r_after_cost": -0.113736,
      "ev_r_double_cost": -0.228046,
      "ev_r_gross": 0.000574,
      "exit_reasons": {
        "sl": 370,
        "time_exit": 29,
        "tp": 178
      },
      "max_drawdown_r": 69.028756,
      "n": 577,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.258183,
          "n": 42,
          "total_r": 10.8437,
          "win_rate": 0.5
        },
        "DE40": {
          "ev_r": -0.603236,
          "n": 42,
          "total_r": -25.3359,
          "win_rate": 0.1667
        },
        "EURJPY": {
          "ev_r": 0.067173,
          "n": 53,
          "total_r": 3.5602,
          "win_rate": 0.4151
        },
        "EURUSD": {
          "ev_r": -0.072177,
          "n": 46,
          "total_r": -3.3201,
          "win_rate": 0.3696
        },
        "GBPJPY": {
          "ev_r": -0.238389,
          "n": 45,
          "total_r": -10.7275,
          "win_rate": 0.2889
        },
        "GBPUSD": {
          "ev_r": 0.058323,
          "n": 46,
          "total_r": 2.6828,
          "win_rate": 0.3913
        },
        "NZDUSD": {
          "ev_r": -0.556468,
          "n": 45,
          "total_r": -25.0411,
          "win_rate": 0.2222
        },
        "US30": {
          "ev_r": -0.008876,
          "n": 43,
          "total_r": -0.3817,
          "win_rate": 0.3721
        },
        "US500": {
          "ev_r": -0.248788,
          "n": 47,
          "total_r": -11.693,
          "win_rate": 0.3191
        },
        "USDCAD": {
          "ev_r": -0.226856,
          "n": 50,
          "total_r": -11.3428,
          "win_rate": 0.3
        },
        "USDJPY": {
          "ev_r": 0.0883,
          "n": 38,
          "total_r": 3.3554,
          "win_rate": 0.3947
        },
        "XAGUSD": {
          "ev_r": -0.118826,
          "n": 42,
          "total_r": -4.9907,
          "win_rate": 0.3333
        },
        "XAUUSD": {
          "ev_r": 0.178029,
          "n": 38,
          "total_r": 6.7651,
          "win_rate": 0.4211
        }
      },
      "total_r": -65.6256,
      "win_rate": 0.3449
    },
    "ORB15_RR2_TS4h": {
      "ev_r_after_cost": -0.106168,
      "ev_r_double_cost": -0.220334,
      "ev_r_gross": 0.007997,
      "exit_reasons": {
        "sl": 369,
        "time_exit": 30,
        "tp": 179
      },
      "max_drawdown_r": 64.362802,
      "n": 578,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.217691,
          "n": 42,
          "total_r": 9.143,
          "win_rate": 0.4762
        },
        "DE40": {
          "ev_r": -0.603236,
          "n": 42,
          "total_r": -25.3359,
          "win_rate": 0.1667
        },
        "EURJPY": {
          "ev_r": 0.065903,
          "n": 53,
          "total_r": 3.4928,
          "win_rate": 0.4151
        },
        "EURUSD": {
          "ev_r": -0.078902,
          "n": 46,
          "total_r": -3.6295,
          "win_rate": 0.3696
        },
        "GBPJPY": {
          "ev_r": -0.186964,
          "n": 45,
          "total_r": -8.4134,
          "win_rate": 0.3333
        },
        "GBPUSD": {
          "ev_r": 0.09266,
          "n": 46,
          "total_r": 4.2624,
          "win_rate": 0.3913
        },
        "NZDUSD": {
          "ev_r": -0.606267,
          "n": 45,
          "total_r": -27.282,
          "win_rate": 0.2
        },
        "US30": {
          "ev_r": -0.008876,
          "n": 43,
          "total_r": -0.3817,
          "win_rate": 0.3721
        },
        "US500": {
          "ev_r": -0.232591,
          "n": 47,
          "total_r": -10.9318,
          "win_rate": 0.3191
        },
        "USDCAD": {
          "ev_r": -0.253639,
          "n": 50,
          "total_r": -12.6819,
          "win_rate": 0.3
        },
        "USDJPY": {
          "ev_r": 0.068197,
          "n": 39,
          "total_r": 2.6597,
          "win_rate": 0.3846
        },
        "XAGUSD": {
          "ev_r": -0.031205,
          "n": 42,
          "total_r": -1.3106,
          "win_rate": 0.381
        },
        "XAUUSD": {
          "ev_r": 0.237987,
          "n": 38,
          "total_r": 9.0435,
          "win_rate": 0.4474
        }
      },
      "total_r": -61.3653,
      "win_rate": 0.3495
    },
    "ORB15_RR3_SESS": {
      "ev_r_after_cost": -0.094845,
      "ev_r_double_cost": -0.209155,
      "ev_r_gross": 0.019465,
      "exit_reasons": {
        "sl": 406,
        "time_exit": 44,
        "tp": 127
      },
      "max_drawdown_r": 59.846757,
      "n": 577,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.305802,
          "n": 42,
          "total_r": 12.8437,
          "win_rate": 0.4048
        },
        "DE40": {
          "ev_r": -0.436569,
          "n": 42,
          "total_r": -18.3359,
          "win_rate": 0.1667
        },
        "EURJPY": {
          "ev_r": 0.17826,
          "n": 53,
          "total_r": 9.4478,
          "win_rate": 0.3585
        },
        "EURUSD": {
          "ev_r": 0.057054,
          "n": 46,
          "total_r": 2.6245,
          "win_rate": 0.3261
        },
        "GBPJPY": {
          "ev_r": -0.275879,
          "n": 45,
          "total_r": -12.4146,
          "win_rate": 0.2222
        },
        "GBPUSD": {
          "ev_r": -0.066855,
          "n": 46,
          "total_r": -3.0753,
          "win_rate": 0.2826
        },
        "NZDUSD": {
          "ev_r": -0.477587,
          "n": 45,
          "total_r": -21.4914,
          "win_rate": 0.2
        },
        "US30": {
          "ev_r": -0.054494,
          "n": 43,
          "total_r": -2.3432,
          "win_rate": 0.2791
        },
        "US500": {
          "ev_r": -0.163543,
          "n": 47,
          "total_r": -7.6865,
          "win_rate": 0.2766
        },
        "USDCAD": {
          "ev_r": -0.379068,
          "n": 50,
          "total_r": -18.9534,
          "win_rate": 0.2
        },
        "USDJPY": {
          "ev_r": 0.226047,
          "n": 38,
          "total_r": 8.5898,
          "win_rate": 0.3684
        },
        "XAGUSD": {
          "ev_r": -0.392563,
          "n": 42,
          "total_r": -16.4876,
          "win_rate": 0.2143
        },
        "XAUUSD": {
          "ev_r": 0.330441,
          "n": 38,
          "total_r": 12.5567,
          "win_rate": 0.3947
        }
      },
      "total_r": -54.7255,
      "win_rate": 0.2825
    },
    "ORB15_RR3_TS4h": {
      "ev_r_after_cost": -0.079434,
      "ev_r_double_cost": -0.1936,
      "ev_r_gross": 0.034731,
      "exit_reasons": {
        "sl": 397,
        "time_exit": 58,
        "tp": 123
      },
      "max_drawdown_r": 51.034301,
      "n": 578,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.245479,
          "n": 42,
          "total_r": 10.3101,
          "win_rate": 0.381
        },
        "DE40": {
          "ev_r": -0.488271,
          "n": 42,
          "total_r": -20.5074,
          "win_rate": 0.1667
        },
        "EURJPY": {
          "ev_r": 0.234258,
          "n": 53,
          "total_r": 12.4157,
          "win_rate": 0.3774
        },
        "EURUSD": {
          "ev_r": 0.03912,
          "n": 46,
          "total_r": 1.7995,
          "win_rate": 0.3261
        },
        "GBPJPY": {
          "ev_r": -0.256014,
          "n": 45,
          "total_r": -11.5206,
          "win_rate": 0.2667
        },
        "GBPUSD": {
          "ev_r": -0.013775,
          "n": 46,
          "total_r": -0.6337,
          "win_rate": 0.2826
        },
        "NZDUSD": {
          "ev_r": -0.524834,
          "n": 45,
          "total_r": -23.6175,
          "win_rate": 0.1778
        },
        "US30": {
          "ev_r": -0.0341,
          "n": 43,
          "total_r": -1.4663,
          "win_rate": 0.3023
        },
        "US500": {
          "ev_r": -0.173278,
          "n": 47,
          "total_r": -8.1441,
          "win_rate": 0.2766
        },
        "USDCAD": {
          "ev_r": -0.391319,
          "n": 50,
          "total_r": -19.5659,
          "win_rate": 0.2
        },
        "USDJPY": {
          "ev_r": 0.103027,
          "n": 39,
          "total_r": 4.0181,
          "win_rate": 0.359
        },
        "XAGUSD": {
          "ev_r": -0.141281,
          "n": 42,
          "total_r": -5.9338,
          "win_rate": 0.2857
        },
        "XAUUSD": {
          "ev_r": 0.445602,
          "n": 38,
          "total_r": 16.9329,
          "win_rate": 0.4211
        }
      },
      "total_r": -45.913,
      "win_rate": 0.2924
    },
    "ORB30_RR1_SESS": {
      "ev_r_after_cost": -0.141615,
      "ev_r_double_cost": -0.241391,
      "ev_r_gross": -0.041839,
      "exit_reasons": {
        "sl": 169,
        "time_exit": 11,
        "tp": 154
      },
      "max_drawdown_r": 49.226228,
      "n": 334,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.105641,
          "n": 20,
          "total_r": 2.1128,
          "win_rate": 0.6
        },
        "DE40": {
          "ev_r": -0.51507,
          "n": 32,
          "total_r": -16.4823,
          "win_rate": 0.2812
        },
        "EURJPY": {
          "ev_r": 0.047036,
          "n": 21,
          "total_r": 0.9878,
          "win_rate": 0.5714
        },
        "EURUSD": {
          "ev_r": -0.204265,
          "n": 28,
          "total_r": -5.7194,
          "win_rate": 0.4643
        },
        "GBPJPY": {
          "ev_r": 0.076936,
          "n": 23,
          "total_r": 1.7695,
          "win_rate": 0.6087
        },
        "GBPUSD": {
          "ev_r": -0.379671,
          "n": 23,
          "total_r": -8.7324,
          "win_rate": 0.3478
        },
        "NZDUSD": {
          "ev_r": -0.346342,
          "n": 24,
          "total_r": -8.3122,
          "win_rate": 0.4167
        },
        "US30": {
          "ev_r": -0.002133,
          "n": 31,
          "total_r": -0.0661,
          "win_rate": 0.5484
        },
        "US500": {
          "ev_r": -0.076151,
          "n": 34,
          "total_r": -2.5891,
          "win_rate": 0.5294
        },
        "USDCAD": {
          "ev_r": -0.208905,
          "n": 36,
          "total_r": -7.5206,
          "win_rate": 0.4722
        },
        "USDJPY": {
          "ev_r": 0.137428,
          "n": 19,
          "total_r": 2.6111,
          "win_rate": 0.5789
        },
        "XAGUSD": {
          "ev_r": -0.330904,
          "n": 21,
          "total_r": -6.949,
          "win_rate": 0.381
        },
        "XAUUSD": {
          "ev_r": 0.072293,
          "n": 22,
          "total_r": 1.5904,
          "win_rate": 0.5455
        }
      },
      "total_r": -47.2995,
      "win_rate": 0.482
    },
    "ORB30_RR1_TS4h": {
      "ev_r_after_cost": -0.141572,
      "ev_r_double_cost": -0.241089,
      "ev_r_gross": -0.042055,
      "exit_reasons": {
        "sl": 172,
        "time_exit": 7,
        "tp": 157
      },
      "max_drawdown_r": 49.495023,
      "n": 336,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.071019,
          "n": 20,
          "total_r": 1.4204,
          "win_rate": 0.6
        },
        "DE40": {
          "ev_r": -0.51507,
          "n": 32,
          "total_r": -16.4823,
          "win_rate": 0.2812
        },
        "EURJPY": {
          "ev_r": 0.040445,
          "n": 21,
          "total_r": 0.8494,
          "win_rate": 0.5714
        },
        "EURUSD": {
          "ev_r": -0.220385,
          "n": 29,
          "total_r": -6.3912,
          "win_rate": 0.4483
        },
        "GBPJPY": {
          "ev_r": 0.112061,
          "n": 23,
          "total_r": 2.5774,
          "win_rate": 0.6087
        },
        "GBPUSD": {
          "ev_r": -0.379671,
          "n": 23,
          "total_r": -8.7324,
          "win_rate": 0.3478
        },
        "NZDUSD": {
          "ev_r": -0.346342,
          "n": 24,
          "total_r": -8.3122,
          "win_rate": 0.4167
        },
        "US30": {
          "ev_r": -0.002133,
          "n": 31,
          "total_r": -0.0661,
          "win_rate": 0.5484
        },
        "US500": {
          "ev_r": -0.093072,
          "n": 35,
          "total_r": -3.2575,
          "win_rate": 0.5143
        },
        "USDCAD": {
          "ev_r": -0.208905,
          "n": 36,
          "total_r": -7.5206,
          "win_rate": 0.4722
        },
        "USDJPY": {
          "ev_r": 0.195025,
          "n": 19,
          "total_r": 3.7055,
          "win_rate": 0.5789
        },
        "XAGUSD": {
          "ev_r": -0.330904,
          "n": 21,
          "total_r": -6.949,
          "win_rate": 0.381
        },
        "XAUUSD": {
          "ev_r": 0.072293,
          "n": 22,
          "total_r": 1.5904,
          "win_rate": 0.5455
        }
      },
      "total_r": -47.5682,
      "win_rate": 0.4792
    },
    "ORB30_RR2_SESS": {
      "ev_r_after_cost": -0.120862,
      "ev_r_double_cost": -0.220638,
      "ev_r_gross": -0.021086,
      "exit_reasons": {
        "sl": 211,
        "time_exit": 28,
        "tp": 95
      },
      "max_drawdown_r": 48.46786,
      "n": 334,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": -0.045132,
          "n": 20,
          "total_r": -0.9026,
          "win_rate": 0.35
        },
        "DE40": {
          "ev_r": -0.656942,
          "n": 32,
          "total_r": -21.0221,
          "win_rate": 0.1562
        },
        "EURJPY": {
          "ev_r": -0.037753,
          "n": 21,
          "total_r": -0.7928,
          "win_rate": 0.381
        },
        "EURUSD": {
          "ev_r": 0.010021,
          "n": 28,
          "total_r": 0.2806,
          "win_rate": 0.3929
        },
        "GBPJPY": {
          "ev_r": -0.27089,
          "n": 23,
          "total_r": -6.2305,
          "win_rate": 0.3043
        },
        "GBPUSD": {
          "ev_r": -0.347532,
          "n": 23,
          "total_r": -7.9932,
          "win_rate": 0.2609
        },
        "NZDUSD": {
          "ev_r": -0.497371,
          "n": 24,
          "total_r": -11.9369,
          "win_rate": 0.25
        },
        "US30": {
          "ev_r": 0.27118,
          "n": 31,
          "total_r": 8.4066,
          "win_rate": 0.4839
        },
        "US500": {
          "ev_r": 0.159093,
          "n": 34,
          "total_r": 5.4092,
          "win_rate": 0.4706
        },
        "USDCAD": {
          "ev_r": -0.240554,
          "n": 36,
          "total_r": -8.6599,
          "win_rate": 0.3056
        },
        "USDJPY": {
          "ev_r": 0.317024,
          "n": 19,
          "total_r": 6.0235,
          "win_rate": 0.4737
        },
        "XAGUSD": {
          "ev_r": -0.29317,
          "n": 21,
          "total_r": -6.1566,
          "win_rate": 0.2857
        },
        "XAUUSD": {
          "ev_r": 0.145778,
          "n": 22,
          "total_r": 3.2071,
          "win_rate": 0.4091
        }
      },
      "total_r": -40.3678,
      "win_rate": 0.3473
    },
    "ORB30_RR2_TS4h": {
      "ev_r_after_cost": -0.121668,
      "ev_r_double_cost": -0.221185,
      "ev_r_gross": -0.022151,
      "exit_reasons": {
        "sl": 216,
        "time_exit": 23,
        "tp": 97
      },
      "max_drawdown_r": 51.733657,
      "n": 336,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": -0.111115,
          "n": 20,
          "total_r": -2.2223,
          "win_rate": 0.35
        },
        "DE40": {
          "ev_r": -0.637803,
          "n": 32,
          "total_r": -20.4097,
          "win_rate": 0.1562
        },
        "EURJPY": {
          "ev_r": -0.097337,
          "n": 21,
          "total_r": -2.0441,
          "win_rate": 0.3333
        },
        "EURUSD": {
          "ev_r": -0.082454,
          "n": 29,
          "total_r": -2.3912,
          "win_rate": 0.3448
        },
        "GBPJPY": {
          "ev_r": -0.156435,
          "n": 23,
          "total_r": -3.598,
          "win_rate": 0.3043
        },
        "GBPUSD": {
          "ev_r": -0.378123,
          "n": 23,
          "total_r": -8.6968,
          "win_rate": 0.2174
        },
        "NZDUSD": {
          "ev_r": -0.489212,
          "n": 24,
          "total_r": -11.7411,
          "win_rate": 0.25
        },
        "US30": {
          "ev_r": 0.254261,
          "n": 31,
          "total_r": 7.8821,
          "win_rate": 0.4839
        },
        "US500": {
          "ev_r": 0.20177,
          "n": 35,
          "total_r": 7.062,
          "win_rate": 0.4571
        },
        "USDCAD": {
          "ev_r": -0.236683,
          "n": 36,
          "total_r": -8.5206,
          "win_rate": 0.3056
        },
        "USDJPY": {
          "ev_r": 0.345552,
          "n": 19,
          "total_r": 6.5655,
          "win_rate": 0.4737
        },
        "XAGUSD": {
          "ev_r": -0.304364,
          "n": 21,
          "total_r": -6.3916,
          "win_rate": 0.2857
        },
        "XAUUSD": {
          "ev_r": 0.164794,
          "n": 22,
          "total_r": 3.6255,
          "win_rate": 0.4091
        }
      },
      "total_r": -40.8804,
      "win_rate": 0.3363
    },
    "ORB30_RR3_SESS": {
      "ev_r_after_cost": -0.033649,
      "ev_r_double_cost": -0.133425,
      "ev_r_gross": 0.066127,
      "exit_reasons": {
        "sl": 221,
        "time_exit": 45,
        "tp": 68
      },
      "max_drawdown_r": 36.04363,
      "n": 334,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.205531,
          "n": 20,
          "total_r": 4.1106,
          "win_rate": 0.35
        },
        "DE40": {
          "ev_r": -0.531942,
          "n": 32,
          "total_r": -17.0221,
          "win_rate": 0.1562
        },
        "EURJPY": {
          "ev_r": -0.140181,
          "n": 21,
          "total_r": -2.9438,
          "win_rate": 0.2857
        },
        "EURUSD": {
          "ev_r": 0.367164,
          "n": 28,
          "total_r": 10.2806,
          "win_rate": 0.3929
        },
        "GBPJPY": {
          "ev_r": -0.452587,
          "n": 23,
          "total_r": -10.4095,
          "win_rate": 0.2174
        },
        "GBPUSD": {
          "ev_r": -0.304053,
          "n": 23,
          "total_r": -6.9932,
          "win_rate": 0.2174
        },
        "NZDUSD": {
          "ev_r": -0.455705,
          "n": 24,
          "total_r": -10.9369,
          "win_rate": 0.2083
        },
        "US30": {
          "ev_r": 0.194115,
          "n": 31,
          "total_r": 6.0176,
          "win_rate": 0.3871
        },
        "US500": {
          "ev_r": 0.232149,
          "n": 34,
          "total_r": 7.8931,
          "win_rate": 0.4412
        },
        "USDCAD": {
          "ev_r": -0.151138,
          "n": 36,
          "total_r": -5.441,
          "win_rate": 0.2778
        },
        "USDJPY": {
          "ev_r": 0.431382,
          "n": 19,
          "total_r": 8.1963,
          "win_rate": 0.4737
        },
        "XAGUSD": {
          "ev_r": -0.102693,
          "n": 21,
          "total_r": -2.1566,
          "win_rate": 0.2857
        },
        "XAUUSD": {
          "ev_r": 0.371187,
          "n": 22,
          "total_r": 8.1661,
          "win_rate": 0.4091
        }
      },
      "total_r": -11.2389,
      "win_rate": 0.3144
    },
    "ORB30_RR3_TS4h": {
      "ev_r_after_cost": -0.038453,
      "ev_r_double_cost": -0.13797,
      "ev_r_gross": 0.061063,
      "exit_reasons": {
        "sl": 225,
        "time_exit": 42,
        "tp": 69
      },
      "max_drawdown_r": 41.946257,
      "n": 336,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": 0.188885,
          "n": 20,
          "total_r": 3.7777,
          "win_rate": 0.35
        },
        "DE40": {
          "ev_r": -0.544053,
          "n": 32,
          "total_r": -17.4097,
          "win_rate": 0.1562
        },
        "EURJPY": {
          "ev_r": -0.260976,
          "n": 21,
          "total_r": -5.4805,
          "win_rate": 0.2381
        },
        "EURUSD": {
          "ev_r": 0.189083,
          "n": 29,
          "total_r": 5.4834,
          "win_rate": 0.3448
        },
        "GBPJPY": {
          "ev_r": -0.319937,
          "n": 23,
          "total_r": -7.3586,
          "win_rate": 0.2174
        },
        "GBPUSD": {
          "ev_r": -0.334644,
          "n": 23,
          "total_r": -7.6968,
          "win_rate": 0.1739
        },
        "NZDUSD": {
          "ev_r": -0.447546,
          "n": 24,
          "total_r": -10.7411,
          "win_rate": 0.2083
        },
        "US30": {
          "ev_r": 0.136332,
          "n": 31,
          "total_r": 4.2263,
          "win_rate": 0.3871
        },
        "US500": {
          "ev_r": 0.295968,
          "n": 35,
          "total_r": 10.3589,
          "win_rate": 0.4286
        },
        "USDCAD": {
          "ev_r": -0.094951,
          "n": 36,
          "total_r": -3.4183,
          "win_rate": 0.2778
        },
        "USDJPY": {
          "ev_r": 0.428597,
          "n": 19,
          "total_r": 8.1433,
          "win_rate": 0.4211
        },
        "XAGUSD": {
          "ev_r": -0.113888,
          "n": 21,
          "total_r": -2.3916,
          "win_rate": 0.2857
        },
        "XAUUSD": {
          "ev_r": 0.435754,
          "n": 22,
          "total_r": 9.5866,
          "win_rate": 0.4091
        }
      },
      "total_r": -12.9203,
      "win_rate": 0.3006
    },
    "ORB60_RR1_SESS": {
      "ev_r_after_cost": -0.156615,
      "ev_r_double_cost": -0.232758,
      "ev_r_gross": -0.080473,
      "exit_reasons": {
        "sl": 55,
        "time_exit": 7,
        "tp": 47
      },
      "max_drawdown_r": 21.903585,
      "n": 109,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": -1.061087,
          "n": 2,
          "total_r": -2.1222,
          "win_rate": 0.0
        },
        "DE40": {
          "ev_r": -0.229887,
          "n": 15,
          "total_r": -3.4483,
          "win_rate": 0.4
        },
        "EURJPY": {
          "ev_r": -0.31548,
          "n": 8,
          "total_r": -2.5238,
          "win_rate": 0.375
        },
        "EURUSD": {
          "ev_r": -0.145846,
          "n": 8,
          "total_r": -1.1668,
          "win_rate": 0.5
        },
        "GBPJPY": {
          "ev_r": 0.418192,
          "n": 8,
          "total_r": 3.3455,
          "win_rate": 0.75
        },
        "GBPUSD": {
          "ev_r": 0.07667,
          "n": 7,
          "total_r": 0.5367,
          "win_rate": 0.5714
        },
        "NZDUSD": {
          "ev_r": 0.528974,
          "n": 3,
          "total_r": 1.5869,
          "win_rate": 0.6667
        },
        "US30": {
          "ev_r": -0.261209,
          "n": 15,
          "total_r": -3.9181,
          "win_rate": 0.4
        },
        "US500": {
          "ev_r": 0.42361,
          "n": 13,
          "total_r": 5.5069,
          "win_rate": 0.7692
        },
        "USDCAD": {
          "ev_r": -0.545518,
          "n": 12,
          "total_r": -6.5462,
          "win_rate": 0.25
        },
        "USDJPY": {
          "ev_r": 0.256051,
          "n": 2,
          "total_r": 0.5121,
          "win_rate": 0.5
        },
        "XAGUSD": {
          "ev_r": -0.586523,
          "n": 8,
          "total_r": -4.6922,
          "win_rate": 0.25
        },
        "XAUUSD": {
          "ev_r": -0.517705,
          "n": 8,
          "total_r": -4.1416,
          "win_rate": 0.25
        }
      },
      "total_r": -17.0711,
      "win_rate": 0.4495
    },
    "ORB60_RR1_TS4h": {
      "ev_r_after_cost": -0.160709,
      "ev_r_double_cost": -0.236852,
      "ev_r_gross": -0.084566,
      "exit_reasons": {
        "sl": 58,
        "time_exit": 2,
        "tp": 49
      },
      "max_drawdown_r": 21.614046,
      "n": 109,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": -1.061087,
          "n": 2,
          "total_r": -2.1222,
          "win_rate": 0.0
        },
        "DE40": {
          "ev_r": -0.257313,
          "n": 15,
          "total_r": -3.8597,
          "win_rate": 0.4
        },
        "EURJPY": {
          "ev_r": -0.31548,
          "n": 8,
          "total_r": -2.5238,
          "win_rate": 0.375
        },
        "EURUSD": {
          "ev_r": -0.086645,
          "n": 8,
          "total_r": -0.6932,
          "win_rate": 0.5
        },
        "GBPJPY": {
          "ev_r": 0.495604,
          "n": 8,
          "total_r": 3.9648,
          "win_rate": 0.75
        },
        "GBPUSD": {
          "ev_r": 0.07667,
          "n": 7,
          "total_r": 0.5367,
          "win_rate": 0.5714
        },
        "NZDUSD": {
          "ev_r": 0.218432,
          "n": 3,
          "total_r": 0.6553,
          "win_rate": 0.6667
        },
        "US30": {
          "ev_r": -0.261209,
          "n": 15,
          "total_r": -3.9181,
          "win_rate": 0.4
        },
        "US500": {
          "ev_r": 0.444406,
          "n": 13,
          "total_r": 5.7773,
          "win_rate": 0.7692
        },
        "USDCAD": {
          "ev_r": -0.630571,
          "n": 12,
          "total_r": -7.5669,
          "win_rate": 0.25
        },
        "USDJPY": {
          "ev_r": 0.533158,
          "n": 2,
          "total_r": 1.0663,
          "win_rate": 1.0
        },
        "XAGUSD": {
          "ev_r": -0.586523,
          "n": 8,
          "total_r": -4.6922,
          "win_rate": 0.25
        },
        "XAUUSD": {
          "ev_r": -0.517705,
          "n": 8,
          "total_r": -4.1416,
          "win_rate": 0.25
        }
      },
      "total_r": -17.5173,
      "win_rate": 0.4587
    },
    "ORB60_RR2_SESS": {
      "ev_r_after_cost": -0.018431,
      "ev_r_double_cost": -0.094574,
      "ev_r_gross": 0.057712,
      "exit_reasons": {
        "sl": 63,
        "time_exit": 14,
        "tp": 32
      },
      "max_drawdown_r": 20.425802,
      "n": 109,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": -1.061087,
          "n": 2,
          "total_r": -2.1222,
          "win_rate": 0.0
        },
        "DE40": {
          "ev_r": -0.132547,
          "n": 15,
          "total_r": -1.9882,
          "win_rate": 0.3333
        },
        "EURJPY": {
          "ev_r": 0.05952,
          "n": 8,
          "total_r": 0.4762,
          "win_rate": 0.375
        },
        "EURUSD": {
          "ev_r": -0.145846,
          "n": 8,
          "total_r": -1.1668,
          "win_rate": 0.375
        },
        "GBPJPY": {
          "ev_r": 0.731258,
          "n": 8,
          "total_r": 5.8501,
          "win_rate": 0.625
        },
        "GBPUSD": {
          "ev_r": 0.648099,
          "n": 7,
          "total_r": 4.5367,
          "win_rate": 0.5714
        },
        "NZDUSD": {
          "ev_r": 0.195641,
          "n": 3,
          "total_r": 0.5869,
          "win_rate": 0.3333
        },
        "US30": {
          "ev_r": 0.067647,
          "n": 15,
          "total_r": 1.0147,
          "win_rate": 0.4
        },
        "US500": {
          "ev_r": 0.500309,
          "n": 13,
          "total_r": 6.504,
          "win_rate": 0.6154
        },
        "USDCAD": {
          "ev_r": -0.474051,
          "n": 12,
          "total_r": -5.6886,
          "win_rate": 0.1667
        },
        "USDJPY": {
          "ev_r": 0.756051,
          "n": 2,
          "total_r": 1.5121,
          "win_rate": 0.5
        },
        "XAGUSD": {
          "ev_r": -0.711523,
          "n": 8,
          "total_r": -5.6922,
          "win_rate": 0.125
        },
        "XAUUSD": {
          "ev_r": -0.728958,
          "n": 8,
          "total_r": -5.8317,
          "win_rate": 0.125
        }
      },
      "total_r": -2.009,
      "win_rate": 0.367
    },
    "ORB60_RR2_TS4h": {
      "ev_r_after_cost": 0.02294,
      "ev_r_double_cost": -0.053203,
      "ev_r_gross": 0.099083,
      "exit_reasons": {
        "sl": 65,
        "time_exit": 10,
        "tp": 34
      },
      "max_drawdown_r": 17.272252,
      "n": 109,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": -1.061087,
          "n": 2,
          "total_r": -2.1222,
          "win_rate": 0.0
        },
        "DE40": {
          "ev_r": -0.15362,
          "n": 15,
          "total_r": -2.3043,
          "win_rate": 0.3333
        },
        "EURJPY": {
          "ev_r": 0.05952,
          "n": 8,
          "total_r": 0.4762,
          "win_rate": 0.375
        },
        "EURUSD": {
          "ev_r": 0.217017,
          "n": 8,
          "total_r": 1.7361,
          "win_rate": 0.5
        },
        "GBPJPY": {
          "ev_r": 0.712025,
          "n": 8,
          "total_r": 5.6962,
          "win_rate": 0.625
        },
        "GBPUSD": {
          "ev_r": 0.648099,
          "n": 7,
          "total_r": 4.5367,
          "win_rate": 0.5714
        },
        "NZDUSD": {
          "ev_r": -0.114901,
          "n": 3,
          "total_r": -0.3447,
          "win_rate": 0.3333
        },
        "US30": {
          "ev_r": 0.091716,
          "n": 15,
          "total_r": 1.3757,
          "win_rate": 0.4
        },
        "US500": {
          "ev_r": 0.561653,
          "n": 13,
          "total_r": 7.3015,
          "win_rate": 0.5385
        },
        "USDCAD": {
          "ev_r": -0.380571,
          "n": 12,
          "total_r": -4.5669,
          "win_rate": 0.25
        },
        "USDJPY": {
          "ev_r": 1.033158,
          "n": 2,
          "total_r": 2.0663,
          "win_rate": 1.0
        },
        "XAGUSD": {
          "ev_r": -0.711523,
          "n": 8,
          "total_r": -5.6922,
          "win_rate": 0.125
        },
        "XAUUSD": {
          "ev_r": -0.707258,
          "n": 8,
          "total_r": -5.6581,
          "win_rate": 0.125
        }
      },
      "total_r": 2.5004,
      "win_rate": 0.3853
    },
    "ORB60_RR3_SESS": {
      "ev_r_after_cost": 0.041946,
      "ev_r_double_cost": -0.034197,
      "ev_r_gross": 0.118089,
      "exit_reasons": {
        "sl": 65,
        "time_exit": 27,
        "tp": 17
      },
      "max_drawdown_r": 16.306297,
      "n": 109,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": -1.061087,
          "n": 2,
          "total_r": -2.1222,
          "win_rate": 0.0
        },
        "DE40": {
          "ev_r": -0.026618,
          "n": 15,
          "total_r": -0.3993,
          "win_rate": 0.3333
        },
        "EURJPY": {
          "ev_r": 0.023038,
          "n": 8,
          "total_r": 0.1843,
          "win_rate": 0.375
        },
        "EURUSD": {
          "ev_r": -0.082477,
          "n": 8,
          "total_r": -0.6598,
          "win_rate": 0.375
        },
        "GBPJPY": {
          "ev_r": 1.040224,
          "n": 8,
          "total_r": 8.3218,
          "win_rate": 0.625
        },
        "GBPUSD": {
          "ev_r": 0.648099,
          "n": 7,
          "total_r": 4.5367,
          "win_rate": 0.4286
        },
        "NZDUSD": {
          "ev_r": 0.528974,
          "n": 3,
          "total_r": 1.5869,
          "win_rate": 0.3333
        },
        "US30": {
          "ev_r": 0.03915,
          "n": 15,
          "total_r": 0.5872,
          "win_rate": 0.3333
        },
        "US500": {
          "ev_r": 0.418742,
          "n": 13,
          "total_r": 5.4436,
          "win_rate": 0.6154
        },
        "USDCAD": {
          "ev_r": -0.407957,
          "n": 12,
          "total_r": -4.8955,
          "win_rate": 0.1667
        },
        "USDJPY": {
          "ev_r": 1.256051,
          "n": 2,
          "total_r": 2.5121,
          "win_rate": 0.5
        },
        "XAGUSD": {
          "ev_r": -0.586523,
          "n": 8,
          "total_r": -4.6922,
          "win_rate": 0.125
        },
        "XAUUSD": {
          "ev_r": -0.728958,
          "n": 8,
          "total_r": -5.8317,
          "win_rate": 0.125
        }
      },
      "total_r": 4.5721,
      "win_rate": 0.3486
    },
    "ORB60_RR3_TS4h": {
      "ev_r_after_cost": 0.116761,
      "ev_r_double_cost": 0.040618,
      "ev_r_gross": 0.192903,
      "exit_reasons": {
        "sl": 67,
        "time_exit": 22,
        "tp": 20
      },
      "max_drawdown_r": 12.313671,
      "n": 109,
      "per_symbol": {
        "AUDUSD": {
          "ev_r": -1.061087,
          "n": 2,
          "total_r": -2.1222,
          "win_rate": 0.0
        },
        "DE40": {
          "ev_r": -0.145591,
          "n": 15,
          "total_r": -2.1839,
          "win_rate": 0.3333
        },
        "EURJPY": {
          "ev_r": 0.013957,
          "n": 8,
          "total_r": 0.1117,
          "win_rate": 0.375
        },
        "EURUSD": {
          "ev_r": 0.260118,
          "n": 8,
          "total_r": 2.0809,
          "win_rate": 0.5
        },
        "GBPJPY": {
          "ev_r": 1.056369,
          "n": 8,
          "total_r": 8.451,
          "win_rate": 0.625
        },
        "GBPUSD": {
          "ev_r": 0.648099,
          "n": 7,
          "total_r": 4.5367,
          "win_rate": 0.4286
        },
        "NZDUSD": {
          "ev_r": 0.218432,
          "n": 3,
          "total_r": 0.6553,
          "win_rate": 0.3333
        },
        "US30": {
          "ev_r": 0.080946,
          "n": 15,
          "total_r": 1.2142,
          "win_rate": 0.3333
        },
        "US500": {
          "ev_r": 0.74261,
          "n": 13,
          "total_r": 9.6539,
          "win_rate": 0.5385
        },
        "USDCAD": {
          "ev_r": -0.198899,
          "n": 12,
          "total_r": -2.3868,
          "win_rate": 0.25
        },
        "USDJPY": {
          "ev_r": 1.533158,
          "n": 2,
          "total_r": 3.0663,
          "win_rate": 1.0
        },
        "XAGUSD": {
          "ev_r": -0.586523,
          "n": 8,
          "total_r": -4.6922,
          "win_rate": 0.125
        },
        "XAUUSD": {
          "ev_r": -0.707258,
          "n": 8,
          "total_r": -5.6581,
          "win_rate": 0.125
        }
      },
      "total_r": 12.7269,
      "win_rate": 0.367
    }
  },
  "coverage": [
    {
      "actual": 20000,
      "first": "2023-07-28T02:00:00+00:00",
      "last": "2026-12-04T23:00:00+00:00",
      "requested": 20000,
      "source": "cache",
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
      "source": "cache",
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
      "source": "cache",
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
      "source": "cache",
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
      "source": "cache",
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
      "source": "cache",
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
      "source": "cache",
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
      "source": "cache",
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
      "source": "cache",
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
      "source": "cache",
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
      "source": "cache",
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
      "source": "cache",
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
      "source": "cache",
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
    "breakouts_considered": 0,
    "incomplete_range": 1155,
    "session_days": 1326,
    "warmup_skipped": 0
  },
  "inconclusive_lt100": false,
  "news_investigation": {
    "conclusion_2026_historical_available": false,
    "db": {
      "calendar_events": {
        "high_impact_2026_days": 0,
        "high_impact_2026_events": 0,
        "range": [
          null,
          null
        ],
        "rows": 0
      },
      "news_items": {
        "rows": 0
      }
    },
    "files": [],
    "high_impact_2026_days_sample": [
      "2026-12-07",
      "2026-12-08",
      "2026-12-09",
      "2026-12-10",
      "2026-12-11"
    ],
    "high_impact_2026_distinct_days": 5,
    "sources": {
      "module_calendar_url": "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
      "module_rss_feeds": [
        "ForexLive",
        "Investing",
        "FederalReserve",
        "ECB"
      ],
      "nextweek_probe": {
        "status": 404,
        "url": "https://nfs.faireconomy.media/ff_calendar_nextweek.json"
      },
      "thisweek": {
        "count": 103,
        "distinct_days": 6,
        "high_impact_count": 23,
        "range": [
          "2026-12-06T19:35:00-05:00",
          "2026-12-11T14:15:00-05:00"
        ],
        "status": 200,
        "url": "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
      }
    }
  },
  "rejections": {
    "incomplete_opening_range": 1155,
    "no_breakout_passing_stop": 1667,
    "range_width_filter": 133
  },
  "total_setups": 1023
}
```
