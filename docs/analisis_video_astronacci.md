# Analisis Video: Astronacci – Home Study Workshop (Prof. Gema Goeyardi)

Sumber: folder Google Drive "Prof. Gema Goeyardi". Isinya dua video:

| File | Durasi | Topik |
|---|---|---|
| Chapter 1.mp4 (2016) | 55,8 menit | Basic Technical Analysis Method (Dow Theory dan price action) |
| Chapter 7.mp4 (2018) | 33,9 menit | Chart Pattern (reversal dan continuation) |

**Cara analisis:**
- Audio ditranskrip otomatis dengan Whisper large-v3.
- Satu gambar layar diambil setiap 45 detik: 75 frame untuk Ch.1 dan 46 frame untuk Ch.7.

**Keterbatasan:**
- Transkrip mesin bisa salah dengar nama. Contoh: "Munahesa Homa" seharusnya Munehisa Homma, "Steve Nielsen" seharusnya Steve Nison.
- Ada sekitar 40 detik pada Ch.7 (17:38–18:14) yang tidak tertranskrip. Isinya contoh double top AUDJPY dan dibaca dari gambar.
- Chapter 2 sampai 6 tidak ada di folder. Jadi materi Fibonacci, waktu, dan strategi lengkap tidak tercakup.

**Hasil akhir (21 Des 2026):** setup mekanik dari video (false break, inside bar, pullback) **tidak punya keunggulan** setelah backtest yang jujur di data broker 10 tahun. Lihat bagian 7. Bagian 5 dan 6 dipertahankan sebagai catatan proses; kesimpulan false break di bagian 6 salah karena bias melihat masa depan dan sudah dikoreksi. Tidak ada strategi baru yang dipasang ke bot.

---

## 1. Ringkasan Chapter 1 – Basic Technical Analysis Method

**Kerangka "4 dimensi" Astronacci:**

| Dimensi | Pertanyaan | Alat |
|---|---|---|
| Why | Dana ditaruh di pasar/aset apa (saham, emas, obligasi, forex) | Makroekonomi |
| What | Instrumen apa yang dibeli (sektor, emiten, pasangan mata uang) | Fundamental (valuasi) |
| Where | Di harga berapa masuk | Price action (naked chart) – **fokus workshop** |
| When | Kapan masuk | Analisis waktu (bab lain) |

**Tiga prinsip Dow Theory yang diajarkan:**
1. **Market moves in trend.** Jangan masuk sebelum tahu arah trend. Trend dianggap berjalan terus seperti bola menggelinding, sampai ada bukti patah.
2. **History repeats itself.** Pola berulang karena *fear & greed* trader selalu sama. Contoh: rising wedge di BBRI berulang dan selalu diikuti penurunan.
3. **Market action discounts everything.** Grafik adalah informasi paling real-time. Berita yang sampai ke publik dianggap sudah "kedaluwarsa".

**Jenis chart:**
- Line chart hanya memakai harga close.
- Bar chart dan candlestick memakai OHLC.
- Peringatan: warna candle bisa memengaruhi psikologi. Pembicara sering memakai bar chart agar lebih netral.
- Kumpulan harga *open* bulanan bisa menjadi support.

**Struktur trend, inti materi:**
- **Pola "cangkul":**
  - Badan cangkul = *primary trend*.
  - Kepala cangkul = *secondary trend* (koreksi).
  - Riak di dalamnya = *minor trend*.
- **Lima formasi dasar:**
  - cangkul bullish dan cangkul bearish;
  - *mirror* (zigzag lanjutan, AB = CD) bullish dan mirror bearish;
  - sideways (supply sama dengan demand, sulit ditradingkan, biasanya diikuti ledakan harga).
- **Aturan menarik garis:** hubungkan swing high dan swing low yang sudah valid. Setiap garis harus "berisi anak" (ada minor swing di dalamnya). Pakai hanya dua derajat, jangan tiga.
- **Swing high valid** bila bar berikutnya menembus low bar puncak ("atap rumah"). Bila bar berikutnya *inside bar*, swing baru valid saat *mother candle* ditembus. Swing high dan swing low inilah yang menjadi support dan resistance.
- **Cara entry:**
  - Ikuti badan cangkul, jangan kontrarian.
  - Masuk di minor trend saat koreksi (secondary) selesai: *buy on weakness*, selama tidak menembus kaki/swing low sebelumnya. Kaki itu berfungsi sebagai "pagar".
  - Sisakan ruang kosong di kanan chart, karena tugas analis memetakan arah berikutnya, bukan bercerita tentang masa lalu.
- **Time frame standar: daily.** Multi time frame dibahas di bab lain.
- **Contoh XAUUSD H1 saat NFP (1 April dan 6 Mei 2016):**
  - Sebelum rilis berita, struktur sudah terbentuk: double top lalu break untuk turun; false break lalu tembus puncak untuk naik.
  - Dipakai sebagai "bukti" bahwa grafik mendahului berita.

## 2. Ringkasan Chapter 7 – Chart Pattern

**Pembagian pola:**
- **Reversal:**
  - double top (M) dan rising wedge: dari bull ke bear;
  - double bottom (W) dan falling wedge: dari bear ke bull.
- **Continuation:** pennant, flag, dan wedge yang muncul di kepala cangkul (secondary reaction).

**Aturan tiap pola:**

| Pola | Ciri | Entry | Target | Stop loss |
|---|---|---|---|---|
| Double top | Puncak ke-2 menembus sedikit puncak ke-1 (false break; di H1/H4 sekitar 20–30 pips), lalu masuk lagi | Sell setelah candle merah false break, saat bar berikutnya menembus low candle itu | Neckline (TP sebagian), lalu jarak puncak ke neckline diproyeksikan ke bawah | Di atas puncak, sehingga SL kecil dan target besar |
| Double bottom | Kebalikan double top (sering setelah orang cut loss di support) | Buy saat false break ke bawah kembali masuk | TP1 sedikit di atas neckline, lalu tinggi pola diproyeksikan ke atas | Di bawah bottom |
| Rising wedge | Dua trendline mengerucut naik, 2–3 puncak | Sell saat false breakout ke atas lalu masuk lagi. Bisa digabung inside bar: entry saat mother candle ditembus | Minimal kaki awal wedge | Di atas puncak false break |
| Falling wedge | Mengerucut turun | Buy saat trendline atas ditembus | Puncak awal wedge (contoh emas: sekitar 170 pips) | Swing low terakhir atau ujung wedge |
| Pennant | Segitiga di kepala cangkul, hanya **3 gerakan (A-B-C)**; kalau 5 gerakan namanya triangle | Saat break searah trend | Panjang tiang (titik awal ke A) diproyeksikan dari titik break | Swing terakhir |
| Flag | Kanal sejajar, gerakan pendek dan rata, miring melawan trend | Saat break searah trend | Panjang "pegangan" diproyeksikan dari titik break (mirip ABCD) | Swing low/high terakhir terdekat; pilih yang risikonya paling kecil |

**Pesan utama Ch.7:**
- Entry, SL, dan TP berbeda untuk tiap pola dan ditentukan objektif dari struktur. Bukan "berapa persen" atau "berapa pips" yang tetap.
- Contoh dipakai: AUDJPY H4, XAUUSD H4, TLKM, USDIDR (pennant yang menurut Astronacci jadi dasar prediksi USDIDR ke 14.000), dan JSX weekly.

---

## 3. Evaluasi Kritis

**Kekuatan:**
- Materinya adalah fondasi price action klasik yang benar dan runtut: Dow Theory, struktur swing, false break, dan measured move.
- Aturan swing high/low dan "garis harus berisi anak" memberi definisi struktur yang **bisa dikodekan**, tidak murni subjektif.
- Penekanan pada SL di struktur (kecil) dan TP terukur (besar) menghasilkan **rasio reward:risk lebih dari 1**. Ini prinsip manajemen risiko yang sehat.

**Kelemahan dan hal yang perlu diwaspadai:**
- **Semua bukti adalah contoh pilihan, dilihat setelah kejadian.** Tidak ada statistik: berapa kali pola gagal, win rate, atau expectancy. Contohnya:
  - NFP disebut "bisa diprediksi";
  - BBRI disebut "akan ke Rp20.000";
  - pola disebut "magic".
- **Klaim "berita sudah kedaluwarsa"** dan "tidak perlu lagi berita" berlebihan. Rilis data seperti NFP tetap memicu volatilitas ekstrem, dan spread melebar.
- **Penentuan pola tetap subjektif:** garis mana yang ditarik, kapan wedge dianggap valid, dan berapa toleransi false break. Dua analis bisa menggambar berbeda.
- **Sideways diakui sulit ditradingkan**, tetapi tidak ada aturan objektif untuk mendeteksinya.
- Ini materi pemasaran kursus. Bab "when" (waktu/astro-Fibonacci) yang menjadi ciri khas Astronacci tidak ada di dua video ini.

## 4. Relevansi untuk OtoTrade MT5

Perbandingan dengan temuan backtest quick scalp kita (2.527 trade, M1, Sep–Des 2026):

| Aspek | Quick scalp OtoTrade sekarang | Ajaran video |
|---|---|---|
| Arah | Trend M5 (EMA20/50) | Primary trend dari struktur swing (higher low / lower high) |
| Entry | Pullback ke EMA20 di M1 + candle konfirmasi | Minor swing di akhir secondary, false break, inside bar/mother candle break |
| Stop loss | 1,2×ATR (jauh) | Di balik swing atau struktur terdekat (dekat) |
| Take profit | 0,35×ATR (dekat) | Measured move: neckline, tinggi pola, panjang tiang |
| Reward:risk | Sekitar 0,3:1, butuh WR sekitar 78–80% | Lebih dari 1:1 |
| Hasil | WR 73,8%, expectancy −0,03R; **tidak ada edge** | Belum teruji secara statistik |

**Pelajaran yang bisa diambil:**
1. **Masalah utama quick scalp kita adalah rasio reward:risk terbalik.** Video ini menekankan kebalikannya: SL di struktur yang dekat dan TP terukur yang jauh. Ide ini **layak diuji**, bukan langsung dipakai.
2. **Definisi swing high/low dari video bisa dikodekan langsung** (bar berikutnya menembus low/high bar puncak, atau inside bar sampai mother candle ditembus). Ini bisa menggantikan EMA sebagai penentu trend dan titik SL.
3. **Setup paling mudah dikodekan dan diuji:**
   - **false break** di swing high/low (double top/bottom) dengan SL di balik ekstrem;
   - **inside bar break** searah trend.
   Keduanya punya aturan entry dan SL yang jelas.
4. **Jangan mengadopsi klaim "berita tidak perlu".** Filter berita dan blackout rollover di OtoTrade tetap dipertahankan.

## 5. Hasil Backtest Awal (20 Des 2026) – DIGANTIKAN oleh bagian 6

> Peringatan: kesimpulan bagian ini ("tidak ada setup yang layak") dibuat dengan simulasi yang masuk **setelah candle breakout tutup**, bukan saat level ditembus seperti ajaran video. Itu membuat semua setup tampak rugi. Lihat koreksi di bagian 6.

Skrip: `scripts/structure_backtest.py`. Hasil lengkap: `data/structure_backtest_results.csv`.

**Data:** M1 broker 4 Sep – 16 Des 2026, 9 simbol, sama dengan data baseline quick scalp.

**Aturan yang diuji:**
- **Swing:** sesuai aturan video. Swing high sah bila low bar puncak ditembus; inside bar menunggu sampai mother candle ditembus. Swing high dan low bergantian.
- **Setup:**
  - `fb`: false break double top/bottom; entry saat low/high candle false break ditembus.
  - `pb`: swing low lebih tinggi terkonfirmasi dalam struktur HH+HL, atau kebalikannya.
  - `ib`: inside bar searah struktur; entry saat mother candle ditembus.
- **Stop loss:** di struktur (swing atau ekstrem candle).
- **Target:** 1,5R, 2R, atau *measured move* (`mm`).
- **Eksekusi:** spread nyata, entry di open M1 berikutnya, jam sesi 07–20 UTC.
- **Kombinasi:** 3 timeframe × 3 setup × 3 target = 27 kombinasi.

**Hasil ringkas (expectancy per trade, setelah spread):**

| Setup | M5 | M15 | H1 |
|---|---|---|---|
| False break (double top/bottom) | −0,11 s/d −0,12R | −0,06 s/d −0,11R | −0,09 s/d −0,12R |
| Pullback akhir koreksi (cangkul) | −0,12 s/d −0,14R | −0,04 s/d −0,07R | −0,03 s/d −0,07R |
| Inside bar searah trend | −0,06 s/d −0,08R | −0,02 s/d −0,04R | −0,02R (1,5R/2R), **+0,19R (mm)** |

Pembanding: quick scalp aktif sekarang −0,03R/trade.

**Kesimpulan backtest:**
- **Setup andalan video, false break double top/bottom, rugi di semua timeframe.** Rasio R:R yang bagus tidak menolong, karena win rate hanya 33–40%.
- **Semua setup di M5 lebih buruk dari quick scalp sekarang.** Biaya spread terlalu besar dibanding jarak SL struktur yang pendek.
- **Satu varian positif, H1 inside bar dengan target measured move: +0,19R, n=263, t=1,7.** Tapi hasil ini **tidak kokoh**:
  - 5 trade terbesar menyumbang 45,7R dari total 50,2R;
  - Oktober negatif (−0,33R);
  - jadi negatif di M30 (−0,11R) dan H2 (−0,07R);
  - turun ke +0,05R bila semua jam dipakai;
  - turun ke sekitar 0 dengan target tetap 1R atau 1,25R.
  
  Dengan 27 kombinasi diuji, satu hasil t≈1,7 wajar muncul karena kebetulan.
- **Tidak ada setup dari video yang layak dipasang ke bot.** Klaim di video tidak terbukti pada data broker 3,5 bulan ini.
- **Yang bisa dipantau:** H1 inside bar + measured move. Uji ulang di data yang lebih panjang (lebih dari 1 tahun H1) sebelum dipertimbangkan.

## 6. Koreksi dan Uji Data Panjang (21 Des 2026) – hasil "entry di break" DIGANTIKAN oleh bagian 7

> Peringatan: baris "di break" pada tabel di bawah (termasuk **false break +0,05 s/d +0,09R**) memakai filter yang melihat masa depan: sinyal dibuang bila bar breakout yang sama juga menyentuh SL. Hasil yang benar ada di bagian 7 dan **negatif**. Bagian ini dipertahankan sebagai catatan proses, jangan dipakai untuk keputusan.

Skrip: `scripts/structure_backtest_h1_long.py` (dijalankan dengan `--shift 42` pada cache lama).

**Dua koreksi metode:**
1. **Titik masuk.** Uji awal masuk di open bar setelah candle breakout tutup (di H1 bisa terlambat sampai 59 menit). Ajaran video masuk saat level ditembus (buy/sell stop). Sekarang disimulasikan masuk di level (atau di open bila gap).
2. **Offset waktu.** Cache H1/M15/M5 sempat bergeser 42 jam karena diunduh saat pasar tutup, sehingga filter jam 07–20 UTC salah. Sudah dikoreksi dengan mencocokkan ke data M1. Pengunduhan berikutnya memakai cadangan GMT+2 bila tick basi (juga ditambal di `quick_scalp_backtest.py`).

**Data:** H1 10 tahun (Okt 2016–Des 2026), M15 4 tahun (Sep 2022–), M5 1,3 tahun (Jul 2025–), 9 simbol. Spread nyata (minimal spread tipikal), sesi 07–20 UTC, SL di struktur, target measured move, parameter tidak dioptimasi.

**Aturan bar yang sama (SL dan TP tersentuh di satu bar) tidak material:** eksekusi di M1, M5, M15, dan H1 memberi hasil hampir identik pada periode yang sama (inside bar +0,19R di semua resolusi).

**Expectancy per trade setelah spread** (rentang = SL-dulu sampai TP-dulu di H1):

| Setup | Entry | H1 (10 th) | M15 (4 th) | M5 (1,3 th) |
|---|---|---|---|---|
| Inside bar | setelah candle tutup | −0,06 s/d −0,08R | −0,06R | −0,05R |
| Inside bar | **di break** | +0,01 s/d +0,03R (t 0,7–2,2) | +0,01R (t 0,5–0,8) | +0,02R (t 0,6) |
| False break | setelah candle tutup | −0,04 s/d −0,07R | −0,03 s/d −0,04R | −0,06R |
| False break | **di break** | **+0,05 s/d +0,08R (t 5,0–7,3)** | **+0,07 s/d +0,09R (t 4,5–5,4)** | +0,03R (t 1,0) |
| Pullback akhir koreksi | setelah candle tutup | −0,07 s/d −0,08R | −0,03R | −0,04R |

**Inside bar:** tidak punya keunggulan. Hasil +0,19R di periode 3,5 bulan pertama hanyalah periode yang bagus. Dalam 10 tahun hasilnya sekitar nol, dan hilang bila ada slippage 0,25–0,5× spread.

**False break (double top/bottom) dengan entry di break, satu-satunya yang konsisten positif:**
- H1 positif di 9 dari 11 tahun dan 31 dari 41 kuartal. M15 positif di 16 dari 18 kuartal. Delapan dari 9 simbol positif (NZDUSD −0,01R).
- Tahan perubahan parameter (M15): TP 1R/1,5R/2R = +0,072/+0,081/+0,090R; hold 6/24 bar = +0,082/+0,089R; semua jam = +0,063R; tanpa XAUUSD = +0,073R.
- **Slippage entry stop** (kali spread tipikal): H1 +0,061 → +0,048 (0,25×) → +0,036 (0,5×) → +0,014R (1×, t 1,4). M15 +0,076 → +0,062 → +0,050 → +0,028R (1×, t 1,8).
- Dengan TP tetap 1R (tanpa ekor kemenangan besar) hasilnya tetap +0,072R, win rate 53,6%. Pada target measured move, 2% trade terbesar menyumbang sebagian besar laba (M15: 333R dari 399R).

**Catatan kehati-hatian:**
- Simbol sebagian besar pasangan USD dan saling berkorelasi, jadi nilai t (4–7) melebih-lebihkan signifikansi. Sampel independen efektif lebih kecil.
- Edge kecil (+0,05–0,08R per trade; sekitar +0,03R bila slippage setengah spread).
- Asumsi simulasi: fill tepat di level (kecuali gap), tanpa swap, spread tidak melebar saat breakout. Belum ada uji maju (walk-forward) maupun uji demo.

**Kesimpulan koreksi (DIBATALKAN oleh bagian 7):**
- ~~False break dengan entry di break layak diuji di demo.~~ Tidak benar: keunggulan itu berasal dari filter yang melihat masa depan.
- Yang tetap berlaku dari bagian ini: entry di candle setelah breakout tutup memang rugi, offset waktu cache 42 jam sudah dikoreksi, dan aturan "SL/TP di bar yang sama" tidak material.

## 7. Koreksi Kedua: Bias Melihat Masa Depan (21 Des 2026) – KESIMPULAN AKHIR

Skrip: `scripts/structure_backtest_bias_check.py` (memakai `tf_signals(..., strict=True, keep_both=True)` dan `simulate(..., both="sim")`).

**Masalahnya.** Pada uji "entry di break" (bagian 6), sinyal dibuang bila bar breakout yang sama juga menyentuh level SL (ekstrem candle false break). Order stop sungguhan akan **terisi lalu langsung kena SL**, jadi filter itu menyaring berdasarkan apa yang terjadi sesudah order dipasang. Itu melihat masa depan dan membuat hasil tampak positif.

- 13–15% sinyal false break (3.249–3.961 dari ±25.000) dan 12–17% sinyal inside bar termasuk kategori ini.
- **Verifikasi urutan di data M1** (false break + inside bar, 136 sinyal kategori ini di jendela 3,5 bulan): pemicu tersentuh lebih dulu pada **65%** (order terisi lalu kena SL, −1R), level SL lebih dulu pada 33% (order seharusnya batal), menit yang sama 2%.
- Batas pesimis (semua kasus ini dihitung rugi) pada false break: −0,07R (M15), −0,12R (M5), −0,04R (M1).

**Perbaikan** (semuanya bisa dijalankan live tanpa melihat masa depan):
1. Sinyal kategori ini tetap dihitung dan diurutkan di data halus (M15/M5/M1): level SL tersentuh sebelum pemicu → order dibatalkan; sesudahnya → terisi lalu kena SL.
2. ATR untuk filter jarak SL diambil saat order dipasang, bukan dari bar pemicu.
3. Order batal bila level SL tersentuh sebelum terisi di bar mana pun.

**Expectancy per trade setelah spread** (SL-dulu / heuristik arah candle / TP-dulu untuk kasus satu bar halus yang sama; di M1 ketiganya identik):

| Setup | Resolusi (periode) | Sebelum koreksi (bias) | Setelah koreksi |
|---|---|---|---|
| False break | H1 (10 th) | +0,059R | −0,093 / **−0,054** / (+0,073)\* |
| False break | M15 (4 th) | +0,074R | −0,049 / **−0,039** / −0,018R (t −3,3 / −2,6 / −1,2) |
| False break | M5 (1,3 th) | +0,022R | −0,092 / **−0,087** / −0,084R (t ≈ −3,4) |
| False break | M1 (3,5 bln) | +0,068R | **−0,006R** (n=344, t −0,1) |
| Inside bar | H1 (10 th) | +0,010R | −0,124 / **−0,056** / (+0,020)\* |
| Inside bar | M15 (4 th) | +0,009R | −0,068 / **−0,057** / −0,044R |
| Inside bar | M5 (1,3 th) | +0,026R | −0,043 / **−0,037** / −0,034R |
| Inside bar | M1 (3,5 bln) | +0,231R | +0,187R (n=253, t 2,2) |

\* Di H1 satu bar tidak bisa diurai lebih halus, dan "TP-dulu" sama dengan membuang semua kasus ambigu (bias lama), jadi angka itu tidak bermakna.

**Inside bar di M1 (+0,19R)** hanya terjadi di jendela 3,5 bulan itu. Jendela M5 yang lebih panjang (1,3 tahun, memuat jendela yang sama) memberi −0,04R, jadi itu periode yang kebetulan bagus.

**Kesimpulan akhir:**
- **False break tidak punya keunggulan** setelah dihitung jujur. Pada resolusi paling halus: M5 −0,09R (t −3,4), M15 −0,04R (t −2,6), M1 ≈ 0. Keunggulan kotornya kira-kira sama dengan biaya spread.
- **Inside bar tidak punya keunggulan** (−0,04 s/d −0,06R di M5/M15/H1). **Pullback** sudah negatif sejak awal.
- **Tidak ada satu pun dari tiga setup mekanik dari video yang layak dipasang ke bot.** Rencana "false break sebagai strategi demo terpisah" **dibatalkan**; tidak ada kode strategi yang ditambahkan ke backend, dan bot tidak diubah atau di-restart.
- Batasan: yang diuji adalah versi mekanis (swing, false break, inside bar sesuai aturan video, SL di ekstrem candle, target measured move). Penarikan garis dan pengenalan pola secara visual oleh analis, yang subjektif, tidak teruji. SL yang lebih lebar atau parameter lain sengaja tidak dicari, agar tidak memburu parameter pada data yang sama.

**Pelajaran untuk backtest berikutnya:**
1. Setiap filter harus bisa dihitung saat order dipasang. Jangan menyaring sinyal berdasarkan hasil bar pemicu atau bar sesudahnya.
2. Hasil +0,05R dengan t = 5–7 pada simbol yang saling berkorelasi tidak boleh dipercaya sebelum model eksekusi (urutan intrabar, pembatalan order, slippage) diverifikasi di data yang paling halus.
3. Bandingkan beberapa resolusi eksekusi. Hasil yang berubah banyak saat resolusi diperhalus adalah tanda ada bias di model.
