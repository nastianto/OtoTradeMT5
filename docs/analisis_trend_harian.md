# Uji jujur trend-following harian (D1) pada 13 simbol (21 Des 2026)

> **Kesimpulan satu kalimat:** **tidak ada edge yang terbukti** pada trend-following timeframe harian di 13 simbol
> broker ini. Dari 6 aturan yang dibekukan sebelum melihat hasil (3 Donchian + 3 momentum deret waktu), **tidak ada
> satu pun yang lolos** kriteria; t-statistik terbaik pada periode utama hanya **+1,35** (butuh ≥ 2,64). Biaya spread
> bukan lagi masalah di harian (≤ 0,007R per trade), jadi kegagalan ini bukan soal biaya: sinyalnya memang tidak
> menambah apa-apa. Bagian yang tampak positif adalah **posisi beli pada emas, perak, dan indeks saham yang naik
> sepanjang periode**; sekadar membeli dan menahan semua simbol malah lebih baik (+0,101R vs +0,073R brutto per
> posisi bulanan). Setelah biaya swap (menahan posisi semalam) sisa keuntungan ≈ 0. **Jangan dipasang di bot.**

Satuan: **R** = 2 × ATR(20) harian pada hari sinyal (jarak stop awal). `brutto` = sebelum biaya, `netto` = setelah
spread. `t-bln` = t-statistik yang diklaster per bulan masuk (simbol saling berkorelasi). `t-port` = t-statistik
deret P&L portofolio bulanan (semua simbol dijumlah), ukuran yang paling konservatif.

---

## 1. Kenapa harian

Uji intraday sebelumnya (`docs/analisis_trend_orb_long.md`, `docs/analisis_video_astronacci.md`) menunjukkan hasil
**kotor ≈ 0** sementara biaya spread ≈ 0,08–0,10R per trade. Di timeframe harian jarak stop 10–20× lebih besar,
sehingga biaya spread per trade turun menjadi ≈ 0,007R. Pertanyaannya sederhana: dengan biaya yang hampir hilang,
apakah aturan trend-following harian klasik punya ekspektasi positif di instrumen broker ini?

## 2. Data dan validasi

* Bar **D1** diunduh dari MT5 (`scripts/daily_data.py`). Permintaan ≥ 20.000 bar D1 gagal ("Call failed"); 10.000 bar
  berhasil (EURUSD 38 tahun). Hasil: EURUSD sejak 1988, USDJPY 1988, EURJPY 1993, XAUUSD 1996, GBPUSD 2000, XAGUSD
  2002, AUDUSD/USDCAD/NZDUSD/GBPJPY 2007, **US500/US30/DE40 sejak 2013**. Semua sampai 2026-12-21.
* Bar hari berjalan dibuang; bar lengkap terakhir 2026-12-18.
* **Periode utama = 2010-01-01 sampai 2026-12-18** (era kuotasi elektronik; riwayat broker sebelum itu sebagian
  sintetis). Indeks hanya sejak 2013-06. Periode **diperluas** (2000-01-01) dipakai hanya sebagai uji ketahanan.
* **Pembersihan (diputuskan sebelum ada hasil):** broker sempat membuat bar Minggu mini (FX Mar 2015–2016: 65 bar;
  indeks 2013–2018: ±243 bar; tick 200–500 vs puluhan ribu pada Senin). Bar itu digabung ke bar berikutnya (open
  Minggu, high/low gabungan, close hari berikutnya). Bar datar O=H=L=C bervolume ≤ 5 (hari libur) dibuang.
* **Validasi terhadap H1:** bar D1 dibandingkan dengan agregasi bar H1 yang saya unduh sebelumnya (hari server =
  waktu New York + 7 jam), 2014–2026, 5 simbol, 1.525–3.360 hari per simbol. **Close identik pada 100% hari**;
  high/low menyimpang lebih dari 5 spread pada ≤ 0,4% hari dan open pada ≤ 1,5% hari (selisih gap pembukaan).
  Jadi data D1 dan pemahaman batas hari server benar.

## 3. Hipotesis yang dibekukan sebelum melihat hasil

Semua ada di docstring `scripts/daily_trend_backtest.py`, ditulis **sebelum** satu pun angka nyata dihitung.
Enam sel, semuanya dilaporkan, tidak ada pemilihan pemenang:

| Keluarga | Aturan | Sel |
|---|---|---|
| **A. Donchian** (long/short, satu posisi per simbol) | Sinyal pada close hari i bila close menembus max/min high/low N hari sebelumnya. Masuk di open hari i+1. Stop tetap 2 ATR. Keluar di open berikutnya bila close menembus kanal M hari berlawanan. Gap menembus stop diisi di open (lebih buruk). Bila stop dan sinyal keluar terjadi di bar yang sama, stop menang. | (N, M) = (20, 10), (55, 20), (100, 50) |
| **B. Momentum deret waktu (TSMOM)** | Di close hari bursa terakhir tiap bulan, posisi = tanda return L hari terakhir. Dipegang dari open awal bulan depan sampai open awal bulan berikutnya. Tanpa stop. | L = 63, 126, 252 hari bursa |

**Biaya:** satu spread per trade (spread tipikal simbol = median 07–20 UTC dari M1 3 bulan terakhir, dalam satuan
harga), sensitivitas 2×. **Swap tidak dimodelkan** (riwayat swap tidak ada di MT5); hanya stres kasar memakai swap
saat ini (bagian 6).

**Kriteria "edge ditemukan"** (semua harus terpenuhi untuk satu sel yang sama, pada periode utama):

1. Netto > 0 dengan `t-bln` ≥ 2,64 **dan** `t-port` ≥ 2,64 (Bonferroni 6 sel, dua sisi 5%).
2. Positif pada paruh pertama **dan** paruh kedua (kronologis).
3. Persentil ≥ 95 terhadap placebo (entri/tanda acak dengan campuran long/short sama per simbol; hasil kotor), supaya
   bukan sekadar drift pasar.
4. Tetap positif pada biaya 2×.
5. Tetap positif bila simbol terbaik dikeluarkan.

## 4. Hasil utama (2010-01-04 → 2026-12-18; 10 simbol sejak 2010, 3 indeks sejak 2013)

| Sel | n | WR% | brutto | **netto** | 2×biaya | t-bln | t-port | paruh 1 | paruh 2 | Sharpe | R/tahun | MDD (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DON 20/10 | 1.756 | 32,5 | −0,018 | **−0,025** | −0,031 | −0,50 | −0,38 | +0,010 | −0,059 | −0,09 | −2,5 | 125 |
| DON 55/20 | 945 | 26,8 | −0,038 | **−0,045** | −0,052 | −0,57 | −0,39 | −0,017 | −0,074 | −0,09 | −2,4 | 119 |
| DON 100/50 | 560 | 20,0 | +0,165 | **+0,158** | +0,151 | +0,75 | +0,75 | +0,182 | +0,134 | +0,18 | +5,1 | 89 |
| TSMOM 63 | 2.492 | 49,6 | +0,016 | **+0,014** | +0,012 | +0,26 | +0,26 | +0,057 | −0,029 | +0,06 | +2,1 | 92 |
| TSMOM 126 | 2.483 | 49,5 | +0,012 | **+0,011** | +0,009 | +0,20 | +0,20 | +0,080 | −0,059 | +0,05 | +1,6 | 127 |
| TSMOM 252 | 2.466 | 51,2 | +0,073 | **+0,072** | +0,071 | +1,35 | +1,34 | +0,062 | +0,082 | +0,33 | +10,5 | 79 |

(Sharpe tahunan dari deret P&L bulanan portofolio; MDD = penurunan terdalam dalam satuan R; untuk TSMOM
granularitas bulanan.)

### 4.1 Daftar periksa kriteria

| Sel | 1. t ≥ 2,64 (bln / port) | 2. kedua paruh > 0 | 3. placebo ≥ pctl 95 | 4. positif di 2× biaya | 5. positif tanpa simbol terbaik | Lulus |
|---|---|---|---|---|---|---|
| DON 20/10 | ✗ (−0,50 / −0,38) | ✗ | ✗ (48) | ✗ (−0,031) | ✗ (−0,041) | **tidak** |
| DON 55/20 | ✗ (−0,57 / −0,39) | ✗ | ✗ (19) | ✗ (−0,052) | ✗ (−0,087) | **tidak** |
| DON 100/50 | ✗ (+0,75 / +0,75) | ✓ | ✗ (59) | ✓ (+0,151) | ✓ (+0,082) | **tidak** |
| TSMOM 63 | ✗ (+0,26 / +0,26) | ✗ | ✗ (28) | ✓ (+0,012) | ✗ (−0,003) | **tidak** |
| TSMOM 126 | ✗ (+0,20 / +0,20) | ✗ | ✗ (18) | ✓ (+0,009) | ✗ (−0,014) | **tidak** |
| TSMOM 252 | ✗ (+1,35 / +1,34) | ✓ | ✗ (73) | ✓ (+0,071) | ✓ (+0,055) | **tidak** |

Tidak ada sel yang mendekati. Bahkan tanpa koreksi sel jamak (ambang 1,96) tidak ada yang lolos pada periode utama.
**Keluarga secara keseluruhan** (rata-rata deret P&L bulanan keenam sel, bobot sama; ditambahkan setelah melihat hasil
sebagai ringkasan deskriptif, memuat semua sel): rata-rata +0,198R/bulan, Sharpe **+0,10**, **t = +0,40**, paruh
pertama +0,577 lalu paruh kedua −0,182.

## 5. Apa yang sebenarnya terlihat (dan kenapa itu bukan edge)

**5.1 Semua keuntungan datang dari sisi beli.**

| Sel | Posisi long (n, netto) | Posisi short (n, netto) |
|---|---|---|
| DON 20/10 | 899 × +0,102 | 857 × −0,157 |
| DON 55/20 | 510 × +0,073 | 435 × −0,184 |
| DON 100/50 | 286 × **+0,546** | 274 × **−0,247** |
| TSMOM 63 | 1.377 × +0,111 | 1.115 × −0,106 |
| TSMOM 126 | 1.444 × +0,096 | 1.039 × −0,108 |
| TSMOM 252 | 1.470 × +0,145 | 996 × −0,036 |

Ciri khas "ikut drift", bukan trend-following yang bekerja di dua arah: posisi short rugi di semua sel.

**5.2 Placebo: pemilihan waktu masuk tidak menambah apa-apa.** Entri acak dengan jumlah long dan short yang sama per
simbol (300 ulangan, mekanisme keluar sama) menghasilkan hasil kotor yang sama baiknya. Untuk DON 100/50: nyata
+0,165 vs placebo rata-rata +0,143 (persentil 59). Untuk TSMOM 252: nyata +0,073 vs placebo +0,054 (persentil 73).

**5.3 Sekadar selalu beli lebih baik daripada sinyalnya.** Untuk TSMOM, referensi "selalu long pada semua simbol, risiko
sama, tanpa sinyal" menghasilkan **+0,101R** per posisi bulanan; TSMOM 252 hanya +0,073R (brutto). Rinciannya (TSMOM 252):

| Kelompok | n | sinyal TSMOM (netto) | selalu long | t-bln sinyal |
|---|---:|---:|---:|---:|
| FX (8 pasang) | 1.624 | +0,033 | +0,022 | +0,53 |
| Emas, perak, US500, US30, DE40 | 842 | +0,147 | **+0,253** | +1,80 |
| Semua | 2.466 | +0,072 | **+0,101** | +1,35 |

Per simbol (selalu-long, risiko sama): US500 +0,332, US30 +0,314, XAUUSD +0,283, USDJPY +0,215, USDCAD +0,182,
DE40 +0,181, XAGUSD +0,171, GBPJPY +0,144; sebaliknya EURUSD −0,122, AUDUSD −0,131, NZDUSD −0,097, GBPUSD −0,096
(dolar AS menguat terhadap mata uang lain dan yen melemah). Jadi yang tampak seperti "trend-following" adalah
**memiliki emas, perak, dan saham, serta dolar terhadap mata uang lain, di pasar yang menanjak 2010–2026**.
Satu-satunya jejak efek momentum yang sebenarnya: setelah sinyal naik, P&L ekuivalen-long bulan berikutnya +0,146R;
setelah sinyal turun +0,035R (beda +0,111R per simbol per bulan). Efek itu kecil dan tidak cukup besar untuk
mengalahkan variasi (t = +1,35).

**5.4 Per tahun hanyalah lemparan koin.** TSMOM 252, jumlah netto semua simbol per tahun (R):
2010 +20,1 · 2011 −15,5 · 2012 −11,7 · 2013 +39,5 · 2014 +18,0 · 2015 +25,9 · 2016 −17,3 · 2017 +45,8 · 2018 −11,8 ·
2019 −0,7 · 2020 −17,6 · 2021 +9,4 · 2022 +21,7 · 2023 −2,9 · 2024 +34,0 · 2025 +45,6 · 2026 −4,5. **Tahun positif 9
dari 17**, median +9,4R, terburuk −17,6R. DON 100/50 juga 8 dari 17 tahun positif (median −1,5R).

**5.5 Satu simbol menopang hasil.** Tanpa simbol terbaik: DON 100/50 turun dari +0,158 ke +0,082 (t +0,45); TSMOM 63
dan 126 menjadi ≈ 0 atau negatif.

## 6. Ketahanan

**6.1 Periode diperluas (2000-01-03 → 2026-12-18; hanya uji ketahanan, bukan dasar kesimpulan).**

| Sel | n | brutto | netto | t-bln | t-port | paruh 1 | paruh 2 | placebo pctl |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| DON 20/10 | 2.249 | +0,006 | −0,001 | −0,02 | −0,01 | +0,042 | −0,044 | 71 |
| DON 55/20 | 1.191 | +0,030 | +0,023 | +0,29 | +0,21 | +0,132 | −0,086 | 51 |
| DON 100/50 | 689 | +0,285 | +0,278 | +1,49 | +1,38 | +0,561 | −0,006 | 83 |
| TSMOM 63 | 3.261 | +0,034 | +0,032 | +0,70 | +0,70 | +0,067 | −0,003 | 50 |
| TSMOM 126 | 3.235 | +0,026 | +0,024 | +0,53 | +0,53 | +0,088 | −0,040 | 28 |
| TSMOM 252 | 3.183 | +0,099 | **+0,098** | **+2,15** | **+2,15** | +0,131 | +0,064 | ≈ 95 |

Satu-satunya hasil yang menyentuh ambang biasa adalah **TSMOM 252 pada sampel diperluas**: t = +2,15 (p ≈ 0,03 dua
sisi). Tetapi: (a) itu satu dari 6 sel, ambang yang dikoreksi 2,64 tidak tercapai (p terkoreksi ≈ 0,19); (b) jendela
2000–2009 ditambahkan karena perluasan, bukan dibekukan lebih dulu; (c) referensi selalu-long pada sampel yang sama
+0,122R, lebih besar dari sinyal (+0,099R brutto); (d) setelah swap (di bawah) nyaris nol. Bacaan yang jujur: **efek
momentum 12 bulan yang kecil mungkin ada** (sejalan dengan literatur: nyata, tetapi paling kuat pada puluhan
kontrak berjangka yang sangat beragam, dan melemah setelah 2010), namun tidak dapat dibuktikan dari 13 simbol yang
didominasi FX ini, dan tidak cukup untuk ditradingkan.

**6.2 Sensitivitas jarak stop (eksploratif, dijalankan setelah hasil utama; satuan R tetap 2 ATR).** Apakah stop 2 ATR
"mencekik" tren? Netto per trade (t-bln):

| Stop | DON 20/10 | DON 55/20 | DON 100/50 |
|---|---|---|---|
| 2 ATR (dibekukan) | −0,025 (−0,50) | −0,045 (−0,57) | +0,158 (+0,75) |
| 3 ATR | −0,033 (−0,63) | −0,050 (−0,54) | +0,102 (+0,41) |
| 4 ATR | −0,038 (−0,70) | −0,059 (−0,58) | +0,124 (+0,50) |
| tanpa stop | −0,046 (−0,83) | −0,055 (−0,53) | +0,167 (+0,61) |

Kesimpulan tidak bergantung pada lebar stop.

**6.3 Biaya.** Biaya spread rata-rata hanya 0,001–0,007R per trade, dan menggandakannya tidak mengubah apa pun.
Biaya yang **tidak** ada di tabel adalah **swap** (menahan posisi semalam). Stres kasar memakai swap broker saat ini
(simbol bermode nol tetapi bernilai bukan nol; dianggap poin, mis. USDJPY short −24,6 poin/hari, XAUUSD long −17,6):

| Sel | netto | swap (stres) per trade | netto − swap |
|---|---:|---:|---:|
| DON 20/10 | −0,025 | 0,075 | **−0,100** |
| DON 55/20 | −0,045 | 0,094 | **−0,139** |
| DON 100/50 | +0,158 | 0,131 | **+0,027** |
| TSMOM 63 | +0,014 | 0,081 | **−0,067** |
| TSMOM 126 | +0,011 | 0,078 | **−0,067** |
| TSMOM 252 | +0,072 | 0,071 | **+0,001** |

Catatan: ini memakai swap 2026 untuk seluruh riwayat. Pada 2010–2021 (suku bunga mendekati nol) swap lebih kecil,
jadi untuk periode itu stres terlalu keras; tetapi untuk berdagang **sekarang**, swap hari ini adalah biaya yang
relevan. Sel terbaik pun menyisakan nol setelah swap.

**6.4 Uang nyata.** Dengan risiko 0,1% per R (angka yang dipakai scalp cepat): +10,5R/tahun (TSMOM 252, sebelum swap) ≈ **+1% per tahun**,
dengan penurunan terdalam 79R ≈ **−8%** (periode 17 tahun). Pada Sharpe 0,33, butuh ≈ **64 tahun** data agar t
mencapai 2,64 (≈ 35 tahun untuk 1,96): efek sekecil itu tidak dapat dibuktikan dalam usia riwayat yang ada.

## 7. Pemeriksaan bias dan uji mesin

* **Tanpa look-ahead:** sinyal pada close, masuk di open berikutnya; kanal memakai `shift(1)` (tidak melihat bar
  sinyal); ATR hanya hingga bar sinyal. Uji mandiri: memotong data di tanggal T dan menjalankan ulang menghasilkan
  **trade-trade yang sudah selesai identik** dengan data penuh (42 trade dibandingkan).
* **Uji unit** logika stop/gap/kanal pada deret tulis-tangan (6 kasus: stop kena intrabar, gap menembus stop diisi di
  open, keluar kanal di open berikut, stop vs kanal di bar sama, short simetris): semua lulus. P&L harian portofolio
  = jumlah (brutto − biaya) trade, tanpa posisi tumpang tindih per simbol.
* **Kontrol negatif dan positif sintetis:** random walk (tanpa tren) menghasilkan brutto −0,052R (se 0,050), yaitu ≈ 0;
  deret dengan rezim tren nyata menghasilkan **+2,10R** dan placebo menaruhnya di persentil 99. Jadi mesin mampu
  mendeteksi tren bila ada, dan tidak mengarang tren yang tidak ada.
* **Data:** D1 dicocokkan dengan H1 (bagian 2); bar Minggu mini digabung; tidak ada duplikat tanggal.
* **Yang ditambahkan setelah melihat hasil utama** (dilabeli jujur): agregat keluarga, referensi selalu-long, rincian
  FX vs emas/indeks, sensitivitas stop. Semuanya deskriptif atau eksploratif; **tidak ada** yang dipakai untuk
  memilih sel atau menyatakan edge, dan tidak ada parameter kriteria yang diubah.

## 8. Keterbatasan

* Universe hanya 13 simbol: 8 pasangan FX yang sangat terkait dolar AS/yen, 2 logam, 3 indeks. Portofolio trend-following yang
  terdokumentasi memakai puluhan pasar (obligasi, komoditas, suku bunga, pertanian) yang tidak ada di broker ini.
  Kesimpulan berlaku untuk **universe ini**, bukan untuk trend-following secara umum.
* Hanya satu rendisi per keluarga (Donchian, TSMOM). Aturan lain (persilangan EMA, ukuran posisi berbasis
  volatilitas, stop berbeda) tidak diuji; menambah sel akan menaikkan beban koreksi sel jamak.
* Swap historis tidak ada; stres memakai swap 2026. Spread dianggap konstan (tipikal 2026) sepanjang riwayat;
  di era lama spread FX lebih lebar, tetapi pada harian dampaknya kecil.
* Tanpa slippage selain pengisian gap di open, tanpa komisi, tanpa jeda berita.
* Sampel indeks hanya 13,5 tahun (sejak 2013) dan periode utama 17 tahun hanya memuat sedikit rezim; efek sekecil
  Sharpe 0,3 tidak terdeteksi di sampel sependek ini.
* Satu hasil nyaris signifikan (TSMOM 252, sampel diperluas) tidak dapat disingkirkan sebagai efek nyata yang kecil;
  yang bisa dikatakan hanyalah bahwa ia tidak terbukti, tidak lebih baik dari sekadar membeli dan menahan, dan
  habis oleh swap.

## 9. Artinya untuk bot

* **Jangan integrasikan** trend-following harian. Tidak ada sel yang lolos, dan mengubah bot menjadi posisi harian
  juga membutuhkan perubahan besar: `execution.py` menutup posisi di akhir pekan (`weekend_close`, Jumat 20:45 UTC),
  dan batas global (maksimum 2 posisi terbuka, 2 rugi per hari, jeda 15 menit setelah rugi) dirancang untuk scalping,
  tidak untuk portofolio berhari-hari yang memegang hingga 13 posisi sekaligus.
* Bersama temuan sebelumnya (setup video Astronacci, `trend_h1`, ORB, dan scalp cepat dengan rasio hadiah:risiko ≈
  0,3:1), **belum ada strategi di repo ini yang terbukti punya edge**. Pola yang konsisten: aturan harga sederhana
  pada instrumen CFD likuid ini memberi ekspektasi kotor ≈ 0; di intraday biaya membuatnya rugi, di harian drift
  pasar dan swap menutupi yang tersisa.
* Demo berguna untuk menguji **infrastruktur** (eksekusi, batas risiko, reset harian, dashboard), bukan untuk
  mengharapkan laba dari sinyal yang ada.

## 10. Cara mengulang

```powershell
.venv\Scripts\python.exe scripts\daily_data.py --out daily13.pkl
.venv\Scripts\python.exe scripts\daily_trend_backtest.py --daily daily13.pkl --long long13.pkl --start 2010-01-01 --reps 300
.venv\Scripts\python.exe scripts\daily_trend_backtest.py --daily daily13.pkl --long long13.pkl --start 2000-01-01 --reps 300
.venv\Scripts\python.exe scripts\daily_trend_backtest.py --daily daily13.pkl --long long13.pkl --start 2010-01-01 --stop-mult 3 --table-only
```

`long13.pkl` (dibuat oleh `scripts/long_data.py`) hanya dipakai untuk spread tipikal; tanpa berkas itu skrip memakai
median spread D1 terakhir. Aturan dan kriteria ada di docstring `scripts/daily_trend_backtest.py`; pengunduh D1 di
`scripts/daily_data.py`. Uji mandiri mesin (logika stop/gap/kanal, tanpa look-ahead, kontrol sintetis) dijalankan
dengan:

```powershell
.venv\Scripts\python.exe scripts\daily_trend_selftest.py
```
