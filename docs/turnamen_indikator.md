# Turnamen indikator populer (data broker sendiri, setelah biaya)

Dijalankan: 2026-12-22 14:29 UTC | skrip `scripts/indicator_tournament.py` | hipotesis dan grid dibekukan di docstring skrip.

**Satuan:** hasil dalam ATR14 per trade (1 ATR kira-kira 0,83 R pada geometri SL 1,2 ATR bot). "Net" = setelah 1 spread (entry long atau exit short, karena harga historis = bid). t-stat dari deret mingguan portofolio 13 simbol, semua simbol dinilai pada jendela waktu yang sama. Swap tidak dimodelkan (menguntungkan strategi yang menahan lama, jadi hasil tren H1 justru terlalu bagus). RC = White Reality Check (koreksi 25 percobaan per time frame). **MDE** = keunggulan bersih per trade yang akan terdeteksi dengan daya 80% pada alfa 5% (seberapa kecil keunggulan yang masih bisa dilihat uji ini).

## H1: 2014-06-03 sampai 2026-12-21 (656 minggu)

Konfigurasi terbaik menurut t-stat: **Tren EMA + pullback RSI** (191 trade, net -0.017 ATR/trade, t = -0.07). Reality Check: statistik maks -0.07, **p = 1.000** (dengan Bonferroni x3 antar time frame: p = 1.000). Konfigurasi dengan net > 0: 0 dari 25. Median MDE: 0.079 ATR/trade (rata-rata biaya per trade: 0.105).

Urut menurut net per trade (semua 25):

| Konfigurasi | Trade | Win% | Gross | Biaya | Net | Net long | Net short | t penuh | t penemuan | t validasi | MDE |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Supertrend 10x3 | 21802 | 36.90 | 0.094 | 0.099 | -0.005 | 0.070 | -0.080 | -0.11 | -0.13 | -0.03 | 0.125 |
| Supertrend 14x3 | 21711 | 36.72 | 0.085 | 0.098 | -0.013 | 0.064 | -0.090 | -0.29 | -0.54 | 0.18 | 0.124 |
| Tren EMA + pullback RSI | 191 | 53.93 | 0.087 | 0.104 | -0.017 | -0.025 | -0.001 | -0.07 | 2.06 | -1.70 | 0.674 |
| Supertrend 7x3 | 22334 | 36.60 | 0.078 | 0.100 | -0.022 | 0.053 | -0.097 | -0.50 | -0.52 | -0.18 | 0.123 |
| EMA 20/50 | 16228 | 29.30 | 0.072 | 0.107 | -0.035 | 0.076 | -0.146 | -0.54 | -0.31 | -0.47 | 0.180 |
| Ichimoku 9-26-52 | 39602 | 29.14 | 0.052 | 0.110 | -0.058 | -0.021 | -0.097 | -2.58 | -2.83 | -0.69 | 0.063 |
| EMA 9/21 | 37536 | 28.43 | 0.048 | 0.109 | -0.061 | -0.015 | -0.107 | -2.15 | -2.17 | -0.81 | 0.080 |
| RSI2 10/90 + EMA200 | 35269 | 61.94 | 0.049 | 0.114 | -0.065 | -0.065 | -0.066 | -5.66 | -6.14 | -1.88 | 0.032 |
| Parabolic SAR 0.01/0.1 | 45995 | 37.38 | 0.035 | 0.105 | -0.070 | -0.034 | -0.106 | -3.33 | -3.81 | -0.98 | 0.059 |
| Supertrend 10x2 | 38266 | 35.85 | 0.030 | 0.102 | -0.072 | -0.026 | -0.118 | -2.85 | -3.11 | -0.98 | 0.071 |
| EMA 50/200 | 5326 | 27.84 | 0.035 | 0.108 | -0.072 | 0.268 | -0.414 | -0.43 | -0.28 | -0.33 | 0.466 |
| MACD + filter nol | 47842 | 33.96 | 0.037 | 0.110 | -0.073 | -0.059 | -0.087 | -4.26 | -4.37 | -1.71 | 0.048 |
| Bollinger 20x2 breakout | 33584 | 34.86 | 0.024 | 0.106 | -0.082 | -0.054 | -0.109 | -3.43 | -3.53 | -1.32 | 0.067 |
| MACD 12-26-9 | 66684 | 33.78 | 0.020 | 0.110 | -0.090 | -0.067 | -0.113 | -5.89 | -6.18 | -2.43 | 0.043 |
| Parabolic SAR 0.02/0.2 | 74793 | 36.81 | 0.007 | 0.107 | -0.100 | -0.078 | -0.122 | -7.95 | -7.55 | -3.84 | 0.035 |
| ADX/DI 14 >25 | 29493 | 32.59 | -0.001 | 0.104 | -0.105 | -0.085 | -0.124 | -4.66 | -4.39 | -2.16 | 0.063 |
| Donchian 20 | 19598 | 36.32 | -0.009 | 0.101 | -0.110 | -0.024 | -0.196 | -2.19 | -2.09 | -0.96 | 0.141 |
| ADX/DI 14 >20 | 44431 | 30.66 | -0.004 | 0.107 | -0.111 | -0.084 | -0.137 | -6.10 | -5.64 | -2.89 | 0.051 |
| Heikin-Ashi + EMA50 | 139780 | 30.05 | -0.003 | 0.112 | -0.114 | -0.102 | -0.127 | -16.59 | -15.94 | -7.57 | 0.019 |
| Tren + Bollinger + RSI | 6394 | 59.16 | -0.024 | 0.100 | -0.124 | -0.092 | -0.163 | -2.63 | -2.98 | -0.79 | 0.132 |
| Donchian 55 | 7919 | 35.70 | -0.034 | 0.098 | -0.132 | 0.103 | -0.367 | -1.04 | 0.43 | -1.96 | 0.354 |
| Stochastic 14-3-3 | 22841 | 57.41 | -0.040 | 0.108 | -0.147 | -0.116 | -0.177 | -5.21 | -4.50 | -2.86 | 0.079 |
| Bollinger 20x2 fade | 33587 | 61.69 | -0.039 | 0.108 | -0.148 | -0.116 | -0.179 | -6.54 | -6.34 | -3.02 | 0.063 |
| RSI14 balik 30/70 | 13121 | 58.00 | -0.095 | 0.101 | -0.196 | -0.142 | -0.250 | -4.96 | -4.56 | -2.40 | 0.111 |
| RSI14 balik 20/80 | 2987 | 52.49 | -0.200 | 0.096 | -0.296 | -0.191 | -0.398 | -3.85 | -3.50 | -1.89 | 0.216 |

Rata-rata per keluarga indikator:

| Keluarga | Trade | Gross | Biaya | Net |
|---|---|---|---|---|
| Supertrend | 104113 | 0.072 | 0.100 | -0.028 |
| EMA silang | 59090 | 0.052 | 0.108 | -0.056 |
| Ichimoku | 39602 | 0.052 | 0.110 | -0.058 |
| Gabungan media | 6585 | 0.032 | 0.102 | -0.070 |
| MACD | 114526 | 0.029 | 0.110 | -0.081 |
| Parabolic SAR | 120788 | 0.021 | 0.106 | -0.085 |
| ADX/DI | 73924 | -0.002 | 0.105 | -0.108 |
| Heikin-Ashi | 139780 | -0.003 | 0.112 | -0.114 |
| Bollinger | 67171 | -0.008 | 0.107 | -0.115 |
| Donchian | 27517 | -0.022 | 0.099 | -0.121 |
| Stochastic | 22841 | -0.040 | 0.108 | -0.147 |
| RSI balik arah | 51377 | -0.082 | 0.104 | -0.186 |

Pemilihan jujur: tiga teratas di paruh awal (penemuan), lalu dilihat di paruh akhir (validasi):

| Konfigurasi | t penemuan | Net mingguan validasi | t validasi |
|---|---|---|---|
| Tren EMA + pullback RSI | 2.06 | -0.018 | -1.70 |
| Donchian 55 | 0.43 | -0.396 | -1.96 |
| Supertrend 10x3 | -0.13 | -0.006 | -0.03 |

## M15: 2022-10-25 sampai 2026-12-21 (218 minggu)

Konfigurasi terbaik menurut t-stat: **Tren EMA + pullback RSI** (322 trade, net 0.027 ATR/trade, t = 0.12). Reality Check: statistik maks 0.12, **p = 0.999** (dengan Bonferroni x3 antar time frame: p = 1.000). Konfigurasi dengan net > 0: 1 dari 25. Median MDE: 0.084 ATR/trade (rata-rata biaya per trade: 0.153).

Urut menurut net per trade (semua 25):

| Konfigurasi | Trade | Win% | Gross | Biaya | Net | Net long | Net short | t penuh | t penemuan | t validasi | MDE |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Tren EMA + pullback RSI | 322 | 52.80 | 0.263 | 0.236 | 0.027 | 0.244 | -0.294 | 0.12 | -0.15 | 0.51 | 0.634 |
| Donchian 55 | 22697 | 41.28 | 0.108 | 0.171 | -0.063 | 0.078 | -0.213 | -0.93 | -1.17 | 0.08 | 0.188 |
| EMA 50/200 | 18819 | 45.71 | 0.087 | 0.175 | -0.087 | 0.072 | -0.268 | -1.09 | -0.47 | -1.28 | 0.225 |
| EMA 20/50 | 29315 | 36.99 | 0.072 | 0.161 | -0.090 | 0.014 | -0.200 | -1.79 | -2.48 | 0.35 | 0.140 |
| RSI2 10/90 + EMA200 | 30175 | 59.97 | 0.021 | 0.141 | -0.120 | -0.127 | -0.113 | -7.50 | -6.32 | -4.09 | 0.045 |
| ADX/DI 14 >25 | 31182 | 33.85 | 0.009 | 0.138 | -0.128 | -0.115 | -0.142 | -4.90 | -5.80 | -1.23 | 0.073 |
| Tren + Bollinger + RSI | 6506 | 60.44 | 0.013 | 0.144 | -0.131 | -0.130 | -0.133 | -1.97 | -1.38 | -1.43 | 0.187 |
| EMA 9/21 | 46729 | 31.22 | 0.021 | 0.153 | -0.132 | -0.069 | -0.196 | -4.37 | -4.67 | -1.13 | 0.084 |
| Supertrend 14x3 | 36209 | 35.88 | 0.020 | 0.156 | -0.137 | -0.064 | -0.212 | -3.76 | -3.96 | -1.07 | 0.102 |
| Heikin-Ashi + EMA50 | 125274 | 30.79 | 0.001 | 0.139 | -0.138 | -0.129 | -0.146 | -15.98 | -13.35 | -8.94 | 0.024 |
| Bollinger 20x2 fade | 34291 | 62.00 | 0.010 | 0.149 | -0.140 | -0.090 | -0.189 | -4.94 | -3.97 | -2.94 | 0.079 |
| Ichimoku 9-26-52 | 44001 | 31.14 | 0.001 | 0.143 | -0.141 | -0.106 | -0.180 | -5.57 | -5.77 | -1.81 | 0.071 |
| ADX/DI 14 >20 | 47547 | 31.89 | -0.001 | 0.142 | -0.142 | -0.111 | -0.173 | -6.34 | -6.67 | -2.24 | 0.063 |
| Supertrend 10x2 | 49878 | 35.32 | 0.004 | 0.151 | -0.147 | -0.094 | -0.202 | -5.98 | -5.28 | -3.05 | 0.069 |
| MACD + filter nol | 49528 | 33.91 | -0.003 | 0.144 | -0.147 | -0.095 | -0.203 | -6.63 | -5.37 | -3.88 | 0.062 |
| Parabolic SAR 0.02/0.2 | 80351 | 36.75 | -0.002 | 0.146 | -0.148 | -0.115 | -0.182 | -10.45 | -8.05 | -6.63 | 0.040 |
| Supertrend 10x3 | 35321 | 35.69 | 0.007 | 0.158 | -0.152 | -0.074 | -0.231 | -4.08 | -4.23 | -1.26 | 0.104 |
| Donchian 20 | 31323 | 35.76 | 0.006 | 0.163 | -0.157 | -0.058 | -0.260 | -3.59 | -3.77 | -0.89 | 0.122 |
| Supertrend 7x3 | 34692 | 35.45 | 0.002 | 0.160 | -0.158 | -0.079 | -0.238 | -4.14 | -4.25 | -1.35 | 0.107 |
| MACD 12-26-9 | 72407 | 34.20 | -0.014 | 0.145 | -0.159 | -0.121 | -0.197 | -8.32 | -5.91 | -6.03 | 0.053 |
| Bollinger 20x2 breakout | 35053 | 33.15 | -0.009 | 0.150 | -0.159 | -0.116 | -0.203 | -5.41 | -4.81 | -2.66 | 0.082 |
| Parabolic SAR 0.01/0.1 | 56562 | 36.78 | -0.020 | 0.149 | -0.168 | -0.120 | -0.218 | -6.92 | -5.61 | -4.03 | 0.068 |
| Stochastic 14-3-3 | 27025 | 54.09 | -0.023 | 0.147 | -0.171 | -0.107 | -0.230 | -5.60 | -3.67 | -4.62 | 0.085 |
| RSI14 balik 30/70 | 15098 | 58.41 | -0.032 | 0.140 | -0.171 | -0.112 | -0.229 | -3.96 | -2.90 | -2.69 | 0.121 |
| RSI14 balik 20/80 | 3670 | 53.49 | -0.127 | 0.127 | -0.254 | -0.176 | -0.333 | -3.18 | -2.33 | -2.25 | 0.224 |

Rata-rata per keluarga indikator:

| Keluarga | Trade | Gross | Biaya | Net |
|---|---|---|---|---|
| Gabungan media | 6828 | 0.138 | 0.190 | -0.052 |
| EMA silang | 94863 | 0.060 | 0.163 | -0.103 |
| Donchian | 54020 | 0.057 | 0.167 | -0.110 |
| ADX/DI | 78729 | 0.004 | 0.140 | -0.135 |
| Heikin-Ashi | 125274 | 0.001 | 0.139 | -0.138 |
| Ichimoku | 44001 | 0.001 | 0.143 | -0.141 |
| Supertrend | 156100 | 0.008 | 0.156 | -0.148 |
| Bollinger | 69344 | 0.000 | 0.150 | -0.150 |
| MACD | 121935 | -0.008 | 0.145 | -0.153 |
| Parabolic SAR | 136913 | -0.011 | 0.147 | -0.158 |
| Stochastic | 27025 | -0.023 | 0.147 | -0.171 |
| RSI balik arah | 48943 | -0.046 | 0.136 | -0.182 |

Pemilihan jujur: tiga teratas di paruh awal (penemuan), lalu dilihat di paruh akhir (validasi):

| Konfigurasi | t penemuan | Net mingguan validasi | t validasi |
|---|---|---|---|
| Tren EMA + pullback RSI | -0.15 | 0.016 | 0.51 |
| EMA 50/200 | -0.47 | -0.919 | -1.28 |
| Donchian 55 | -1.17 | 0.057 | 0.08 |

## M5: 2025-07-29 sampai 2026-12-21 (74 minggu)

Konfigurasi terbaik menurut t-stat: **EMA 50/200** (9429 trade, net -0.043 ATR/trade, t = -0.30). Reality Check: statistik maks -0.30, **p = 1.000** (dengan Bonferroni x3 antar time frame: p = 1.000). Konfigurasi dengan net > 0: 0 dari 25. Median MDE: 0.107 ATR/trade (rata-rata biaya per trade: 0.225).

Urut menurut net per trade (semua 25):

| Konfigurasi | Trade | Win% | Gross | Biaya | Net | Net long | Net short | t penuh | t penemuan | t validasi | MDE |
|---|---|---|---|---|---|---|---|---|---|---|---|
| EMA 50/200 | 9429 | 38.03 | 0.202 | 0.245 | -0.043 | -0.031 | -0.056 | -0.30 | -1.53 | 1.20 | 0.398 |
| Tren + Bollinger + RSI | 4750 | 60.93 | 0.117 | 0.223 | -0.105 | -0.046 | -0.178 | -1.52 | -0.90 | -1.23 | 0.194 |
| Tren EMA + pullback RSI | 148 | 48.65 | 0.127 | 0.242 | -0.115 | 0.094 | -0.397 | -0.44 | 1.21 | -1.43 | 0.726 |
| Donchian 55 | 11727 | 35.34 | 0.071 | 0.244 | -0.173 | -0.116 | -0.231 | -1.51 | -1.91 | -0.01 | 0.322 |
| RSI14 balik 30/70 | 10994 | 59.15 | 0.043 | 0.219 | -0.176 | -0.064 | -0.288 | -3.20 | -2.18 | -2.37 | 0.154 |
| EMA 20/50 | 19054 | 30.12 | 0.054 | 0.233 | -0.179 | -0.143 | -0.216 | -2.43 | -2.83 | -0.35 | 0.206 |
| Stochastic 14-3-3 | 23371 | 55.55 | 0.043 | 0.222 | -0.179 | -0.107 | -0.247 | -4.71 | -3.45 | -3.15 | 0.107 |
| RSI2 10/90 + EMA200 | 29783 | 56.90 | 0.039 | 0.221 | -0.183 | -0.182 | -0.183 | -11.22 | -8.96 | -6.35 | 0.046 |
| Bollinger 20x2 fade | 28691 | 61.10 | 0.042 | 0.226 | -0.184 | -0.139 | -0.229 | -6.00 | -4.26 | -4.16 | 0.086 |
| RSI14 balik 20/80 | 2331 | 57.19 | -0.012 | 0.192 | -0.204 | -0.135 | -0.276 | -1.49 | -0.89 | -1.22 | 0.384 |
| ADX/DI 14 >25 | 24387 | 30.75 | 0.001 | 0.213 | -0.212 | -0.173 | -0.250 | -5.79 | -6.17 | -2.08 | 0.102 |
| ADX/DI 14 >20 | 39309 | 28.50 | -0.023 | 0.217 | -0.240 | -0.219 | -0.260 | -8.33 | -7.81 | -3.83 | 0.081 |
| Heikin-Ashi + EMA50 | 122508 | 27.77 | -0.021 | 0.219 | -0.241 | -0.241 | -0.240 | -20.99 | -16.17 | -11.24 | 0.032 |
| MACD 12-26-9 | 62294 | 32.00 | -0.019 | 0.223 | -0.241 | -0.225 | -0.258 | -11.74 | -9.21 | -6.78 | 0.058 |
| Parabolic SAR 0.02/0.2 | 70526 | 34.71 | -0.020 | 0.223 | -0.243 | -0.230 | -0.255 | -14.24 | -11.84 | -7.51 | 0.048 |
| Parabolic SAR 0.01/0.1 | 45464 | 35.60 | -0.019 | 0.225 | -0.244 | -0.224 | -0.264 | -9.57 | -8.44 | -4.83 | 0.071 |
| EMA 9/21 | 37576 | 28.75 | -0.017 | 0.228 | -0.245 | -0.216 | -0.273 | -6.42 | -6.26 | -2.72 | 0.107 |
| Ichimoku 9-26-52 | 37443 | 26.57 | -0.028 | 0.221 | -0.250 | -0.236 | -0.265 | -8.11 | -6.62 | -4.54 | 0.086 |
| Supertrend 10x3 | 24107 | 34.23 | -0.024 | 0.228 | -0.252 | -0.221 | -0.285 | -4.48 | -4.52 | -1.82 | 0.158 |
| Supertrend 7x3 | 24111 | 34.30 | -0.023 | 0.231 | -0.254 | -0.220 | -0.287 | -4.43 | -4.16 | -2.01 | 0.160 |
| MACD + filter nol | 44527 | 31.10 | -0.029 | 0.224 | -0.254 | -0.232 | -0.276 | -10.07 | -8.85 | -5.08 | 0.071 |
| Supertrend 10x2 | 39636 | 34.06 | -0.030 | 0.225 | -0.255 | -0.224 | -0.286 | -7.32 | -6.32 | -3.76 | 0.097 |
| Supertrend 14x3 | 24354 | 34.34 | -0.035 | 0.227 | -0.262 | -0.224 | -0.301 | -4.81 | -4.43 | -2.29 | 0.152 |
| Bollinger 20x2 breakout | 28980 | 31.40 | -0.037 | 0.226 | -0.263 | -0.222 | -0.303 | -7.55 | -6.91 | -3.57 | 0.098 |
| Donchian 20 | 21635 | 34.42 | -0.061 | 0.233 | -0.294 | -0.260 | -0.329 | -4.72 | -4.87 | -1.87 | 0.174 |

Rata-rata per keluarga indikator:

| Keluarga | Trade | Gross | Biaya | Net |
|---|---|---|---|---|
| Gabungan media | 4898 | 0.122 | 0.233 | -0.110 |
| EMA silang | 66059 | 0.080 | 0.235 | -0.156 |
| Stochastic | 23371 | 0.043 | 0.222 | -0.179 |
| RSI balik arah | 43108 | 0.023 | 0.211 | -0.188 |
| Bollinger | 57671 | 0.003 | 0.226 | -0.223 |
| ADX/DI | 63696 | -0.011 | 0.215 | -0.226 |
| Donchian | 33362 | 0.005 | 0.239 | -0.234 |
| Heikin-Ashi | 122508 | -0.021 | 0.219 | -0.241 |
| Parabolic SAR | 115990 | -0.020 | 0.224 | -0.243 |
| MACD | 106821 | -0.024 | 0.224 | -0.248 |
| Ichimoku | 37443 | -0.028 | 0.221 | -0.250 |
| Supertrend | 112208 | -0.028 | 0.228 | -0.256 |

Pemilihan jujur: tiga teratas di paruh awal (penemuan), lalu dilihat di paruh akhir (validasi):

| Konfigurasi | t penemuan | Net mingguan validasi | t validasi |
|---|---|---|---|
| Tren EMA + pullback RSI | 1.21 | -0.109 | -1.43 |
| RSI14 balik 20/80 | -0.89 | -0.650 | -1.22 |
| Tren + Bollinger + RSI | -0.90 | -0.741 | -1.23 |

## Khusus XAUUSD (simbol utama bot; satu-satunya yang lolos gerbang biaya)

Dinilai sendirian (1 simbol), jendela waktu sama dengan di atas. Konfigurasi dengan kurang dari 50 trade ditandai `*` (terlalu sedikit untuk disimpulkan; aturan 50 trade pada p-value kedua ditambahkan setelah hasil pertama terlihat, karena satu konfigurasi dengan 11 trade bisa menguasai statistik maksimum). Net long jauh di atas net short berarti untung berasal dari tren naik emas (drift), bukan dari ketepatan sinyal.

### H1 (Reality Check pada XAUUSD saja: p = 0.575 untuk semua konfigurasi; p = 0.739 hanya untuk 24 konfigurasi dengan >= 50 trade; net > 0: 13 dari 25)

| Konfigurasi | Trade | Win% | Gross | Biaya | Net | Net long | Net short | t penuh | t validasi |
|---|---|---|---|---|---|---|---|---|---|
| Tren EMA + pullback RSI * | 13 | 69.23 | 1.744 | 0.118 | 1.626 | 0.733 | 2.023 | 1.49 | -0.59 |
| EMA 50/200 | 416 | 29.09 | 0.754 | 0.078 | 0.676 | 1.884 | -0.532 | 1.25 | 1.66 |
| Donchian 55 | 612 | 35.95 | 0.420 | 0.069 | 0.351 | 1.254 | -0.552 | 1.03 | 0.64 |
| EMA 20/50 | 1332 | 28.83 | 0.221 | 0.076 | 0.145 | 0.589 | -0.298 | 0.93 | 1.50 |
| Supertrend 14x3 | 1670 | 37.07 | 0.203 | 0.071 | 0.132 | 0.491 | -0.226 | 1.16 | 0.88 |
| Supertrend 10x3 | 1680 | 37.38 | 0.190 | 0.071 | 0.119 | 0.466 | -0.228 | 1.07 | 0.72 |
| Supertrend 7x3 | 1730 | 36.94 | 0.172 | 0.072 | 0.101 | 0.448 | -0.247 | 0.92 | 0.69 |
| EMA 9/21 | 3048 | 27.85 | 0.145 | 0.077 | 0.067 | 0.281 | -0.146 | 1.00 | 1.76 |

### M15 (Reality Check pada XAUUSD saja: p = 0.229 untuk semua konfigurasi; p = 0.225 hanya untuk 24 konfigurasi dengan >= 50 trade; net > 0: 6 dari 25)

| Konfigurasi | Trade | Win% | Gross | Biaya | Net | Net long | Net short | t penuh | t validasi |
|---|---|---|---|---|---|---|---|---|---|
| Tren EMA + pullback RSI * | 13 | 61.54 | 0.415 | 0.079 | 0.336 | 1.123 | -0.922 | 0.55 | -0.51 |
| Donchian 55 | 1641 | 44.30 | 0.351 | 0.061 | 0.290 | 0.455 | 0.110 | 2.02 | 1.11 |
| EMA 50/200 | 1426 | 46.00 | 0.225 | 0.061 | 0.164 | 0.365 | -0.069 | 0.92 | 0.44 |
| EMA 20/50 | 2163 | 38.10 | 0.219 | 0.058 | 0.161 | 0.298 | 0.013 | 1.51 | 1.69 |
| Tren + Bollinger + RSI | 474 | 63.71 | 0.203 | 0.056 | 0.146 | 0.254 | 0.002 | 1.13 | -0.79 |
| Donchian 20 | 2320 | 36.16 | 0.065 | 0.058 | 0.007 | 0.138 | -0.132 | 0.07 | 1.16 |
| RSI2 10/90 + EMA200 | 2281 | 64.23 | 0.038 | 0.052 | -0.014 | 0.072 | -0.128 | -0.43 | -0.04 |
| EMA 9/21 | 3550 | 31.86 | 0.036 | 0.056 | -0.020 | 0.053 | -0.096 | -0.33 | 1.23 |

### M5 (Reality Check pada XAUUSD saja: p = 0.043 untuk semua konfigurasi; p = 0.898 hanya untuk 24 konfigurasi dengan >= 50 trade; net > 0: 7 dari 25)

| Konfigurasi | Trade | Win% | Gross | Biaya | Net | Net long | Net short | t penuh | t validasi |
|---|---|---|---|---|---|---|---|---|---|
| Tren EMA + pullback RSI * | 11 | 90.91 | 1.934 | 0.046 | 1.888 | 1.827 | 2.161 | 2.73 | 1.61 |
| EMA 50/200 | 707 | 38.19 | 0.271 | 0.041 | 0.230 | 0.143 | 0.321 | 0.85 | 1.35 |
| Donchian 55 | 861 | 37.51 | 0.169 | 0.040 | 0.129 | 0.106 | 0.152 | 0.56 | -0.46 |
| Stochastic 14-3-3 | 1799 | 59.81 | 0.113 | 0.041 | 0.072 | 0.100 | 0.047 | 0.87 | -0.84 |
| Tren + Bollinger + RSI | 365 | 66.30 | 0.108 | 0.041 | 0.067 | 0.338 | -0.299 | 0.48 | -0.70 |
| Bollinger 20x2 fade | 2231 | 66.83 | 0.074 | 0.040 | 0.034 | 0.133 | -0.075 | 0.57 | -1.18 |
| RSI2 10/90 + EMA200 | 2303 | 62.96 | 0.043 | 0.040 | 0.003 | 0.033 | -0.033 | 0.10 | 1.92 |
| EMA 20/50 | 1502 | 31.36 | 0.029 | 0.041 | -0.013 | -0.018 | -0.007 | -0.11 | 0.42 |

