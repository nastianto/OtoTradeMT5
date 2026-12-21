# Uji jujur `trend_h1` dan `ORB` pada data panjang (21 Des 2026)

> **Kesimpulan satu kalimat:** kedua strategi riset (`backend/app/trend_h1.py` dan `backend/app/orb.py`)
> **tidak punya edge**. Dari 28 sel beku (10 trend + 18 ORB) yang diuji di data M5 penuh (17 bulan, 13 simbol),
> **semuanya rugi setelah biaya**, dan hasil kotor (sebelum biaya) rata-rata ≈ 0. Varian skala M15 (4,3 tahun)
> memberi hasil yang sama: semua sel rugi, pada kedua cara menjangkar sesi ORB. **Jangan dipasang di bot.**

Satuan: **R** = risiko per trade (jarak stop). `brutto` = sebelum biaya, `netto` = setelah spread.

---

## 1. Kenapa diulang

Uji lama (`docs/TREND_H1_TEST.md`, `docs/ORB_TEST.md`, `docs/ORB_VALIDATION.md`) memasangkan bar M5 8 bulan
dengan bar M1 yang hanya ±50 hari kalender (±36 hari bursa). Akibatnya hanya rentang M1 itu yang benar-benar
bersih. Selain itu:

| Masalah di uji lama | Dampak |
|---|---|
| Satu offset UTC tunggal untuk seluruh riwayat | Waktu musim panas bergeser 1 jam, jendela sesi ORB salah-jangkar separuh tahun |
| Sampel kecil (437 setup trend, 1.023 setup ORB) | Satu sel ORB tampak positif (+0,117R, n=109) dan satu simbol (GBPJPY) menyeret hasil |
| Banyak sel diuji sekaligus | Sel "terbaik" hampir pasti kebetulan |

## 2. Metode

**Data** (diunduh dari MT5 dengan `scripts/long_data.py`, 13 simbol `config/symbols.yaml`):

| TF | Rentang | Catatan |
|---|---|---|
| H1 | dari 2010 atau lebih awal (FX, logam), 2013 (indeks) → 2026-12 | untuk bias, EMA, ATR |
| M15 | 2022-08/10 → 2026-12-18 (≈ 4,3 tahun) | varian skala |
| M5 | 2025-07-16/28 → 2026-12-18 (≈ 17 bulan) | **aturan beku** |
| M1 | 2026-09-09 → 2026-12-18 (≈ 3,3 bulan) | kalibrasi resolusi |

Batas rentang adalah batas terminal MT5 ("Max bars in chart" = 100.000 bar). Saya **tidak mengubah**
pengaturan terminal; menambah riwayat M5/M1 butuh Anda menaikkan angka itu.

**Waktu server → UTC (sadar DST).** Broker memakai waktu server "NY-close": server = waktu New York + 7 jam
(GMT+2 musim dingin, GMT+3 musim panas). Buktinya: bar terakhir pekan selalu jam server 23 dan bar pertama
jam 0 di kedua musim (848 pekan EURUSD), dan **jeda harian 1 jam selalu jatuh pada 17:00–18:00 New York**
(21:00–22:00 UTC musim panas, 22:00–23:00 UTC musim dingin; terlihat di EURUSD dan US500).

**Aturan beku, tanpa diubah.** Semua parameter dan grid persis seperti docstring modul. Tidak ada sel yang
dipilih sebagai "pemenang"; semua sel dilaporkan.

**Port divalidasi terhadap modul asli.** Untuk menjalankan aturan yang sama di resolusi bar berbeda saya
menulis ulang logikanya (`scripts/trend_orb_long_backtest.py`). Di jendela M1, port dan modul asli menghasilkan:

| | Setup modul | Setup port | Identik | Hasil per sel dibandingkan | Selisih maks |
|---|---|---|---|---|---|
| trend_h1 | 802 | 802 | **802** | 8.004 | 5,0e-07 (pembulatan) |
| ORB | 1.137 | 1.137 | **1.137** | 6.804 | 5,0e-07 (pembulatan) |

**Biaya.** `netto = brutto − biaya`, biaya = spread dibagi jarak stop. Spread yang dipakai = nilai terbesar dari
spread bar sinyal dan spread tipikal simbol (median 07–20 UTC dari M1). Versi "spread bar apa adanya" (cara
modul beku) memberi hasil yang sama sampai 3 desimal, dan kolom `2×biaya` menguji biaya dua kali lipat.

**Statistik.** Simbol saling berkorelasi, jadi t per trade menyesatkan. Tabel memakai **t klaster-per-hari**
(`t-hari`) dan separuh pertama/kedua secara kronologis. Untuk "keluarga strategi" dipakai rata-rata semua sel
per setup, juga diklaster per hari, supaya tidak ada pemilihan sel.

## 3. Hasil

### 3.1 trend_h1, aturan beku, M5 (4.019 setup, 2025-07-16 → 2026-12-18)

| Sel | n | WR% | brutto | **netto** | 2×biaya | t-hari | paruh 1 | paruh 2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RR1.5_TS2h | 4019 | 45,1 | +0,004 | **−0,072** | −0,148 | −3,75 | −0,076 | −0,069 |
| RR1.5_TS4h | 4019 | 43,7 | +0,018 | **−0,058** | −0,133 | −2,56 | −0,052 | −0,063 |
| RR1.5_TS8h | 4015 | 42,6 | +0,034 | **−0,042** | −0,117 | −1,72 | −0,038 | −0,045 |
| RR2_TS2h | 4019 | 43,8 | +0,003 | **−0,072** | −0,148 | −3,60 | −0,075 | −0,070 |
| RR2_TS4h | 4019 | 41,1 | +0,016 | **−0,059** | −0,135 | −2,48 | −0,042 | −0,076 |
| RR2_TS8h | 4015 | 37,8 | +0,033 | **−0,042** | −0,118 | −1,56 | −0,021 | −0,063 |
| RR3_TS2h | 4019 | 43,5 | +0,010 | **−0,066** | −0,141 | −3,04 | −0,065 | −0,066 |
| RR3_TS4h | 4019 | 39,7 | +0,017 | **−0,058** | −0,134 | −2,21 | −0,031 | −0,086 |
| RR3_TS8h | 4015 | 33,6 | +0,033 | **−0,042** | −0,118 | −1,31 | −0,006 | −0,079 |
| TRAIL_ATR2_TS8h | 4015 | 33,0 | +0,041 | **−0,035** | −0,110 | −0,99 | +0,013 | −0,083 |

10 dari 10 sel negatif. Brutto rata-rata hanya +0,021R (t-hari +0,90, tidak berbeda dari nol); biaya rata-rata
0,076R per trade menenggelamkannya. Semua 6 kuartal negatif.

### 3.2 ORB, aturan beku, M5, jangkar UTC beku (6.035 setup)

| Sel | n | WR% | brutto | **netto** | 2×biaya | t-hari | paruh 1 | paruh 2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ORB15_RR1_SESS | 3825 | 49,9 | +0,002 | **−0,101** | −0,205 | −5,97 | −0,086 | −0,117 |
| ORB15_RR1_TS4h | 3834 | 49,6 | −0,002 | **−0,105** | −0,208 | −6,11 | −0,087 | −0,123 |
| ORB15_RR2_SESS | 3825 | 36,4 | +0,015 | **−0,088** | −0,191 | −3,75 | −0,072 | −0,104 |
| ORB15_RR2_TS4h | 3834 | 35,9 | +0,006 | **−0,097** | −0,200 | −4,19 | −0,069 | −0,125 |
| ORB15_RR3_SESS | 3825 | 31,7 | +0,019 | **−0,084** | −0,187 | −2,93 | −0,088 | −0,080 |
| ORB15_RR3_TS4h | 3834 | 32,0 | +0,014 | **−0,089** | −0,193 | −3,18 | −0,073 | −0,106 |
| ORB30_RR1_SESS | 1734 | 49,2 | −0,009 | **−0,101** | −0,192 | −3,98 | −0,109 | −0,092 |
| ORB30_RR1_TS4h | 1741 | 49,3 | −0,011 | **−0,103** | −0,195 | −3,99 | −0,104 | −0,102 |
| ORB30_RR2_SESS | 1734 | 38,0 | +0,016 | **−0,076** | −0,167 | −2,31 | −0,108 | −0,044 |
| ORB30_RR2_TS4h | 1741 | 36,9 | +0,010 | **−0,081** | −0,173 | −2,46 | −0,106 | −0,057 |
| ORB30_RR3_SESS | 1734 | 34,5 | +0,016 | **−0,076** | −0,168 | −2,03 | −0,137 | −0,015 |
| ORB30_RR3_TS4h | 1741 | 33,4 | +0,023 | **−0,069** | −0,161 | −1,79 | −0,123 | −0,015 |
| ORB60_RR1_SESS | 458 | 51,1 | +0,017 | **−0,068** | −0,153 | −1,69 | −0,037 | −0,099 |
| ORB60_RR1_TS4h | 460 | 50,0 | +0,003 | **−0,082** | −0,168 | −1,99 | −0,055 | −0,109 |
| ORB60_RR2_SESS | 458 | 41,3 | +0,038 | **−0,047** | −0,133 | −0,86 | −0,027 | −0,068 |
| ORB60_RR2_TS4h | 460 | 37,4 | +0,040 | **−0,045** | −0,131 | −0,78 | −0,028 | −0,062 |
| ORB60_RR3_SESS | 458 | 38,9 | +0,016 | **−0,069** | −0,154 | −1,12 | −0,043 | −0,095 |
| ORB60_RR3_TS4h | 460 | 34,6 | +0,034 | **−0,051** | −0,136 | −0,77 | −0,016 | −0,086 |

18 dari 18 sel negatif. Brutto rata-rata +0,010R (t-hari +0,51). Sel ORB60 hanya n≈460, jadi tidak ada yang
signifikan, tetapi tidak ada satu pun yang positif.

### 3.3 Ringkasan semua uji

| Uji | Setup | Sel | Sel netto<0 | Rentang netto per sel | Brutto rata-rata | Netto rata-rata | t-hari netto | t-hari brutto |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| trend M5 (beku) | 4.019 | 10 | **10** | −0,072 … −0,035 | +0,021 | −0,055 | −2,37 | +0,90 |
| ORB M5 jangkar UTC (beku) | 6.035 | 18 | **18** | −0,105 … −0,045 | +0,010 | −0,091 | −4,77 | +0,51 |
| ORB M5 jangkar jam pasar (DST) | 6.386 | 18 | **18** | −0,134 … −0,042 | +0,001 | −0,096 | −4,69 | +0,06 |
| trend M15 (skala, 4,3 th) | 8.686 | 10 | **10** | −0,092 … −0,048 | +0,000 | −0,080 | −5,33 | +0,00 |
| ORB M15 jangkar UTC (skala) | 37.898 | 18 | **18** | −0,094 … −0,055 | +0,011 | −0,073 | −8,18 | +1,22 |
| ORB M15 jangkar jam pasar (skala) | 39.617 | 18 | **18** | −0,111 … −0,073 | −0,006 | −0,089 | −9,81 | −0,65 |

* Brutto tidak pernah berbeda dari nol (|t| ≤ 1,2). Biaya 0,07–0,10R per trade yang membuat netto rugi, jadi
  **spread yang lebih murah pun tidak menyelamatkannya**: tidak ada sinyal untuk diselamatkan.
* Per kuartal: trend M5 6/6 negatif, ORB M5 6/6 (kedua jangkar), trend M15 16/18, ORB M15 18/18 (kedua jangkar).
* Per simbol: simbol terbaik di tiap uji paling tinggi t = +1,6 (XAUUSD pada ORB-UTC M5), dan hasilnya hilang
  (+0,009, t +0,1) begitu jangkar sesi digeser 1 jam. Dengan 13 simbol dan 6 uji, nilai setinggi itu normal
  secara kebetulan (setelah koreksi Bonferroni untuk 13 simbol butuh t ≈ 2,7–2,9).

### 3.4 Apakah resolusi bar mengubah hasil? (kalibrasi M1, 3,3 bulan, jendela yang sama)

| | eksekusi M1 | eksekusi M5 |
|---|---:|---:|
| trend, netto rata-rata semua sel | −0,016 | −0,015 |
| ORB jangkar UTC | −0,136 | −0,136 |
| ORB jangkar jam pasar | −0,172 | −0,172 |

Resolusi tidak berpengaruh (stop cukup lebar dibanding satu bar), sehingga hasil M5/M15 bisa dipercaya.

### 3.5 Dibanding uji lama

| | Uji lama (±35 hari efektif) | Uji ini |
|---|---|---|
| trend_h1 | 437 setup, 10/10 negatif (−0,04 … −0,09R) | **4.019** setup, 10/10 negatif (−0,035 … −0,072R) |
| ORB | 1.023 setup, satu sel "positif" ORB60_RR3_TS4h: +0,117R (n=109) | sel itu −0,051R (n=460, t-hari −0,77) di M5 dan −0,081R (n=4.283, t-hari −3,9) di M15 |

Sel yang tadinya tampak positif adalah **kebetulan sampel kecil**. Kesimpulan lama (negatif) bertahan.

## 4. Pemeriksaan bias yang dilakukan

1. **Port identik dengan modul beku** (tabel di bagian 2), di data final 13 simbol.
2. **Tidak ada look-ahead:** modul masuk di open bar berikutnya, bias H1 memakai bar H1 yang sudah selesai.
   (Berbeda dengan false-break video, tidak ada filter berdasarkan apa yang terjadi di bar pemicu.)
3. **Resolusi:** M1 = M5 (3.4).
4. **Jangkar sesi:** UTC beku dan jam pasar mengikuti DST sama-sama negatif.
5. **Biaya:** spread bar vs lantai spread tipikal sama; 2× biaya lebih buruk; brutto ≈ 0.
6. **Stabilitas:** paruh 1 dan paruh 2 hampir semuanya negatif; hampir semua kuartal negatif.
7. **Tidak ada pemilihan sel, simbol, atau periode.** Semua sel dan simbol dilaporkan.

**Penjaga yang saya tambahkan (di luar modul beku).** Modul asli mengambil "bar M1 berikutnya" berapa pun
jaraknya. Bila sinyal jatuh tepat sebelum jeda harian 17:00–18:00 New York atau akhir pekan, bar berikutnya
datang 1 jam+ kemudian di harga lain, entry yang tak mungkin dieksekusi. Penjaga menolak entry yang bar
berikutnya terlambat lebih dari 3 bar. Dampaknya kecil: 26 dari 4.045 kandidat trend (0,6%); pada ORB yang
ditolak hanyalah kandidat di bar terakhir sesi UTC musim panas (21:00 UTC = awal jeda).

## 5. Temuan data yang berguna untuk riset berikutnya

* **Waktu server = New York + 7 jam, mengikuti DST AS.** Loader lama memakai satu offset sehingga data musim
  panas bergeser 1 jam; `scripts/long_data.py` memperbaikinya untuk data baru.
* **Jeda harian 1 jam** pada 17:00–18:00 New York (semua simbol yang diperiksa). Posisi yang masih terbuka
  melewatinya, dan bar pertama setelahnya bisa gap.
* **Nama simbol broker berbeda:** `DE40` di proyek = `DE30` di broker. `long_data.py` kini mencoba alias dari
  `config/symbols.yaml`.
* **Batas riwayat MT5** (100.000 bar per timeframe) membuat M1 hanya ±3,3 bulan dan M5 ±17 bulan.

## 6. Keterbatasan (jujur)

* Hanya satu rendisi mekanis dari tiap ide (hipotesis beku). Tidak menyentuh varian lain, dengan sengaja,
  agar tidak terjebak data-mining. "Tidak ada edge pada aturan ini" ≠ "ide tren/breakout tidak mungkin berguna".
* Varian M15 adalah **parametrisasi berbeda** dari ide yang sama (bar sinyal M15, swing 20 bar M15), bukan uji
  out-of-sample dari aturan M5 yang persis sama. Tapi arah dan besar hasilnya konsisten dengan M5.
* Yang tidak dimodelkan: slippage, komisi/swap, news blackout. Pada trend, stop yang kena gap dihitung tepat
  −1R (sedikit optimis). Semua ini hanya memperburuk hasil, tidak membalik tandanya.
* Sampel M5 17 bulan mencakup satu rezim pasar; M15 4,3 tahun mencakup beberapa rezim dan hasilnya sama.

## 7. Kesimpulan

* `trend_h1` dan `orb` **tidak boleh diintegrasikan ke bot**. Tidak ada keunggulan yang terukur, bahkan sebelum
  biaya.
* Bersama temuan sebelumnya (false break, inside bar, dan pullback dari video tidak punya edge; lihat
  `docs/analisis_video_astronacci.md` bagian 7), tiga keluarga ide yang diuji dengan metode jujur sama-sama nihil.
* Bot demo tetap berjalan dengan `quick_scalp` (satu-satunya strategi aktif). Hasilnya dipantau lewat statistik
  trade nyata di akun demo, bukan lewat klaim backtest.

## Cara mengulang

```powershell
# 1) unduh data (butuh terminal MT5 terbuka; ±20-40 menit karena H1 tiap simbol diunduh lambat dari broker)
.venv\Scripts\python.exe scripts\long_data.py --out long13.pkl
# 2) validasi port + kalibrasi M1, aturan beku M5, varian M15 (kedua jangkar ORB)
.venv\Scripts\python.exe scripts\trend_orb_long_backtest.py --data long13.pkl --runs validate,m1,m5,m15 --anchor both
```
