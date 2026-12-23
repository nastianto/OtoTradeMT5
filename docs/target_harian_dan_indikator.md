# Target harian $10: apa yang bisa dijamin, dan indikator mana yang benar-benar untung

Tanggal: 2026-12-22 | Akun demo (saldo awal hari sekitar $4,998) | Skrip: `scripts/daily_target_analysis.py`, `scripts/indicator_tournament.py`
Laporan rinci turnamen indikator: [`turnamen_indikator.md`](turnamen_indikator.md) dan [`hasil_turnamen/ringkasan.csv`](hasil_turnamen/ringkasan.csv)

Permintaan: ubah skema supaya target $10 per hari **wajib** tercapai, pilih indikator yang paling banyak untung berdasarkan riset dan media daring, lalu buat algoritma yang sesuai.

## 1. Jawaban singkat

1. **Target harian tidak bisa dijamin oleh indikator atau skema apa pun.** $10 per hari adalah 0.2% saldo, sekitar +65% per tahun bila di-compound 250 hari kerja, tanpa satu hari rugi pun. Satu-satunya cara membuat target itu "wajib" adalah menambah risiko (terus trading sampai tercapai, melipatkan lot setelah rugi, mencopot SL). Di data bot sendiri skema itu memang mencapai +$10 di 57-78% hari, tetapi rata-rata harian turun dari -$0.9 menjadi -$13 sampai -$34 dan drawdown 10% terjadi hampir pasti dalam setahun (bagian 3). **Skema paksa itu tidak dibangun.**
2. **Tidak ada indikator populer yang untung setelah biaya di data broker ini.** Dari 25 konfigurasi (12 keluarga indikator, 13 simbol, H1/M15/M5) 0 untung di H1, 0 di M5, dan 1 di M15 (322 trade, t = 0.12, tidak signifikan). White Reality Check p = 0.999-1.000 di ketiga time frame (bagian 4).
3. **Cara jujur menerapkan "target $10/hari" adalah kunci laba**: berhenti membuka posisi baru setelah laba tertutup hari itu mencapai +$10, dengan batas rugi yang tetap berlaku. Ini mengamankan hasil, bukan menjamin hasil (bagian 5).

Asumsi: kata "skill" dibaca sebagai aturan/algoritma trading, bukan berkas SKILL.md untuk agen lain.

## 2. Apa kata riset dan media daring

| Temuan | Sumber |
|---|---|
| 74-89% akun CFD ritel merugi (analisis otoritas nasional, 2018); ulasan 28 penyedia CFD: 54-83% merugi, rata-rata 76% | ESMA; CMS; Babypips |
| Pedagang harian: yang konsisten untung bersih hanya segelintir (sekitar 0.3-1%), mayoritas merugi | Barber, Lee, Liu, Odean |
| Aturan teknikal FX setelah koreksi data snooping dan biaya transaksi: hanya "kadang-kadang" untung; keunggulan prediktif banyak aturan hilang oleh biaya transaksi kecil (23 pasar maju + 18 berkembang) | Zarrabi, Snaith, Coakley; Springer 2023 |
| Daftar "indikator paling untung" di media tidak berbasis uji yang bisa dipercaya. Uji milik Babypips sendiri: Bollinger -19.5% (20 trade), MACD +3.9% (110 trade), harian, "hanya ilustrasi"; pelajaran terbarunya menyatakan tidak ada indikator terbaik | Babypips |
| Sumber hasil FX yang punya bukti riset bukan indikator, tetapi premi risiko portofolio: momentum mata uang (selisih sampai 10%/tahun antara pemenang dan pecundang, sebagian dimakan biaya) dan carry (faktor carry menjelaskan sekitar 70% selisih rata-rata imbal hasil enam portofolio; premi itu kompensasi risiko di masa buruk). Horizon bulanan, banyak mata uang. Bukan alat "+$10 tiap hari" | Menkhoff dkk. 2012; Lustig, Roussanov, Verdelhan 2011 |

Resep populer di media (EMA20/50 + RSI14 + Bollinger 20,2) adalah konvensi, bukan hasil uji. Bot sendiri sudah memakai versi serupa (EMA20/50 M5, pullback ke EMA20 M1): backtest-nya 2,527 trade memberi ekspektasi -0.032R per trade (docstring `backend/app/quick_scalp.py`).

## 3. Data bot sendiri: seberapa sering +$10 per hari

Quick scalp (demo), 36 trade tertutup, hari = hari UTC, net = profit + komisi + swap:

| Hari | Trade | Menang | Kalah | Net |
|---|---|---|---|---|
| 12-16 | 11 | 9 | 2 | +11.72 |
| 12-17 | 13 | 8 | 5 | -13.16 |
| 12-18 | 1 | 1 | 0 | +0.09 |
| 12-21 | 9 | 7 | 2 | +3.08 |
| 12-22 | 2 | 0 | 2 | -6.11 |
| **Total** | 36 | 25 | 11 | **-4.38** |

- Hari yang mencapai +$10: 1 dari 5. Rata-rata -$0.88/hari, SD harian $9.40 (hampir sebesar targetnya sendiri).
- Per trade: rata-rata -$0.122 (SE 0.416, t = -0.29, CI95 -$0.94 sampai +$0.69). Menang 69% dengan rata-rata +$1.18; kalah 31% dengan rata-rata -$3.08. Win rate impas dari ukuran itu 72%, aktual 69%. Satu kalah menghapus 2.6 kemenangan.
- Untuk +$10 dari kemenangan rata-rata $1.18 dibutuhkan sekitar 9 kemenangan tanpa satu pun kalah.
- Agar 95% hari mencapai +$10 dengan SD harian $9.40, rata-rata harian harus sekitar $25 (aproksimasi normal), padahal nyatanya -$0.88.
- Statistik gabungan di dasbor (profit factor, win rate) mencakup semua trade tertutup, termasuk fase formula lama (30 Nov - 3 Des: 246 trade, +$47.86, PF 1.50). Laba fase itu 110% berasal dari satu hari (30 Nov, +$52.86); tiga hari lain total -$5.00. Itu bukan bukti keunggulan strategi yang berjalan sekarang.

### Simulasi skema (bootstrap dari 36 trade nyata, 10,000 hari per skema)

| Skema | Hari mencapai +$10 | Rata-rata/hari | Hari <= -$50 | Terburuk | Trade/hari | Lot maks | Drawdown >= $500 dalam 250 hari |
|---|---|---|---|---|---|---|---|
| Alami (bot sekarang) | 4.2% | -$0.89 | 0.0% | -$39 | 7.2 | 1x | 0.8% |
| Kunci laba +$10 (aturan bot: maks 2 kalah, 10 trade) | 7.0% | -$0.80 | 0.0% | -$15 | 5.9 | 1x | 0.1% |
| WAJIB +$10, batas rugi $150 | 56.6% | -$13.46 | 17.6% | -$156 | 112 | 1x | 100% |
| WAJIB +$10, tanpa batas rugi | 61.2% | -$33.61 | 33.0% | -$290 (plafon 600 trade) | 276 | 1x | 100% |
| Martingale x2, batas rugi $150 | 77.5% | -$13.99 | 15.1% | -$638 | 64 | 64x | 100% |

Cara membacanya: skema paksa menaikkan "hari tercapai" karena bot terus mencoba sampai kebetulan menang, lalu membayarnya di hari gagal dengan rugi jauh lebih dalam. Ini bukan kebetulan simulasi, melainkan sifat umum: **menghentikan permainan pada waktu yang dipilih tidak mengubah ekspektasi** (teorema optional stopping). Bila ekspektasi per trade negatif, semua skema berhenti-saat-menang tetap negatif; bila positif, skema paksa tidak diperlukan. Batasan: sampel hanya 36 trade (CI95 per trade mencakup nol), trade dianggap saling bebas, dan hasil bergantung pada tanda ekspektasi yang belum pasti.

## 4. Turnamen indikator (hipotesis dibekukan sebelum dijalankan)

Desain: 25 konfigurasi dari indikator yang paling sering disebut media (EMA silang 9/21, 20/50, 50/200; MACD; Supertrend 4 varian; Parabolic SAR 2; ADX/DI 2; Ichimoku; Donchian 20/55; Heikin-Ashi + EMA50; RSI14 30/70 dan 20/80; RSI2 + EMA200; Bollinger fade dan breakout; Stochastic; dua resep gabungan media). Data 13 simbol broker sendiri: H1 tersedia sejak 2011, M15 sejak 2022, M5 sejak 2025; semua simbol dinilai pada jendela bersama (tabel di bawah). Sinyal dari bar yang sudah tutup, entry di open bar berikutnya, biaya satu spread per trade (spread historis, harga = bid), swap tidak dimodelkan. M15/M5 hanya jam 07-20 UTC tanpa bawa posisi semalam. Hasil dalam satuan ATR14 per trade. Koreksi multiple testing: White Reality Check (25 percobaan per time frame) ditambah pemisahan penemuan/validasi 60/40.

Validasi mesin uji sebelum dipakai (`--selftest`, lulus): data acak murni tidak menghasilkan pemenang (0 dari 8 seed ditolak), momentum dan balik-arah yang ditanam terdeteksi (RC p = 0.000 dan 0.035), dan sinyal yang sengaja mengintip bar depan langsung terlihat sebagai keuntungan palsu (bukti jalur jujur tidak bocor).

| Time frame | Rentang (minggu) | Konfigurasi net > 0 | Terbaik menurut net | Rata-rata gross / biaya (ATR) | Reality Check p |
|---|---|---|---|---|---|
| H1 | 2014-06 sampai 2026-12 (656) | 0 dari 25 | Supertrend 10x3: -0.005 (t = -0.11) | +0.012 / 0.105 | 1.000 |
| M15 | 2022-10 sampai 2026-12 (218) | 1 dari 25 | Tren EMA + pullback RSI, 322 trade: +0.027 (t = +0.12) | +0.017 / 0.153 | 0.999 |
| M5 | 2025-07 sampai 2026-12 (74) | 0 dari 25 | EMA 50/200: -0.043 (t = -0.30) | +0.014 / 0.225 | 1.000 |

- **Gross hampir nol, biaya yang menentukan.** Rata-rata keunggulan sebelum biaya +0.01 sampai +0.02 ATR per trade, sedangkan biaya 0.10 (H1) sampai 0.23 (M5) ATR. Keluarga terbaik (Supertrend H1: gross +0.072 vs biaya 0.100) hanya menutup sekitar 72% biayanya; konfigurasi terbaik (Supertrend 10x3) sekitar 95%.
- **Keluarga paling sedikit rugi:** H1 Supertrend (-0.028), EMA silang (-0.056), Ichimoku (-0.058). **Paling rugi:** RSI balik arah (-0.186), Stochastic (-0.147), Donchian (-0.121), Bollinger (-0.115). Di H1 dan M15 strategi mengikuti tren lebih baik daripada balik-arah, tetapi keduanya masih di bawah biaya.
- **Win rate tinggi menipu:** RSI/Bollinger fade menang 58-62% namun net -0.15 sampai -0.30 ATR per trade, pola yang sama dengan quick scalp (menang kecil sering, kalah besar jarang).
- **Resep gabungan media** (tren EMA + pullback RSI, tren + Bollinger + RSI): net per trade H1 -0.070, M15 -0.052, M5 -0.110.
- **Validasi:** hanya satu konfigurasi yang melewati t = 2 di paruh penemuan (Tren EMA + pullback RSI di H1, 191 trade, t = 2.06) dan ia berbalik negatif di paruh validasi (t = -1.70). Tidak ada konfigurasi yang positif signifikan di validasi (t validasi tertinggi 1.20).
- **Daya uji:** keunggulan bersih sekitar 0.08-0.11 ATR per trade (median MDE, daya 80%) akan terlihat; jadi "tidak ada pemenang" adalah hasil yang bermakna, bukan sekadar kurang data. Keunggulan lebih kecil dari itu tidak bisa dibedakan dari nol.

**Khusus XAUUSD** (simbol utama bot; satu-satunya yang lolos gerbang biaya, spread hanya 0.04-0.12 ATR): Reality Check pada emas saja p = 0.575 (H1), 0.229 (M15), 0.043 (M5). Angka 0.043 di M5 hanya karena satu konfigurasi dengan 11 trade; tanpa konfigurasi di bawah 50 trade p = 0.898 (aturan 50 trade ditambahkan setelah hasil pertama terlihat, dan kedua p-value dilaporkan). Di H1, 13 konfigurasi berlaba, dan pada tujuh konfigurasi tren bersampel memadai (EMA, Donchian, Supertrend) laba hanya datang dari sisi long, sedangkan sisi short rugi (contoh EMA 50/200: long +1.88 vs short -0.53 ATR per trade): itu naiknya harga emas 2014-2026, bukan ketepatan sinyal. Petunjuk terkuat, Donchian 55 di M15 (1,641 trade, net +0.29 ATR, t = 2.02, long dan short sama-sama positif), tidak lolos koreksi (p = 0.225) dan belum bisa disebut keunggulan.

Keterbatasan: hanya parameter baku dari media (bukan semua kombinasi); biaya hanya spread (tanpa slippage), swap tidak dimodelkan sehingga hasil strategi yang menahan lama sedikit terlalu bagus; jendela M5 hanya 74 minggu; hasil mengatakan "tidak ada bukti keunggulan", bukan "terbukti tidak mungkin".

## 5. Skema yang diusulkan (aman, bukan paksa)

| Elemen | Nilai | Catatan |
|---|---|---|
| Kunci laba harian | `max_daily_profit_pct: 0.002` di `config/risk.yaml` (0.2% x saldo awal hari, sekitar $10.00) | Pemeriksaan `daily_profit_lock` di `backend/app/risk.py` (baris 337-347): bila laba tertutup hari UTC itu >= batas, tidak ada entry baru ("berhenti hari ini"). Posisi terbuka tetap berjalan sampai TP/SL. Sekarang nilainya 0.04 (sekitar $200), jadi praktis tidak pernah memicu. |
| Batas rugi efektif | `max_losses_per_day: 2` (sudah ada) | Dengan rata-rata kalah -$3.08 (terbesar -$3.54) batas ini sekitar -$6 sampai -$7 per hari; `max_daily_loss_pct: 0.03` ($150) hanya jaring pengaman terakhir. |
| Konfigurasi mati | `daily_target_r: 2.0` | Tidak dibaca kode mana pun di `backend/app`; angka itu tidak menegakkan apa-apa. Sebaiknya dihapus atau dihubungkan ke kunci laba agar tidak menyesatkan. |
| Tidak dilakukan | trade sampai target, lot naik setelah rugi, mencopot SL, melonggarkan batas rugi | Lihat bagian 3. |

Dampak yang perlu dipahami: kunci +$10 membatasi hari baik dan tidak membuat hari buruk lebih baik. Selama ekspektasi per trade nol atau negatif, pembatasan itu tidak merugikan secara ekspektasi (simulasi: -$0.80 per hari dengan kunci vs -$0.89 tanpa kunci, selisih kecil), tetapi juga tidak menciptakan laba. Konfigurasi dibaca ulang lewat `POST /api/config/reload` bila server menyala, atau otomatis saat server dinyalakan.

## 6. Cara mengulang

```
.venv\Scripts\python.exe scripts\daily_target_analysis.py --strategy quick_scalp
.venv\Scripts\python.exe scripts\indicator_tournament.py --selftest
.venv\Scripts\python.exe scripts\indicator_tournament.py --data long13.pkl --tfs H1,M15,M5
```

`long13.pkl` (sekitar 245 MB, tidak ikut repo) dibuat dengan `scripts/long_data.py --out long13.pkl` saat MT5 terbuka. Semua skrip baca-saja, berjalan dengan prioritas rendah, dan tidak menyentuh jalur trading.

## Sumber

- ESMA, keputusan intervensi produk CFD 2018: https://www.esma.europa.eu/sites/default/files/library/esma35-43-1135_notice_of_pi_decisions_on_cfds_and_binary_options.pdf
- CMS, ringkasan langkah ESMA/FCA: https://cms.law/en/gbr/regulatory-news/esma-fca-measures-on-the-provision-of-contracts-for-differences-and-binary-options-to-retail-investors-in-the-eu
- Babypips, ulasan penyedia CFD: https://www.babypips.com/news/almost-80-percent-of-retail-traders-are-unprofitable
- Barber, Lee, Liu, Odean, Day Trading Skill: https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf
- Zarrabi, Snaith, Coakley, FX technical trading rules can be profitable sometimes: https://repository.essex.ac.uk/18805/
- Springer 2023, aturan teknikal di 41 pasar: https://link.springer.com/10.1007/s11408-023-00433-2
- Babypips, uji indikator tunggal: https://www.babypips.com/learn/forex/what-is-the-most-profitable-indicator
- Babypips, indikator terbaik: https://www.babypips.com/learn/forex/best-technical-indicator-forex
- Menkhoff, Sarno, Schmeling, Schrimpf, Currency momentum strategies (2012): https://openaccess.city.ac.uk/3296
- Lustig, Roussanov, Verdelhan, Common risk factors in currency markets (2011): https://nber.org/papers/w14082
