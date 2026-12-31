# Pola dari sumber luar: hasil uji dengan standar lab

_Dibuat otomatis oleh `scripts/pola_luar.py` pada 2026-12-31 01:54 UTC. Jangan diedit manual. Kode aturan `bce6e694744b5825`, didaftarkan 2026-12-23, forward sejak hari New York 2026-12-23._

## P01. False breakout candle 4 jam pertama hari New York

**Sumber:** video YouTube Shorts "Strategi Scalping Cuma Pakai 1 Candle 4 Jam" (Edwin Ardyanto | Algorithmic Trader, 8 Des 2026, https://www.youtube.com/watch?v=O_knUFtF3fQ). Klaim video: diuji di Bitcoin, emas, dan saham, tanpa indikator; yang ditunjukkan hanya contoh menang dan kalah, bukan statistik.

**Sudah ada di skill kita?** Belum dalam bentuk ini. Yang terdekat sudah diuji dan semuanya rugi setelah biaya: ORB (tembus range sesi lalu IKUT arah; `docs/analisis_trend_orb_long.md`), false break di swing double top/bottom dari video Astronacci (`docs/analisis_video_astronacci.md`, M5 -0,09R), dan fade Bollinger di lab (T05). Yang BARU di P01: area = candle 4 jam pertama hari New York, sinyal = close di luar lalu close masuk kembali, SL di ekstrem tembusan, TP 2R, arah berlawanan dengan tembusan.

### Aturan (dibekukan sebelum hasil dilihat)

1. Hari New York 00:00-24:00 (sadar DST). Area = high-low candle 4 jam pertama hari itu (00:00-04:00 NY).
2. Setelah 04:00 NY, candle M5 yang CLOSE di luar area, lalu candle M5 yang CLOSE kembali di dalam area, keduanya di hari yang sama. Candle close-masuk = sinyal; entri market di open candle M5 berikutnya.
3. Tembus atas lalu masuk = SELL; tembus bawah lalu masuk = BUY.
4. SL = ekstrem tembusan (high tertinggi / low terendah dari candle close-luar pertama sampai candle close-masuk); TP = 2 x jarak SL; sisa ditutup di 24:00 NY.
5. Satu posisi per simbol; satu area boleh memberi lebih dari satu setup. Gerbang biaya bot: spread <= batas simbol dan TP >= 5 x spread.

### Hasil riwayat (hari NY sebelum 2026-12-23; 10 dari 13 simbol menghasilkan trade)

Simbol tanpa trade: US500 (2061 sinyal mentah, 0 lolos gerbang spread; spread median 110 poin vs batas bot 8); US30 (2005 sinyal mentah, 0 lolos gerbang spread; spread median 637 poin vs batas bot 15); DE40 (1584 sinyal mentah, 0 lolos gerbang spread; spread median 520 poin vs batas bot 20). Gerbang spread bot dipakai apa adanya; konfigurasi tidak diubah.

* **M5** (jendela 2025-07-18 s/d 2026-12-23): jalur di dalam bar M5 tidak diketahui, jadi R bersih dilaporkan sebagai rentang konservatif (SL lebih dulu) sampai optimistis (TP lebih dulu).
* **M1** (jendela 2026-09-10 s/d 2026-12-23): jalur tepat per menit; ini yang paling dipercaya, tetapi sampelnya lebih kecil.

**M5, sampel panjang**

| varian | deskripsi | n | menang | R bersih (konservatif) | R bersih (optimistis) | R bruto | biaya R | t | q (BH) |
|---|---|---|---|---|---|---|---|---|---|
| V0_video **(utama)** | persis video: area 4 jam pertama hari NY, close di luar lalu close masuk, SL di ekstrem tembusan, TP 2R | 7509 | 33% | -0.140 | -0.134 | -0.038 | 0.099 | -7.94 | - |
| V1_tren_harian | V0 hanya searah tren harian (close kemarin vs SMA20 close harian) | 3772 | 34% | -0.122 | -0.116 | -0.011 | 0.101 | -5.04 | 0.00 |
| V2_sl_candle_pertama | V0 dengan SL hanya di ujung candle tembus pertama | 11488 | 28% | -0.199 | -0.181 | -0.034 | 0.160 | -14.81 | 0.00 |
| V3_tp_1R | V0 dengan TP 1R | 7596 | 45% | -0.095 | -0.091 | -0.019 | 0.076 | -7.66 | 0.00 |
| V4_tp_3R | V0 dengan TP 3R | 7174 | 29% | -0.142 | -0.137 | -0.039 | 0.105 | -6.78 | 0.00 |
| V5_jam_bot | V0 hanya entri 07-20 UTC (jam bot) | 6890 | 32% | -0.147 | -0.140 | -0.041 | 0.102 | -7.66 | 0.00 |
| V6_area_utc | V0 dengan area UTC tetap 05-09 (tanpa DST) | 7352 | 34% | -0.115 | -0.108 | -0.001 | 0.101 | -6.69 | 0.00 |
| C0_acak | kontrol: entri acak (waktu/arah acak, jarak SL sama, TP 2R) | 74990 | 34% | -0.137 | -0.131 | -0.029 | 0.103 | -25.22 | - |

**M1, jalur tepat**

| varian | deskripsi | n | menang | R bersih (konservatif) | R bersih (optimistis) | R bruto | biaya R | t | q (BH) |
|---|---|---|---|---|---|---|---|---|---|
| V0_video **(utama)** | persis video: area 4 jam pertama hari NY, close di luar lalu close masuk, SL di ekstrem tembusan, TP 2R | 1449 | 35% | -0.106 | -0.104 | -0.021 | 0.099 | -2.43 | - |
| V1_tren_harian | V0 hanya searah tren harian (close kemarin vs SMA20 close harian) | 509 | 41% | +0.023 | +0.023 | +0.146 | 0.098 | +0.30 | 0.76 |
| V2_sl_candle_pertama | V0 dengan SL hanya di ujung candle tembus pertama | 2313 | 29% | -0.169 | -0.164 | -0.001 | 0.167 | -4.89 | 0.00 |
| V3_tp_1R | V0 dengan TP 1R | 1520 | 46% | -0.091 | -0.088 | -0.013 | 0.079 | -3.00 | 0.01 |
| V4_tp_3R | V0 dengan TP 3R | 1392 | 31% | -0.088 | -0.082 | -0.010 | 0.105 | -1.68 | 0.11 |
| V5_jam_bot | V0 hanya entri 07-20 UTC (jam bot) | 1337 | 33% | -0.120 | -0.117 | -0.031 | 0.104 | -2.53 | 0.02 |
| V6_area_utc | V0 dengan area UTC tetap 05-09 (tanpa DST) | 1419 | 36% | -0.076 | -0.074 | +0.013 | 0.101 | -1.68 | 0.11 |
| C0_acak | kontrol: entri acak (waktu/arah acak, jarak SL sama, TP 2R) | 14451 | 34% | -0.130 | -0.128 | -0.017 | 0.108 | -9.89 | - |

**M5 pada jendela M1 (cek bias resolusi)**

| varian | deskripsi | n | menang | R bersih (konservatif) | R bersih (optimistis) | R bruto | biaya R | t | q (BH) |
|---|---|---|---|---|---|---|---|---|---|
| V0_video **(utama)** | persis video: area 4 jam pertama hari NY, close di luar lalu close masuk, SL di ekstrem tembusan, TP 2R | 1468 | 35% | -0.111 | -0.109 | -0.028 | 0.097 | -2.53 | - |
| V1_tren_harian | V0 hanya searah tren harian (close kemarin vs SMA20 close harian) | 725 | 39% | -0.013 | -0.013 | +0.100 | 0.098 | -0.20 | 0.84 |
| V2_sl_candle_pertama | V0 dengan SL hanya di ujung candle tembus pertama | 2338 | 29% | -0.170 | -0.163 | -0.005 | 0.166 | -4.95 | 0.00 |
| V3_tp_1R | V0 dengan TP 1R | 1538 | 46% | -0.094 | -0.089 | -0.018 | 0.078 | -3.11 | 0.01 |
| V4_tp_3R | V0 dengan TP 3R | 1411 | 31% | -0.095 | -0.089 | -0.020 | 0.103 | -1.82 | 0.09 |
| V5_jam_bot | V0 hanya entri 07-20 UTC (jam bot) | 1356 | 32% | -0.124 | -0.122 | -0.039 | 0.102 | -2.63 | 0.02 |
| V6_area_utc | V0 dengan area UTC tetap 05-09 (tanpa DST) | 1436 | 36% | -0.080 | -0.078 | +0.006 | 0.098 | -1.77 | 0.09 |
| C0_acak | kontrol: entri acak (waktu/arah acak, jarak SL sama, TP 2R) | 14651 | 35% | -0.118 | -0.112 | -0.023 | 0.100 | -8.87 | - |

**V0 (M5)**: 7509 trade di 365 hari; R bersih konservatif -0.140R (CI95 -0.176 s/d -0.107, t -7.94); optimistis -0.134R; bruto -0.038R (t -2.00); biaya 0.099R. Selisih terhadap entri acak (berpasangan): bruto -0.009R (t -0.46), bersih -0.003R (t -0.18).
**V0 (M1)**: 1449 trade di 72 hari; R bersih konservatif -0.106R (CI95 -0.192 s/d -0.014, t -2.43); optimistis -0.104R; bruto -0.021R (t -0.47); biaya 0.099R. Selisih terhadap entri acak (berpasangan): bruto -0.004R (t -0.09), bersih +0.024R (t +0.50).

Gambaran V0 (M5): median SL = 2.31 x ATR M5 (P10-P90: 1.01-5.67), median lama posisi 80 menit; harga rata-rata 15.4 candle (median 5) close di luar area sebelum masuk kembali; 2.06 trade per simbol per hari NY (10 simbol).

**V0 menurut lama harga di luar area (pasca-hoc, deskriptif; TIDAK mengubah vonis).** Pertanyaannya: apakah tembusan yang cepat kembali (false break 'asli') berbeda dari tembusan yang lama di luar? Selisih bruto = R bruto V0 dikurangi R bruto entri acak pada hari yang sama.

| candle M5 di luar area | n (M5) | R bersih | R bruto | selisih bruto vs acak | t selisih | n (M1) | R bersih (M1) | selisih bruto (M1) |
|---|---|---|---|---|---|---|---|---|
| 1 candle | 1643 | -0.163 | -0.005 | +0.007 | +0.19 | 293 | -0.130 | +0.001 |
| 2-3 candle | 1398 | -0.186 | -0.066 | -0.058 | -1.46 | 268 | -0.120 | -0.045 |
| 4-11 candle | 2004 | -0.135 | -0.033 | +0.004 | +0.12 | 371 | -0.094 | +0.022 |
| >= 12 candle (>= 1 jam) | 2464 | -0.103 | -0.047 | -0.002 | -0.09 | 517 | -0.095 | -0.006 |


**V0 per simbol (M5)**

| simbol | n | R bersih | R bruto | t |
|---|---|---|---|---|
| XAUUSD | 825 | -0.090 | -0.067 | -1.94 |
| USDCAD | 815 | -0.162 | -0.030 | -3.90 |
| GBPUSD | 760 | -0.105 | -0.027 | -2.36 |
| EURUSD | 744 | -0.220 | -0.112 | -5.04 |
| XAGUSD | 741 | -0.108 | -0.003 | -2.35 |
| NZDUSD | 740 | -0.185 | -0.035 | -4.03 |
| GBPJPY | 735 | -0.158 | -0.043 | -3.69 |
| USDJPY | 733 | -0.077 | +0.001 | -1.62 |
| AUDUSD | 715 | -0.147 | -0.010 | -3.07 |
| EURJPY | 701 | -0.157 | -0.047 | -3.60 |

Kestabilan V0 (M5), paruh awal vs akhir: 3808 trade -0.120R vs 3701 trade -0.161R.

**V0 per simbol (M1)**

| simbol | n | R bersih | R bruto | t |
|---|---|---|---|---|
| NZDUSD | 158 | -0.222 | -0.081 | -2.43 |
| XAGUSD | 152 | -0.061 | +0.054 | -0.53 |
| USDCAD | 150 | -0.184 | +0.017 | -1.76 |
| XAUUSD | 149 | -0.005 | +0.017 | -0.04 |
| GBPUSD | 147 | -0.122 | -0.054 | -1.20 |
| USDJPY | 147 | +0.001 | +0.009 | +0.01 |
| AUDUSD | 145 | -0.032 | +0.076 | -0.26 |
| EURUSD | 141 | -0.324 | -0.248 | -3.56 |
| GBPJPY | 138 | -0.120 | -0.080 | -1.31 |
| EURJPY | 122 | +0.026 | +0.086 | +0.22 |

Kestabilan V0 (M1), paruh awal vs akhir: 742 trade -0.142R vs 707 trade -0.069R.

### Hasil forward (harian, dari bar M1 lab)

| varian | n | hari | menang | R bersih | R optimistis | R bruto | biaya R | t |
|---|---|---|---|---|---|---|---|---|
| V0_video | 20 | 1 | 50% | +0.281 | +0.281 | +0.297 | 0.083 | - |
| V1_tren_harian | 10 | 1 | 50% | +0.242 | +0.242 | +0.281 | 0.116 | - |
| V2_sl_candle_pertama | 36 | 1 | 39% | +0.143 | +0.143 | +0.320 | 0.174 | - |
| V3_tp_1R | 25 | 1 | 52% | -0.019 | -0.019 | -0.008 | 0.085 | - |
| V4_tp_3R | 17 | 1 | 53% | +0.627 | +0.627 | +0.645 | 0.109 | - |
| V5_jam_bot | 18 | 1 | 50% | +0.351 | +0.351 | +0.365 | 0.087 | - |
| V6_area_utc | 20 | 1 | 50% | +0.281 | +0.281 | +0.297 | 0.083 | - |
| C0_acak | 200 | 1 | 38% | +0.058 | +0.058 | +0.137 | 0.093 | - |


### Kesimpulan untuk pertimbangan open posisi

**Vonis: Tidak terbukti: riwayat jelas rugi setelah biaya (R bersih konservatif -0.140R, t -7.94). Forward tetap dicatat sebagai konfirmasi.**

* Jangan jadikan P01 syarat atau pemicu masuk di bot. Pakai hanya sebagai informasi (lihat `--status`) dan jangan menaikkan keyakinan atau ukuran posisi karenanya.
* Cek cepat sebelum membuka posisi manual: `.venv\Scripts\python.exe scripts\pola_luar.py --status` menampilkan area 4 jam hari ini dan apakah sinyal P01 sedang terbentuk.
* Batasan: yang diuji adalah versi mekanis aturan video. Penilaian visual (garis support/resistance terdekat untuk SL, kekuatan tren harian) tidak teruji. Varian selain V0 eksploratif; hasil bagus pada satu varian saja tanpa q (BH) rendah bukan bukti.
