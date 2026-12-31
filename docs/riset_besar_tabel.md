# Riset besar: tabel lengkap (dibuat scripts/riset_lapor.py, jangan diedit tangan)

Aturan uji dibekukan di docstring scripts/riset_besar.py. Net dalam R (jarak SL) setelah spread. PF = profit factor. IS = penyaringan, VAL = validasi, HOLD = holdout.

## M1

Hari trading 20260911..20261224 (75). Konfigurasi: 7,200; dengan n IS >= 150: 6,556. Median net IS -0.065 R (kotor -0.003 R); 5.8% konfigurasi net > 0; 5 dengan net > 0 dan t >= 2.
t IS terbaik: data asli +2.55; data acak +2.38, +2.73, +2.67. Jumlah net>0 dan t>=2 pada data acak: 6, 1, 8. Reality Check: p terkecil 0.651.

### Finalis (aturan beku)

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PIVOT_PANTUL | ikut | semua | E5 | 213 | 44.6% | 1.47 | +0.197 | +2.55 | 114 | -0.116 | 105 | 30.5% | 0.64 | -0.196 | -1.88 | tidak terbukti |
| ORB_NY_30_GAGAL | ikut | sesi | E5 | 256 | 42.2% | 1.40 | +0.168 | +2.12 | 178 | +0.053 | 109 | 36.7% | 0.91 | -0.049 | -0.36 | tidak terbukti |
| RANGE_FILTER | ikut | bot | E5 | 867 | 41.5% | 1.15 | +0.067 | +2.06 | 593 | -0.098 | 383 | 38.1% | 0.95 | -0.023 | -0.27 | tidak terbukti |
| RSI14_20_80 | ikut | bot | E5 | 152 | 46.1% | 1.53 | +0.199 | +2.05 | 110 | +0.080 | 60 | 40.0% | 1.02 | +0.010 | +0.07 | tidak terbukti |

### Win rate tertinggi di IS (jebakan win rate)

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BINTANG_PAGI | balik | tren | E1 | 167 | 71.3% | 1.05 | +0.008 | +0.21 | 125 | -0.077 | 103 | 69.9% | 0.67 | -0.068 | -1.22 |  |
| DONCHIAN_55 | balik | tren | E1 | 213 | 70.9% | 0.99 | -0.002 | -0.07 | 118 | -0.016 | 87 | 66.7% | 0.60 | -0.099 | -2.18 |  |
| R00_acak | ikut | tren | E1 | 273 | 70.7% | 1.01 | +0.001 | +0.06 | 192 | +0.017 | 146 | 69.2% | 0.81 | -0.035 | -1.04 |  |
| PIVOT_PANTUL | ikut | semua | E1 | 332 | 69.9% | 0.87 | -0.025 | -1.13 | 192 | -0.085 | 160 | 61.3% | 0.56 | -0.095 | -2.38 |  |
| PIVOT_PANTUL | ikut | sesi | E1 | 289 | 69.6% | 0.85 | -0.028 | -1.28 | 156 | -0.105 | 138 | 60.1% | 0.54 | -0.106 | -2.25 |  |
| VWAP_PANTUL | ikut | tren | E1 | 223 | 69.5% | 0.77 | -0.045 | -1.52 | 156 | -0.099 | 102 | 67.6% | 0.70 | -0.060 | -1.48 |  |
| ORB_LDN_15_GAGAL | ikut | bot | E1 | 390 | 69.5% | 0.84 | -0.029 | -1.29 | 231 | -0.037 | 140 | 67.9% | 0.80 | -0.037 | -1.37 |  |
| T10_supertrend5 | balik | semua | E1 | 527 | 69.4% | 0.85 | -0.028 | -1.54 | 289 | -0.037 | 228 | 68.9% | 0.77 | -0.043 | -1.26 |  |

### Profit factor tertinggi di IS

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RSI14_20_80 | ikut | bot | E5 | 152 | 46.1% | 1.53 | +0.199 | +2.05 | 110 | +0.080 | 60 | 40.0% | 1.02 | +0.010 | +0.07 |  |
| PIVOT_PANTUL | ikut | semua | E5 | 213 | 44.6% | 1.47 | +0.197 | +2.55 | 114 | -0.116 | 105 | 30.5% | 0.64 | -0.196 | -1.88 |  |
| PIVOT_PANTUL | ikut | bot | E5 | 163 | 46.6% | 1.44 | +0.177 | +1.74 | 85 | -0.051 | 68 | 32.4% | 0.58 | -0.224 | -1.35 |  |
| ORB_NY_30_GAGAL | ikut | bot | E5 | 234 | 41.9% | 1.41 | +0.175 | +1.97 | 156 | +0.066 | 93 | 38.7% | 0.93 | -0.037 | -0.23 |  |
| ORB_NY_30_GAGAL | ikut | semua | E5 | 256 | 42.2% | 1.40 | +0.168 | +2.12 | 179 | +0.047 | 109 | 36.7% | 0.91 | -0.049 | -0.36 |  |
| ORB_NY_30_GAGAL | ikut | sesi | E5 | 256 | 42.2% | 1.40 | +0.168 | +2.12 | 178 | +0.053 | 109 | 36.7% | 0.91 | -0.049 | -0.36 |  |
| PIVOT_PANTUL | ikut | sesi | E5 | 186 | 44.6% | 1.40 | +0.163 | +1.81 | 96 | -0.098 | 91 | 29.7% | 0.58 | -0.227 | -1.70 |  |
| RSI14_20_80 | ikut | sesi | E5 | 188 | 44.7% | 1.37 | +0.147 | +1.60 | 130 | +0.016 | 85 | 45.9% | 1.35 | +0.145 | +1.38 |  |

### Terbaik (t IS) per keluarga metode

| keluarga | sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SMC/ICT | CHOCH | ikut | bot | E4 | 856 | 38.9% | 1.15 | +0.091 | +1.72 | 512 | -0.153 | 346 | 30.3% | 0.80 | -0.139 | -1.82 |  |
| breakout | DONCHIAN_55 | balik | sesi | E5 | 964 | 38.7% | 1.06 | +0.029 | +0.65 | 627 | -0.057 | 415 | 35.9% | 1.02 | +0.011 | +0.18 |  |
| level | PIVOT_PANTUL | ikut | semua | E5 | 213 | 44.6% | 1.47 | +0.197 | +2.55 | 114 | -0.116 | 105 | 30.5% | 0.64 | -0.196 | -1.88 |  |
| pembalikan | RSI14_20_80 | ikut | bot | E5 | 152 | 46.1% | 1.53 | +0.199 | +2.05 | 110 | +0.080 | 60 | 40.0% | 1.02 | +0.010 | +0.07 |  |
| populer | RANGE_FILTER | ikut | bot | E5 | 867 | 41.5% | 1.15 | +0.067 | +2.06 | 593 | -0.098 | 383 | 38.1% | 0.95 | -0.023 | -0.27 |  |
| price action | ENGULFING | ikut | bot | E5 | 1193 | 40.7% | 1.11 | +0.049 | +1.51 | 801 | -0.054 | 527 | 38.1% | 0.91 | -0.045 | -1.07 |  |
| sesi | ORB_NY_30_GAGAL | ikut | sesi | E5 | 256 | 42.2% | 1.40 | +0.168 | +2.12 | 178 | +0.053 | 109 | 36.7% | 0.91 | -0.049 | -0.36 |  |
| skill/lab: dasar | B00_bot_pullback | balik | bot | E4 | 1048 | 35.8% | 1.01 | +0.009 | +0.19 | 693 | -0.126 | 492 | 30.3% | 0.80 | -0.136 | -1.76 |  |
| skill/lab: gabungan | G08_bot_overlap | balik | bot | E4 | 457 | 39.4% | 1.17 | +0.098 | +1.24 | 301 | -0.166 | 221 | 29.4% | 0.76 | -0.168 | -1.46 |  |
| skill/lab: kontrol | R00_acak | ikut | tren | E6 | 258 | 50.0% | 1.18 | +0.023 | +1.07 | 185 | +0.044 | 140 | 49.3% | 0.91 | -0.012 | -0.27 |  |
| skill/lab: tunggal | T01_ema_cross | ikut | bot | E4 | 1019 | 38.4% | 1.11 | +0.068 | +1.72 | 661 | -0.146 | 433 | 31.9% | 0.82 | -0.119 | -2.04 |  |
| skill/lab: tunggal+tren | F03_stoch_t5 | balik | bot | E4 | 826 | 39.1% | 1.15 | +0.091 | +1.95 | 539 | -0.147 | 392 | 29.8% | 0.78 | -0.150 | -1.87 |  |
| tren | AWESOME_NOL | ikut | bot | E4 | 1060 | 39.0% | 1.13 | +0.076 | +1.96 | 671 | -0.111 | 446 | 32.5% | 0.86 | -0.092 | -1.42 |  |

### 30 aturan skill/lab (varian IS terbaik tiap aturan)

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T01_ema_cross | ikut | bot | E4 | 1019 | 38.4% | 1.11 | +0.068 | +1.72 | 661 | -0.146 | 433 | 31.9% | 0.82 | -0.119 | -2.04 |  |
| T02_rsi7_revert | ikut | bot | E5 | 1125 | 38.8% | 1.03 | +0.012 | +0.32 | 747 | -0.022 | 477 | 34.4% | 0.83 | -0.083 | -1.37 |  |
| T03_stoch_extreme | ikut | semua | E5 | 1799 | 35.8% | 0.95 | -0.027 | -0.84 | 1171 | -0.024 | 810 | 38.6% | 0.99 | -0.006 | -0.17 |  |
| T04_macd_flip | ikut | bot | E4 | 1407 | 35.1% | 1.00 | -0.003 | -0.07 | 901 | -0.078 | 597 | 32.2% | 0.86 | -0.097 | -1.42 |  |
| T05_bb_fade | ikut | bot | E5 | 1045 | 37.4% | 1.00 | +0.002 | +0.05 | 712 | -0.015 | 435 | 36.8% | 0.95 | -0.022 | -0.32 |  |
| T06_bb_squeeze | ikut | semua | E5 | 1043 | 38.3% | 0.99 | -0.006 | -0.13 | 692 | +0.008 | 466 | 39.9% | 1.09 | +0.043 | +1.00 |  |
| T07_donchian20 | balik | semua | E5 | 1695 | 36.5% | 0.96 | -0.019 | -0.60 | 1110 | -0.066 | 757 | 36.3% | 0.87 | -0.066 | -1.60 |  |
| T08_engulfing | ikut | bot | E5 | 1193 | 40.7% | 1.11 | +0.049 | +1.51 | 801 | -0.054 | 527 | 38.1% | 0.91 | -0.045 | -1.07 |  |
| T09_pinbar | balik | bot | E5 | 1104 | 38.9% | 1.05 | +0.021 | +0.59 | 721 | -0.033 | 469 | 37.3% | 0.97 | -0.015 | -0.26 |  |
| T10_supertrend5 | ikut | sesi | E5 | 360 | 35.0% | 0.97 | -0.012 | -0.18 | 201 | -0.125 | 154 | 39.6% | 0.94 | -0.028 | -0.27 |  |
| T11_sar5 | ikut | bot | E4 | 758 | 36.9% | 1.05 | +0.029 | +0.71 | 495 | -0.146 | 309 | 28.2% | 0.73 | -0.190 | -2.24 |  |
| B00_bot_pullback | balik | bot | E4 | 1048 | 35.8% | 1.01 | +0.009 | +0.19 | 693 | -0.126 | 492 | 30.3% | 0.80 | -0.136 | -1.76 |  |
| F01_ema_cross_t5 | balik | semua | E5 | 672 | 38.1% | 1.07 | +0.032 | +0.56 | 478 | -0.187 | 319 | 34.2% | 0.94 | -0.030 | -0.36 |  |
| F02_rsi7_pullback | balik | bot | E4 | 840 | 36.8% | 1.02 | +0.012 | +0.27 | 558 | -0.168 | 391 | 30.4% | 0.79 | -0.146 | -1.63 |  |
| F03_stoch_t5 | balik | bot | E4 | 826 | 39.1% | 1.15 | +0.091 | +1.95 | 539 | -0.147 | 392 | 29.8% | 0.78 | -0.150 | -1.87 |  |
| F04_macd_t5 | balik | semua | E5 | 1010 | 37.8% | 1.06 | +0.028 | +0.54 | 697 | -0.097 | 470 | 35.5% | 0.93 | -0.036 | -0.54 |  |
| F05_donchian_t5 | balik | semua | E5 | 1112 | 36.0% | 1.04 | +0.018 | +0.44 | 786 | -0.171 | 512 | 34.8% | 0.85 | -0.076 | -1.16 |  |
| F06_engulf_pb | balik | bot | E5 | 679 | 40.6% | 1.02 | +0.009 | +0.15 | 456 | -0.139 | 303 | 33.0% | 0.73 | -0.145 | -1.82 |  |
| F07_pinbar_pb | balik | semua | E5 | 879 | 38.8% | 1.08 | +0.036 | +0.66 | 567 | -0.148 | 410 | 35.1% | 0.87 | -0.062 | -0.87 |  |
| G01_bot_adx25 | balik | bot | E4 | 583 | 38.4% | 1.13 | +0.077 | +1.09 | 420 | -0.203 | 300 | 28.7% | 0.72 | -0.199 | -1.98 |  |
| G02_bot_rsi_turn | balik | sesi | E5 | 774 | 37.7% | 0.94 | -0.030 | -0.61 | 500 | -0.125 | 360 | 31.1% | 0.80 | -0.103 | -1.32 |  |
| G03_bot_stoch | balik | bot | E4 | 1002 | 35.6% | 1.00 | +0.002 | +0.05 | 664 | -0.131 | 454 | 30.2% | 0.78 | -0.147 | -1.91 |  |
| G04_bot_macd | balik | bot | E5 | 642 | 39.6% | 1.14 | +0.063 | +1.20 | 435 | -0.193 | 291 | 37.5% | 1.15 | +0.067 | +0.54 |  |
| G05_bot_h1 | balik | sesi | E5 | 665 | 39.4% | 1.15 | +0.068 | +1.14 | 461 | -0.171 | 326 | 33.1% | 0.79 | -0.108 | -1.16 |  |
| G06_bot_supertrend | balik | bot | E5 | 853 | 39.2% | 1.00 | +0.001 | +0.02 | 578 | -0.185 | 384 | 33.9% | 0.86 | -0.074 | -0.81 |  |
| G07_bot_ketat | balik | semua | E5 | 508 | 36.4% | 1.01 | +0.004 | +0.07 | 377 | -0.240 | 260 | 35.4% | 0.91 | -0.046 | -0.44 |  |
| G08_bot_overlap | balik | bot | E4 | 457 | 39.4% | 1.17 | +0.098 | +1.24 | 301 | -0.166 | 221 | 29.4% | 0.76 | -0.168 | -1.46 |  |
| G09_donchian_adx_bb | balik | semua | E5 | 581 | 36.3% | 1.10 | +0.048 | +0.90 | 438 | -0.197 | 303 | 32.3% | 0.71 | -0.150 | -2.44 |  |
| G10_cross_rsi_adx | ikut | bot | E4 | 749 | 37.9% | 1.07 | +0.044 | +0.87 | 496 | -0.185 | 331 | 31.4% | 0.79 | -0.145 | -2.27 |  |
| G11_fade_ekstrem | balik | semua | E5 | 381 | 37.3% | 1.03 | +0.014 | +0.23 | 242 | +0.045 | 156 | 41.0% | 1.10 | +0.046 | +0.40 |  |
| R00_acak | ikut | tren | E6 | 258 | 50.0% | 1.18 | +0.023 | +1.07 | 185 | +0.044 | 140 | 49.3% | 0.91 | -0.012 | -0.27 |  |
| B00_bot_pullback | ikut | bot | E1 | 2348 | 63.7% | 0.67 | -0.067 | -7.47 | 1698 | -0.031 | 1068 | 66.5% | 0.82 | -0.033 | -2.17 | = aturan bot sekarang |

### Peringkat indikator/metode (seluruh data, median semua varian; deskriptif, bukan bukti)

| sinyal | keluarga | konfig | median net (R) | varian net > 0 | median win | median PF |
|---|---|---|---|---|---|---|
| ORB_LDN_60 | sesi | 42 | -0.029 | 16.7% | 41.4% | 0.94 |
| BINTANG_PAGI | price action | 48 | -0.040 | 16.7% | 41.5% | 0.86 |
| ORB_LDN_15 | sesi | 36 | -0.041 | 25.0% | 39.5% | 0.79 |
| R00_acak | skill/lab: kontrol | 48 | -0.041 | 16.7% | 42.3% | 0.84 |
| EMA_50_200 | tren | 42 | -0.042 | 35.7% | 42.3% | 0.88 |
| ORB_NY_30 | sesi | 42 | -0.044 | 28.6% | 43.3% | 0.88 |
| CCI_200 | pembalikan | 48 | -0.047 | 0.0% | 40.5% | 0.83 |
| ORB_NY_60 | sesi | 42 | -0.047 | 23.8% | 41.9% | 0.81 |
| G05_bot_h1 | skill/lab: gabungan | 42 | -0.048 | 0.0% | 41.7% | 0.84 |
| ICHIMOKU_TK | tren | 48 | -0.050 | 8.3% | 40.0% | 0.86 |
| G08_bot_overlap | skill/lab: gabungan | 42 | -0.050 | 7.1% | 41.7% | 0.86 |
| AROON_25 | tren | 48 | -0.050 | 4.2% | 41.3% | 0.85 |
| FIB_ZONA | price action | 48 | -0.050 | 6.2% | 41.7% | 0.85 |
| ORB_NY_15_GAGAL | sesi | 42 | -0.051 | 21.4% | 42.7% | 0.84 |
| ORDER_BLOCK | SMC/ICT | 48 | -0.051 | 12.5% | 41.0% | 0.86 |

**Cara menentukan arah** (median semua konfigurasi):

| arah | konfig | median net (R) | net > 0 | median win | median PF |
|---|---|---|---|---|---|
| ikut | 3443 | -0.056 | 8.9% | 41.9% | 0.86 |
| balik | 3379 | -0.061 | 4.8% | 40.4% | 0.84 |

**Filter** (median semua konfigurasi):

| filter | konfig | median net (R) | net > 0 | median win | median PF |
|---|---|---|---|---|---|
| tren | 1494 | -0.046 | 13.5% | 41.9% | 0.88 |
| semua | 1776 | -0.061 | 5.2% | 41.1% | 0.84 |
| sesi | 1776 | -0.062 | 4.8% | 41.2% | 0.84 |
| bot | 1776 | -0.062 | 4.8% | 41.1% | 0.84 |

**Model keluar** (median semua konfigurasi):

| keluar | konfig | median net (R) | net > 0 | median win | median PF |
|---|---|---|---|---|---|
| E6 | 1137 | -0.019 | 4.7% | 47.1% | 0.87 |
| E5 | 1136 | -0.021 | 25.7% | 37.2% | 0.96 |
| E4 | 1136 | -0.047 | 9.9% | 33.6% | 0.93 |
| E1 | 1139 | -0.060 | 0.2% | 65.6% | 0.70 |
| E2 | 1137 | -0.102 | 0.0% | 44.6% | 0.81 |
| E3 | 1137 | -0.109 | 0.4% | 30.8% | 0.84 |

**10 konfigurasi dengan PF tertinggi di seluruh data** (dipilih setelah melihat semua data, jadi pasti terlalu optimistis):

| konfigurasi | n | win | PF | net (R) | t | n holdout | net holdout (R) |
|---|---|---|---|---|---|---|---|
| EMA_50_200 / ikut / tren / E5 | 177 | 45.2% | 1.47 | +0.199 | +2.16 | 31 | +0.570 |
| ORB_NY_30 / ikut / tren / E4 | 183 | 41.5% | 1.39 | +0.223 | +1.88 | 44 | +0.241 |
| ORB_NY_30 / ikut / tren / E5 | 183 | 43.7% | 1.36 | +0.148 | +1.51 | 44 | +0.230 |
| EMA_50_200 / ikut / tren / E4 | 178 | 41.0% | 1.35 | +0.201 | +1.95 | 31 | +0.504 |
| RSI14_20_80 / ikut / bot / E5 | 322 | 44.1% | 1.30 | +0.123 | +1.74 | 60 | +0.010 |
| ORB_LDN_30_GAGAL / ikut / sesi / E5 | 420 | 40.0% | 1.29 | +0.124 | +1.76 | 80 | +0.270 |
| ORB_LDN_30_GAGAL / ikut / semua / E5 | 420 | 40.0% | 1.29 | +0.124 | +1.76 | 80 | +0.270 |
| ORB_NY_15_GAGAL / balik / tren / E4 | 344 | 41.3% | 1.27 | +0.157 | +2.15 | 69 | +0.453 |
| ORB_LDN_15 / balik / semua / E5 | 234 | 39.3% | 1.26 | +0.113 | +1.19 | 49 | +0.172 |
| ORB_LDN_15 / balik / sesi / E5 | 234 | 39.3% | 1.26 | +0.113 | +1.19 | 49 | +0.172 |

### Seleksi berjalan bulanan (10 konfigurasi terbaik periode lalu)

1 bulan uji, 989 trade, net +0.005 R per trade (t +0.07), total +4.8 R, 100.0% bulan positif. Rata-rata semua konfigurasi pada bulan yang sama: -0.060 R.

| bulan | trade | net (R) | total (R) | net semua konfigurasi |
|---|---|---|---|---|
| 202612 | 989 | +0.005 | +4.8 | -0.060 |

### Suara bersama (>= 2 dari 10 finalis, sinyal berbeda)

Anggota: PIVOT_PANTUL (ikut, semua); ORB_NY_30_GAGAL (ikut, sesi); RANGE_FILTER (ikut, bot); RSI14_20_80 (ikut, bot)

| keluar | bagian | n | win | PF | net (R) | t | total (R) |
|---|---|---|---|---|---|---|---|
| E2 | IS | 177 | 53.7% | 1.17 | +0.073 | +0.97 | +13.0 |
| E2 | VALIDASI | 123 | 44.7% | 0.78 | -0.119 | -1.35 | -14.6 |
| E2 | HOLDOUT | 74 | 28.4% | 0.38 | -0.433 | -4.87 | -32.0 |
| E4 | IS | 161 | 34.2% | 0.98 | -0.010 | -0.08 | -1.6 |
| E4 | VALIDASI | 118 | 36.4% | 1.09 | +0.059 | +0.66 | +7.0 |
| E4 | HOLDOUT | 69 | 29.0% | 0.80 | -0.139 | -0.95 | -9.6 |

### Per simbol

| simbol | konfig n>=n_min/2 | net>0 IS | median net IS | t IS maks | p RC x13 terkecil | finalis | lolos VAL | lolos HOLD | terbukti |
|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 14 | 0.0% | -0.064 | -0.16 | 1.000 | 0 | 0 | 0 | 0 |
| GBPUSD | 2838 | 11.3% | -0.076 | +2.98 | 1.000 | 5 | 0 | 0 | 0 |
| USDJPY | 5615 | 10.5% | -0.080 | +3.22 | 1.000 | 10 | 2 | 0 | 0 |
| XAUUSD | 6397 | 15.2% | -0.043 | +2.41 | 1.000 | 2 | 1 | 0 | 0 |
| AUDUSD | 0 | - | - | - | - | 0 | 0 | 0 | 0 |
| USDCAD | 0 | - | - | - | - | 0 | 0 | 0 | 0 |
| NZDUSD | 0 | - | - | - | - | 0 | 0 | 0 | 0 |
| EURJPY | 4147 | 10.6% | -0.088 | +2.56 | 1.000 | 1 | 1 | 0 | 0 |
| GBPJPY | 79 | 13.9% | -0.085 | +1.01 | 1.000 | 0 | 0 | 0 | 0 |
| XAGUSD | 359 | 9.5% | -0.070 | +1.48 | 1.000 | 0 | 0 | 0 | 0 |
| US500 | 0 | - | - | - | - | 0 | 0 | 0 | 0 |
| US30 | 4639 | 16.3% | -0.073 | +2.73 | 1.000 | 20 | 6 | 0 | 0 |
| DE40 | 5206 | 12.3% | -0.074 | +2.31 | 1.000 | 1 | 0 | 0 | 0 |

## M5

Hari trading 20250801..20261223 (362). Konfigurasi: 7,200; dengan n IS >= 200: 6,972. Median net IS -0.072 R (kotor -0.013 R); 7.7% konfigurasi net > 0; 13 dengan net > 0 dan t >= 2.
t IS terbaik: data asli +2.49; data acak +2.36, +1.80, +3.00. Jumlah net>0 dan t>=2 pada data acak: 9, 0, 6. Reality Check: p terkecil 0.986.

### Finalis (aturan beku)

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BERUNTUN_5 | ikut | sesi | E6 | 2078 | 52.3% | 1.17 | +0.042 | +2.49 | 487 | -0.086 | 797 | 47.8% | 0.93 | -0.020 | -0.66 | tidak terbukti |
| BINTANG_PAGI | balik | semua | E6 | 802 | 52.2% | 1.26 | +0.073 | +2.42 | 168 | -0.046 | 289 | 38.8% | 0.66 | -0.122 | -2.73 | tidak terbukti |
| EMA_50_200 | balik | bot | E6 | 499 | 55.3% | 1.33 | +0.071 | +2.42 | 112 | -0.133 | 163 | 49.7% | 0.82 | -0.051 | -1.09 | tidak terbukti |
| BAR_BESAR | balik | tren | E6 | 327 | 54.7% | 1.43 | +0.132 | +2.39 | 114 | +0.034 | 150 | 44.0% | 0.85 | -0.065 | -0.73 | tidak terbukti |
| VWAP_FADE_2 | balik | semua | E6 | 3524 | 50.6% | 1.11 | +0.031 | +2.36 | 849 | +0.013 | 1227 | 49.1% | 1.01 | +0.004 | +0.16 | tidak terbukti |
| LINREG_50 | balik | sesi | E4 | 1706 | 36.6% | 1.14 | +0.090 | +2.30 | 381 | -0.145 | 575 | 36.9% | 1.15 | +0.097 | +1.58 | tidak terbukti |
| BERUNTUN_5 | ikut | bot | E6 | 1766 | 52.2% | 1.15 | +0.039 | +2.12 | 388 | -0.094 | 681 | 47.9% | 0.92 | -0.024 | -0.74 | tidak terbukti |
| EMA_50_200 | balik | sesi | E6 | 616 | 54.5% | 1.26 | +0.057 | +2.10 | 148 | -0.126 | 218 | 51.4% | 0.84 | -0.045 | -1.17 | tidak terbukti |
| ORB_LDN_15 | balik | sesi | E6 | 784 | 56.2% | 1.25 | +0.066 | +2.07 | 174 | -0.019 | 287 | 50.2% | 1.00 | +0.001 | +0.03 | tidak terbukti |
| LINREG_50 | balik | bot | E4 | 1466 | 36.5% | 1.13 | +0.087 | +2.03 | 309 | -0.150 | 469 | 36.7% | 1.14 | +0.090 | +1.36 | tidak terbukti |
| G11_fade_ekstrem | balik | tren | E5 | 208 | 40.9% | 1.51 | +0.225 | +2.03 | 54 | +0.044 | 72 | 44.4% | 1.55 | +0.235 | +1.02 | tidak terbukti |
| VWAP_FADE_2 | balik | sesi | E6 | 2448 | 51.2% | 1.13 | +0.034 | +2.02 | 564 | +0.034 | 841 | 49.2% | 1.05 | +0.013 | +0.46 | tidak terbukti |

### Win rate tertinggi di IS (jebakan win rate)

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T10_supertrend5 | ikut | sesi | E1 | 339 | 74.6% | 1.10 | +0.019 | +0.51 | 107 | -0.041 | 160 | 65.0% | 0.62 | -0.110 | -1.88 |  |
| T10_supertrend5 | ikut | bot | E1 | 257 | 74.3% | 1.14 | +0.026 | +0.88 | 60 | -0.099 | 113 | 61.1% | 0.52 | -0.156 | -2.30 |  |
| RSI14_30_70 | ikut | tren | E1 | 573 | 73.1% | 0.95 | -0.009 | -0.40 | 134 | -0.100 | 194 | 59.3% | 0.51 | -0.151 | -2.97 |  |
| ORB_LDN_30 | ikut | tren | E1 | 269 | 72.9% | 0.95 | -0.011 | -0.34 | 58 | -0.086 | 99 | 63.6% | 0.60 | -0.116 | -1.88 |  |
| BB_RSI | ikut | tren | E1 | 489 | 72.4% | 0.95 | -0.010 | -0.42 | 101 | -0.058 | 161 | 59.0% | 0.49 | -0.165 | -3.08 |  |
| T10_supertrend5 | ikut | semua | E1 | 412 | 72.3% | 1.00 | -0.000 | -0.00 | 130 | -0.000 | 191 | 63.4% | 0.57 | -0.132 | -2.30 |  |
| BB_FADE_2.5 | ikut | tren | E1 | 915 | 71.6% | 0.83 | -0.040 | -1.97 | 198 | -0.095 | 278 | 65.1% | 0.57 | -0.131 | -3.36 |  |
| MFI_20_80 | ikut | tren | E1 | 386 | 71.2% | 0.89 | -0.025 | -1.03 | 91 | -0.150 | 114 | 71.9% | 0.81 | -0.043 | -0.88 |  |

### Profit factor tertinggi di IS

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G11_fade_ekstrem | balik | tren | E5 | 208 | 40.9% | 1.51 | +0.225 | +2.03 | 54 | +0.044 | 72 | 44.4% | 1.55 | +0.235 | +1.02 |  |
| BAR_BESAR | balik | tren | E6 | 327 | 54.7% | 1.43 | +0.132 | +2.39 | 114 | +0.034 | 150 | 44.0% | 0.85 | -0.065 | -0.73 |  |
| ASIA_TEMBUS | balik | sesi | E5 | 317 | 38.2% | 1.39 | +0.183 | +1.91 | 56 | +0.027 | 104 | 34.6% | 1.17 | +0.085 | +0.58 |  |
| BINTANG_PAGI | balik | tren | E6 | 307 | 52.1% | 1.37 | +0.103 | +1.96 | 71 | -0.049 | 118 | 41.5% | 0.61 | -0.121 | -2.55 |  |
| EMA_50_200 | balik | bot | E6 | 499 | 55.3% | 1.33 | +0.071 | +2.42 | 112 | -0.133 | 163 | 49.7% | 0.82 | -0.051 | -1.09 |  |
| G11_fade_ekstrem | balik | tren | E6 | 207 | 53.1% | 1.33 | +0.102 | +1.48 | 52 | -0.029 | 69 | 50.7% | 1.08 | +0.024 | +0.22 |  |
| ASIA_TEMBUS | balik | bot | E5 | 283 | 37.1% | 1.31 | +0.151 | +1.41 | 46 | -0.111 | 92 | 35.9% | 1.13 | +0.063 | +0.44 |  |
| G11_fade_ekstrem | balik | tren | E4 | 225 | 39.1% | 1.29 | +0.177 | +1.91 | 57 | +0.053 | 78 | 34.6% | 1.06 | +0.038 | +0.21 |  |

### Terbaik (t IS) per keluarga metode

| keluarga | sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SMC/ICT | SILVER_BULLET | ikut | tren | E5 | 245 | 36.3% | 1.17 | +0.087 | +0.78 | 55 | +0.099 | 73 | 42.5% | 1.38 | +0.166 | +0.84 |  |
| breakout | DONCHIAN_20 | balik | sesi | E5 | 3986 | 37.1% | 1.09 | +0.040 | +1.60 | 947 | -0.012 | 1433 | 31.9% | 0.77 | -0.119 | -3.68 |  |
| level | PIVOT_PANTUL | balik | tren | E5 | 593 | 38.3% | 1.16 | +0.074 | +1.27 | 136 | +0.086 | 240 | 33.8% | 0.87 | -0.066 | -0.85 |  |
| pembalikan | BERUNTUN_5 | ikut | sesi | E6 | 2078 | 52.3% | 1.17 | +0.042 | +2.49 | 487 | -0.086 | 797 | 47.8% | 0.93 | -0.020 | -0.66 |  |
| populer | WAVETREND | balik | tren | E5 | 1173 | 35.5% | 1.12 | +0.058 | +1.18 | 271 | +0.014 | 452 | 37.8% | 1.21 | +0.095 | +1.04 |  |
| price action | BINTANG_PAGI | balik | semua | E6 | 802 | 52.2% | 1.26 | +0.073 | +2.42 | 168 | -0.046 | 289 | 38.8% | 0.66 | -0.122 | -2.73 |  |
| sesi | ORB_LDN_15 | balik | sesi | E6 | 784 | 56.2% | 1.25 | +0.066 | +2.07 | 174 | -0.019 | 287 | 50.2% | 1.00 | +0.001 | +0.03 |  |
| skill/lab: dasar | B00_bot_pullback | ikut | semua | E5 | 4370 | 34.6% | 0.99 | -0.003 | -0.10 | 1051 | +0.020 | 1450 | 35.4% | 1.02 | +0.011 | +0.24 |  |
| skill/lab: gabungan | G11_fade_ekstrem | balik | tren | E5 | 208 | 40.9% | 1.51 | +0.225 | +2.03 | 54 | +0.044 | 72 | 44.4% | 1.55 | +0.235 | +1.02 |  |
| skill/lab: kontrol | R00_acak | ikut | tren | E6 | 359 | 51.0% | 1.22 | +0.054 | +1.16 | 97 | +0.057 | 137 | 40.1% | 0.50 | -0.178 | -3.18 |  |
| skill/lab: tunggal | T07_donchian20 | balik | sesi | E4 | 4977 | 34.8% | 1.06 | +0.036 | +1.64 | 1196 | -0.071 | 1770 | 29.3% | 0.82 | -0.128 | -3.83 |  |
| skill/lab: tunggal+tren | F05_donchian_t5 | balik | bot | E5 | 1654 | 37.6% | 1.11 | +0.050 | +1.25 | 382 | -0.057 | 599 | 34.9% | 0.97 | -0.016 | -0.24 |  |
| tren | EMA_50_200 | balik | bot | E6 | 499 | 55.3% | 1.33 | +0.071 | +2.42 | 112 | -0.133 | 163 | 49.7% | 0.82 | -0.051 | -1.09 |  |

### 30 aturan skill/lab (varian IS terbaik tiap aturan)

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T01_ema_cross | ikut | tren | E5 | 1411 | 34.4% | 1.04 | +0.022 | +0.51 | 320 | +0.130 | 458 | 37.6% | 0.95 | -0.025 | -0.46 |  |
| T02_rsi7_revert | balik | tren | E5 | 2414 | 34.0% | 1.00 | -0.002 | -0.07 | 610 | -0.031 | 906 | 37.4% | 1.10 | +0.046 | +0.75 |  |
| T03_stoch_extreme | ikut | bot | E6 | 4275 | 49.6% | 1.01 | +0.001 | +0.11 | 985 | -0.054 | 1514 | 48.9% | 1.05 | +0.014 | +0.69 |  |
| T04_macd_flip | ikut | tren | E5 | 2332 | 34.4% | 1.03 | +0.014 | +0.46 | 566 | +0.087 | 803 | 32.6% | 0.86 | -0.072 | -1.55 |  |
| T05_bb_fade | balik | tren | E5 | 1961 | 34.2% | 1.01 | +0.003 | +0.10 | 505 | -0.024 | 717 | 36.5% | 1.05 | +0.024 | +0.44 |  |
| T06_bb_squeeze | balik | sesi | E6 | 1302 | 51.2% | 1.09 | +0.027 | +1.32 | 309 | -0.051 | 446 | 48.9% | 1.03 | +0.009 | +0.19 |  |
| T07_donchian20 | balik | sesi | E4 | 4977 | 34.8% | 1.06 | +0.036 | +1.64 | 1196 | -0.071 | 1770 | 29.3% | 0.82 | -0.128 | -3.83 |  |
| T08_engulfing | ikut | tren | E5 | 3588 | 34.5% | 1.01 | +0.004 | +0.14 | 869 | +0.018 | 1240 | 34.6% | 0.93 | -0.034 | -0.74 |  |
| T09_pinbar | balik | tren | E5 | 2270 | 34.7% | 1.02 | +0.010 | +0.28 | 557 | +0.076 | 809 | 34.7% | 0.95 | -0.023 | -0.43 |  |
| T10_supertrend5 | ikut | sesi | E2 | 339 | 53.7% | 1.16 | +0.074 | +1.11 | 107 | -0.215 | 160 | 39.4% | 0.65 | -0.207 | -2.28 |  |
| T11_sar5 | balik | bot | E6 | 739 | 51.7% | 1.18 | +0.044 | +1.58 | 168 | -0.037 | 266 | 47.0% | 0.92 | -0.026 | -0.56 |  |
| B00_bot_pullback | ikut | semua | E5 | 4370 | 34.6% | 0.99 | -0.003 | -0.10 | 1051 | +0.020 | 1450 | 35.4% | 1.02 | +0.011 | +0.24 |  |
| F01_ema_cross_t5 | ikut | bot | E5 | 921 | 35.8% | 1.09 | +0.045 | +0.84 | 182 | +0.298 | 277 | 39.0% | 1.04 | +0.018 | +0.26 |  |
| F02_rsi7_pullback | ikut | bot | E5 | 2076 | 35.2% | 1.00 | -0.002 | -0.04 | 444 | -0.064 | 640 | 37.3% | 1.14 | +0.064 | +0.98 |  |
| F03_stoch_t5 | ikut | bot | E5 | 1935 | 34.2% | 0.98 | -0.010 | -0.28 | 403 | -0.022 | 641 | 36.7% | 1.10 | +0.050 | +0.72 |  |
| F04_macd_t5 | ikut | semua | E5 | 2332 | 34.4% | 1.03 | +0.014 | +0.46 | 566 | +0.087 | 803 | 32.6% | 0.86 | -0.072 | -1.55 |  |
| F05_donchian_t5 | balik | bot | E5 | 1654 | 37.6% | 1.11 | +0.050 | +1.25 | 382 | -0.057 | 599 | 34.9% | 0.97 | -0.016 | -0.24 |  |
| F06_engulf_pb | ikut | bot | E5 | 1717 | 35.3% | 1.07 | +0.032 | +0.78 | 376 | -0.100 | 543 | 36.6% | 0.98 | -0.011 | -0.17 |  |
| F07_pinbar_pb | balik | semua | E6 | 1750 | 48.5% | 1.05 | +0.015 | +0.67 | 416 | -0.006 | 537 | 49.7% | 0.96 | -0.012 | -0.38 |  |
| G01_bot_adx25 | ikut | semua | E5 | 2575 | 35.8% | 1.01 | +0.007 | +0.22 | 665 | +0.003 | 890 | 35.3% | 1.04 | +0.018 | +0.32 |  |
| G02_bot_rsi_turn | ikut | semua | E5 | 2783 | 34.3% | 1.00 | -0.001 | -0.04 | 627 | +0.055 | 921 | 34.9% | 1.00 | -0.002 | -0.03 |  |
| G03_bot_stoch | ikut | semua | E5 | 4030 | 34.5% | 1.01 | +0.003 | +0.12 | 962 | +0.038 | 1342 | 34.9% | 0.99 | -0.005 | -0.10 |  |
| G04_bot_macd | ikut | semua | E5 | 2674 | 34.7% | 1.08 | +0.038 | +1.10 | 682 | +0.051 | 907 | 34.4% | 0.91 | -0.045 | -1.08 |  |
| G05_bot_h1 | ikut | semua | E5 | 3550 | 34.6% | 1.00 | -0.001 | -0.04 | 883 | -0.008 | 1229 | 36.2% | 1.05 | +0.024 | +0.52 |  |
| G06_bot_supertrend | ikut | semua | E5 | 3974 | 35.0% | 1.02 | +0.009 | +0.33 | 991 | +0.034 | 1332 | 35.9% | 1.03 | +0.014 | +0.31 |  |
| G07_bot_ketat | ikut | semua | E5 | 2173 | 35.4% | 0.99 | -0.007 | -0.22 | 597 | +0.026 | 766 | 36.8% | 1.08 | +0.040 | +0.68 |  |
| G08_bot_overlap | ikut | bot | E5 | 1430 | 36.0% | 1.04 | +0.018 | +0.37 | 300 | -0.049 | 456 | 36.0% | 1.07 | +0.034 | +0.53 |  |
| G09_donchian_adx_bb | balik | sesi | E5 | 971 | 37.0% | 1.07 | +0.034 | +0.69 | 242 | -0.166 | 388 | 35.1% | 0.96 | -0.018 | -0.22 |  |
| G10_cross_rsi_adx | balik | tren | E5 | 1429 | 34.6% | 1.09 | +0.047 | +1.02 | 344 | +0.109 | 470 | 32.8% | 0.86 | -0.074 | -1.15 |  |
| G11_fade_ekstrem | balik | tren | E5 | 208 | 40.9% | 1.51 | +0.225 | +2.03 | 54 | +0.044 | 72 | 44.4% | 1.55 | +0.235 | +1.02 |  |
| R00_acak | ikut | tren | E6 | 359 | 51.0% | 1.22 | +0.054 | +1.16 | 97 | +0.057 | 137 | 40.1% | 0.50 | -0.178 | -3.18 |  |
| B00_bot_pullback | ikut | bot | E1 | 6729 | 66.6% | 0.73 | -0.065 | -9.95 | 1397 | -0.064 | 2149 | 67.1% | 0.72 | -0.070 | -4.72 | = aturan bot sekarang |

### Peringkat indikator/metode (seluruh data, median semua varian; deskriptif, bukan bukti)

| sinyal | keluarga | konfig | median net (R) | varian net > 0 | median win | median PF |
|---|---|---|---|---|---|---|
| F07_pinbar_pb | skill/lab: tunggal+tren | 42 | -0.055 | 2.4% | 38.2% | 0.90 |
| SILVER_BULLET | SMC/ICT | 48 | -0.056 | 18.8% | 40.9% | 0.87 |
| MFI_20_80 | pembalikan | 48 | -0.057 | 4.2% | 38.8% | 0.87 |
| CCI_200 | pembalikan | 48 | -0.057 | 12.5% | 39.2% | 0.88 |
| RSI14_30_70 | pembalikan | 48 | -0.057 | 12.5% | 39.4% | 0.86 |
| G07_bot_ketat | skill/lab: gabungan | 42 | -0.058 | 4.8% | 38.9% | 0.87 |
| ORB_LDN_30_GAGAL | sesi | 48 | -0.058 | 16.7% | 37.9% | 0.85 |
| BB_FADE_2.5 | pembalikan | 48 | -0.060 | 6.2% | 38.8% | 0.90 |
| ALLIGATOR | tren | 48 | -0.061 | 10.4% | 39.0% | 0.91 |
| G01_bot_adx25 | skill/lab: gabungan | 42 | -0.061 | 11.9% | 38.8% | 0.87 |
| PINBAR | price action | 48 | -0.061 | 2.1% | 39.3% | 0.87 |
| T09_pinbar | skill/lab: tunggal | 48 | -0.061 | 2.1% | 39.3% | 0.87 |
| FISHER_10 | pembalikan | 48 | -0.062 | 4.2% | 38.8% | 0.86 |
| F04_macd_t5 | skill/lab: tunggal+tren | 42 | -0.062 | 4.8% | 38.6% | 0.87 |
| EMA_20_50 | tren | 48 | -0.062 | 4.2% | 38.7% | 0.89 |

**Cara menentukan arah** (median semua konfigurasi):

| arah | konfig | median net (R) | net > 0 | median win | median PF |
|---|---|---|---|---|---|
| ikut | 3564 | -0.068 | 7.7% | 37.9% | 0.86 |
| balik | 3450 | -0.073 | 6.6% | 38.1% | 0.85 |

**Filter** (median semua konfigurasi):

| filter | konfig | median net (R) | net > 0 | median win | median PF |
|---|---|---|---|---|---|
| tren | 1614 | -0.065 | 15.1% | 38.6% | 0.87 |
| semua | 1800 | -0.070 | 4.4% | 37.8% | 0.86 |
| sesi | 1800 | -0.073 | 4.6% | 38.0% | 0.85 |
| bot | 1800 | -0.073 | 5.4% | 37.7% | 0.85 |

**Model keluar** (median semua konfigurasi):

| keluar | konfig | median net (R) | net > 0 | median win | median PF |
|---|---|---|---|---|---|
| E6 | 1169 | -0.015 | 17.6% | 47.7% | 0.95 |
| E5 | 1169 | -0.024 | 20.3% | 34.2% | 0.95 |
| E4 | 1169 | -0.057 | 4.6% | 31.6% | 0.92 |
| E1 | 1169 | -0.076 | 0.0% | 66.5% | 0.70 |
| E3 | 1169 | -0.127 | 0.3% | 29.1% | 0.82 |
| E2 | 1169 | -0.135 | 0.1% | 43.2% | 0.76 |

**10 konfigurasi dengan PF tertinggi di seluruh data** (dipilih setelah melihat semua data, jadi pasti terlalu optimistis):

| konfigurasi | n | win | PF | net (R) | t | n holdout | net holdout (R) |
|---|---|---|---|---|---|---|---|
| G11_fade_ekstrem / balik / tren / E5 | 334 | 41.6% | 1.45 | +0.198 | +2.22 | 72 | +0.235 |
| G11_fade_ekstrem / ikut / tren / E6 | 211 | 57.8% | 1.37 | +0.104 | +1.82 | 50 | +0.161 |
| G11_fade_ekstrem / ikut / tren / E5 | 213 | 44.1% | 1.36 | +0.158 | +1.54 | 52 | +0.125 |
| ASIA_TEMBUS / balik / sesi / E5 | 477 | 37.5% | 1.30 | +0.143 | +1.90 | 104 | +0.085 |
| JUDAS_SWING / balik / sesi / E6 | 275 | 52.4% | 1.29 | +0.073 | +1.60 | 63 | +0.200 |
| JUDAS_SWING / balik / sesi / E5 | 280 | 37.5% | 1.26 | +0.120 | +1.32 | 65 | +0.394 |
| ORB_NY_30_GAGAL / ikut / tren / E6 | 625 | 53.1% | 1.25 | +0.065 | +1.59 | 123 | +0.075 |
| RSI14_20_80 / ikut / bot / E5 | 541 | 40.9% | 1.25 | +0.113 | +1.67 | 110 | +0.271 |
| ORB_NY_30 / balik / tren / E6 | 615 | 52.0% | 1.24 | +0.069 | +1.58 | 130 | +0.021 |
| JUDAS_SWING / balik / semua / E6 | 324 | 52.8% | 1.22 | +0.057 | +1.35 | 74 | +0.213 |

### Seleksi berjalan bulanan (10 konfigurasi terbaik periode lalu)

14 bulan uji, 21325 trade, net -0.017 R per trade (t -1.19), total -369.0 R, 35.7% bulan positif. Rata-rata semua konfigurasi pada bulan yang sama: -0.077 R.

| bulan | trade | net (R) | total (R) | net semua konfigurasi |
|---|---|---|---|---|
| 202511 | 1142 | -0.022 | -24.9 | -0.069 |
| 202512 | 1824 | +0.037 | +67.4 | -0.081 |
| 202601 | 3251 | +0.012 | +39.2 | -0.072 |
| 202602 | 2931 | -0.059 | -172.6 | -0.081 |
| 202603 | 2588 | -0.054 | -138.7 | -0.089 |
| 202604 | 892 | -0.001 | -0.9 | -0.088 |
| 202605 | 709 | +0.012 | +8.5 | -0.084 |
| 202606 | 1846 | -0.023 | -42.6 | -0.068 |
| 202607 | 1091 | +0.024 | +25.9 | -0.077 |
| 202608 | 562 | -0.002 | -1.2 | -0.071 |
| 202609 | 1599 | +0.012 | +18.4 | -0.077 |
| 202610 | 1028 | -0.033 | -34.0 | -0.090 |
| 202611 | 1291 | -0.005 | -6.7 | -0.065 |
| 202612 | 571 | -0.187 | -106.9 | -0.067 |

### Suara bersama (>= 2 dari 10 finalis, sinyal berbeda)

Anggota: BERUNTUN_5 (ikut, sesi); BINTANG_PAGI (balik, semua); EMA_50_200 (balik, bot); BAR_BESAR (balik, tren); VWAP_FADE_2 (balik, semua); LINREG_50 (balik, sesi); ORB_LDN_15 (balik, sesi); G11_fade_ekstrem (balik, tren)

| keluar | bagian | n | win | PF | net (R) | t | total (R) |
|---|---|---|---|---|---|---|---|
| E2 | IS | 1356 | 44.7% | 0.81 | -0.105 | -3.62 | -142.5 |
| E2 | VALIDASI | 306 | 51.3% | 1.05 | +0.026 | +0.45 | +8.0 |
| E2 | HOLDOUT | 505 | 45.7% | 0.84 | -0.085 | -1.64 | -43.0 |
| E4 | IS | 1309 | 37.3% | 1.19 | +0.120 | +2.78 | +157.5 |
| E4 | VALIDASI | 295 | 29.8% | 0.85 | -0.103 | -1.13 | -30.3 |
| E4 | HOLDOUT | 490 | 34.9% | 1.07 | +0.043 | +0.57 | +21.2 |

### Per simbol

| simbol | konfig n>=n_min/2 | net>0 IS | median net IS | t IS maks | p RC x13 terkecil | finalis | lolos VAL | lolos HOLD | terbukti |
|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 2220 | 10.6% | -0.102 | +2.13 | 1.000 | 1 | 0 | 0 | 0 |
| GBPUSD | 6141 | 8.0% | -0.098 | +3.07 | 1.000 | 16 | 5 | 0 | 0 |
| USDJPY | 6473 | 11.4% | -0.087 | +2.39 | 1.000 | 3 | 0 | 0 | 0 |
| XAUUSD | 6833 | 22.1% | -0.047 | +3.30 | 1.000 | 20 | 15 | 0 | 0 |
| AUDUSD | 896 | 8.5% | -0.118 | +2.18 | 1.000 | 1 | 0 | 0 | 0 |
| USDCAD | 0 | - | - | - | - | 0 | 0 | 0 | 0 |
| NZDUSD | 0 | - | - | - | - | 0 | 0 | 0 | 0 |
| EURJPY | 3494 | 9.0% | -0.108 | +1.99 | 1.000 | 0 | 0 | 0 | 0 |
| GBPJPY | 1368 | 13.7% | -0.099 | +1.67 | 1.000 | 0 | 0 | 0 | 0 |
| XAGUSD | 6100 | 14.4% | -0.080 | +3.01 | 1.000 | 16 | 8 | 0 | 0 |
| US500 | 496 | 6.9% | -0.130 | +2.20 | 1.000 | 2 | 0 | 0 | 0 |
| US30 | 3357 | 10.6% | -0.100 | +2.50 | 1.000 | 2 | 2 | 0 | 0 |
| DE40 | 5180 | 13.7% | -0.085 | +2.19 | 1.000 | 2 | 0 | 0 | 0 |

## M15

Hari trading 20250801..20261223 (362). Konfigurasi: 7,200; dengan n IS >= 150: 7,050. Median net IS -0.081 R (kotor -0.024 R); 5.4% konfigurasi net > 0; 2 dengan net > 0 dan t >= 2.
t IS terbaik: data asli +2.23; data acak +2.23, +2.59, +2.14. Jumlah net>0 dan t>=2 pada data acak: 3, 4, 2. Reality Check: p terkecil 0.996.

### Finalis (aturan beku)

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G01_bot_adx25 | balik | bot | E6 | 1274 | 51.1% | 1.27 | +0.073 | +2.23 | 331 | +0.006 | 570 | 42.6% | 0.80 | -0.068 | -1.54 | tidak terbukti |
| G01_bot_adx25 | balik | bot | E5 | 1474 | 38.4% | 1.24 | +0.111 | +2.14 | 392 | -0.101 | 683 | 29.0% | 0.83 | -0.094 | -1.46 | tidak terbukti |

### Win rate tertinggi di IS (jebakan win rate)

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ULTIMATE_30_70 | ikut | tren | E1 | 402 | 71.4% | 0.82 | -0.041 | -1.39 | 122 | -0.132 | 210 | 67.1% | 0.70 | -0.074 | -2.08 |  |
| ULTIMATE_30_70 | balik | tren | E1 | 746 | 71.3% | 0.88 | -0.026 | -1.17 | 186 | -0.064 | 271 | 66.4% | 0.72 | -0.069 | -1.87 |  |
| LINREG_50 | ikut | tren | E1 | 546 | 70.3% | 0.83 | -0.037 | -1.62 | 132 | -0.077 | 202 | 64.9% | 0.60 | -0.113 | -3.05 |  |
| SILVER_BULLET | balik | tren | E1 | 155 | 70.3% | 0.93 | -0.015 | -0.33 | 35 | -0.198 | 64 | 64.1% | 0.81 | -0.041 | -0.58 |  |
| CHOCH | balik | bot | E1 | 1380 | 69.7% | 0.77 | -0.057 | -3.28 | 366 | -0.079 | 536 | 65.7% | 0.67 | -0.088 | -3.91 |  |
| G09_donchian_adx_bb | balik | sesi | E1 | 1014 | 69.5% | 0.80 | -0.048 | -2.39 | 242 | -0.093 | 512 | 66.4% | 0.69 | -0.083 | -3.02 |  |
| KELTNER_BREAK | balik | tren | E1 | 1262 | 69.5% | 0.76 | -0.059 | -3.33 | 287 | -0.070 | 448 | 67.4% | 0.70 | -0.079 | -2.62 |  |
| TIGA_PRAJURIT | balik | tren | E1 | 496 | 69.4% | 0.77 | -0.056 | -2.20 | 120 | -0.047 | 201 | 68.7% | 0.71 | -0.075 | -1.66 |  |

### Profit factor tertinggi di IS

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G07_bot_ketat | balik | bot | E6 | 908 | 50.8% | 1.29 | +0.078 | +1.90 | 233 | +0.030 | 451 | 43.9% | 0.87 | -0.044 | -0.85 |  |
| G09_donchian_adx_bb | balik | bot | E5 | 692 | 37.1% | 1.28 | +0.133 | +1.48 | 160 | -0.184 | 344 | 35.5% | 1.09 | +0.045 | +0.45 |  |
| G01_bot_adx25 | balik | bot | E6 | 1274 | 51.1% | 1.27 | +0.073 | +2.23 | 331 | +0.006 | 570 | 42.6% | 0.80 | -0.068 | -1.54 |  |
| G09_donchian_adx_bb | balik | sesi | E5 | 777 | 36.8% | 1.24 | +0.113 | +1.36 | 187 | -0.192 | 389 | 34.4% | 1.03 | +0.013 | +0.15 |  |
| G01_bot_adx25 | balik | bot | E5 | 1474 | 38.4% | 1.24 | +0.111 | +2.14 | 392 | -0.101 | 683 | 29.0% | 0.83 | -0.094 | -1.46 |  |
| G07_bot_ketat | balik | bot | E5 | 1059 | 38.1% | 1.23 | +0.107 | +1.74 | 275 | -0.118 | 544 | 29.2% | 0.85 | -0.082 | -1.13 |  |
| ASIA_GAGAL | ikut | tren | E5 | 217 | 34.1% | 1.21 | +0.099 | +0.90 | 59 | +0.456 | 90 | 35.6% | 1.13 | +0.064 | +0.46 |  |
| RSI14_20_80 | balik | sesi | E6 | 378 | 50.0% | 1.21 | +0.051 | +0.94 | 117 | +0.095 | 197 | 45.7% | 0.95 | -0.014 | -0.21 |  |

### Terbaik (t IS) per keluarga metode

| keluarga | sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SMC/ICT | ORDER_BLOCK | ikut | sesi | E6 | 1017 | 50.0% | 1.11 | +0.031 | +1.08 | 279 | -0.095 | 457 | 46.2% | 0.85 | -0.050 | -1.19 |  |
| breakout | DONCHIAN_10 | balik | bot | E5 | 3967 | 35.3% | 1.04 | +0.017 | +0.71 | 944 | -0.013 | 1557 | 34.4% | 1.06 | +0.032 | +0.74 |  |
| level | CAMARILLA_FADE | balik | tren | E5 | 1186 | 35.4% | 1.10 | +0.049 | +0.96 | 284 | +0.076 | 509 | 35.8% | 1.09 | +0.041 | +0.57 |  |
| pembalikan | BB_FADE_2.5 | balik | tren | E6 | 868 | 47.9% | 1.16 | +0.047 | +1.38 | 227 | +0.056 | 368 | 47.6% | 1.04 | +0.013 | +0.21 |  |
| populer | NADARAYA_KERNEL | balik | sesi | E6 | 3520 | 49.7% | 1.09 | +0.024 | +1.33 | 842 | -0.051 | 1323 | 47.2% | 0.93 | -0.021 | -0.88 |  |
| price action | BINTANG_PAGI | ikut | sesi | E6 | 519 | 48.6% | 1.16 | +0.044 | +1.14 | 125 | +0.091 | 223 | 50.7% | 1.07 | +0.019 | +0.31 |  |
| sesi | ASIA_TEMBUS | balik | bot | E3 | 606 | 35.5% | 1.10 | +0.064 | +1.04 | 115 | -0.217 | 232 | 30.6% | 0.88 | -0.082 | -0.75 |  |
| skill/lab: dasar | B00_bot_pullback | balik | bot | E6 | 2424 | 48.1% | 1.07 | +0.020 | +0.91 | 584 | -0.048 | 933 | 42.1% | 0.78 | -0.075 | -2.10 |  |
| skill/lab: gabungan | G01_bot_adx25 | balik | bot | E6 | 1274 | 51.1% | 1.27 | +0.073 | +2.23 | 331 | +0.006 | 570 | 42.6% | 0.80 | -0.068 | -1.54 |  |
| skill/lab: kontrol | R00_acak | ikut | tren | E5 | 319 | 32.0% | 1.17 | +0.085 | +0.60 | 67 | -0.246 | 110 | 37.3% | 0.95 | -0.020 | -0.19 |  |
| skill/lab: tunggal | T04_macd_flip | balik | sesi | E6 | 3714 | 49.9% | 1.08 | +0.021 | +1.22 | 909 | -0.078 | 1415 | 48.1% | 1.03 | +0.009 | +0.40 |  |
| skill/lab: tunggal+tren | F05_donchian_t5 | balik | bot | E5 | 1485 | 35.5% | 1.11 | +0.052 | +1.00 | 344 | -0.091 | 619 | 34.2% | 1.04 | +0.020 | +0.31 |  |
| tren | MACD_SINYAL_NOL | balik | bot | E6 | 2845 | 50.9% | 1.13 | +0.034 | +1.68 | 660 | -0.041 | 1056 | 47.6% | 0.99 | -0.003 | -0.11 |  |

### 30 aturan skill/lab (varian IS terbaik tiap aturan)

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T01_ema_cross | ikut | tren | E6 | 1112 | 48.2% | 1.01 | +0.004 | +0.14 | 258 | +0.003 | 413 | 43.6% | 0.87 | -0.042 | -0.98 |  |
| T02_rsi7_revert | balik | bot | E6 | 3399 | 46.8% | 0.97 | -0.008 | -0.46 | 838 | +0.004 | 1307 | 47.9% | 0.99 | -0.003 | -0.11 |  |
| T03_stoch_extreme | balik | tren | E5 | 2017 | 33.3% | 0.93 | -0.035 | -0.90 | 484 | +0.022 | 826 | 37.2% | 1.08 | +0.036 | +0.56 |  |
| T04_macd_flip | balik | sesi | E6 | 3714 | 49.9% | 1.08 | +0.021 | +1.22 | 909 | -0.078 | 1415 | 48.1% | 1.03 | +0.009 | +0.40 |  |
| T05_bb_fade | balik | tren | E5 | 1571 | 33.3% | 0.98 | -0.009 | -0.20 | 415 | +0.033 | 686 | 35.0% | 1.01 | +0.006 | +0.09 |  |
| T06_bb_squeeze | ikut | tren | E5 | 700 | 35.6% | 1.08 | +0.037 | +0.62 | 151 | +0.162 | 297 | 30.3% | 0.65 | -0.192 | -2.85 |  |
| T07_donchian20 | balik | bot | E5 | 3576 | 35.9% | 1.02 | +0.010 | +0.36 | 862 | +0.007 | 1407 | 34.7% | 1.06 | +0.028 | +0.71 |  |
| T08_engulfing | balik | semua | E6 | 6555 | 48.6% | 1.00 | -0.000 | -0.04 | 1570 | -0.023 | 2498 | 46.6% | 0.92 | -0.025 | -1.54 |  |
| T09_pinbar | balik | tren | E5 | 1840 | 33.9% | 0.99 | -0.006 | -0.16 | 484 | +0.028 | 736 | 35.5% | 1.03 | +0.016 | +0.28 |  |
| T10_supertrend5 | ikut | semua | E3 | 275 | 36.0% | 1.14 | +0.091 | +0.88 | 73 | -0.122 | 103 | 30.1% | 0.84 | -0.115 | -0.75 |  |
| T11_sar5 | ikut | bot | E6 | 451 | 49.2% | 1.11 | +0.026 | +0.63 | 125 | +0.020 | 198 | 43.4% | 0.65 | -0.102 | -1.83 |  |
| B00_bot_pullback | balik | bot | E6 | 2424 | 48.1% | 1.07 | +0.020 | +0.91 | 584 | -0.048 | 933 | 42.1% | 0.78 | -0.075 | -2.10 |  |
| F01_ema_cross_t5 | balik | bot | E5 | 712 | 35.3% | 1.12 | +0.060 | +0.98 | 182 | -0.078 | 292 | 32.2% | 0.85 | -0.077 | -0.76 |  |
| F02_rsi7_pullback | balik | bot | E6 | 1677 | 48.3% | 1.06 | +0.016 | +0.69 | 415 | +0.018 | 610 | 41.3% | 0.72 | -0.091 | -2.93 |  |
| F03_stoch_t5 | balik | sesi | E6 | 1755 | 47.0% | 1.02 | +0.004 | +0.18 | 444 | -0.003 | 670 | 43.7% | 0.84 | -0.051 | -1.40 |  |
| F04_macd_t5 | balik | bot | E6 | 1288 | 49.3% | 1.07 | +0.020 | +0.68 | 303 | -0.045 | 499 | 44.7% | 0.94 | -0.018 | -0.38 |  |
| F05_donchian_t5 | balik | bot | E5 | 1485 | 35.5% | 1.11 | +0.052 | +1.00 | 344 | -0.091 | 619 | 34.2% | 1.04 | +0.020 | +0.31 |  |
| F06_engulf_pb | balik | sesi | E6 | 1729 | 48.1% | 1.05 | +0.014 | +0.60 | 399 | -0.049 | 655 | 44.1% | 0.89 | -0.035 | -0.97 |  |
| F07_pinbar_pb | balik | bot | E6 | 946 | 46.4% | 1.00 | +0.001 | +0.03 | 244 | +0.082 | 337 | 47.2% | 0.93 | -0.022 | -0.50 |  |
| G01_bot_adx25 | balik | bot | E6 | 1274 | 51.1% | 1.27 | +0.073 | +2.23 | 331 | +0.006 | 570 | 42.6% | 0.80 | -0.068 | -1.54 |  |
| G02_bot_rsi_turn | balik | bot | E6 | 1458 | 47.9% | 1.07 | +0.019 | +0.72 | 340 | -0.057 | 570 | 44.0% | 0.75 | -0.083 | -2.18 |  |
| G03_bot_stoch | balik | sesi | E6 | 2460 | 47.5% | 1.05 | +0.014 | +0.67 | 604 | -0.041 | 954 | 42.2% | 0.75 | -0.082 | -2.78 |  |
| G04_bot_macd | balik | bot | E5 | 1805 | 36.1% | 1.10 | +0.045 | +1.11 | 439 | -0.153 | 703 | 31.0% | 0.77 | -0.122 | -2.10 |  |
| G05_bot_h1 | ikut | semua | E6 | 2649 | 48.8% | 1.01 | +0.002 | +0.08 | 626 | -0.022 | 1003 | 47.0% | 0.97 | -0.009 | -0.31 |  |
| G06_bot_supertrend | balik | bot | E6 | 2176 | 48.5% | 1.08 | +0.023 | +0.96 | 539 | -0.052 | 859 | 42.5% | 0.81 | -0.063 | -1.67 |  |
| G07_bot_ketat | balik | bot | E6 | 908 | 50.8% | 1.29 | +0.078 | +1.90 | 233 | +0.030 | 451 | 43.9% | 0.87 | -0.044 | -0.85 |  |
| G08_bot_overlap | balik | bot | E6 | 1052 | 48.3% | 1.09 | +0.031 | +0.80 | 292 | -0.024 | 436 | 43.6% | 0.88 | -0.047 | -0.81 |  |
| G09_donchian_adx_bb | balik | bot | E5 | 692 | 37.1% | 1.28 | +0.133 | +1.48 | 160 | -0.184 | 344 | 35.5% | 1.09 | +0.045 | +0.45 |  |
| G10_cross_rsi_adx | ikut | tren | E5 | 858 | 35.7% | 1.05 | +0.027 | +0.51 | 209 | -0.065 | 331 | 36.6% | 1.09 | +0.039 | +0.50 |  |
| G11_fade_ekstrem | balik | tren | E5 | 202 | 32.7% | 1.08 | +0.042 | +0.41 | 43 | +0.048 | 75 | 32.0% | 1.10 | +0.057 | +0.26 |  |
| R00_acak | ikut | tren | E5 | 319 | 32.0% | 1.17 | +0.085 | +0.60 | 67 | -0.246 | 110 | 37.3% | 0.95 | -0.020 | -0.19 |  |
| B00_bot_pullback | ikut | bot | E1 | 6392 | 65.6% | 0.67 | -0.084 | -10.29 | 1437 | -0.086 | 2424 | 66.7% | 0.72 | -0.068 | -6.34 | = aturan bot sekarang |

### Peringkat indikator/metode (seluruh data, median semua varian; deskriptif, bukan bukti)

| sinyal | keluarga | konfig | median net (R) | varian net > 0 | median win | median PF |
|---|---|---|---|---|---|---|
| T10_supertrend5 | skill/lab: tunggal | 36 | -0.039 | 16.7% | 39.8% | 0.88 |
| ORDER_BLOCK | SMC/ICT | 48 | -0.053 | 12.5% | 38.8% | 0.89 |
| TIGA_PRAJURIT | price action | 48 | -0.059 | 10.4% | 37.8% | 0.86 |
| CAMARILLA_FADE | level | 48 | -0.059 | 14.6% | 38.2% | 0.86 |
| R00_acak | skill/lab: kontrol | 48 | -0.060 | 6.2% | 37.7% | 0.86 |
| F07_pinbar_pb | skill/lab: tunggal+tren | 42 | -0.063 | 4.8% | 39.2% | 0.87 |
| FVG_RETEST | SMC/ICT | 48 | -0.064 | 0.0% | 38.9% | 0.87 |
| KELTNER_FADE | pembalikan | 48 | -0.064 | 4.2% | 38.5% | 0.87 |
| ASIA_TEMBUS | sesi | 48 | -0.064 | 8.3% | 36.4% | 0.87 |
| T02_rsi7_revert | skill/lab: tunggal | 48 | -0.065 | 2.1% | 38.2% | 0.85 |
| WAVETREND | populer | 48 | -0.065 | 4.2% | 38.5% | 0.88 |
| CCI_200 | pembalikan | 48 | -0.065 | 4.2% | 38.2% | 0.84 |
| ORB_LDN_15 | sesi | 48 | -0.066 | 20.8% | 38.4% | 0.86 |
| ULTIMATE_30_70 | pembalikan | 48 | -0.066 | 10.4% | 38.3% | 0.85 |
| F06_engulf_pb | skill/lab: tunggal+tren | 42 | -0.066 | 0.0% | 38.7% | 0.85 |

**Cara menentukan arah** (median semua konfigurasi):

| arah | konfig | median net (R) | net > 0 | median win | median PF |
|---|---|---|---|---|---|
| balik | 3492 | -0.072 | 7.3% | 37.1% | 0.86 |
| ikut | 3593 | -0.080 | 2.7% | 37.3% | 0.84 |

**Filter** (median semua konfigurasi):

| filter | konfig | median net (R) | net > 0 | median win | median PF |
|---|---|---|---|---|---|
| semua | 1800 | -0.074 | 3.1% | 36.8% | 0.86 |
| tren | 1685 | -0.075 | 8.0% | 36.9% | 0.85 |
| sesi | 1800 | -0.077 | 4.2% | 37.1% | 0.85 |
| bot | 1800 | -0.077 | 4.9% | 37.9% | 0.84 |

**Model keluar** (median semua konfigurasi):

| keluar | konfig | median net (R) | net > 0 | median win | median PF |
|---|---|---|---|---|---|
| E6 | 1180 | -0.020 | 12.0% | 47.2% | 0.93 |
| E5 | 1181 | -0.034 | 14.6% | 33.8% | 0.93 |
| E4 | 1181 | -0.063 | 3.1% | 31.3% | 0.91 |
| E1 | 1181 | -0.081 | 0.0% | 66.0% | 0.68 |
| E3 | 1181 | -0.135 | 0.3% | 28.9% | 0.81 |
| E2 | 1181 | -0.143 | 0.0% | 42.9% | 0.75 |

**10 konfigurasi dengan PF tertinggi di seluruh data** (dipilih setelah melihat semua data, jadi pasti terlalu optimistis):

| konfigurasi | n | win | PF | net (R) | t | n holdout | net holdout (R) |
|---|---|---|---|---|---|---|---|
| ASIA_GAGAL / ikut / tren / E5 | 366 | 35.0% | 1.31 | +0.148 | +1.68 | 90 | +0.064 |
| JUDAS_SWING / ikut / tren / E6 | 187 | 48.7% | 1.23 | +0.067 | +0.98 | 41 | +0.133 |
| RSI14_20_80 / balik / tren / E6 | 425 | 52.0% | 1.19 | +0.048 | +1.18 | 112 | +0.113 |
| RSI14_20_80 / balik / tren / E5 | 420 | 38.8% | 1.17 | +0.079 | +1.06 | 110 | +0.251 |
| ORB_LDN_30_GAGAL / ikut / tren / E6 | 748 | 51.5% | 1.16 | +0.048 | +1.39 | 188 | +0.080 |
| BINTANG_PAGI / ikut / sesi / E6 | 867 | 49.7% | 1.16 | +0.044 | +1.46 | 223 | +0.019 |
| RSI14_20_80 / balik / sesi / E6 | 692 | 49.3% | 1.16 | +0.040 | +1.03 | 197 | -0.014 |
| ORB_LDN_30 / balik / tren / E6 | 899 | 52.3% | 1.15 | +0.042 | +1.29 | 215 | +0.114 |
| ORB_LDN_60 / balik / tren / E6 | 802 | 51.4% | 1.15 | +0.042 | +1.24 | 196 | +0.090 |
| ORB_LDN_30 / ikut / tren / E6 | 884 | 46.6% | 1.14 | +0.041 | +1.20 | 222 | +0.007 |

### Seleksi berjalan bulanan (10 konfigurasi terbaik periode lalu)

14 bulan uji, 21321 trade, net -0.040 R per trade (t -3.05), total -845.9 R, 21.4% bulan positif. Rata-rata semua konfigurasi pada bulan yang sama: -0.086 R.

| bulan | trade | net (R) | total (R) | net semua konfigurasi |
|---|---|---|---|---|
| 202511 | 1226 | -0.043 | -53.3 | -0.092 |
| 202512 | 896 | -0.055 | -48.9 | -0.092 |
| 202601 | 1288 | -0.017 | -21.8 | -0.069 |
| 202602 | 1476 | -0.069 | -101.3 | -0.095 |
| 202603 | 2507 | -0.027 | -66.9 | -0.097 |
| 202604 | 1531 | -0.071 | -109.3 | -0.091 |
| 202605 | 2160 | +0.014 | +29.2 | -0.103 |
| 202606 | 2551 | -0.074 | -188.1 | -0.071 |
| 202607 | 1641 | -0.031 | -51.5 | -0.077 |
| 202608 | 431 | +0.084 | +36.2 | -0.100 |
| 202609 | 949 | +0.051 | +48.0 | -0.079 |
| 202610 | 1616 | -0.083 | -134.7 | -0.097 |
| 202611 | 1969 | -0.078 | -154.3 | -0.061 |
| 202612 | 1080 | -0.027 | -29.2 | -0.073 |

### Suara bersama

Kurang dari 2 finalis, tidak bisa dibentuk.

### Per simbol

| simbol | konfig n>=n_min/2 | net>0 IS | median net IS | t IS maks | p RC x13 terkecil | finalis | lolos VAL | lolos HOLD | terbukti |
|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 5824 | 9.7% | -0.101 | +2.37 | 1.000 | 3 | 3 | 0 | 0 |
| GBPUSD | 6608 | 10.6% | -0.091 | +2.55 | 1.000 | 8 | 1 | 1 | 0 |
| USDJPY | 6572 | 14.0% | -0.091 | +2.64 | 1.000 | 8 | 4 | 0 | 0 |
| XAUUSD | 6649 | 30.2% | -0.040 | +3.45 | 1.000 | 20 | 10 | 0 | 0 |
| AUDUSD | 4186 | 15.9% | -0.119 | +2.93 | 1.000 | 20 | 2 | 0 | 0 |
| USDCAD | 919 | 7.6% | -0.128 | +1.77 | 1.000 | 0 | 0 | 0 | 0 |
| NZDUSD | 533 | 6.8% | -0.123 | +1.83 | 1.000 | 0 | 0 | 0 | 0 |
| EURJPY | 6237 | 7.8% | -0.107 | +2.25 | 1.000 | 2 | 0 | 0 | 0 |
| GBPJPY | 5782 | 12.4% | -0.100 | +2.27 | 1.000 | 8 | 1 | 0 | 0 |
| XAGUSD | 6245 | 22.4% | -0.070 | +2.65 | 1.000 | 20 | 11 | 0 | 0 |
| US500 | 2879 | 12.1% | -0.109 | +2.07 | 1.000 | 1 | 0 | 0 | 0 |
| US30 | 5074 | 14.3% | -0.102 | +2.64 | 1.000 | 13 | 2 | 0 | 0 |
| DE40 | 6063 | 17.9% | -0.079 | +2.58 | 1.000 | 9 | 4 | 0 | 0 |

Lolos validasi dan holdout per simbol:

| simbol | konfigurasi | n IS | net IS | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| GBPUSD | ASIA_TEMBUS / balik / bot / E5 | 106 | +0.337 | +2.12 | 20 | +0.088 | 26 | 53.8% | 2.49 | +0.501 | +1.67 | KANDIDAT UJI MAJU |

## H1

Hari trading 20231002..20261204 (824). Konfigurasi: 6,432; dengan n IS >= 150: 6,222. Median net IS -0.083 R (kotor -0.028 R); 8.4% konfigurasi net > 0; 1 dengan net > 0 dan t >= 2.
t IS terbaik: data asli +2.08; data acak +2.88, +2.36, +1.57. Jumlah net>0 dan t>=2 pada data acak: 8, 3, 0. Reality Check: p terkecil 1.000.

### Finalis (aturan beku)

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RSI_DIVERGEN | balik | bot | E5 | 647 | 38.5% | 1.31 | +0.142 | +2.08 | 250 | -0.043 | 316 | 33.9% | 1.05 | +0.025 | +0.25 | tidak terbukti |

### Win rate tertinggi di IS (jebakan win rate)

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RSI14_20_80 | balik | tren | E1 | 245 | 73.1% | 0.88 | -0.027 | -0.75 | 89 | -0.029 | 116 | 67.2% | 0.56 | -0.133 | -1.79 |  |
| RSI_DIVERGEN | balik | bot | E1 | 658 | 71.9% | 0.88 | -0.025 | -1.11 | 254 | -0.071 | 321 | 64.5% | 0.61 | -0.109 | -3.18 |  |
| RSI_DIVERGEN | balik | sesi | E1 | 767 | 71.7% | 0.90 | -0.021 | -0.99 | 286 | -0.085 | 354 | 64.4% | 0.61 | -0.111 | -3.37 |  |
| VWAP_FADE_3 | balik | tren | E1 | 238 | 71.4% | 0.83 | -0.038 | -1.12 | 120 | +0.002 | 139 | 67.6% | 0.63 | -0.108 | -1.68 |  |
| RSI_DIVERGEN | balik | tren | E1 | 491 | 71.1% | 0.81 | -0.042 | -1.63 | 221 | -0.130 | 244 | 70.1% | 0.82 | -0.040 | -0.96 |  |
| RSI14_20_80 | balik | bot | E1 | 324 | 70.4% | 0.75 | -0.059 | -1.79 | 128 | -0.114 | 142 | 58.5% | 0.46 | -0.185 | -2.84 |  |
| RSI14_20_80 | balik | sesi | E1 | 380 | 70.3% | 0.76 | -0.057 | -1.85 | 148 | -0.099 | 163 | 60.1% | 0.48 | -0.177 | -2.53 |  |
| BB_RSI | balik | tren | E1 | 860 | 70.2% | 0.81 | -0.042 | -2.12 | 338 | -0.056 | 390 | 63.1% | 0.58 | -0.126 | -3.47 |  |

### Profit factor tertinggi di IS

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BINTANG_PAGI | balik | tren | E6 | 187 | 50.8% | 1.51 | +0.118 | +1.71 | 71 | +0.082 | 100 | 44.0% | 0.94 | -0.017 | -0.21 |  |
| BINTANG_PAGI | balik | tren | E5 | 188 | 37.8% | 1.35 | +0.156 | +1.37 | 72 | +0.042 | 100 | 38.0% | 0.96 | -0.018 | -0.13 |  |
| EMA_50_200 | balik | bot | E5 | 283 | 38.2% | 1.34 | +0.157 | +1.50 | 126 | -0.115 | 144 | 36.1% | 1.15 | +0.070 | +0.61 |  |
| RSI_DIVERGEN | balik | bot | E5 | 647 | 38.5% | 1.31 | +0.142 | +2.08 | 250 | -0.043 | 316 | 33.9% | 1.05 | +0.025 | +0.25 |  |
| BINTANG_PAGI | balik | bot | E5 | 447 | 36.2% | 1.27 | +0.126 | +1.65 | 165 | -0.215 | 214 | 35.0% | 0.91 | -0.045 | -0.50 |  |
| BINTANG_PAGI | balik | semua | E5 | 573 | 37.2% | 1.26 | +0.118 | +1.79 | 223 | -0.127 | 274 | 33.9% | 0.93 | -0.039 | -0.47 |  |
| R00_acak | balik | tren | E5 | 269 | 37.2% | 1.25 | +0.121 | +0.95 | 124 | -0.151 | 162 | 26.5% | 0.61 | -0.233 | -1.60 |  |
| R00_acak | ikut | tren | E6 | 247 | 54.7% | 1.25 | +0.063 | +0.81 | 148 | +0.066 | 119 | 40.3% | 0.40 | -0.223 | -2.52 |  |

### Terbaik (t IS) per keluarga metode

| keluarga | sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SMC/ICT | SAPUAN_SWING | ikut | bot | E5 | 2947 | 36.3% | 1.09 | +0.043 | +1.42 | 1205 | -0.069 | 1474 | 33.6% | 0.91 | -0.044 | -1.01 |  |
| breakout | PDHL_TEMBUS | balik | semua | E5 | 3622 | 36.9% | 1.08 | +0.036 | +1.23 | 1481 | -0.028 | 1768 | 34.7% | 0.99 | -0.007 | -0.18 |  |
| level | PIVOT_PANTUL | balik | tren | E6 | 880 | 49.1% | 1.16 | +0.051 | +1.45 | 352 | -0.104 | 387 | 46.0% | 0.99 | -0.005 | -0.09 |  |
| pembalikan | RSI_DIVERGEN | balik | bot | E5 | 647 | 38.5% | 1.31 | +0.142 | +2.08 | 250 | -0.043 | 316 | 33.9% | 1.05 | +0.025 | +0.25 |  |
| populer | UTBOT_2_10 | balik | bot | E5 | 2718 | 36.8% | 1.08 | +0.041 | +1.29 | 1101 | +0.007 | 1272 | 31.4% | 0.76 | -0.123 | -2.86 |  |
| price action | BINTANG_PAGI | balik | semua | E5 | 573 | 37.2% | 1.26 | +0.118 | +1.79 | 223 | -0.127 | 274 | 33.9% | 0.93 | -0.039 | -0.47 |  |
| skill/lab: dasar | B00_bot_pullback | balik | bot | E5 | 3015 | 35.5% | 0.99 | -0.004 | -0.11 | 1261 | +0.001 | 1418 | 34.0% | 0.94 | -0.033 | -0.71 |  |
| skill/lab: gabungan | G10_cross_rsi_adx | balik | bot | E5 | 1288 | 37.7% | 1.16 | +0.079 | +1.76 | 399 | +0.004 | 617 | 31.0% | 0.73 | -0.153 | -2.85 |  |
| skill/lab: kontrol | R00_acak | balik | tren | E5 | 269 | 37.2% | 1.25 | +0.121 | +0.95 | 124 | -0.151 | 162 | 26.5% | 0.61 | -0.233 | -1.60 |  |
| skill/lab: tunggal | T09_pinbar | ikut | semua | E5 | 4463 | 35.9% | 1.09 | +0.044 | +1.77 | 1769 | +0.040 | 2264 | 33.3% | 0.91 | -0.048 | -1.36 |  |
| skill/lab: tunggal+tren | F05_donchian_t5 | ikut | semua | E5 | 1663 | 35.6% | 1.07 | +0.037 | +0.88 | 704 | +0.037 | 789 | 35.9% | 0.99 | -0.004 | -0.08 |  |
| tren | EMA_50_200 | balik | bot | E5 | 283 | 38.2% | 1.34 | +0.157 | +1.50 | 126 | -0.115 | 144 | 36.1% | 1.15 | +0.070 | +0.61 |  |

### 30 aturan skill/lab (varian IS terbaik tiap aturan)

| sinyal | arah | filter | keluar | n IS | win IS | PF IS | net IS (R) | t IS | n VAL | net VAL | n HOLD | win HOLD | PF HOLD | net HOLD | t HOLD | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T01_ema_cross | balik | tren | E5 | 1404 | 35.4% | 1.05 | +0.023 | +0.56 | 566 | -0.088 | 680 | 31.8% | 0.77 | -0.122 | -2.35 |  |
| T02_rsi7_revert | balik | sesi | E5 | 4148 | 34.9% | 1.01 | +0.007 | +0.25 | 1599 | -0.016 | 2014 | 36.2% | 1.04 | +0.020 | +0.45 |  |
| T03_stoch_extreme | balik | tren | E6 | 2051 | 49.2% | 1.06 | +0.019 | +0.73 | 893 | -0.003 | 978 | 48.1% | 0.99 | -0.003 | -0.07 |  |
| T04_macd_flip | ikut | tren | E6 | 2130 | 48.3% | 1.03 | +0.009 | +0.33 | 920 | -0.028 | 1044 | 47.9% | 1.02 | +0.006 | +0.16 |  |
| T05_bb_fade | balik | tren | E6 | 1612 | 48.6% | 1.13 | +0.039 | +1.34 | 606 | +0.035 | 762 | 44.9% | 0.90 | -0.033 | -0.75 |  |
| T06_bb_squeeze | ikut | tren | E6 | 988 | 47.6% | 1.12 | +0.042 | +1.02 | 387 | +0.073 | 463 | 45.4% | 0.88 | -0.045 | -0.83 |  |
| T07_donchian20 | ikut | tren | E5 | 1663 | 35.6% | 1.07 | +0.037 | +0.88 | 704 | +0.037 | 789 | 35.9% | 0.99 | -0.004 | -0.08 |  |
| T08_engulfing | balik | sesi | E5 | 5372 | 34.7% | 1.02 | +0.011 | +0.47 | 2112 | -0.030 | 2600 | 34.7% | 1.02 | +0.011 | +0.29 |  |
| T09_pinbar | ikut | semua | E5 | 4463 | 35.9% | 1.09 | +0.044 | +1.77 | 1769 | +0.040 | 2264 | 33.3% | 0.91 | -0.048 | -1.36 |  |
| B00_bot_pullback | balik | bot | E5 | 3015 | 35.5% | 0.99 | -0.004 | -0.11 | 1261 | +0.001 | 1418 | 34.0% | 0.94 | -0.033 | -0.71 |  |
| F01_ema_cross_t5 | balik | semua | E5 | 1164 | 34.5% | 1.00 | +0.000 | +0.00 | 450 | +0.045 | 571 | 35.2% | 0.87 | -0.066 | -1.10 |  |
| F02_rsi7_pullback | balik | sesi | E6 | 1978 | 47.7% | 1.01 | +0.005 | +0.18 | 818 | +0.069 | 956 | 46.0% | 0.99 | -0.004 | -0.10 |  |
| F03_stoch_t5 | balik | sesi | E6 | 1805 | 46.9% | 0.96 | -0.012 | -0.41 | 717 | -0.000 | 884 | 46.9% | 1.03 | +0.010 | +0.24 |  |
| F04_macd_t5 | ikut | sesi | E6 | 1565 | 48.6% | 1.05 | +0.017 | +0.52 | 647 | -0.022 | 740 | 48.4% | 1.02 | +0.006 | +0.14 |  |
| F05_donchian_t5 | ikut | semua | E5 | 1663 | 35.6% | 1.07 | +0.037 | +0.88 | 704 | +0.037 | 789 | 35.9% | 0.99 | -0.004 | -0.08 |  |
| F06_engulf_pb | ikut | sesi | E6 | 1850 | 49.7% | 1.07 | +0.023 | +0.82 | 731 | -0.031 | 857 | 47.8% | 0.83 | -0.058 | -1.66 |  |
| F07_pinbar_pb | ikut | semua | E5 | 1534 | 35.6% | 1.07 | +0.033 | +0.80 | 658 | -0.024 | 796 | 33.8% | 0.90 | -0.051 | -0.92 |  |
| G01_bot_adx25 | balik | bot | E5 | 1573 | 37.8% | 1.08 | +0.037 | +0.81 | 479 | -0.009 | 698 | 32.5% | 0.85 | -0.077 | -1.18 |  |
| G02_bot_rsi_turn | balik | semua | E6 | 2282 | 48.2% | 1.02 | +0.005 | +0.21 | 913 | +0.015 | 1086 | 46.1% | 0.93 | -0.022 | -0.68 |  |
| G03_bot_stoch | ikut | bot | E5 | 2496 | 34.7% | 0.98 | -0.010 | -0.27 | 1053 | -0.030 | 1226 | 34.6% | 0.98 | -0.009 | -0.18 |  |
| G04_bot_macd | balik | bot | E5 | 1959 | 36.3% | 1.01 | +0.006 | +0.16 | 806 | +0.025 | 907 | 31.9% | 0.89 | -0.058 | -0.96 |  |
| G05_bot_h1 | balik | bot | E5 | 3015 | 35.5% | 0.99 | -0.004 | -0.11 | 1261 | +0.001 | 1418 | 34.0% | 0.94 | -0.033 | -0.71 |  |
| G06_bot_supertrend | balik | bot | E5 | 2858 | 35.7% | 0.99 | -0.007 | -0.21 | 1067 | +0.022 | 1279 | 34.2% | 0.95 | -0.028 | -0.57 |  |
| G07_bot_ketat | balik | bot | E5 | 1554 | 38.1% | 1.08 | +0.041 | +0.88 | 462 | -0.016 | 693 | 32.5% | 0.85 | -0.081 | -1.25 |  |
| G08_bot_overlap | balik | bot | E5 | 1655 | 36.5% | 0.99 | -0.003 | -0.06 | 648 | -0.038 | 795 | 32.7% | 0.90 | -0.054 | -0.87 |  |
| G09_donchian_adx_bb | ikut | bot | E6 | 565 | 47.1% | 1.11 | +0.036 | +0.71 | 148 | +0.097 | 264 | 49.2% | 1.00 | +0.000 | +0.01 |  |
| G10_cross_rsi_adx | balik | bot | E5 | 1288 | 37.7% | 1.16 | +0.079 | +1.76 | 399 | +0.004 | 617 | 31.0% | 0.73 | -0.153 | -2.85 |  |
| G11_fade_ekstrem | balik | semua | E5 | 651 | 37.5% | 1.18 | +0.081 | +1.21 | 385 | -0.141 | 336 | 38.4% | 1.03 | +0.015 | +0.17 |  |
| R00_acak | balik | tren | E5 | 269 | 37.2% | 1.25 | +0.121 | +0.95 | 124 | -0.151 | 162 | 26.5% | 0.61 | -0.233 | -1.60 |  |
| B00_bot_pullback | ikut | bot | E1 | 5843 | 65.8% | 0.67 | -0.089 | -9.23 | 2454 | -0.085 | 2840 | 66.5% | 0.69 | -0.083 | -6.01 | = aturan bot sekarang |

### Peringkat indikator/metode (seluruh data, median semua varian; deskriptif, bukan bukti)

| sinyal | keluarga | konfig | median net (R) | varian net > 0 | median win | median PF |
|---|---|---|---|---|---|---|
| T11_sar5 | skill/lab: tunggal | 12 | -0.036 | 25.0% | 42.1% | 0.93 |
| R00_acak | skill/lab: kontrol | 48 | -0.058 | 6.2% | 38.8% | 0.86 |
| RSI14_20_80 | pembalikan | 48 | -0.059 | 2.1% | 39.8% | 0.84 |
| RSI_DIVERGEN | pembalikan | 48 | -0.059 | 22.9% | 38.9% | 0.87 |
| VWAP_FADE_3 | pembalikan | 48 | -0.059 | 14.6% | 39.2% | 0.88 |
| F04_macd_t5 | skill/lab: tunggal+tren | 42 | -0.060 | 2.4% | 38.5% | 0.89 |
| VWAP_CROSS | tren | 48 | -0.063 | 4.2% | 38.1% | 0.89 |
| F06_engulf_pb | skill/lab: tunggal+tren | 42 | -0.065 | 4.8% | 37.7% | 0.84 |
| EMA_20_50 | tren | 48 | -0.065 | 16.7% | 39.1% | 0.89 |
| MACD_SINYAL_NOL | tren | 48 | -0.066 | 4.2% | 38.1% | 0.87 |
| NR7_TEMBUS | breakout | 48 | -0.067 | 4.2% | 38.5% | 0.87 |
| INSIDE_BREAK | price action | 48 | -0.069 | 0.0% | 38.0% | 0.87 |
| BB_RSI | pembalikan | 48 | -0.069 | 6.2% | 38.2% | 0.87 |
| HMA_16 | tren | 48 | -0.069 | 0.0% | 37.4% | 0.88 |
| HALFTREND | populer | 48 | -0.070 | 2.1% | 38.0% | 0.85 |

**Cara menentukan arah** (median semua konfigurasi):

| arah | konfig | median net (R) | net > 0 | median win | median PF |
|---|---|---|---|---|---|
| ikut | 3174 | -0.079 | 4.9% | 36.6% | 0.84 |
| balik | 3072 | -0.079 | 6.2% | 37.4% | 0.85 |

**Filter** (median semua konfigurasi):

| filter | konfig | median net (R) | net > 0 | median win | median PF |
|---|---|---|---|---|---|
| tren | 1482 | -0.074 | 10.9% | 37.5% | 0.85 |
| semua | 1596 | -0.076 | 5.1% | 37.0% | 0.85 |
| bot | 1584 | -0.081 | 3.2% | 37.1% | 0.84 |
| sesi | 1584 | -0.085 | 3.3% | 36.3% | 0.84 |

**Model keluar** (median semua konfigurasi):

| keluar | konfig | median net (R) | net > 0 | median win | median PF |
|---|---|---|---|---|---|
| E5 | 1041 | -0.018 | 17.0% | 34.2% | 0.96 |
| E6 | 1041 | -0.018 | 14.1% | 47.1% | 0.94 |
| E4 | 1041 | -0.060 | 2.0% | 31.4% | 0.91 |
| E1 | 1041 | -0.092 | 0.0% | 65.8% | 0.66 |
| E3 | 1041 | -0.144 | 0.1% | 28.6% | 0.80 |
| E2 | 1041 | -0.162 | 0.0% | 41.9% | 0.72 |

**10 konfigurasi dengan PF tertinggi di seluruh data** (dipilih setelah melihat semua data, jadi pasti terlalu optimistis):

| konfigurasi | n | win | PF | net (R) | t | n holdout | net holdout (R) |
|---|---|---|---|---|---|---|---|
| BINTANG_PAGI / balik / tren / E6 | 358 | 50.3% | 1.28 | +0.073 | +1.55 | 100 | -0.017 |
| VWAP_FADE_3 / balik / tren / E6 | 436 | 49.8% | 1.23 | +0.056 | +1.38 | 125 | +0.025 |
| T11_sar5 / ikut / semua / E5 | 263 | 39.9% | 1.21 | +0.095 | +1.01 | 31 | +0.428 |
| BINTANG_PAGI / balik / tren / E5 | 360 | 36.9% | 1.18 | +0.085 | +1.07 | 100 | -0.018 |
| RSI_DIVERGEN / ikut / tren / E5 | 538 | 37.0% | 1.17 | +0.085 | +1.22 | 131 | +0.154 |
| EMA_50_200 / balik / bot / E5 | 553 | 36.7% | 1.16 | +0.072 | +1.11 | 144 | +0.070 |
| NADARAYA_AMPLOP / balik / tren / E6 | 865 | 50.6% | 1.15 | +0.045 | +1.35 | 197 | -0.008 |
| RSI_DIVERGEN / balik / bot / E5 | 1213 | 36.4% | 1.15 | +0.073 | +1.52 | 316 | +0.025 |
| G11_fade_ekstrem / balik / tren / E6 | 419 | 50.8% | 1.14 | +0.045 | +1.01 | 90 | +0.003 |
| ULTIMATE_30_70 / balik / tren / E5 | 1113 | 37.3% | 1.13 | +0.062 | +1.26 | 267 | +0.004 |

### Seleksi berjalan bulanan (10 konfigurasi terbaik periode lalu)

27 bulan uji, 15261 trade, net -0.046 R per trade (t -2.94), total -695.2 R, 18.5% bulan positif. Rata-rata semua konfigurasi pada bulan yang sama: -0.091 R.

| bulan | trade | net (R) | total (R) | net semua konfigurasi |
|---|---|---|---|---|
| 202410 | 1289 | -0.034 | -43.8 | -0.112 |
| 202411 | 1263 | -0.084 | -106.1 | -0.097 |
| 202412 | 904 | -0.061 | -54.9 | -0.095 |
| 202501 | 435 | +0.043 | +18.6 | -0.090 |
| 202502 | 390 | -0.000 | -0.1 | -0.091 |
| 202503 | 656 | -0.028 | -18.6 | -0.098 |
| 202504 | 544 | -0.075 | -41.0 | -0.066 |
| 202505 | 408 | -0.020 | -8.2 | -0.085 |
| 202506 | 255 | -0.107 | -27.2 | -0.077 |
| 202507 | 405 | -0.009 | -3.5 | -0.097 |
| 202508 | 302 | -0.095 | -28.6 | -0.106 |
| 202509 | 384 | -0.021 | -8.1 | -0.102 |
| 202510 | 408 | -0.033 | -13.4 | -0.086 |
| 202511 | 476 | -0.118 | -56.2 | -0.106 |
| 202512 | 456 | -0.101 | -45.9 | -0.102 |
| 202601 | 532 | +0.039 | +21.0 | -0.061 |
| 202602 | 277 | -0.155 | -43.1 | -0.106 |
| 202603 | 426 | -0.071 | -30.2 | -0.090 |
| 202604 | 295 | -0.116 | -34.3 | -0.083 |
| 202605 | 409 | -0.037 | -15.2 | -0.086 |
| 202606 | 336 | -0.140 | -47.1 | -0.072 |
| 202607 | 758 | -0.042 | -32.1 | -0.107 |
| 202608 | 307 | +0.075 | +23.1 | -0.114 |
| 202609 | 1002 | +0.116 | +116.5 | -0.107 |
| 202610 | 1260 | -0.129 | -162.5 | -0.093 |
| 202611 | 949 | -0.058 | -55.1 | -0.024 |
| 202612 | 135 | +0.007 | +1.0 | -0.104 |

### Suara bersama

Kurang dari 2 finalis, tidak bisa dibentuk.

### Per simbol

| simbol | konfig n>=n_min/2 | net>0 IS | median net IS | t IS maks | p RC x13 terkecil | finalis | lolos VAL | lolos HOLD | terbukti |
|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 5689 | 15.5% | -0.098 | +2.86 | 1.000 | 9 | 5 | 0 | 0 |
| GBPUSD | 5761 | 20.9% | -0.075 | +2.27 | 1.000 | 8 | 1 | 0 | 0 |
| USDJPY | 5742 | 29.2% | -0.047 | +3.05 | 1.000 | 20 | 13 | 0 | 0 |
| XAUUSD | 5741 | 27.6% | -0.063 | +3.16 | 1.000 | 20 | 15 | 0 | 0 |
| AUDUSD | 5548 | 9.1% | -0.101 | +1.79 | 1.000 | 0 | 0 | 0 | 0 |
| USDCAD | 5457 | 12.4% | -0.104 | +1.93 | 1.000 | 0 | 0 | 0 | 0 |
| NZDUSD | 5339 | 9.2% | -0.104 | +1.83 | 1.000 | 0 | 0 | 0 | 0 |
| EURJPY | 5705 | 21.4% | -0.063 | +3.21 | 1.000 | 10 | 4 | 0 | 0 |
| GBPJPY | 5722 | 18.0% | -0.070 | +2.97 | 1.000 | 8 | 2 | 0 | 0 |
| XAGUSD | 628 | 6.5% | -0.143 | +1.74 | 1.000 | 0 | 0 | 0 | 0 |
| US500 | 4304 | 18.3% | -0.114 | +2.56 | 1.000 | 4 | 3 | 0 | 0 |
| US30 | 5152 | 12.2% | -0.124 | +2.46 | 1.000 | 8 | 1 | 0 | 0 |
| DE40 | 5426 | 23.9% | -0.099 | +2.79 | 1.000 | 20 | 7 | 0 | 0 |

## Martingale (hanya demonstrasi risiko, tidak dipasang)

Masukan: aturan bot di M1 (n=5114, win 66.1%, PF 0.74, net -0.048 R). 2000 trade, ukuran digandakan setelah rugi (maks 10 kali), bangkrut = saldo turun 50%.

| risiko dasar | cara | peluang turun 50% | saldo median | saldo rata-rata |
|---|---|---|---|---|
| 0.1% | ukuran tetap | 0.0% | -9.6% | -9.6% |
| 0.1% | martingale | 3.0% | -16.9% | -19.2% |
| 0.5% | ukuran tetap | 43.0% | -48.1% | -45.7% |
| 0.5% | martingale | 93.7% | -51.7% | -53.6% |

## Tambahan: mesin extreme_fade bot (nonaktif), emas M1

| keluar | bagian | n | win | net (R) | total (R) |
|---|---|---|---|---|---|
| E1 | IS | 31 | 67.7% | -0.138 | -4.3 |
| E1 | VALIDASI | 14 | 64.3% | -0.163 | -2.3 |
| E1 | HOLDOUT | 7 | 57.1% | -0.178 | -1.2 |
| E2 | IS | 30 | 40.0% | -0.200 | -6.0 |
| E2 | VALIDASI | 14 | 35.7% | -0.286 | -4.0 |
| E2 | HOLDOUT | 7 | 57.1% | +0.143 | +1.0 |
| E3 | IS | 30 | 30.0% | -0.077 | -2.3 |
| E3 | VALIDASI | 14 | 28.6% | -0.143 | -2.0 |
| E3 | HOLDOUT | 7 | 42.9% | +0.286 | +2.0 |
| E4 | IS | 30 | 36.7% | +0.100 | +3.0 |
| E4 | VALIDASI | 14 | 42.9% | +0.286 | +4.0 |
| E4 | HOLDOUT | 7 | 28.6% | -0.566 | -4.0 |
| E5 | IS | 28 | 53.6% | +0.239 | +6.7 |
| E5 | VALIDASI | 14 | 50.0% | +0.178 | +2.5 |
| E5 | HOLDOUT | 7 | 14.3% | -0.632 | -4.4 |
| E6 | IS | 30 | 60.0% | +0.049 | +1.5 |
| E6 | VALIDASI | 14 | 64.3% | +0.023 | +0.3 |
| E6 | HOLDOUT | 7 | 42.9% | -0.055 | -0.4 |

## Model belajar mesin (walk-forward bulanan)

| TF | keluar | model | trade | win | net (R) | t | total (R) | bulan positif | IC | status |
|---|---|---|---|---|---|---|---|---|---|---|
| M5 | E2 | logit | 785 | 48.0% | -0.039 | -1.09 | -30.4 | 0/10 (trading 5) | +0.037 | tidak |
| M5 | E2 | logit_top5 | 5165 | 47.0% | -0.059 | -3.76 | -304.5 | 1/10 (trading 10) | - | tidak |
| M5 | E2 | gbdt | 814 | 45.5% | -0.092 | -2.74 | -74.7 | 0/10 (trading 5) | +0.037 | tidak |
| M5 | E2 | gbdt_top5 | 5170 | 47.3% | -0.055 | -3.81 | -285.5 | 2/10 (trading 10) | - | tidak |
| M5 | E4 | logit | 368 | 35.1% | +0.052 | +0.65 | +19.2 | 3/10 (trading 4) | +0.015 | tidak |
| M5 | E4 | logit_top5 | 3240 | 32.6% | -0.020 | -0.68 | -65.7 | 3/10 (trading 10) | - | tidak |
| M5 | E4 | gbdt | 733 | 34.7% | +0.037 | +0.84 | +27.0 | 2/10 (trading 3) | +0.009 | tidak |
| M5 | E4 | gbdt_top5 | 3511 | 31.7% | -0.049 | -1.85 | -172.5 | 4/10 (trading 10) | - | tidak |
| M15 | E2 | logit | 369 | 45.5% | -0.091 | -1.60 | -33.6 | 0/10 (trading 1) | +0.044 | tidak |
| M15 | E2 | logit_top5 | 4681 | 47.2% | -0.055 | -3.58 | -257.6 | 1/10 (trading 10) | - | tidak |
| M15 | E2 | gbdt | 90 | 52.2% | +0.044 | +0.52 | +4.0 | 1/10 (trading 1) | +0.040 | tidak |
| M15 | E2 | gbdt_top5 | 4386 | 46.3% | -0.075 | -4.56 | -327.7 | 0/10 (trading 10) | - | tidak |
| M15 | E4 | logit | 444 | 31.8% | -0.053 | -0.65 | -23.7 | 3/10 (trading 7) | +0.013 | tidak |
| M15 | E4 | logit_top5 | 2987 | 31.9% | -0.048 | -1.35 | -142.8 | 3/10 (trading 10) | - | tidak |
| M15 | E4 | gbdt | 706 | 33.6% | -0.001 | -0.02 | -1.0 | 3/10 (trading 7) | +0.020 | tidak |
| M15 | E4 | gbdt_top5 | 2881 | 31.5% | -0.058 | -1.63 | -166.5 | 2/10 (trading 10) | - | tidak |
| H1 | E2 | logit | 1101 | 43.1% | -0.134 | -3.52 | -147.1 | 2/27 (trading 11) | +0.047 | tidak |
| H1 | E2 | logit_top5 | 6485 | 46.9% | -0.059 | -3.62 | -380.4 | 7/27 (trading 27) | - | tidak |
| H1 | E2 | gbdt | 1037 | 48.8% | -0.023 | -0.62 | -23.9 | 4/27 (trading 10) | +0.053 | tidak |
| H1 | E2 | gbdt_top5 | 6863 | 46.5% | -0.070 | -4.89 | -477.6 | 5/27 (trading 27) | - | tidak |
| H1 | E4 | logit | 899 | 30.4% | -0.089 | -1.58 | -80.0 | 4/27 (trading 12) | -0.003 | tidak |
| H1 | E4 | logit_top5 | 4243 | 32.0% | -0.042 | -1.60 | -178.4 | 11/27 (trading 27) | - | tidak |
| H1 | E4 | gbdt | 1052 | 32.8% | -0.020 | -0.37 | -20.8 | 8/27 (trading 18) | +0.005 | tidak |
| H1 | E4 | gbdt_top5 | 4235 | 33.4% | -0.004 | -0.17 | -18.4 | 11/27 (trading 27) | - | tidak |

## Pola jam, musiman, dan ORB (net setelah spread; bps, ORB dalam R)

| aturan | TF | trade | net semua | t semua | net OOS | t OOS | status |
|---|---|---|---|---|---|---|---|
| fix beli USD 19:15->20:55 NY (6 pasangan) | M5 | 2166 | -2.222 | -5.21 | -2.148 | -3.69 | tidak |
| fix beli USD 19:15->20:55 NY (XAUUSD) | M5 | 360 | -4.718 | -1.89 | -0.444 | -0.12 | tidak |
| fix jual USD 20:55->02:00 NY (6 pasangan) | M5 | 2166 | -3.068 | -4.74 | -2.765 | -3.17 | tidak |
| fix jual USD 20:55->02:00 NY (XAUUSD) | M5 | 360 | -6.634 | -1.66 | -6.849 | -1.24 | tidak |
| fix beli USD 02:00->08:15 NY (6 pasangan) | M5 | 2166 | -0.733 | -0.79 | -0.451 | -0.36 | tidak |
| fix beli USD 02:00->08:15 NY (XAUUSD) | M5 | 360 | -4.546 | -1.08 | -5.804 | -1.15 | tidak |
| fix jual USD 11:00->16:45 NY (6 pasangan) | M5 | 2040 | -2.091 | -2.36 | -3.777 | -2.92 | tidak |
| fix jual USD 11:00->16:45 NY (XAUUSD) | M5 | 323 | -1.195 | -0.29 | -9.083 | -1.36 | tidak |
| jam lokal Breedon-Ranaldo (4 pasangan) | M5 | 2804 | -0.865 | -1.36 | -1.481 | -1.49 | tidak |
| fix beli USD 20:00->21:00 NY (6 pasangan) | H1 | 4944 | -2.375 | -9.39 | -2.184 | -6.38 | tidak |
| fix beli USD 20:00->21:00 NY (XAUUSD) | H1 | 820 | -3.044 | -3.12 | -5.375 | -2.87 | tidak |
| fix jual USD 21:00->02:00 NY (6 pasangan) | H1 | 4944 | -2.446 | -5.11 | -3.336 | -5.25 | tidak |
| fix jual USD 21:00->02:00 NY (XAUUSD) | H1 | 821 | -1.844 | -0.93 | -5.919 | -1.57 | tidak |
| fix beli USD 02:00->08:00 NY (6 pasangan) | H1 | 4944 | -0.001 | -0.00 | -0.079 | -0.09 | tidak |
| fix beli USD 02:00->08:00 NY (XAUUSD) | H1 | 821 | -4.715 | -2.24 | -5.476 | -1.38 | tidak |
| fix jual USD 11:00->16:00 NY (6 pasangan) | H1 | 4748 | -1.468 | -2.32 | -1.838 | -2.10 | tidak |
| fix jual USD 11:00->16:00 NY (XAUUSD) | H1 | 729 | +1.333 | +0.61 | +0.403 | +0.10 | tidak |
| jam lokal Breedon-Ranaldo (4 pasangan) | H1 | 6462 | -0.903 | -1.98 | -0.583 | -0.90 | tidak |
| momentum intraday A (13 simbol) | M5 | 4579 | -0.407 | -1.26 | -0.397 | -0.65 | tidak |
| momentum intraday B (13 simbol) | M5 | 4548 | -0.521 | -1.39 | -1.253 | -1.86 | tidak |
| noise area (13 simbol) | M5 | 4259 | -0.669 | -0.77 | -0.923 | -0.73 | tidak |
| ORB 5 menit Zarattini, 13 simbol (R) | M5 | 4465 | -0.179 | -3.40 | -0.144 | -1.68 | tidak |
| jam terbaik IS (16 sel) | H1 | 5948 | - | - | +0.579 | +1.31 | tidak |

## Lampiran: semua sinyal yang diuji

| keluarga | sinyal | arti |
|---|---|---|
| SMC/ICT | BOS | break of structure (pivot 5) |
| SMC/ICT | CHOCH | change of character |
| SMC/ICT | FVG_RETEST | kembali ke Fair Value Gap |
| SMC/ICT | JUDAS_SWING | ICT Judas swing / Power of 3 di London |
| SMC/ICT | ORDER_BLOCK | kembali ke order block setelah impuls |
| SMC/ICT | PDHL_SAPU | sapuan high/low kemarin lalu close kembali |
| SMC/ICT | SAPUAN_SWING | sapuan likuiditas pivot lalu close kembali |
| SMC/ICT | SILVER_BULLET | ICT Silver Bullet: sapuan lalu FVG di jendela 03/10/14 NY |
| SMC/ICT | TURTLE_SOUP | low/high 20 bar disapu lalu close kembali |
| breakout | BB_SQUEEZE | Bollinger menyempit lalu tembus band |
| breakout | DONCHIAN_10 | close menembus high/low 10 bar |
| breakout | DONCHIAN_20 | close menembus high/low 20 bar |
| breakout | DONCHIAN_55 | close menembus high/low 55 bar |
| breakout | FRACTAL_BREAK | close menembus fractal Williams terakhir |
| breakout | KELTNER_BREAK | close keluar Keltner 20/2 |
| breakout | NR7_TEMBUS | tembus bar tersempit dari 7 bar |
| breakout | PDHL_TEMBUS | close menembus high/low kemarin |
| breakout | RETEST_TEMBUS | tembus 20 bar lalu uji ulang level |
| level | CAMARILLA_FADE | pantulan Camarilla L3/H3 |
| level | CAMARILLA_TEMBUS | tembus Camarilla H4/L4 |
| level | PIVOT_PANTUL | pantulan pivot harian S1/R1 |
| level | PIVOT_TEMBUS | tembus pivot harian R1/S1 |
| pembalikan | BAR_BESAR | candle badan > 2 ATR (lawan) |
| pembalikan | BB_FADE_2 | close kembali ke dalam Bollinger 20x2 |
| pembalikan | BB_FADE_2.5 | close kembali ke dalam Bollinger 20x2.5 |
| pembalikan | BB_RSI | di luar Bollinger + RSI14 <30/>70, masuk saat kembali ke dalam |
| pembalikan | BERUNTUN_3 | 3 close searah berturut-turut (lawan) |
| pembalikan | BERUNTUN_5 | 5 close searah berturut-turut (lawan) |
| pembalikan | CCI_100 | CCI20 kembali dari +-100 |
| pembalikan | CCI_200 | CCI20 kembali dari +-200 |
| pembalikan | CONNORS_RSI | Connors RSI <10 / >90 |
| pembalikan | FISHER_10 | Fisher Transform berbalik di ekstrem |
| pembalikan | KELTNER_FADE | close kembali ke dalam Keltner 20/2 |
| pembalikan | MFI_20_80 | Money Flow Index keluar dari <20 / >80 |
| pembalikan | RSI14_20_80 | RSI14 kembali dari <20 / >80 |
| pembalikan | RSI14_30_70 | RSI14 kembali dari <30 / >70 |
| pembalikan | RSI2_10_90 | RSI2 <10 / >90 |
| pembalikan | RSI2_CONNORS | RSI2<5 di atas SMA200 (beli) / >95 di bawah (jual) |
| pembalikan | RSI7_20_80 | RSI7 kembali dari <20 / >80 |
| pembalikan | RSI_DIVERGEN | divergensi RSI14 pada swing pivot 5 |
| pembalikan | SCHAFF_STC | Schaff Trend Cycle keluar dari 25 / 75 |
| pembalikan | STOCHRSI | Stoch RSI silang di zona 20/80 |
| pembalikan | STOCH_14 | Stochastic 14 silang di zona 20/80 |
| pembalikan | STOCH_5 | Stochastic 5 silang di zona 20/80 |
| pembalikan | ULTIMATE_30_70 | Ultimate Oscillator keluar dari <30 / >70 |
| pembalikan | VWAP_FADE_2 | harga kembali dari 2 ATR di luar VWAP harian |
| pembalikan | VWAP_FADE_3 | harga kembali dari 3 ATR di luar VWAP harian |
| pembalikan | WILLIAMS_R | Williams %R keluar dari zona -80/-20 |
| populer | HALFTREND | HalfTrend amplitudo 2 |
| populer | LORENTZIAN | klasifikasi Lorentzian (KNN) ala jdehorty |
| populer | NADARAYA_AMPLOP | amplop Nadaraya-Watson (versi tanpa repaint): tembus bawah/atas lalu lawan |
| populer | NADARAYA_KERNEL | kernel rational-quadratic (jdehorty) berbalik arah |
| populer | QQE | QQE (RSI14, SF5, 4.236) memotong garis ikutnya |
| populer | RANGE_FILTER | Range Filter 100x3 (scalping 5 menit) |
| populer | SQUEEZE_MOMENTUM | Squeeze Momentum (LazyBear): lepas tekanan searah momentum |
| populer | SSL_10 | SSL Channel 10 |
| populer | SSL_20 | SSL Channel 20 |
| populer | TIGA_EMA_PULLBACK | EMA 8/13/21 berurutan, sentuh EMA13 lalu tutup di atas EMA8 |
| populer | UTBOT_1_10 | UT Bot Alerts (ATR trailing 1x10) |
| populer | UTBOT_2_10 | UT Bot Alerts (ATR trailing 2x10) |
| populer | UTBOT_3_14 | UT Bot Alerts (ATR trailing 3x14) |
| populer | WAVETREND | WaveTrend silang di zona jenuh |
| price action | BINTANG_PAGI | morning / evening star |
| price action | ENGULFING | candle engulfing |
| price action | FIB_ZONA | pullback Fibonacci 50-61.8% dari swing terakhir |
| price action | INSIDE_BREAK | tembus induk setelah inside bar |
| price action | OUTSIDE_BAR | outside bar searah close |
| price action | PINBAR | pin bar (ekor panjang) |
| price action | TIGA_PRAJURIT | three white soldiers / black crows |
| sesi | ASIA_GAGAL | tembusan rentang Asia gagal (kembali) |
| sesi | ASIA_TEMBUS | tembus rentang Asia (00-07 London) saat London |
| sesi | ORB_LDN_15 | tembus range pembukaan LDN 15 menit |
| sesi | ORB_LDN_15_GAGAL | tembusan range pembukaan LDN 15 menit gagal |
| sesi | ORB_LDN_30 | tembus range pembukaan LDN 30 menit |
| sesi | ORB_LDN_30_GAGAL | tembusan range pembukaan LDN 30 menit gagal |
| sesi | ORB_LDN_60 | tembus range pembukaan LDN 60 menit |
| sesi | ORB_LDN_60_GAGAL | tembusan range pembukaan LDN 60 menit gagal |
| sesi | ORB_NY_15 | tembus range pembukaan NY 15 menit |
| sesi | ORB_NY_15_GAGAL | tembusan range pembukaan NY 15 menit gagal |
| sesi | ORB_NY_30 | tembus range pembukaan NY 30 menit |
| sesi | ORB_NY_30_GAGAL | tembusan range pembukaan NY 30 menit gagal |
| sesi | ORB_NY_60 | tembus range pembukaan NY 60 menit |
| sesi | ORB_NY_60_GAGAL | tembusan range pembukaan NY 60 menit gagal |
| skill/lab: dasar | B00_bot_pullback | aturan bot sekarang: tren M5 + pullback EMA20 M1 + candle konfirmasi |
| skill/lab: gabungan | G01_bot_adx25 | dasar bot + ADX14 M5 >= 25 |
| skill/lab: gabungan | G02_bot_rsi_turn | dasar bot + RSI7 berbalik lewat 40/60 dalam 3 bar |
| skill/lab: gabungan | G03_bot_stoch | dasar bot + Stochastic searah (K>D / K<D) |
| skill/lab: gabungan | G04_bot_macd | dasar bot + histogram MACD searah |
| skill/lab: gabungan | G05_bot_h1 | dasar bot + tren H1 searah (EMA50 H1) |
| skill/lab: gabungan | G06_bot_supertrend | dasar bot + Supertrend M5 searah |
| skill/lab: gabungan | G07_bot_ketat | dasar bot + ADX>=25 + tren H1 + Supertrend M5 (konfluensi ketat) |
| skill/lab: gabungan | G08_bot_overlap | dasar bot hanya jam overlap London-New York 12-16 UTC |
| skill/lab: gabungan | G09_donchian_adx_bb | tembus 20 bar + ADX>=25 + Bollinger melebar + tren M5 |
| skill/lab: gabungan | G10_cross_rsi_adx | EMA9/21 silang + RSI7 searah + ADX>=20 |
| skill/lab: gabungan | G11_fade_ekstrem | RSI7 + Stochastic + Bollinger ekstrem bersamaan saat ADX<20 (lawan arah) |
| skill/lab: kontrol | R00_acak | entri acak (arah acak, 1% bar lolos gerbang): menunjukkan biaya murni |
| skill/lab: tunggal | T01_ema_cross | EMA9 memotong EMA21 (M1), tanpa filter |
| skill/lab: tunggal | T02_rsi7_revert | RSI7 M1 kembali masuk dari <30 / >70 (lawan arah) |
| skill/lab: tunggal | T03_stoch_extreme | Stochastic 14-3-3 M1 silang di zona <20 / >80 (lawan arah) |
| skill/lab: tunggal | T04_macd_flip | histogram MACD 12-26-9 M1 memotong nol |
| skill/lab: tunggal | T05_bb_fade | close M1 kembali ke dalam Bollinger 20x2 setelah di luar (lawan arah) |
| skill/lab: tunggal | T06_bb_squeeze | Bollinger M1 menyempit lalu close menembus band |
| skill/lab: tunggal | T07_donchian20 | close M1 menembus high/low 20 bar sebelumnya |
| skill/lab: tunggal | T08_engulfing | candle engulfing M1 |
| skill/lab: tunggal | T09_pinbar | pin bar M1 (ekor panjang, badan kecil) |
| skill/lab: tunggal | T10_supertrend5 | Supertrend 10x3 M5 berbalik arah |
| skill/lab: tunggal | T11_sar5 | Parabolic SAR 0.02/0.2 M5 berbalik arah |
| skill/lab: tunggal+tren | F01_ema_cross_t5 | EMA9/21 M1 silang searah tren M5 |
| skill/lab: tunggal+tren | F02_rsi7_pullback | RSI7 M1 berbalik lewat 40/60 searah tren M5 |
| skill/lab: tunggal+tren | F03_stoch_t5 | Stochastic M1 silang dari <30 / >70 searah tren M5 |
| skill/lab: tunggal+tren | F04_macd_t5 | histogram MACD M1 memotong nol searah tren M5 |
| skill/lab: tunggal+tren | F05_donchian_t5 | tembus 20 bar M1 searah tren M5 |
| skill/lab: tunggal+tren | F06_engulf_pb | engulfing di pullback EMA20 searah tren M5 |
| skill/lab: tunggal+tren | F07_pinbar_pb | pin bar di pullback EMA20 searah tren M5 |
| tren | ADX_DI_20 | +DI/-DI memotong dengan ADX>=20 |
| tren | ADX_DI_25 | +DI/-DI memotong dengan ADX>=25 |
| tren | ALLIGATOR | Alligator Williams mulai berurutan |
| tren | AROON_25 | Aroon Up memotong Aroon Down |
| tren | AWESOME_NOL | Awesome Oscillator memotong nol |
| tren | CHANDELIER_22_3 | Chandelier Exit berbalik |
| tren | CMF_20 | Chaikin Money Flow memotong nol |
| tren | EMA_20_50 | EMA20 memotong EMA50 |
| tren | EMA_50_200 | EMA50 memotong EMA200 |
| tren | EMA_5_13 | EMA5 memotong EMA13 |
| tren | EMA_9_21 | EMA9 memotong EMA21 |
| tren | HEIKIN_ASHI | Heikin Ashi ganti warna setelah >= 2 candle berlawanan |
| tren | HMA_16 | Hull MA 16 berbalik arah |
| tren | HMA_55 | Hull MA 55 berbalik arah |
| tren | ICHIMOKU_KUMO | close menembus awan |
| tren | ICHIMOKU_TK | Tenkan memotong Kijun searah awan |
| tren | KAMA_10 | close memotong KAMA(10,2,30) |
| tren | LINREG_20 | kemiringan regresi linear 20 berganti tanda |
| tren | LINREG_50 | kemiringan regresi linear 50 berganti tanda |
| tren | MACD_HIST_12_26 | histogram MACD 12-26-9 memotong nol |
| tren | MACD_HIST_5_35 | histogram MACD 5-35-5 memotong nol |
| tren | MACD_SINYAL_NOL | MACD memotong garis sinyal di sisi nol yang sesuai |
| tren | OBV_EMA20 | OBV (volume tick) memotong EMA20-nya |
| tren | PULLBACK_EMA20 | sentuh EMA20 (3 bar) + candle konfirmasi (dasar aturan bot) |
| tren | ROC_10 | momentum 10 bar memotong nol |
| tren | ROC_20 | momentum 20 bar memotong nol |
| tren | SAR_0.01 | Parabolic SAR 0.01/0.1 berbalik |
| tren | SAR_0.02 | Parabolic SAR 0.02/0.2 berbalik |
| tren | SUPERTREND_10_2 | Supertrend 10x2 berbalik |
| tren | SUPERTREND_10_3 | Supertrend 10x3 berbalik |
| tren | SUPERTREND_7_1.5 | Supertrend 7x1.5 berbalik |
| tren | TEMA_9_21 | TEMA9 memotong TEMA21 |
| tren | TRIX_15 | TRIX memotong garis sinyal |
| tren | VORTEX_14 | Vortex VI+ memotong VI- |
| tren | VWAP_CROSS | close memotong VWAP harian |
| tren | VWAP_PANTUL | tren di atas/bawah VWAP, harga menyentuh VWAP lalu menutup kembali |

## Stres biaya (spread 1.5x dan 2x) untuk konfigurasi yang lolos

| TF | di | konfigurasi | hold 1x | hold 1.5x | hold 2x | semua 1x | semua 1.5x | semua 2x |
|---|---|---|---|---|---|---|---|---|
| M15 | GBPUSD | ASIA_TEMBUS / balik / bot / E5 | +0.501 (t +1.67) | +0.479 (t +1.60) | +0.416 (t +1.38) | +0.332 (t +2.59) | +0.313 (t +2.45) | +0.277 (t +2.16) |

