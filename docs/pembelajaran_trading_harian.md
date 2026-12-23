# Pembelajaran trading harian: audit, laboratorium uji, dan cara kerjanya

Ditulis 2026-12-23. Menjawab permintaan: "lakukan trading harian untuk menguji strategi, improve skill scalping, pelajari pola dan gerakan harga,
uji indikator tunggal dan gabungan, pelajari setiap transaksi dan jadikan skill/knowledge, cari formulasi yang paling menguntungkan".

## 1. Ringkasan jujur

* **Trading harian sudah berjalan sendiri** di akun demo (auto-eksekusi aktif). Saya tidak mengirim order apa pun; semua transaksi dibuat bot.
* Bot hanya menghasilkan ~7 trade per hari dengan hasil per trade yang sangat bervariasi (SD sekitar $3). Dengan jumlah itu, **tidak mungkin
  membedakan puluhan indikator lewat trade nyata saja**: butuh ribuan trade per indikator. Karena itu pengujian indikator dilakukan lewat
  **trade bayangan** (laboratorium) pada setiap bar M1 semua simbol, dengan biaya spread nyata dan aturan keluar yang sama dengan bot.
* **Hasil sampai sekarang (riwayat 2026-09-12 s/d 2026-12-22): tidak ada satu pun dari 90 varian yang untung setelah biaya**
  (0 dari 90; Reality Check p = 1.000). Keunggulan mentah aturan masuk (R bruto, tanpa spread) berkisar -0.056 s/d +0.056R (median -0.001R; pada model keluar
  bot sekitar -0.03 s/d +0.01R), sedangkan biaya spread pada model keluar bot sekitar 0.037R per trade. Ini konsisten dengan tiga studi sebelumnya (video Astronacci, trend harian,
  turnamen 25 indikator).
* Pembuktian yang sah hanya datang dari **data forward** (sejak 2026-12-23 00:00 UTC): data yang belum ada saat aturan dirancang. Vonis
  "terbukti" butuh >= 20 hari, >= 300 trade per varian, dan lolos nilai kritis Reality Check seluruh keluarga 90 varian. Perkiraan jujur:
  besar kemungkinan hasilnya tetap "tidak ada formula yang untung"; itu tetap jawaban yang berguna, bukan kegagalan.
* **Tidak ada perubahan pada bot.** Satu-satunya perubahan konfigurasi hari ini adalah kunci laba harian $10 yang sudah Anda setujui.

## 2. Audit "memori trade" bawaan bot

Bot sudah punya modul belajar (`backend/app/learning.py`, tabel `trade_memory`). Hasil audit pada 282 trade tersimpan:

| temuan | angka |
|---|---|
| Dasar penilaian | win rate (bukan expectancy), 60 trade terakhir per simbol, minimal 3-4 trade |
| Daya prediksi skor memori terhadap hasil (korelasi Spearman dengan R) | semua trade +0.030 (p 0.68, n 282); quick_scalp -0.284 (p 0.13, n 36) |
| Pengaruh nyata pada quick_scalp | skor memori kosmetik (grade dikunci "B"); yang bekerja hanya jeda 120 menit setelah >= 3 loss beruntun per simbol |
| Campur strategi | trade formula lama (246) ikut menilai simbol yang kini dipakai quick_scalp |
| Ambang "simbol panas" | win rate 60%, padahal win rate impas quick_scalp sekitar 72% (rata-rata menang $1.18 vs kalah $3.08) |

Kesimpulan: modul itu tidak menambah keunggulan; jangan dijadikan dasar keputusan masuk. Tidak saya ubah.

## 3. Laboratorium forward (`scripts/scalp_lab.py`)

* **90 varian** = 30 aturan masuk x 3 model keluar: 11 indikator tunggal (EMA cross, RSI7, Stochastic, MACD, Bollinger fade dan squeeze,
  Donchian, engulfing, pin bar, Supertrend M5, PSAR M5), aturan bot sekarang, 7 tunggal + filter tren M5, dan 11 gabungan (ADX, RSI, Stochastic,
  MACD, tren H1, Supertrend, overlap sesi, konfluensi ketat, fade ekstrem). Plus kontrol entri acak (bukan hipotesis).
* **Dibekukan sebelum ada data forward** (hash kode dicatat di `data/lab/state.json`); bila kode aturan berubah, lab memperingatkan.
* **Diuji dulu**: kausalitas (tidak mengintip masa depan), kecocokan simulator dengan backtest lama (XAUUSD 2,059 trade identik, selisih R = 0),
  data acak murni (tidak menemukan keunggulan palsu: 0 dari 10 replikasi pada 70 hari dan 20 hari), keunggulan yang ditanam (momentum dan
  mean-reversion terdeteksi), jalur forward (ledger idempoten) dan transisi ledger kosong ke berisi.
* **Rentang konservatif-optimistis**: bila SL dan TP sama-sama tersentuh dalam satu bar M1, urutannya tidak diketahui. Simulator memakai SL dulu
  (konservatif) dan juga mencatat batas optimistis (TP dulu). Autopsi trade nyata menunjukkan hasil nyata cenderung di sisi lebih baik.
* Keluaran: `docs/lab_scalping.md` (laporan), `docs/skill_scalping.md` (skill/pengetahuan yang sudah teruji), `data/lab/knowledge.json`
  (data mesin; kolom `approved_for_bot` hanya diisi manusia), `data/lab/ledger_forward_daily.csv` (bukti forward, baris lama tidak pernah ditimpa).

## 4. Autopsi setiap transaksi (`scripts/trade_autopsy.py`)

Setiap trade quick_scalp yang tertutup dibedah dengan bar M1: MFE/MAE, apakah level kunci tercapai, apa yang terjadi 15 menit sesudah keluar,
kondisi saat sinyal, dan kecocokan dengan simulator. Hasil: `docs/belajar_dari_transaksi.md` dan `docs/hasil_belajar/autopsi_trade.csv`.
Temuan 36 trade pertama: 18 TP penuh, 7 kunci profit kecil, 5 time stop, 6 SL penuh; kerugian terutama dari sedikit SL penuh (lot minimum emas
membuat satu SL = $3.5-$7.7); tidak ada kondisi sinyal yang andal membedakan menang/kalah (sampel terlalu kecil untuk menurunkan filter).

## 5. Cara menjalankan

```powershell
.venv\Scripts\python.exe scripts\scalp_lab.py --daily      # tarik bar M1 -> autopsi -> simulasi 90 varian -> laporan (+/- 1 menit)
.venv\Scripts\python.exe scripts\scalp_lab.py --selftest   # uji mandiri (+/- 45 detik)
.venv\Scripts\python.exe scripts\scalp_lab.py --parity     # cocokkan dengan quick_scalp_backtest.py
```

Jalankan sesudah pukul 21:00 UTC (04:00 WIB) agar hari itu terhitung selesai. Hanya membaca MT5 (tidak mengirim order); berjalan dengan prioritas
rendah. Satu hari baru masuk ledger forward bila bar terakhir simbol itu sudah melewati pukul 20:31 UTC pada hari tersebut.

### Tugas terjadwal (disetujui dan dipasang 2026-12-23)

Windows Task Scheduler: tugas **OtoTrade Lab Harian**, setiap hari pukul **04:30 WIB (21:30 UTC)**, menjalankan `scripts\lab_harian.ps1`, yang memanggil
`scalp_lab.py --daily`.

* Hanya berjalan saat Anda masuk (login) ke Windows; bila terlewat, dijalankan begitu komputer tersedia lagi (`StartWhenAvailable`). Batas 30 menit,
  satu proses pada satu waktu, prioritas rendah.
* **MT5 harus sudah berjalan.** Bila terminal MT5 mati, lab melewati pembaruan data dan mencatatnya di log; lab TIDAK menyalakan MT5 sendiri
  (agar tidak melawan file kontrol server di Desktop).
* Log: `data\lab\daily.log` (dirotasi pada 512 KB). Baris terakhir `=== selesai: kode keluar 0 ===` berarti sukses.
* Hasil: `docs\lab_scalping.md` (vonis tiap varian), `docs\skill_scalping.md` (skill/pengetahuan), `docs\belajar_dari_transaksi.md` (autopsi trade).
* Uji manual: `Start-ScheduledTask -TaskName "OtoTrade Lab Harian"`. Matikan sementara: `Disable-ScheduledTask -TaskName "OtoTrade Lab Harian"`.
  Hapus: `Unregister-ScheduledTask -TaskName "OtoTrade Lab Harian" -Confirm:$false`.

## 6. Pola dari sumber luar (video, buku, kursus): `scripts/pola_luar.py`

Pola yang dipelajari dari luar tidak langsung dipercaya. Alurnya sama dengan lab: aturan dirumuskan persis dari sumbernya dan dibekukan sebelum hasil
dilihat (hash kode tercatat di `data/lab/pola_luar_state.json`), diuji pada riwayat M5 (sekitar 17 bulan) dan M1 (sekitar 3 bulan, jalur tepat) dengan biaya
spread nyata dan kontrol entri acak, lalu dicatat forward setiap hari lewat `scalp_lab.py --daily`. Ringkasannya masuk otomatis ke `docs/skill_scalping.md`
bagian 6.

* **P01 (video "Strategi Scalping Cuma Pakai 1 Candle 4 Jam", 2026-12-08): tidak terbukti.** Area = high/low candle 4 jam pertama hari New York; candle M5
  close di luar lalu close kembali di dalam; masuk berlawanan dengan tembusan, SL di ekstrem tembusan, TP 2R. Riwayat: 7509 trade M5, R bersih -0.14R
  (t -7.9); M1 jalur tepat -0.11R (t -2.4); selisih terhadap entri acak nol, jadi kerugian = biaya spread. Rincian: `docs/pola_luar.md`. Forward mulai
  hari New York 2026-12-23. Tidak dipakai bot.

```powershell
.venv\Scripts\python.exe scripts\pola_luar.py --status     # area 4 jam hari ini dan status pola per simbol (baca-saja; bukan sinyal bot)
.venv\Scripts\python.exe scripts\pola_luar.py --history    # hitung ulang riwayat dan laporan
.venv\Scripts\python.exe scripts\pola_luar.py --selftest   # uji mandiri
```

## 7. Yang sengaja belum dilakukan

* Tidak ada perubahan aturan masuk/keluar, risiko, atau kode bot. Perubahan hanya setelah vonis `terbukti` di data forward DAN persetujuan Anda.
* Setiap push ke GitHub (repositori publik) diaudit dulu isinya.
* Opsi lanjutan (butuh restart bot, hanya bila tidak ada posisi terbuka dan Anda setuju): "gerbang pengetahuan" yang hanya mencatat (tanpa memblokir)
  apa yang akan dikatakan lab pada setiap sinyal bot, untuk membandingkan dengan hasil nyata.
