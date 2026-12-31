# Skill scalping OtoTrade (pengetahuan yang sudah teruji)

_Dihasilkan otomatis oleh `scripts/scalp_lab.py` pada 2026-12-31 01:54 UTC dari `docs/lab_scalping.md` dan `docs/belajar_dari_transaksi.md`. Jangan diedit manual._

## 1. Status bukti

**Belum ada aturan masuk yang terbukti untung setelah biaya.** Hari forward selesai: 2 (vonis butuh >= 20 hari dan >= 300 trade per varian). Sebaran vonis: belum terbukti: 88, belum ada data forward: 2.

Dipakai bot dari hasil lab saat ini: tidak ada.

## 2. Fakta riwayat yang sudah teruji (jendela 2026-09-12 s/d 2026-12-22, 13 simbol)

* **0 dari 90** varian punya R bersih > 0 (urutan SL/TP konservatif); 0 dari 90 pada batas optimistis.
* Keunggulan aturan masuk itu sendiri (R bruto tanpa spread) berkisar -0.056 s/d +0.056R, median -0.001R; biaya spread (median) pada model keluar bot (X1) 0.037R per trade. Selama R bruto < biaya, trade merugi.
* Kontrol entri acak: bruto R00_acak · X1 +0.003R; R00_acak · X2 +0.008R; R00_acak · X3 +0.071R (entri acak tidak punya keunggulan: bruto seharusnya mendekati nol; simpangan kecil adalah kebetulan sampel, hasil bersih = -biaya).
* Aturan bot sekarang (B00): B00_bot_pullback · X1 -0.036R konservatif / -0.022R optimistis (n=2340); B00_bot_pullback · X2 -0.150R konservatif / -0.148R optimistis (n=3601); B00_bot_pullback · X3 -0.226R konservatif / -0.223R optimistis (n=7307).
* White Reality Check riwayat: p = 1.000 (p kecil = ada keunggulan di atas kebetulan; di sini tidak ada).

**Filter tambahan dibanding aturan dasar bot** (model keluar X1; R bruto dasar +0.001R). Selisih kecil dan t negatif berarti filter itu tidak menambah keunggulan:

| aturan | deskripsi | n | R bersih | R bruto | selisih bruto vs dasar | t |
|---|---|---|---|---|---|---|
| G07_bot_ketat | dasar bot + ADX>=25 + tren H1 + Supertrend M5 (konfluensi ketat) | 816 | -0.030 | +0.007 | +0.006 | -1.67 |
| G11_fade_ekstrem | RSI7 + Stochastic + Bollinger ekstrem bersamaan saat ADX<20 (lawan arah) | 364 | -0.036 | +0.005 | +0.004 | -1.50 |
| F07_pinbar_pb | pin bar di pullback EMA20 searah tren M5 | 789 | -0.028 | +0.003 | +0.002 | -1.67 |
| F02_rsi7_pullback | RSI7 M1 berbalik lewat 40/60 searah tren M5 | 1211 | -0.032 | +0.003 | +0.002 | -2.43 |
| G05_bot_h1 | dasar bot + tren H1 searah (EMA50 H1) | 1514 | -0.034 | +0.003 | +0.002 | -2.61 |
| G06_bot_supertrend | dasar bot + Supertrend M5 searah | 2151 | -0.032 | +0.003 | +0.002 | -3.32 |
| G03_bot_stoch | dasar bot + Stochastic searah (K>D / K<D) | 2032 | -0.032 | +0.003 | +0.002 | -3.06 |
| G02_bot_rsi_turn | dasar bot + RSI7 berbalik lewat 40/60 dalam 3 bar | 1130 | -0.033 | +0.000 | -0.001 | -2.56 |
| G08_bot_overlap | dasar bot hanya jam overlap London-New York 12-16 UTC | 894 | -0.035 | -0.001 | -0.002 | -2.36 |
| G04_bot_macd | dasar bot + histogram MACD searah | 1203 | -0.041 | -0.002 | -0.003 | -3.68 |
| G01_bot_adx25 | dasar bot + ADX14 M5 >= 25 | 1208 | -0.041 | -0.004 | -0.005 | -3.00 |
| F03_stoch_t5 | Stochastic M1 silang dari <30 / >70 searah tren M5 | 1092 | -0.048 | -0.007 | -0.008 | -3.33 |
| F01_ema_cross_t5 | EMA9/21 M1 silang searah tren M5 | 498 | -0.044 | -0.007 | -0.008 | -2.02 |
| F06_engulf_pb | engulfing di pullback EMA20 searah tren M5 | 1144 | -0.045 | -0.011 | -0.012 | -2.70 |
| G10_cross_rsi_adx | EMA9/21 silang + RSI7 searah + ADX>=20 | 983 | -0.057 | -0.011 | -0.012 | -4.05 |
| F05_donchian_t5 | tembus 20 bar M1 searah tren M5 | 1967 | -0.048 | -0.015 | -0.016 | -5.47 |
| G09_donchian_adx_bb | tembus 20 bar + ADX>=25 + Bollinger melebar + tren M5 | 805 | -0.056 | -0.020 | -0.021 | -3.44 |
| F04_macd_t5 | histogram MACD M1 memotong nol searah tren M5 | 950 | -0.059 | -0.028 | -0.029 | -4.38 |

## 3. Pelajaran dari transaksi nyata (autopsi)

* 36 trade quick_scalp tertutup: menang 69% vs win rate impas 72%; laba bersih -4.38. Jenis keluar: TP 18, Kunci profit 7, Time stop 5, SL langsung 4, Kunci (impas) 1, SL setelah naik 1.
* Simulator vs nyata: selisih R +0.052R (nyata - simulasi); R nyata dalam rentang konservatif-optimistis (toleransi 0.1R) pada 58% trade. Angka lab dipakai sebagai perkiraan, bukan jaminan.
* Fitur kondisi sinyal yang membedakan menang/kalah: p terkecil 0.052 (ambang koreksi 0.0063): tidak ada yang andal; jangan menurunkan filter dari sampel sekecil ini.

## 4. Aturan operasional yang berlaku sekarang (dibaca dari config)

* Profil: `quick_scalp`; risiko per trade 0.001 dari ekuitas (lot minimum broker berlaku).
* Masuk: tren M5 (EMA20>EMA50, harga>EMA20, EMA20 naik) + pullback EMA20 M1 + candle konfirmasi; jam 7-20 UTC.
* Keluar: TP 0.35 x ATR, SL 1.2 x ATR, kunci profit di 0.6 dari TP, time stop 10/15 menit.
* Target minimal 5.0 x spread; rollover 20.75-23.25 UTC tanpa entri.
* Pagar harian: maks 2 loss, 10 trade, rugi harian 0.03, kunci laba 0.002 dari saldo awal hari.

## 5. Daftar periksa sebelum membuka posisi (hanya yang punya bukti)

1. Gerbang biaya dulu: spread <= batas simbol dan TP >= 5 x spread (biaya per trade = spread / jarak SL; pada X1 sekitar 0.04R). Tanpa keunggulan bruto, biaya ini adalah hasil rata-rata.
2. Rasio ATR M5 antara 0.8 dan 1.6; jam sesi 07-20 UTC; satu posisi per simbol; jeda 15 menit setelah loss.
3. Jangan menambah filter (ADX, RSI, Stochastic, MACD, tren H1, Supertrend, jam overlap) ke aturan bot: tidak ada yang terbukti menambah keunggulan (bagian 2).
4. Win rate tinggi bukan bukti: dengan target kecil dan SL besar, win rate impas sekitar 72%; yang dinilai adalah R per trade setelah biaya.
5. Setiap trade tertutup masuk ke autopsi; pelajaran hanya jadi aturan setelah lolos uji laboratorium dan disetujui pengguna.
6. Pola dari sumber luar (video, buku, kursus) bukan syarat atau pemicu masuk selama vonisnya bukan "terbukti" (bagian 6). Sinyalnya boleh dilihat sebagai informasi, tetapi tidak menaikkan keyakinan atau ukuran posisi.

## 6. Pola dari sumber luar (video, buku, kursus)

Setiap pola luar diuji dengan standar yang sama: aturan dirumuskan persis dari sumbernya dan dibekukan sebelum hasil dilihat, biaya spread nyata, kontrol entri acak, riwayat M5 (sekitar 17 bulan) dan M1 (sekitar 3 bulan, jalur tepat), lalu forward harian. Rincian: `docs/pola_luar.md`. Pola luar hanya layak dipertimbangkan untuk open posisi bila vonisnya "terbukti" dan pengguna menyetujui.

| pola | vonis | riwayat M5: R bersih | riwayat M1 (tepat): R bersih | beda bruto vs entri acak (M5) | forward | dipakai bot |
|---|---|---|---|---|---|---|
| P01_h4_ny_false_break | tidak terbukti (rugi di riwayat) | -0.140R (t -7.94; n=7509) | -0.106R (t -2.43; n=1449) | -0.009R (t -0.46) | +0.281R (t -; n=20, 1 hari) | tidak |

* **P01_h4_ny_false_break - False breakout candle 4 jam pertama hari New York.** Sumber: https://www.youtube.com/watch?v=O_knUFtF3fQ (didaftarkan 2026-12-23). Area = high/low candle 4 jam pertama hari New York (00:00-04:00 NY). Candle M5 close di luar area, lalu candle M5 close kembali di dalam: masuk berlawanan dengan tembusan (tembus atas = SELL, tembus bawah = BUY); SL di ekstrem tembusan, TP 2 x jarak SL.
* Vonis: Tidak terbukti: riwayat jelas rugi setelah biaya (R bersih konservatif -0.140R, t -7.94). Forward tetap dicatat sebagai konfirmasi.
* Sampel M5: 7509 trade, menang 33% (impas kasar 33% untuk TP 2R, ditambah biaya spread 0.099R per trade); R bruto -0.038R tidak berbeda dari entri acak (selisih -0.009R, t -0.46; M1 -0.004R, t -0.09): sinyalnya tidak membawa informasi arah, hasil bersih = biaya.
* Simbol tanpa trade karena gerbang spread bot menolak semua sinyalnya: US500, US30, DE40.
* Untuk melihat area dan status pola hari ini (baca-saja, bukan sinyal yang disetujui bot): `.venv\Scripts\python.exe scripts\pola_luar.py --status`.

## 7. Riset besar indikator, metode, dan model (2026-12-30)

**Tidak ada yang terbukti untung setelah biaya.** 1 konfigurasi lolos saringan, validasi, dan holdout tetapi gagal uji kebetulan: hanya layak diuji maju tanpa uang.

| TF | hari | konfigurasi layak | median net (R) | net > 0 | t terbaik asli | t terbaik data acak | finalis | lolos holdout |
|---|---|---|---|---|---|---|---|---|
| M1 | 75 | 6556 | -0.065 | 5.8% | +2.55 | +2.73 | 4 | 0 |
| M5 | 362 | 6972 | -0.072 | 7.7% | +2.49 | +3.00 | 12 | 0 |
| M15 | 362 | 7050 | -0.081 | 5.4% | +2.23 | +2.59 | 2 | 0 |
| H1 | 824 | 6222 | -0.083 | 8.4% | +2.08 | +2.88 | 1 | 0 |

* Kandidat (bukan pemicu masuk): M15 GBPUSD `ASIA_TEMBUS / balik / bot / E5` - holdout n=26, win 54%, net +0.501R, t +1.67.
* Aturan bot sekarang pada simulasi ini (holdout, 13 simbol): M1 -0.033R (menang 66%); M5 -0.070R (menang 67%); M15 -0.068R (menang 67%); H1 -0.083R (menang 67%).
* Model keluar lebih menentukan daripada indikator (median semua konfigurasi, rata-rata 4 TF): E6 -0.018R, E5 -0.024R, E4 -0.057R, E1 -0.077R, E3 -0.129R, E2 -0.136R. E1 = TP 0.35/SL 1.2 ATR (bot), E2 0.6/0.6, E3 1.0/0.5, E4 2.0/1.0, E5 SL 1.5 + trailing 2.0, E6 SL 3.0 keluar setelah 12 bar. Stop lebar paling sedikit rugi karena spread kecil dibanding jarak stop, tetapi tetap rugi.
* Model belajar mesin walk-forward: 0 dari 24 varian lulus. Pola jam/musiman dan ORB: 0 dari 23 aturan lulus.
* Uji maju tanpa order sejak 2026-12-24 (`docs/uji_maju.md`, bukan pemicu masuk): A GBPUSD M15, lawan tembusan range Asia: belum ada trade tertutup, BERJALAN; B Emas H1, ikut tembusan 10 candle: belum ada trade tertutup, BERJALAN.
* Peringkat indikator dari data lama bukan petunjuk untung: bandingkan kolom t terbaik asli dengan data acak. Rincian: `docs/riset_besar.md` dan `docs/riset_besar_tabel.md`.

## 8. Menambah pola baru

Pola dari lab sendiri: tambahkan aturan di `build_rules()` dan `RULE_INFO`, naikkan `REGISTRY_VERSION`, isi `RULE_SINCE[id]` dengan tanggal hari itu (bukti forward aturan baru dihitung sejak tanggal itu; riwayat hanya penyaring), lalu jalankan `--rebase` bila ledger lama harus dipisah.

Pola dari sumber luar (video, buku): pakai `scripts/pola_luar.py` sebagai kerangka. Rumuskan aturan persis dari sumbernya dan bekukan sebelum melihat hasil, uji riwayat M5 dan M1 dengan kontrol acak, catat forward harian; ringkasannya masuk ke bagian 6 secara otomatis.
