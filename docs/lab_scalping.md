# Laboratorium scalping: uji maju indikator tunggal dan gabungan

_Dibuat otomatis oleh `scripts/scalp_lab.py` pada 2026-12-30 17:03 UTC. Registry v1, hash `a7f2abb9554ec89f`. Jangan diedit manual._

## 1. Apa ini dan cara membacanya

Bot menghasilkan ~7 trade per hari: terlalu sedikit untuk membedakan puluhan indikator. Laboratorium ini menjalankan **trade bayangan** (tanpa order) untuk 30 aturan masuk x 3 model keluar = 90 varian, pada setiap bar M1 semua 13 simbol bot, dengan gerbang, biaya spread, dan konvensi keluar yang sama dengan bot. Satuan hasil: **R** (1R = jarak SL awal), setelah spread; slippage dan swap tidak dimodelkan, jadi hasil nyata bisa lebih buruk.

* **Riwayat** = data sebelum 2026-12-23 (jendela 2026-09-12 s/d 2026-12-22; penemuan sampai 2026-11-11, validasi sesudahnya). Hanya untuk menyaring: aturan dirancang setelah melihat riset sebelumnya pada data yang sama, jadi riwayat **bukan bukti**.
* **Forward** = data sejak 2026-12-23 (tidak pernah dilihat saat aturan dirancang). Hanya ini yang dihitung sebagai bukti.
* Vonis (ditetapkan di muka): **terbukti** = >= 20 hari, >= 300 trade, rata-rata R > 0, statistik harian varian >= nilai kritis 95% Reality Check seluruh keluarga 90 varian, dan R paruh-validasi riwayat > 0. **kandidat** = >= 10 hari, R > 0, t >= 2 (tanpa koreksi; hanya penanda, bukan bukti). **gugur** = >= 300 trade dan rata-rata + 2 SE < 0.

## 2. Riwayat (penyaringan)

* Varian dengan R bersih > 0 di riwayat: **0 dari 90**. White Reality Check keluarga (varian >= 100 trade: 90): t maksimum -1.25, **p = 1.000** (B = 2000; p kecil = ada yang lebih baik dari kebetulan).
* Kontrol entri acak (menunjukkan biaya murni per model keluar): R00_acak · X1 -0.034 R (bruto tanpa spread +0.003; n=455); R00_acak · X2 -0.135 R (bruto tanpa spread +0.008; n=969); R00_acak · X3 -0.170 R (bruto tanpa spread +0.071; n=2275).
* Uji seleksi: varian terbaik di paruh **penemuan** = `T10_supertrend5/X1_bot` (R -0.040, t -1.02); di paruh **validasi**: R -0.035 (SE 0.048, n=105). Bila validasi tidak positif, keunggulan penemuan hanyalah kebetulan pemilihan-terbaik.
* **Aturan bot sekarang (B00)** per model keluar: B00_bot_pullback · X1 -0.036 R konservatif / -0.022 R optimistis (WR 73%, ambigu 4.8%, n=2340); B00_bot_pullback · X2 -0.150 R konservatif / -0.148 R optimistis (WR 42%, ambigu 0.1%, n=3601); B00_bot_pullback · X3 -0.226 R konservatif / -0.223 R optimistis (WR 27%, ambigu 0.1%, n=7307).

**12 varian dengan t tertinggi di riwayat** (SE dan t memakai kluster per hari; q = koreksi BH antar 90 varian):

| varian | kelompok | n | WR | R/trade | R optimistis | SE | t | R penemuan | R validasi | biaya R | R bruto | q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `T10_supertrend5/X1_bot` | tunggal | 264 | 75% | -0.038 | -0.029 | 0.030 | -1.26 | -0.040 | -0.035 | 0.045 | +0.007 | 0.21 |
| `G11_fade_ekstrem/X1_bot` | gabungan | 364 | 76% | -0.036 | -0.017 | 0.024 | -1.50 | -0.065 | +0.003 | 0.041 | +0.005 | 0.13 |
| `G07_bot_ketat/X1_bot` | gabungan | 816 | 73% | -0.030 | -0.015 | 0.018 | -1.67 | -0.043 | -0.006 | 0.037 | +0.007 | 0.10 |
| `F07_pinbar_pb/X1_bot` | tunggal+tren | 789 | 75% | -0.028 | -0.021 | 0.017 | -1.67 | -0.053 | +0.010 | 0.032 | +0.003 | 0.10 |
| `F01_ema_cross_t5/X1_bot` | tunggal+tren | 498 | 74% | -0.044 | -0.032 | 0.022 | -2.02 | -0.054 | -0.030 | 0.037 | -0.007 | 0.05 |
| `G08_bot_overlap/X1_bot` | gabungan | 894 | 74% | -0.035 | -0.018 | 0.015 | -2.36 | -0.050 | -0.014 | 0.034 | -0.001 | 0.02 |
| `F02_rsi7_pullback/X1_bot` | tunggal+tren | 1211 | 73% | -0.032 | -0.021 | 0.013 | -2.43 | -0.047 | -0.010 | 0.036 | +0.003 | 0.02 |
| `T11_sar5/X1_bot` | tunggal | 843 | 75% | -0.040 | -0.028 | 0.016 | -2.48 | -0.023 | -0.066 | 0.041 | +0.001 | 0.01 |
| `T05_bb_fade/X1_bot` | tunggal | 2138 | 76% | -0.025 | -0.012 | 0.010 | -2.51 | -0.019 | -0.034 | 0.039 | +0.014 | 0.01 |
| `G02_bot_rsi_turn/X1_bot` | gabungan | 1130 | 72% | -0.033 | -0.017 | 0.013 | -2.56 | -0.066 | +0.016 | 0.033 | +0.000 | 0.01 |
| `G05_bot_h1/X1_bot` | gabungan | 1514 | 74% | -0.034 | -0.019 | 0.013 | -2.61 | -0.045 | -0.018 | 0.037 | +0.003 | 0.01 |
| `F06_engulf_pb/X1_bot` | tunggal+tren | 1144 | 73% | -0.045 | -0.033 | 0.017 | -2.70 | -0.068 | -0.009 | 0.033 | -0.011 | 0.01 |

Keterangan: **R/trade** memakai urutan konservatif (SL dihitung lebih dulu bila SL dan TP sama-sama tersentuh dalam satu bar M1); **R optimistis** = trade yang sama bila urutan ambigu itu jatuh ke TP. Kebenaran ada di antara keduanya dan hanya data tick yang bisa menyempitkan rentang (autopsi trade nyata menunjukkan hasil nyata cenderung di sisi lebih baik). **R bruto** = R trade yang sama bila spread nol: ukuran keunggulan aturan masuk itu sendiri; biaya R = R bruto - R/trade (termasuk pengaruh spread pada peluang kena TP/SL).

**Ringkasan per kelompok** (rata-rata R bersih antar varian; negatif = biaya lebih besar dari keunggulan):

| kelompok | varian | rata-rata R | terbaik | terburuk |
|---|---|---|---|---|
| dasar | 3 | -0.137 | -0.036 | -0.226 |
| gabungan | 33 | -0.139 | -0.030 | -0.293 |
| tunggal | 33 | -0.129 | -0.025 | -0.251 |
| tunggal+tren | 21 | -0.134 | -0.028 | -0.245 |

## 3. Forward (bukti)

Hari forward selesai: **2**. Reality Check forward (varian >= 50 trade): p = **-** (0 varian).

| varian | n | R/trade | SE | t | vonis |
|---|---|---|---|---|---|
| `F07_pinbar_pb/X1_bot` | 14 | +0.009 | 0.000 | +8830421926455856.00 | belum terbukti |
| `G01_bot_adx25/X1_bot` | 15 | +0.065 | 0.000 | +8724943389064813.00 | belum terbukti |
| `F01_ema_cross_t5/X2_seimbang` | 10 | +0.329 | 0.000 | +7413837994762312.00 | belum terbukti |
| `F03_stoch_t5/X1_bot` | 11 | +0.148 | 0.000 | +7318759585840316.00 | belum terbukti |
| `G09_donchian_adx_bb/X2_seimbang` | 11 | +0.009 | 0.000 | +7318145205147808.00 | belum terbukti |
| `T05_bb_fade/X2_seimbang` | 33 | +0.128 | 0.011 | +11.67 | belum terbukti |
| `T09_pinbar/X2_seimbang` | 40 | +0.002 | 0.000 | +7.07 | belum terbukti |
| `T10_supertrend5/X2_seimbang` | 4 | +0.500 | 0.530 | +0.94 | belum terbukti |
| `G11_fade_ekstrem/X3_tp_besar` | 18 | +0.167 | 0.432 | +0.39 | belum terbukti |
| `G10_cross_rsi_adx/X2_seimbang` | 15 | +0.071 | 0.202 | +0.35 | belum terbukti |
| `T01_ema_cross/X2_seimbang` | 27 | +0.013 | 0.106 | +0.12 | belum terbukti |
| `T08_engulfing/X2_seimbang` | 46 | +0.003 | 0.061 | +0.05 | belum terbukti |
| `F06_engulf_pb/X2_seimbang` | 19 | -0.008 | 0.074 | -0.11 | belum terbukti |
| `T07_donchian20/X2_seimbang` | 45 | -0.028 | 0.102 | -0.27 | belum terbukti |
| `T10_supertrend5/X3_tp_besar` | 21 | -0.120 | 0.296 | -0.41 | belum terbukti |

Vonis saat ini: belum terbukti: 88, belum ada data forward: 2.

## 4. Batasan yang harus diingat

* Slippage, latensi, dan swap tidak dimodelkan; spread memakai kolom historis MT5 (jadwal per jam, bukan tick). Kecocokan simulator dengan fill bot diukur terpisah oleh `scripts/trade_autopsy.py`.
* 90 varian diuji bersamaan: pemenang di riwayat hampir selalu hasil pemilihan-terbaik. Itu sebabnya hanya forward + Reality Check yang dihitung.
* Tidak ada hasil di sini yang otomatis dipakai bot. Aturan baru hanya boleh masuk ke bot setelah vonis `terbukti` DAN persetujuan pengguna (`approved_for_bot` di `data/lab/knowledge.json`).
* "Tidak ada bukti" bukan "mustahil": daya uji terbatas, dan hanya parameter baku yang diuji.
