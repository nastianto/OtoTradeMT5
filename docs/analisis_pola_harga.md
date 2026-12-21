# Analisis pola pergerakan harga sebagai bahan pertimbangan open posisi

Tanggal: 21 Desember 2026. Akun: demo. Data: riwayat 13 simbol dari broker (H1 sejak 2011, M5 17 bulan, M1 3,3 bulan).
Semua perhitungan memakai biaya spread akun ini. Aturan uji utama dibekukan sebelum hasil dihitung; pemeriksaan tambahan sesudahnya diberi label post-hoc (bagian 3.4 dan 5).

## 1. Ringkasan

**Tidak ada pola pergerakan harga yang terbukti memberi arah cukup kuat untuk mengalahkan biaya.** Itu hasil dari sekitar 1.700 sel uji pola (klasik dan kalender), dua model prediksi arah, dan perbandingan pola masuk bot dengan entri acak. Yang terbukti dan berguna bukan "arah", melainkan **kapan biaya murah, seberapa besar gerak yang bisa diharapkan, dan kapan sebaiknya tidak masuk**.

1. **Biaya menentukan hasil scalping, bukan pola.** Pada geometri bot (target 0,35 x ATR, stop 1,2 x ATR) hasil rata-rata per trade bila arah tidak punya keunggulan sama dengan minus spread. Terukur: bot -0,0355R, entri acak -0,033R. Selisihnya tidak berarti (p = 0,61 sampai 0,64). Arah yang dibalik pun sama buruknya (-0,029R).
2. **Dari 13 simbol, hanya emas yang biayanya cukup rendah** untuk lolos gerbang bot (90% bar di jendela scalp). FX mayor lolos 0,1% sampai 11,5%, indeks 0%.
3. **Gerak (volatilitas) bisa diprediksi, arah tidak.** ATR dan jam menjelaskan 45% variasi rentang satu jam ke depan di luar sampel, ditambah rasio kompresi menjadi 48%.
4. **Pola klasik** (bar besar, breakout, pullback, jauh dari EMA, RSI, candle, level harga) tidak ada yang lolos kriteria. Di M5 hasilnya tidak berbeda dari kebisingan. Di H1 ada efek kecil yang nyata secara statistik, tetapi lebih kecil dari biaya.
5. **Dua keluarga sempat lolos kriteria (jam New York dan celah akhir pekan), tetapi keduanya artefak** di tepi jeda harian dan beberapa menit pertama pekan. Tidak bisa dieksekusi, dan hampir hilang sejak Maret 2026.
6. **Model gabungan** menemukan informasi arah yang kecil di H1 (AUC 0,5185 dibanding batas acak 0,5052). Informasi itu menyusut dari tahun ke tahun, setengahnya hilang bila jam rollover dibuang, dan return kotornya (+0,046 ATR) lebih kecil dari biaya (0,078 ATR). Di M5 tidak ada sama sekali.

Artinya bagi keputusan open posisi: pola harga tidak boleh menjadi alasan arah. Yang bisa dipakai adalah daftar periksa di bagian 2.

## 2. Bahan pertimbangan sebelum membuka posisi

Urutan dari yang paling berpengaruh:

1. **Biaya dulu, pola belakangan.** Hitung spread dibagi ATR M5 saat ini. Pada geometri bot, hasil per trade rata-rata sama dengan minus spread (dalam satuan ATR) bila arah acak. Aturan bot "target minimal 5 x spread" berarti spread paling banyak 0,07 ATR. Yang memenuhinya di jendela scalp (persentase bar): emas 90%, USDJPY 11,5%, XAGUSD 9,9%, GBPUSD 5,8%, EURJPY 2,4%, EURUSD dan GBPJPY 1,1%, lainnya hampir nol. Di atas batas itu, trade tanpa keunggulan arah pasti merugi dalam jangka panjang, apa pun polanya.
2. **Jam.** Biaya relatif terendah dan gerak terbesar bertemu di overlap London dan New York: **21:00 sampai 24:00 WIB** saat musim dingin AS (kira-kira November sampai Maret), **20:00 sampai 23:00 WIB** saat musim panas AS. Gerak terbesar kedua saat London buka (15:00 sampai 17:00 WIB musim dingin, 14:00 sampai 16:00 musim panas). Jam paling sepi: sekitar 04:00 WIB, 06:00 sampai 07:00 WIB, dan 12:00 sampai 13:00 WIB (musim dingin).
3. **Jangan masuk di tepi jeda harian dan pembukaan pekan.** Jeda broker 17:00 sampai 18:00 New York, ditambah 15 menit di kedua sisinya: 04:45 sampai 06:15 WIB (musim dingin) atau 03:45 sampai 05:15 WIB (musim panas). Hindari juga 15 sampai 30 menit pertama setelah pembukaan pekan (Senin sekitar 05:00 WIB musim dingin, 04:00 musim panas). Pelindung rollover di bot (20:45 sampai 23:15 UTC, setara 03:45 sampai 06:15 WIB) sudah menutup kedua tepi itu di kedua musim, jadi temuan ini mendukung aturan yang sudah ada.
4. **AUDUSD dan NZDUSD: hindari 06:00 sampai 12:00 WIB (musim dingin; 05:00 sampai 11:00 musim panas).** Spread tercatat 26 sampai 29 poin, normalnya 7 sampai 8, dan melewati batas bot (20 dan 22), sehingga bot tidak bisa membuka posisi pada jam itu. Akibatnya sesi Asia yang ditambahkan untuk dua simbol ini (00:00 sampai 08:00 UTC = 07:00 sampai 15:00 WIB) hanya bisa dipakai sekitar 12:00 sampai 15:00 WIB (musim panas: 11:00 sampai 15:00).
5. **Atur target dan stop dengan ATR dan jam.** Rentang satu jam ke depan setelah volatilitas menyempit (ATR M5 sekitar 0,55 x rata-rata 24 jam terakhir) rata-rata 4,8 x ATR, sedangkan setelah lonjakan (sekitar 1,7 x) hanya 3,2 x. Jadi target yang sama untuk semua kondisi tidak masuk akal.
6. **Arah: tidak ada pola harga yang boleh dipakai sebagai alasan.** Candle, breakout, pullback, RSI, level harga, jam, dan hari tidak ada yang mengalahkan biaya. Bila tetap membuka posisi karena penilaian sendiri (berita, fundamental), perlakukan sebagai taruhan tanpa keunggulan terbukti: risiko kecil, batas harian tetap berlaku.
7. **Dua pengamatan yang layak dipantau, belum layak dipakai** (bagian 3.4): efek hari Senin dan kelanjutan arah di H1 pada USDJPY.

Makin panjang waktu tahan, makin kecil biaya relatif terhadap gerak (spread sekitar 1% sampai 6% dari rentang H1), tetapi uji trend H1, ORB, dan trend harian sebelumnya juga tidak menemukan keunggulan.

## 3. Dasar temuan

### 3.1 Peta waktu dan biaya

![Biaya relatif per jam](gambar_pola/1_biaya_per_jam.png)

Biaya relatif = spread dibagi ATR M5 (median per simbol per jam New York, dikonversi ke WIB musim dingin). Profil jam stabil: pada 10 simbol yang punya data cukup (indeks tidak punya paruh awal), korelasi peringkat antara paruh awal dan akhir data 0,65 (USDJPY) sampai 0,97, dan 0,89 atau lebih untuk 7 simbol.

| Simbol | Median spread / ATR M5 | Tiga jam termurah (WIB, musim dingin) | Bar lolos gerbang bot di jendela scalp |
|---|---|---|---|
| XAUUSD | 0,034 | 05, 21, 22 | 90% |
| USDJPY | 0,126 | 21, 22, 23 | 11,5% |
| XAGUSD | 0,135 | 21, 22, 23 | 9,9% |
| GBPUSD | 0,148 | 21, 22, 23 | 5,8% |
| EURJPY | 0,169 | 15, 21, 22 | 2,4% |
| GBPJPY | 0,198 | 21, 22, 23 | 1,1% |
| EURUSD | 0,222 | 21, 22, 23 | 1,1% |
| US30 | 0,250 | 00, 22, 23 | 0% (spread 637 poin, batas config 15) |
| AUDUSD | 0,277 | 21, 22, 23 | 0,6% |
| US500 | 0,287 | 00, 22, 23 | 0% (spread 110 poin, batas config 8) |
| DE40 | 0,327 | 15, 16, 22 | 0% (spread 250 poin, batas config 20) |
| USDCAD | 0,349 | 21, 22, 23 | 0,1% |
| NZDUSD | 0,360 | 21, 22, 23 | 0,1% |

Catatan: DE40 di proyek adalah DE30 di broker ini. Spread median indeks jauh di atas batas config, sehingga ketiga indeks tidak pernah lolos (kemungkinan beda satuan poin; perlu dicek bila indeks ingin diaktifkan). Tabel lengkap per simbol per jam ada di [peta_jam_biaya.csv](peta_jam_biaya.csv) (pemisah titik koma, desimal koma, siap dibuka di Excel).

### 3.2 Ruang gerak: volatilitas bisa diprediksi

Model dilatih pada M5 Juli 2025 sampai Maret 2026 dan diuji pada April sampai Desember 2026. Daya prediksi di luar sampel (R kuadrat, rata-rata 13 simbol) untuk log rentang satu jam ke depan (12 bar M5):

| Prediktor | R kuadrat |
|---|---|
| ATR saja | 0,352 |
| ATR + jam New York | 0,454 |
| ATR + jam + rasio kompresi | 0,479 |

Rasio kompresi = ATR M5 sekarang dibagi rata-rata ATR 24 jam terakhir (288 bar). Rentang satu jam ke depan dibagi ATR M5, menurut kuintil rasio (rata-rata 13 simbol): kuintil terendah (ATR menyempit, rasio sekitar 0,55) 4,78; lalu 4,13; 3,96; 3,73; kuintil tertinggi (ATR melonjak, rasio sekitar 1,70) 3,19. Ini bukan petunjuk arah. Gunanya untuk menentukan jarak target dan stop yang realistis.

### 3.3 Pola klasik: tidak ada bias arah di atas biaya

Pemindaian terdiri atas 1.736 sel (1.106 di H1, 630 di M5), per simbol dan gabungan, dengan hasil dalam satuan ATR, entri di open bar berikutnya, spread dikurangkan, statistik t berklaster per pekan, dan pembagian temuan dan validasi (H1 dipotong 1 Januari 2020, M5 pada 1 April 2026).

| Keluarga | H1: sel per simbol dengan \|t\| > 1,96 | H1: efek gabungan terbesar vs biaya | M5: sel per simbol dengan \|t\| > 1,96 | M5: efek gabungan terbesar vs biaya |
|---|---|---|---|---|
| F1 bar besar (lanjut) | 15% | +0,049 vs 0,081 | 11% | -0,016 vs 0,319 |
| F2 breakout kanal (lanjut) | 23% | -0,018 vs 0,077 | 10% | -0,012 vs 0,306 |
| F3 pullback tren (lanjut) | 8% | +0,005 vs 0,079 | 8% | -0,010 vs 0,301 |
| F4 jauh dari EMA (balik) | 18% | -0,023 vs 0,075 | 14% | +0,020 vs 0,315 |
| F5 RSI ekstrem (balik) | 9% | -0,010 vs 0,078 | 3% | +0,029 vs 0,300 |
| F6 candle klasik (balik) | 33% | -0,025 vs 0,078 | 15% | -0,017 vs 0,309 |
| F7 level harga (pantul) | 7% | -0,012 vs 0,092 | 3% | -0,010 vs 0,168 |
| F10 momentum hari | 27% | +0,014 vs 0,027 | - | - |

Cara membaca: "efek gabungan terbesar" adalah ekses rata-rata (dalam ATR) sel gabungan 13 simbol dengan nilai \|t\| tertinggi di keluarga itu. Tanda minus berarti data lebih condong ke arah sebaliknya dari teori klasik, dan besarnya pun di bawah biaya. Keluarga F8, F9, dan F11 dibahas di bagian 3.4.

Kalibrasi mesin uji (hasil digeser acak per pekan, 4 ulangan per skala waktu):

| Ukuran | Data nyata | Data acak (placebo, semua 1.106 sel H1 atau 630 sel M5) |
|---|---|---|
| H1, sel klasik (F1 sampai F7, F9, F10): \|t\| > 1,96 | 17,3% | 5,2% sampai 7,2% |
| H1, sel klasik: \|t\| > 3,29 | 2,5% | 0,09% sampai 0,27% |
| M5: \|t\| > 1,96 | 9,2% | 3,7% sampai 12,1% |
| M5: \|t\| > 3,29 | 0,8% | 0,0% sampai 0,8% |
| Kandidat lolos kriteria | H1 klasik 0, M5 0 | 0 di semua ulangan |

Jadi di M5 tidak ada bukti di atas kebisingan. Di H1 ada efek yang nyata secara statistik (terutama USDJPY, 48% sel F1 sampai F7-nya signifikan, lalu GBPJPY 29%), tetapi kecil dan tidak stabil antar periode: tidak satu pun lolos temuan, validasi, dan biaya sekaligus.

Yang paling menonjol adalah USDJPY di H1, yang cenderung melanjutkan arah (setelah bar besar, jarak jauh dari EMA20, atau breakout 72 bar). Pada horizon 1 jam efeknya +0,04 sampai +0,06 ATR (t sekitar 3,6 sampai 3,8), sebanding dengan biaya 0,04. Pada horizon 4 sampai 12 jam estimasinya lebih besar (+0,19 sampai +0,30 ATR) tetapi tidak stabil (t 1,6 sampai 3,1, dan hampir seluruhnya muncul setelah 2020; periode temuan tidak signifikan).

Daya uji cukup: efek sebesar biaya terdeteksi di 77% sel gabungan H1 (efek minimum terdeteksi median 0,037 ATR vs biaya 0,078) dan 93% sel gabungan M5 (0,056 vs 0,307). Jadi "tidak ada" di sini bukan karena ujinya terlalu lemah untuk efek sebesar biaya.

Peringatan penyaringan: 194 dari 1.309 sel klasik (n minimal 300) punya efek lebih besar dari biayanya, tetapi hanya 11 yang \|t\| 3,29 atau lebih, dan tidak satu pun memenuhi syarat temuan dan validasi sekaligus. Sel dengan efek besar umumnya sel kecil dengan t rendah, yaitu pola khas hasil kebetulan yang terpilih dari banyak sel.

### 3.4 Dua keluarga yang lolos kriteria, ternyata bukan peluang

Pada aturan pra-registrasi, 30 sel lolos sebagai "kandidat" (29 di antaranya "kandidat-kuat"). Semuanya di dua keluarga:

- **F8, return per jam New York** (20 sel): jam 16 negatif (-0,082 ATR, t -20,6), jam 17 positif (+0,046, t +9,1), jam 18 positif (+0,090, t +20,1). Pada 21 jam lainnya \|t\| paling besar 3,3 dan tidak ada yang lolos validasi.
- **F11, mengisi celah pembukaan pekan** (10 sel): h = 1 bar, +0,201 ATR (t +10,7, n 3.848) dengan biaya 0,079.

Diagnosis lanjutan di bawah ini dibuat **setelah melihat hasil (post-hoc)**, jadi tidak boleh dibaca sebagai bukti pra-registrasi. Hasilnya konsisten satu sama lain.

![Efek di sekitar jeda harian](gambar_pola/2_rollover_artefak.png)

- Efek F8 hampir seluruhnya ada di dua bar M5: 16:55 New York (-0,344 ATR M5, t -18) dan 18:00 (+0,305, t +14), tepat di dua sisi jeda. Bar Jumat 16:55 jauh lebih kuat (-0,816) daripada Senin sampai Kamis (-0,228).
- Efek itu besar pada Juli 2025 sampai awal Maret 2026 dan hampir hilang sejak pertengahan Maret 2026 (grafik di atas, 8 pasangan FX). Pada M1 September sampai Desember 2026, EURUSD, GBPUSD, dan AUDUSD tidak menunjukkan penurunan pada 16:55 sampai 16:58 hari Senin sampai Kamis.
- Di data H1 sebelum 2023 ada bar jam 17 New York setiap hari kerja, sejak 2023 tidak ada lagi. Jadi hasil F8 gabungan mencampur dua rezim data.
- Efek F11 hanya ada di beberapa menit pertama pekan. Dengan entri di open bar pertama, +0,162 ATR H1 (t 2,7, n 500, data M5); bila entri tertunda 5 menit +0,062 (t 1,3), 10 menit +0,028, 15 menit +0,031, 30 menit -0,004. Mendapat harga pembukaan pertama pekan, saat spread paling lebar, tidak realistis untuk bot.
- Pemeriksaan ketahanan (kontrol per jam masuk) hampir tidak mengubah hasil keluarga lain, jadi tingginya angka signifikan di H1 bukan karena komposisi jam.

Kesimpulan: keduanya efek kuotasi harga bid di tepi jeda atau pembukaan, bukan peluang yang bisa dieksekusi.

**Dua pengamatan yang tidak lolos kriteria tetapi layak dipantau ke depan:**

- **Hari Senin (hari server, mulai Minggu 17:00 New York):** ekses +0,042 ATR harian (t 3,88) di 13 simbol, positif di 11 dari 13 (emas negatif). Tetapi hampir seluruhnya muncul sejak 2020: periode temuan +0,010 (t 0,75), validasi +0,069 (t 4,13). Ini bukan artefak pembukaan: setelah 2 jam pertama dibuang tetap +0,029 (t 2,8) untuk seluruh periode dan +0,048 (t 3,1) sejak 2020. Per tahun tidak konsisten (negatif pada 2011, 2012, dan 2022; +0,15 pada 2025). Tidak lolos ambang temuan (t 3,29), sehingga statusnya hipotesis, belum pola.
- **USDJPY di H1, kelanjutan arah** setelah bar besar, jarak jauh dari EMA20, atau breakout 72 bar: pada horizon 1 jam +0,04 sampai +0,06 ATR kotor dengan biaya 0,04 (sisa nol sampai +0,02). Horizon lebih panjang memberi estimasi lebih besar tetapi tidak stabil (bagian 3.3). Statusnya hipotesis, belum pola.

### 3.5 Model gabungan (24 fitur)

![Model gabungan](gambar_pola/4_omnibus_auc.png)

Dua model (regresi logistik dan boosting pohon) memprediksi arah return h bar ke depan dari 24 fitur (bentuk candle, jarak ke EMA, RSI, rasio ATR, jam, hari, jarak ke high dan low 24 bar, dan lainnya), diuji walk-forward (H1: tiap tahun 2016 sampai 2026 dengan jeda 5 hari; M5: tiga kuartal 2026) dan dibandingkan dengan 30 ulangan label yang digeser acak.

| | Baris | AUC | Batas acak (p99) | Return kotor desil terbaik | Return bersih |
|---|---|---|---|---|---|
| H1, boosting | 945.405 | 0,5185 | 0,5052 | +0,0455 ATR (t +6,9) | -0,0343 (t -5,2) |
| H1, logistik | 945.405 | 0,5125 | 0,5052 | +0,0014 (t +0,2) | -0,0802 (t -9,5) |
| H1, boosting, tanpa jam rollover | 710.426 | 0,5100 | 0,5033 | +0,0219 (t +2,3) | -0,0615 (t -6,4) |
| M5, boosting | 1.267.800 | 0,5091 | 0,5001 | +0,0064 (t +0,4) | -0,3016 (t -14,4) |
| M5, logistik | 1.267.800 | 0,5090 | 0,5016 | -0,0007 (t -0,04) | -0,3111 (t -15,0) |

AUC 0,5 sama dengan menebak. Hasilnya:

- Di H1 ada informasi arah kecil (AUC di atas 0,5 di 11 dari 11 tahun, dan keseluruhan di atas batas acak). Fitur terkuat adalah jam dan hari (41% dari total gain). Bila baris yang menyentuh jam New York 16 sampai 18 dibuang, AUC turun ke 0,5100 dan return kotor setengahnya.
- Informasi itu menyusut: AUC boosting 0,52 sampai 0,53 pada 2016 sampai 2023, lalu 0,505 sampai 0,51 pada 2024 sampai 2026, dengan return kotor -0,007 sampai +0,032 ATR. Itu ciri anomali yang menghilang.
- Return kotor desil terbaik (+0,046 ATR) lebih kecil dari biaya (0,078), sehingga bersihnya negatif di hampir semua tahun (kecuali 2021).
- Di M5 AUC sedikit di atas batas acak, tetapi return kotor nol; bersihnya -0,30 ATR.

Aturan keputusan yang dibekukan (AUC di atas batas acak DAN return bersih positif dengan t 3,0 atau lebih DAN AUC di atas 0,5 di 70% lipatan) tidak terpenuhi: **tidak ada struktur arah yang layak dipakai**.

### 3.6 Pola masuk bot vs entri acak (M1, September sampai Desember 2026)

![Bot vs entri acak](gambar_pola/3_bot_vs_acak.png)

Simulasi mekanis yang meniru bot (sinyal bot direkonstruksi persis, 9 simbol, 2.400 trade) dibandingkan dengan 100 ulangan entri acak yang memakai aturan keluar, jam, dan penyaring yang sama:

- Bot: win rate 73,3%, hasil -0,0355R. Arah dibalik: 75,1%, -0,0292R.
- Entri acak: arah diundi pada waktu yang sama -0,0334R (p = 0,64), waktu dan arah acak -0,0335R (p = 0,61), hanya tren M5 -0,0369R (p = 0,38), pullback tanpa tren -0,0372R (p = 0,43). Tidak satu pun perbedaan berarti.
- Kontrol kebenaran simulator: tanpa spread, entri acak menang 76,7% (teori 77,4%) dengan hasil -0,009R, mendekati nol seperti seharusnya.
- Per simbol: emas 2.070 trade, -0,034R; USDJPY 198 trade, -0,089R; simbol lain terlalu sedikit untuk disimpulkan.

Kesimpulan: pola masuk bot (arah EMA M5, pullback M1, pemicu candle) tidak membawa informasi arah. Hasilnya hanya ditentukan oleh geometri dan spread.

## 4. Usulan (poin 1 sudah dibuat; poin 2 dan 3 menunggu persetujuan)

Tidak ada perubahan pada aturan bot, konfigurasi, atau database. Usulan, semuanya opsional:

1. **Panel baca-saja "Kondisi masuk"** di dashboard. **Sudah dibuat** (tab "Kondisi masuk", `GET /api/entry-conditions`, modul `backend/app/entry_conditions.py`): per simbol menampilkan spread / ATR M5 saat ini, status gerbang biaya yang sama dengan bot, jam termurah, dan peta 24 jam. Hanya informasi, tidak mengubah aturan trading. Aktif setelah dashboard dibangun ulang (`npm run build`) dan server di-restart.
2. **Pencatat bayangan (paper-log) untuk dua pengamatan di bagian 3.4** (Senin dan USDJPY H1 lanjut), tanpa membuka posisi, agar tiga sampai enam bulan ke depan ada bukti baru di luar sampel.
3. **Rapikan batas spread indeks dan alias DE40** hanya bila indeks memang ingin diperdagangkan. Mengingat tidak ada keunggulan terbukti, saya tidak menganjurkannya sebagai prioritas.

## 5. Keterbatasan

- Harga OHLC dari MT5 adalah harga bid. Kolom spread di M5 dan M1 tampak seperti jadwal per jam (EURUSD 7 poin di semua jam), bukan spread tiap tick. Biaya di sini adalah median per jam dan tidak memodelkan pelebaran saat berita.
- Spread H1 lama tidak andal, jadi seluruh sel memakai spread akun sekarang. Biaya historis sebenarnya bisa berbeda.
- M5 hanya 17 bulan dan M1 3,3 bulan (batas 100.000 bar dari terminal), jadi uji skala scalp berdaya terbatas untuk efek yang kecil.
- Diagnosis artefak (bagian 3.4), pemeriksaan hari Senin, dan uji model tanpa jam rollover dibuat setelah melihat hasil. Statusnya eksploratif.
- Tidak diuji: berita dan fundamental, order flow, korelasi lintas aset, opsi, dan skala M15, M30, H4 secara terpisah.
- "Tidak ada bukti" bukan "terbukti tidak ada". Efek yang lebih kecil dari batas deteksi atau yang bergantung pada eksekusi di bawah level yang bisa dicapai bot tidak akan terlihat di sini. Hasil berlaku untuk broker, spread, dan jam akun ini.

## 6. Berkas dan cara mengulang

| Berkas | Isi |
|---|---|
| `scripts/pattern_study.py` | Bagian A (peta waktu dan biaya), B (ruang gerak), C (pemindaian pola, placebo) |
| `scripts/pattern_omnibus.py` | Bagian D (model gabungan, walk-forward, nol acak) |
| `scripts/pattern_placebo.py` | Bagian E (pola bot vs entri acak di M1) |
| `scripts/pattern_figures.py` | Grafik di `docs/gambar_pola/` |
| `scripts/pattern_study_selftest.py`, `scripts/pattern_omnibus_selftest.py` | Uji mesin dengan data sintetis (pola yang ditanam harus ketemu, data tanpa pola tidak boleh menghasilkan kandidat) |
| `docs/hasil_pola/` | Semua hasil mentah (CSV dan JSON) dan log |
| `docs/peta_jam_biaya.csv` | Peta jam dan biaya per simbol (Excel Indonesia) |

Data panjang (`long13.pkl`, 257 MB) disimpan di folder sementara dan bisa hilang. Bila perlu mengulang, buat lagi dengan `scripts/long_data.py` (sekitar 30 menit), lalu jalankan dari folder proyek:

```powershell
.venv\Scripts\python.exe scripts\long_data.py --out long13.pkl
.venv\Scripts\python.exe scripts\pattern_study.py --long long13.pkl --part A,B,C --out docs\hasil_pola
.venv\Scripts\python.exe scripts\pattern_omnibus.py --long long13.pkl --tf H1,M5 --out docs\hasil_pola --null 30
.venv\Scripts\python.exe scripts\pattern_placebo.py --long long13.pkl --reps 100 --out docs\hasil_pola
.venv\Scripts\python.exe scripts\pattern_figures.py --long long13.pkl --res docs\hasil_pola --out docs\gambar_pola
```

Semua skrip menurunkan prioritas prosesnya sendiri (BelowNormal) supaya server bot tidak terganggu.
