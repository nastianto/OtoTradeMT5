# Belajar dari setiap transaksi (autopsi trade quick_scalp)

_Dibuat otomatis oleh `scripts/trade_autopsy.py` pada 2026-12-23 00:14 UTC dari 36 trade quick_scalp yang sudah tertutup (bar M1 MT5, baca-saja). Jangan diedit manual._

**Batas yang jujur:** sampel kecil dan didominasi emas. Bagian perbandingan di bawah bersifat deskriptif; tidak ada aturan masuk yang diturunkan dari sini. Bukti statistik datang dari laboratorium (`docs/lab_scalping.md`).

## 1. Gambaran hasil nyata

* 36 trade, menang 25 (69%), laba bersih setelah komisi **-4.38** (rata-rata menang +1.18, rata-rata kalah -3.08).
* Dengan rasio menang/kalah sebesar ini, win rate impas = **72%**; win rate nyata 69% (selisih -3 poin; SE sekitar 8 poin).

**Pola keluar** (MFE = gerak terjauh searah trade, % dari jarak target; MAE = gerak terjauh melawan, % dari jarak SL):

| jenis | n | laba total | laba rata-rata | MFE rata-rata | MAE rata-rata | menit |
|---|---|---|---|---|---|---|
| TP | 18 | +28.48 | +1.58 | 153% | 30% | 3.2 |
| Kunci profit | 7 | +1.03 | +0.15 | 83% | 25% | 3.4 |
| Time stop | 5 | -7.55 | -1.51 | 25% | 77% | 10.0 |
| SL langsung | 4 | -22.33 | -5.58 | 12% | 129% | 4.9 |
| Kunci (impas) | 1 | -0.03 | -0.03 | 70% | 28% | 2.5 |
| SL setelah naik | 1 | -3.98 | -3.98 | 53% | 106% | 4.8 |

Per simbol: EURJPY 2 trade, 2 menang, +2.15; GBPUSD 1 trade, 0 menang, -1.02; USDJPY 1 trade, 1 menang, +0.09; XAUUSD 32 trade, 22 menang, -5.60.

## 2. Seberapa dipercaya simulator laboratorium?

* Jenis keluar sama (tp/kunci/sl/time) pada **67%** dari 36 trade.
* Selisih R (nyata - simulasi) rata-rata **+0.052R** (SD 0.155); korelasi R nyata vs simulasi 0.94. Selisih negatif berarti eksekusi nyata lebih buruk dari model (slippage, penundaan, kunci profit).
* R nyata berada di dalam rentang [konservatif - 0.1R, optimistis + 0.1R] pada **58%** trade; selisih terhadap batas optimistis +0.045R. Rentang itu muncul karena urutan SL/TP dalam satu bar M1 tidak diketahui.
* Harga masuk nyata vs open bar berikutnya + spread: rata-rata **+0.78 spread** (+0.035 ATR; masuk beberapa detik setelah menit baru, jadi sebagian adalah gerak harga biasa).
* Tidak cocok: #339 nyata tp/simulasi lock; #340 nyata lock/simulasi time; #341 nyata tp/simulasi lock; #351 nyata tp/simulasi lock; #354 nyata tp/simulasi lock; #355 nyata tp/simulasi lock; #356 nyata tp/simulasi time; #360 nyata lock/simulasi time ....

## 3. Kondisi saat sinyal: pemenang vs pecundang (deskriptif)

| fitur | median menang | median kalah | p (Mann-Whitney) |
|---|---|---|---|
| ADX14 M5 | 21.80 | 14.93 | 0.152 |
| rasio ATR M5 | 1.00 | 0.95 | 0.651 |
| RSI7 M1 (searah) | 58.10 | 60.20 | 0.501 |
| jarak ke EMA20 M1 (ATR) | 0.31 | 0.28 | 0.840 |
| pemisahan EMA20-EMA50 M5 (ATR) | 0.98 | 0.89 | 0.860 |
| kemiringan EMA20 M5 (ATR) | 0.38 | 0.14 | 0.052 |
| spread / ATR | 0.05 | 0.05 | 0.306 |
| jam UTC | 13.00 | 11.00 | 0.860 |

Ambang setelah koreksi 8 fitur (Bonferroni) = **0.0063**; p terkecil = 0.052 -> **tidak ada fitur yang membedakan menang/kalah secara andal**. Searah tren H1: 86% trade; searah Supertrend M5: 100%.

## 4. Pelajaran per transaksi

| id | masuk (UTC) | simbol | arah | laba | R | jenis | MFE | MAE | pelajaran |
|---|---|---|---|---|---|---|---|---|---|
| 338 | 12-16 15:34 | XAUUSD | SELL | +2.30 | +0.26 | TP | 187% | 14% | Target tercapai dalam 1 menit; tekanan lawan maks 14% dari SL. |
| 339 | 12-16 15:36 | XAUUSD | SELL | +2.42 | +0.28 | TP | 113% | 27% | Target tercapai dalam 2 menit; tekanan lawan maks 27% dari SL. |
| 340 | 12-16 15:39 | XAUUSD | SELL | +0.24 | +0.03 | Kunci profit | 71% | 23% | Sempat 71% menuju target, kunci profit menutup di +0.03R lalu pasar berbalik; hasil lebih kecil dari target penuh. |
| 341 | 12-16 15:48 | XAUUSD | SELL | +2.91 | +0.36 | TP | 213% | 18% | Target tercapai dalam 7 menit; tekanan lawan maks 18% dari SL. |
| 342 | 12-16 16:10 | XAUUSD | SELL | +1.97 | +0.27 | TP | 127% | 94% | Target tercapai dalam 9 menit; tekanan lawan maks 94% dari SL. |
| 343 | 12-16 16:19 | XAUUSD | SELL | +2.40 | +0.36 | TP | 232% | 37% | Target tercapai dalam 3 menit; tekanan lawan maks 37% dari SL. |
| 344 | 12-16 16:33 | XAUUSD | SELL | +2.12 | +0.32 | TP | 117% | 3% | Target tercapai dalam 2 menit; tekanan lawan maks 3% dari SL. |
| 345 | 12-16 16:34 | XAUUSD | SELL | +1.36 | +0.20 | TP | 82% | 18% | Target tercapai dalam 1 menit; tekanan lawan maks 18% dari SL. |
| 346 | 12-16 17:28 | XAUUSD | SELL | +0.15 | +0.03 | Kunci profit | 98% | 15% | Sempat 98% menuju target, kunci profit menutup di +0.03R lalu pasar berbalik; hasil lebih kecil dari target penuh. |
| 347 | 12-16 18:16 | XAUUSD | SELL | -0.03 | -0.00 | Kunci (impas) | 70% | 28% | Sempat 70% menuju target, kunci profit menutup di -0.00R lalu pasar berbalik; hasil lebih kecil dari target penuh. |
| 348 | 12-16 18:35 | XAUUSD | SELL | -4.12 | -1.01 | SL langsung | 0% | 122% | Harga langsung melawan (maks 0% target ke arah kita, 122% SL terpakai); pullback tidak menjadi kelanjutan tren. |
| 349 | 12-17 07:07 | XAUUSD | BUY | -1.55 | -0.33 | Time stop | 4% | 95% | Tidak ada kemajuan memadai dalam 10 menit (maks 4% target): pasar datar, keluar di harga pasar. |
| 350 | 12-17 11:24 | XAUUSD | SELL | +0.12 | +0.03 | Kunci profit | 78% | 5% | Sempat 78% menuju target, kunci profit menutup di +0.03R lalu pasar berbalik; hasil lebih kecil dari target penuh. |
| 351 | 12-17 11:25 | XAUUSD | SELL | +1.27 | +0.29 | TP | 138% | 30% | Target tercapai dalam 5 menit; tekanan lawan maks 30% dari SL. |
| 352 | 12-17 11:31 | XAUUSD | SELL | -3.98 | -0.96 | SL setelah naik | 53% | 106% | Sempat 53% menuju target tapi belum menyentuh level kunci (60%), lalu berbalik ke SL. |
| 353 | 12-17 12:32 | GBPUSD | SELL | -1.02 | -0.24 | Time stop | 17% | 70% | Tidak ada kemajuan memadai dalam 10 menit (maks 17% target): pasar datar, keluar di harga pasar. |
| 354 | 12-17 12:33 | XAUUSD | BUY | +1.22 | +0.27 | TP | 150% | 34% | Target tercapai dalam 7 menit; tekanan lawan maks 34% dari SL. |
| 355 | 12-17 13:21 | XAUUSD | BUY | +1.15 | +0.17 | TP | 102% | 53% | Target tercapai dalam 5 menit; tekanan lawan maks 53% dari SL. |
| 356 | 12-17 13:22 | EURJPY | SELL | +0.88 | +0.20 | TP | 70% | 22% | Target tercapai dalam 1 menit; tekanan lawan maks 22% dari SL. |
| 357 | 12-17 13:26 | XAUUSD | BUY | +1.93 | +0.28 | TP | 99% | 16% | Target tercapai dalam 2 menit; tekanan lawan maks 16% dari SL. |
| 358 | 12-17 13:28 | XAUUSD | BUY | -7.01 | -1.00 | SL langsung | 28% | 146% | Harga langsung melawan (maks 28% target ke arah kita, 146% SL terpakai); pullback tidak menjadi kelanjutan tren. |
| 359 | 12-17 13:28 | EURJPY | SELL | +1.27 | +0.29 | TP | 119% | 18% | Target tercapai dalam 5 menit; tekanan lawan maks 18% dari SL. |
| 360 | 12-17 15:33 | XAUUSD | SELL | +0.22 | +0.03 | Kunci profit | 72% | 50% | Sempat 72% menuju target, kunci profit menutup di +0.03R lalu pasar berbalik; hasil lebih kecil dari target penuh. |
| 361 | 12-17 15:44 | XAUUSD | SELL | -7.66 | -0.98 | SL langsung | 6% | 128% | Harga langsung melawan (maks 6% target ke arah kita, 128% SL terpakai); pullback tidak menjadi kelanjutan tren. |
| 362 | 12-18 04:18 | USDJPY | SELL | +0.09 | +0.03 | Kunci profit | 104% | 10% | Sempat 104% menuju target, kunci profit menutup di +0.03R lalu pasar berbalik; hasil lebih kecil dari target penuh. |
| 363 | 12-21 07:00 | XAUUSD | SELL | +1.60 | +0.44 | TP | 423% | 65% | Target tercapai dalam 4 menit; tekanan lawan maks 65% dari SL. |
| 364 | 12-21 07:04 | XAUUSD | SELL | +0.93 | +0.26 | TP | 174% | 44% | Target tercapai dalam 0 menit; tekanan lawan maks 44% dari SL. |
| 365 | 12-21 07:40 | XAUUSD | SELL | +1.10 | +0.31 | TP | 108% | 7% | Target tercapai dalam 1 menit; tekanan lawan maks 7% dari SL. |
| 366 | 12-21 07:41 | XAUUSD | SELL | -1.52 | -0.42 | Time stop | 71% | 64% | Tidak ada kemajuan memadai dalam 10 menit (maks 71% target): pasar datar, keluar di harga pasar. |
| 367 | 12-21 08:18 | XAUUSD | SELL | +0.59 | +0.16 | TP | 159% | 21% | Target tercapai dalam 1 menit; tekanan lawan maks 21% dari SL. |
| 368 | 12-21 08:19 | XAUUSD | SELL | +0.10 | +0.03 | Kunci profit | 74% | 47% | Sempat 74% menuju target, kunci profit menutup di +0.03R lalu pasar berbalik; hasil lebih kecil dari target penuh. |
| 369 | 12-21 08:32 | XAUUSD | SELL | +0.11 | +0.03 | Kunci profit | 80% | 29% | Sempat 80% menuju target, kunci profit menutup di +0.03R lalu pasar berbalik; hasil lebih kecil dari target penuh. |
| 370 | 12-21 08:41 | XAUUSD | SELL | +1.06 | +0.26 | TP | 134% | 14% | Target tercapai dalam 2 menit; tekanan lawan maks 14% dari SL. |
| 371 | 12-21 09:05 | XAUUSD | SELL | -0.89 | -0.20 | Time stop | 33% | 58% | Tidak ada kemajuan memadai dalam 10 menit (maks 33% target): pasar datar, keluar di harga pasar. |
| 372 | 12-22 11:05 | XAUUSD | SELL | -2.57 | -0.69 | Time stop | 0% | 97% | Tidak ada kemajuan memadai dalam 10 menit (maks 0% target): pasar datar, keluar di harga pasar. |
| 373 | 12-22 11:48 | XAUUSD | SELL | -3.54 | -1.00 | SL langsung | 13% | 122% | Harga langsung melawan (maks 13% target ke arah kita, 122% SL terpakai); pullback tidak menjadi kelanjutan tren. |

## 5. Pengetahuan yang diambil (dan yang tidak)

1. **Struktur hasil**: 50% trade berakhir TP penuh; sisanya kunci profit kecil, time stop, atau SL penuh. Kerugian SL penuh 26.31 total vs time stop 7.55: kerugian berasal terutama dari sedikit SL penuh yang besar (lot minimum emas membuat satu SL = $3.5-$7.7), bukan dari kemenangan yang kurang banyak.
2. **Simulator**: selisih R nyata-simulasi +0.052R; angka lab untuk aturan bot (X1) boleh dipakai sebagai perkiraan bila selisih ini kecil dibanding biaya spread (~0.04R), dan hasil nyata dianggap lebih buruk sebesar selisih itu.
3. **Kondisi sinyal**: tidak ada fitur yang andal membedakan menang/kalah pada sampel sekecil ini (lihat bagian 3); karena itu tidak ada filter baru yang diusulkan dari autopsi. Filter hanya boleh datang dari uji laboratorium dengan data forward.
4. **Kebiasaan yang dibawa ke transaksi berikutnya** (tanpa mengubah bot): setiap trade tertutup masuk ke autopsi ini; laboratorium menilai ulang 90 varian setiap hari; perubahan aturan bot hanya setelah vonis `terbukti` dan persetujuan pengguna.
