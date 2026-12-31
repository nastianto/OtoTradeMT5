# Riset besar: indikator, metode scalping, dan cara menentukan buy/sell (30 Desember 2026)

## 1. Jawaban singkat

* **Tidak ada indikator, metode, kombinasi, model belajar mesin, atau pola jam yang terbukti untung setelah spread** pada data
  akun ini. Dari 28.032 konfigurasi (13 simbol digabung, M1/M5/M15/H1), **nol** yang lolos saringan, validasi, dan holdout
  sekaligus.
* **Hasil terbaik pada data asli tidak lebih baik daripada hasil terbaik pada data acak** (arah tiap candle dibalik acak). Artinya
  "pemenang" yang terlihat di riwayat adalah kebetulan.
* **Entri acak setara dengan indikator.** Dalam peringkat median, entri acak berada di urutan ke-6 dari 148 sinyal. Tidak satu pun
  dari 148 sinyal punya median hasil di atas nol.
* **Aturan bot sekarang rugi di semua time frame** pada simulasi (holdout): -0.03 sampai -0.08 R per trade, walaupun menang 66-67%.
* Per simbol, hanya **M15 GBPUSD, melawan tembusan range Asia**, yang menembus semua saringan, dan itu pun karena di
  kelompoknya tidak ada pesaing. Ia gagal uji kebetulan, jadi **hanya layak diuji maju tanpa order**.
* **Usaha membuat model baru** (belajar mesin, gabungan suara, pilih pemenang terbaru, pola jam dan ORB) juga tidak
  menghasilkan apa pun yang lulus.

*R = jarak stop loss. -0.07 R berarti rata-rata rugi 7% dari risiko per trade.*

## 2. Apa yang diuji

| bagian | isi |
|---|---|
| Sinyal masuk | 150: 120 indikator, price action, SMC/ICT, dan sesi + 30 aturan skill/lab (termasuk aturan bot dan entri acak). Di H1: 134 (tanpa sinyal berbasis sesi) |
| Populer / diklaim unggul | Nadaraya-Watson (amplop dan kernel), Range Filter, HalfTrend, UT Bot, Chandelier, QQE, Lorentzian (KNN), WaveTrend, Squeeze Momentum, ICT Silver Bullet, FVG, order block, Judas swing, ORB London/New York, tembusan Asia, dan lainnya (daftar lengkap di lampiran tabel) |
| Cara menentukan arah | ikut sinyal, atau lawan sinyal |
| Filter | semua jam, searah tren time frame atas, jam 07-20 UTC, jam + volatilitas ala bot |
| Model keluar | E1 bot (TP 0.35/SL 1.2 ATR), E2 (0.6/0.6), E3 (1.0/0.5), E4 (2.0/1.0), E5 (SL 1.5 + trailing 2.0), E6 (SL 3.0, keluar setelah 12 candle) |
| Data | 13 simbol. M1: 11 Sep - 24 Des 2026. M5/M15: Agu 2025 - Des 2026. H1: Okt 2023 - Des 2026 |
| Biaya | spread akun per jam. Slippage, komisi, dan swap tidak dimodelkan (ada uji spread 1.5x dan 2x) |
| Tambahan | model belajar mesin walk-forward, pola jam/musiman dan ORB dari literatur, seleksi pemenang bulanan, suara bersama, martingale |

Mesin simulasi diuji dulu: hasilnya identik dengan simulator lab untuk entri yang sama, tidak ada sinyal yang melihat masa depan
(diperiksa pada sampel), entri acak pada jalan acak buatan menghasilkan nol, dan tren buatan terdeteksi.

## 3. Cara menilai (dibekukan sebelum hasil dilihat)

1. **Saringan**: trade cukup banyak, hasil bersih > 0, dan t >= 2 pada bagian data pertama.
2. **Validasi**: tetap untung pada bagian kedua.
3. **Holdout** (dilihat sekali): untung dengan t >= 1.65, dikoreksi untuk banyaknya yang diuji.
4. **Uji kebetulan**: White Reality Check, atau t di atas t terbaik dari tiga set data acak.

"Terbukti" harus lolos keempatnya. Lolos 1-3 saja = hanya kandidat uji maju. Aturan lengkap ada di awal `scripts/riset_besar.py`.

## 4. Hasil per time frame (13 simbol digabung)

| TF | konfigurasi | median net (R) | net > 0 | t terbaik asli | t terbaik data acak (3 set) | finalis | lolos validasi | lolos holdout |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| M1 | 7.200 | -0.065 | 5.8% | 2.55 | 2.38 / 2.73 / 2.67 | 4 | 2 | 0 |
| M5 | 7.200 | -0.072 | 7.7% | 2.49 | 2.36 / 1.80 / 3.00 | 12 | 4 | 0 |
| M15 | 7.200 | -0.081 | 5.4% | 2.23 | 2.23 / 2.59 / 2.14 | 2 | 1 | 0 |
| H1 | 6.432 | -0.083 | 8.4% | 2.08 | 2.88 / 2.36 / 1.57 | 1 | 0 | 0 |

Median, persentase, dan t dihitung atas konfigurasi yang trade-nya cukup banyak. Contoh pemenang yang runtuh: M1 "pantulan
pivot" +0.197 R di saringan menjadi -0.196 R di holdout.

## 5. Mana yang rasio untungnya paling tinggi?

### 5.1 Peringkat yang jujur: median semua varian tiap indikator, rata-rata 4 time frame

| urutan | sinyal | median net (R) | median profit factor | median win |
|---:|---|---:|---:|---:|
| 1 | CCI20 kembali dari +-200 | -0.061 | 0.85 | 39% |
| 2 | MACD memotong garis sinyal | -0.063 | 0.85 | 39% |
| 3 | Fade Keltner | -0.064 | 0.86 | 39% |
| 4 | Fisher Transform | -0.066 | 0.85 | 39% |
| 5 | Histogram MACD memotong nol searah tren TF atas (aturan lab F04) | -0.063 | 0.86 | 39% |
| **6** | **Entri acak (kontrol)** | **-0.059** | **0.85** | **39%** |
| 7 | RSI14 kembali dari 30/70 | -0.065 | 0.85 | 39% |
| - | Aturan bot sekarang (B00) | -0.069 | 0.86 | 39% |

Urutan memakai posisi relatif di tiap time frame. Selisih antar indikator sangat kecil dan tidak ada yang di atas nol.

### 5.2 Konfigurasi tunggal dengan profit factor tertinggi (dipilih setelah melihat seluruh data: jangan dipercaya)

| TF | konfigurasi (sinyal / arah / filter / keluar) | trade | win | profit factor | net (R) |
|---|---|---:|---:|---:|---:|
| M1 | EMA50x200 / ikut / tren / E5 | 177 | 45% | 1.47 | +0.199 |
| M1 | ORB New York 30 menit / ikut / tren / E4 | 183 | 42% | 1.39 | +0.223 |
| M5 | Fade ekstrem (G11) / lawan / tren / E5 | 334 | 42% | 1.45 | +0.198 |
| M5 | Tembusan range Asia / lawan / sesi / E5 | 477 | 38% | 1.30 | +0.143 |
| M15 | Tembusan Asia gagal / ikut / tren / E5 | 366 | 35% | 1.31 | +0.148 |
| M15 | Judas swing / ikut / tren / E6 | 187 | 49% | 1.23 | +0.067 |
| H1 | Bintang pagi/sore / lawan / tren / E6 | 358 | 50% | 1.28 | +0.073 |
| H1 | VWAP fade 3 ATR / lawan / tren / E6 | 436 | 50% | 1.23 | +0.056 |

Angka-angka ini adalah yang terbaik dari ribuan percobaan, jadi pasti terlalu bagus. Tidak satu pun lolos saringan, validasi,
dan holdout sekaligus. Daftar 10 teratas per time frame ada di `docs/riset_besar_tabel.md`.

### 5.3 Yang benar-benar mengubah hasil: model keluar, bukan indikator

| model keluar | median net (R), rata-rata 4 TF | median win |
|---|---:|---:|
| E6: stop 3 ATR, keluar setelah 12 candle | -0.018 | 47% |
| E5: stop 1.5 ATR + trailing | -0.024 | 34-37% |
| E4: TP 2 / SL 1 | -0.057 | 31-34% |
| E1: cara bot (TP kecil, SL lebar) | -0.077 | **66%** |
| E3: TP 1 / SL 0.5 | -0.129 | 29-31% |
| E2: TP 0.6 / SL 0.6 | -0.136 | 42-45% |

* **Stop lebar paling sedikit rugi** karena spread kecil dibanding jarak stop. Stop rapat membuat biaya per trade besar.
* **Win rate tertinggi (E1) bukan yang terbaik.** Entri acak dengan cara keluar bot bisa menang 71% padahal hasil bersihnya nol
  (dan rugi di holdout).
* **Filter searah tren** sedikit lebih baik daripada tanpa filter; **ikut atau lawan sinyal hampir sama** (ciri sinyal yang tidak
  membawa informasi arah).

## 6. Aturan bot dan aturan di skill

| time frame | holdout: trade | win | net per trade (R) |
|---|---:|---:|---:|
| M1 (cara bot) | 1.068 | 66% | -0.033 |
| M5 | 2.149 | 67% | -0.070 |
| M15 | 2.424 | 67% | -0.068 |
| H1 | 2.840 | 67% | -0.083 |

Dari 30 aturan skill/lab (termasuk semua filter tambahan ADX, RSI, Stochastic, MACD, tren H1, Supertrend, jam overlap), tidak
ada varian yang lolos.

## 7. Usaha memaksimalkan rasio

| cara | hasil |
|---|---|
| Model belajar mesin (logistik dan pohon boosting, latih ulang tiap bulan, 43 ciri) | 0 dari 24 varian lulus. Terbaik: M5 +0.052 R (t 0.65, hanya masuk di 4 dari 10 bulan uji). Korelasi prediksi 0.00-0.05, dan di M5 mengetahui biaya saja (spread/ATR) sudah memberi korelasi yang sama: model pada dasarnya hanya menebak entri yang murah, bukan arah |
| Pilih 10 pemenang 3 bulan terakhir tiap bulan (H1: 12 bulan) | M5 -0.017, M15 -0.040, H1 -0.046 R per trade. Lebih baik dari rata-rata (-0.08 sampai -0.09) tetapi tetap rugi. M1 hanya punya 1 bulan uji (+0.005, t 0.07) |
| Suara bersama (minimal 2 dari 10 finalis) | M5 holdout -0.085 (E2) dan +0.043 (E4, t 0.6, gagal di validasi); M1 holdout -0.43 R (t -4.9) |
| Pola fix FX, jam lokal mata uang, momentum intraday, "noise area", ORB 5 menit, "jam terbaik" | 0 dari 23 lulus. ORB 5 menit -0.18 R; "jam terbaik" +0.58 bps (t 1.3) terutama dari jam 18:00 New York (artefak kutipan setelah jeda harian) |
| Mesin "extreme fade" bot (nonaktif), emas M1 | sampel terlalu kecil (30 trade saringan, 7 holdout) untuk disimpulkan |

**Martingale** (menggandakan lot setelah rugi) tidak memperbaiki apa pun. Dengan aturan bot (win 66%, profit factor 0.74),
peluang saldo turun 50% dalam 2.000 trade pada risiko dasar 0.5% naik dari **43% menjadi 94%**. Tidak dipasang.

## 8. Per simbol

Diuji per simbol, total ada 321 finalis dan 129 lolos validasi. Di holdout, **7** menembus batas t >= 1.65, kira-kira sama
dengan yang diharapkan dari kebetulan (sekitar 6). Setelah koreksi ganda hanya 1 yang tersisa.

**Kandidat menurut aturan: GBPUSD, M15, melawan tembusan range Asia.**

* Range Asia = high/low pukul 00:00-07:00 waktu London.
* Antara 07:00 dan 12:00 London, close M15 **pertama** di atas range = **jual**; di bawah range = **beli** (satu kali per arah per
  hari).
* Hanya jam 07:00-20:00 UTC, bila volatilitas normal (ATR 0.8-1.6 kali rata-rata 20 candle) dan spread <= 10% ATR; masuk di
  candle berikutnya.
* Stop awal 1.5 ATR; stop mengikuti harga terbaik dengan jarak 2 ATR; paling lama 96 candle (24 jam).

| bagian | trade | win | profit factor | net (R) | t |
|---|---:|---:|---:|---:|---:|
| saringan | 106 | 42% | 1.75 | +0.337 | 2.12 |
| validasi | 20 | 35% | 1.18 | +0.088 | 0.29 |
| holdout | 26 | 54% | 2.49 | +0.501 | 1.67 |
| seluruh data, spread 1x | 152 | - | - | +0.332 | 2.59 |
| seluruh data, spread 2x | 152 | - | - | +0.277 | 2.16 |

Mengapa belum layak dipercaya:

* Ia lolos koreksi ganda hanya karena di kelompoknya (GBPUSD M15) cuma satu yang lolos validasi, jadi tidak ada pesaing.
* Gagal uji kebetulan (p = 1.0 setelah dikoreksi 13 simbol).
* Aturan yang sama pada 13 simbol digabung tidak untung (holdout -0.018 R).
* Sekitar 9 trade per bulan: butuh kira-kira 11 bulan untuk 100 trade baru.
* Posisi bisa menginap, dan swap tidak dimodelkan.

**Yang lain patut diketahui: emas (XAUUSD) H1 berpola momentum.** Lima dari tujuh yang menembus batas holdout ada di sini, semua
dengan keluar setelah 12 jam dan stop 3 ATR. Yang paling kuat: ikut tembusan 10 candle (close di atas high 10 candle = beli, di
bawah low = jual).

| bagian | beli: trade, net (R) | jual: trade, net (R) |
|---|---|---|
| saringan | 314, +0.200 | 233, -0.019 |
| validasi | 120, +0.250 | 74, -0.160 |
| holdout (emas turun 28%) | 99, +0.013 | 128, +0.236 |

Untungnya mengikuti arah tren emas: dari sisi beli saat naik, dari sisi jual saat turun. Holdout gabungan +0.139 R (t 2.4),
tetapi **gagal koreksi ganda** (ada 15 pesaing), hanya satu instrumen, dan riset sebelumnya tidak menemukan keunggulan tren pada
13 simbol. Ini **bukan kandidat**, hanya bahan pengamatan.

## 9. Dalam uang

Dengan risiko 0.1% per trade (pengaturan bot), hasil median -0.07 R berarti sekitar **-0.007% saldo per trade**, atau **-3.5% per
500 trade**. Tidak ada konfigurasi yang bisa dijanjikan memberi keuntungan.

## 10. Usulan uji di server

1. **Jangan memasang model mana pun untuk order sungguhan sekarang**, dan jangan memindahkan bot ke akun riil: tidak ada bukti
   keunggulan, dan aturan bot sekarang pun rugi di simulasi.
2. **Uji maju tanpa order** (sinyal dicatat, hasilnya dihitung dari harga sesudahnya, tidak ada posisi dibuka). Disetujui dan
   **sudah dipasang** (31 Desember 2026): `scripts/riset_maju.py`, ikut job lab harian, laporan di `docs/uji_maju.md`:
   * **A. GBPUSD M15** (kandidat di atas), sekitar 9 trade per bulan.
   * **B. Emas H1 tembusan 10 candle** (pengamatan, bukan kandidat), sekitar 20 trade per bulan.
   * Data: sesudah 23 Desember 2026, yang belum dipakai riset ini. Aturan dibekukan sekarang.
   * Lulus: minimal 100 trade, hasil bersih > 0, dan t >= 2.3 (lebih ketat karena dua aturan diuji).
   * Dihentikan: bila setelah 50 trade hasil bersih <= 0.
3. Baru bila lulus, dibicarakan pemasangan di bot (demo dulu, risiko 0.1%).

Data sesudah 23 Desember 2026 adalah satu-satunya bukti yang benar-benar bersih, karena riset-riset sebelumnya sudah melihat data
lama.

## 11. Batasan

* Biaya hanya spread (dan uji 1.5x/2x). Slippage, komisi, swap, dan requote tidak dimodelkan, jadi hasil nyata bisa lebih buruk.
* Bila SL dan TP tersentuh di candle yang sama, dianggap SL lebih dulu (konservatif).
* Holdout tidak sepenuhnya baru bagi proyek ini.
* Koreksi ganda per simbol dihitung per kelompok simbol dan time frame, sehingga kelompok tanpa pesaing lebih mudah lolos.
* Efek yang sangat kecil (kira-kira di bawah 0.05 R) tidak terdeteksi. Itu juga lebih kecil daripada biaya.
* Tidak diuji: data tick/order flow, berita, sentimen, dan data luar (indeks dolar, imbal hasil).
* Kesimpulannya "tidak ada bukti keunggulan", bukan "mustahil selamanya".

## 12. Cara mengulang

    .venv\Scripts\python.exe scripts\riset_besar.py --selftest
    .venv\Scripts\python.exe scripts\riset_besar.py --screen M5,M15,H1,M1
    .venv\Scripts\python.exe scripts\riset_besar.py --screen M5,M15,H1,M1 --noise 101      (juga 102, 103)
    .venv\Scripts\python.exe scripts\riset_ml.py --tfs M5,M15,H1
    .venv\Scripts\python.exe scripts\riset_musiman.py
    .venv\Scripts\python.exe scripts\riset_lapor.py

Data diambil dari cache lokal (`data/lab`, `data/walkforward_cache`); tidak membuka MT5 dan tidak mengirim order.

## 13. Sumber klaim yang diuji

* [Nadaraya-Watson Envelope (LuxAlgo)](https://www.tradingview.com/script/Iko0E2kL-Nadaraya-Watson-Envelope-LuxAlgo): bisa repaint (sinyal lama berubah); halamannya tidak memberi data kinerja.
* [Can Day Trading Really Be Profitable? (ORB 5 menit)](https://papers.ssrn.com/abstract=4416622) dan [replikasinya](https://www.mql5.com/en/blogs/post/776235): hasil kotor terulang, hasil bersih sekitar nol.
* [Beat the Market (momentum "noise area")](https://www.alexandria.unisg.ch/entities/publication/71ef0a23-34e3-4b37-a8d7-d98285579662).
* [Momentum intraday (Gao dkk.)](https://c.mql5.com/forextsd/forum/173/intraday_momentum_-_the_first_half-hour_return_predicts_the_last_half-hour_return.pdf).
* [Fix FX dan pembalikan intraday (Krohn dkk.)](https://www.bankofcanada.ca/wp-content/uploads/2021/10/swp2021-48.pdf).
* [Pola jam lokal mata uang (Breedon & Ranaldo)](https://www.snb.ch/en/publications/research/working-papers/2011/working_paper_2011_04).
* [ICT Silver Bullet (ulasan backtest vendor)](https://backtrex.com/en/blog/ict-silver-bullet-backtest-results-complete): tidak ditemukan angka yang terverifikasi.
* [London breakout emas](https://www.mql5.com/en/blogs/post/777540) dan [sapuan range Asia](https://www.tradingview.com/script/sEBNrVta/).
* [LSTM vs gradient boosting pada data 5 menit](https://arxiv.org/pdf/2605.17724): tidak ada keunggulan yang signifikan.
