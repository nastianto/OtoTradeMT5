# Perbaikan data `r_multiple` (21 Des 2026)

Ringkasan: nilai **R** (hasil trade dibagi risiko awal) di database salah untuk 112 dari 272 trade tertutup. Penyebabnya
dua hal yang berbeda, dan keduanya sudah dibereskan. **Profit, status, volume, harga masuk/keluar, serta penanda menang/kalah
tidak berubah sama sekali.** Yang berubah hanya `risk_amount` (13 trade) dan `r_multiple` (112 trade) serta salinannya di
tabel memori belajar `trade_memory` (111 baris).

## 1. Gejala

- Dashboard menampilkan rata-rata R yang janggal: scalp XAUUSD yang menang tercatat hanya `+0,03R`, sedangkan satu kekalahan
  penuh (#348) tercatat `-0,10R`, padahal kekalahan penuh seharusnya mendekati `-1,00R`.
- Sebagian besar trade era awal (30 Nov - 2 Des) menunjukkan `R = 0,00` walau profit/rugi jelas tidak nol.

## 2. Akar masalah

| # | Kelompok | Sebab | Dampak |
|---|---|---|---|
| 1 | 11 trade scalp XAUUSD, id 338-348 (16 Des) | `trade_tick_value` broker untuk CFD logam melaporkan nilai yang salah. `risk_amount` tersimpan sekitar **10x** terlalu besar (rasio 9,2-11,8x). Penyebabnya sudah diperbaiki 17 Des di `mt5_client.calibrated_tick_value` (dibandingkan dengan `order_calc_profit`), tetapi baris lama tidak ikut dikoreksi. | R terlalu kecil sekitar 10x |
| 2 | Sekitar 99 trade era LLM (30 Nov - 2 Des) | `r_multiple` tidak pernah dihitung (tersimpan `0,0`) walau `risk_amount` ada. Hanya trade yang ditutup 2-3 Des yang punya R. | R = 0 palsu |
| 3 | 2 trade dengan `risk_amount = 0` dan profit tidak nol | id 113 (GBPUSD, ditutup kill switch; rencana tanpa SL, dipakai kolom `sl`) dan id 337 (`demo_force_entry`, SL rencana diketahui). | R tidak bisa dihitung |

`trade_memory` menyimpan salinan `r_multiple` dan `context.risk_amount` yang sama salahnya (271 baris, 111 di antaranya perlu koreksi).

## 3. Cara memperbaiki

Skrip: `scripts/repair_r_multiple.py` (tes: `tests/test_repair_r_multiple.py`, 9 tes lulus).

- **Aman secara bawaan:** tanpa argumen hanya *dry-run* (laporan). `--apply` baru menulis.
- **Menolak jalan saat server hidup** (port 8010 diperiksa, opsi `--port`), karena database dibuka server.
- **Cadangan otomatis** lewat API backup SQLite sebelum menulis; perubahan ditulis dalam satu transaksi (`BEGIN IMMEDIATE`).
- **Log tiap baris yang berubah** ke CSV, dan **uji idempotensi** di akhir (menjalankan ulang = 0 perubahan).
- Aturan deterministik:
  1. Nilai P&L per satuan harga per lot tiap simbol *diturunkan dari P&L nyata* (median dari `profit / (selisih harga x volume)`);
     simbol dengan kurang dari 3 sampel atau sebaran lebih dari 5% tidak dipakai untuk deteksi.
  2. Risiko berbasis SL = `|entry - SL rencana| x volume x nilai per satuan harga`.
  3. `risk_amount` diganti hanya bila selisihnya dengan risiko berbasis SL >= 5x atau <= 0,2x. Selisih kecil (mis. 1,5x karena
     pembulatan lot minimum) tidak disentuh.
  4. `risk_amount = 0` dengan profit tidak nol: diturunkan dari SL rencana (atau kolom `sl`), SL harus di sisi rugi.
  5. `r_multiple = round(profit / risk_amount, 2)`, definisi yang sama dengan `execution._finalize`.
  6. Baris `trade_memory` dipasangkan ke trade lewat (simbol, arah, entry, profit; urutan waktu bila kembar), lalu disamakan.

Dijalankan 21 Des 2026 09:53 dengan server mati:

| Berkas | Lokasi |
|---|---|
| Cadangan sebelum perbaikan | `data\ototrade.db.bak-prer-20261221-095309` |
| Log baris yang berubah (223 baris) | `data\repair_r_multiple-20261221-095310.csv` |

## 4. Hasil

Scalp XAUUSD #338-348 (risiko dan R, lama -> baru):

| id | risiko ($) | R |
|---:|---|---|
| 338 | 88,52 -> 9,12 | +0,03 -> **+0,25** |
| 339 | 85,83 -> 8,65 | +0,03 -> **+0,28** |
| 340 | 85,83 -> 7,25 | +0,00 -> **+0,03** |
| 341 | 82,15 -> 7,69 | +0,04 -> **+0,38** |
| 342 | 74,41 -> 7,63 | +0,03 -> **+0,26** |
| 343 | 67,71 -> 6,33 | +0,04 -> **+0,38** |
| 344 | 67,11 -> 6,54 | +0,03 -> **+0,33** |
| 345 | 67,11 -> 7,30 | +0,02 -> **+0,19** |
| 346 | 53,72 -> 5,16 | +0,00 -> **+0,03** |
| 347 | 42,69 -> 4,25 | +0,00 -> **-0,00** |
| 348 | 40,81 -> 4,11 | -0,10 -> **-1,00** |

Dua baris tanpa risiko: #113 risiko 0 -> 1,54 (R **-0,45**); #337 risiko 0 -> 1,68 (R **-0,20**).

Rata-rata R gaya dashboard (hanya R tidak nol), sebelum -> sesudah:

| Kelompok | Sebelum | Sesudah |
|---|---:|---:|
| Era LLM (n = 246 sesudah koreksi) | -0,101 | **+0,102** |
| Scalp cepat (`quick_scalp`) | -0,081 | **-0,032** |
| `demo_force_entry` | 0 | **-0,200** |

Verifikasi mandiri setelah menulis (baca-saja): `PRAGMA integrity_check` = ok (juga pada cadangan); 272 trade utuh; 0 baris dengan
`r != round(profit/risk, 2)`; 0 baris dengan profit tidak nol tetapi R = 0 (hanya #347 yang membulat ke 0,00); 0 baris risiko 0 dengan
profit tidak nol; 0 selisih antara `trade_memory` dan trade pasangannya.

## 5. Yang perlu dibaca dengan benar

- **Ini koreksi pencatatan, bukan perbaikan strategi.** Scalp cepat setelah koreksi: 25 trade, 18 menang (72%), 7 kalah. Rata-rata R
  menang `+0,207`, rata-rata R kalah `-0,644`, rasio hadiah:risiko sekitar **0,32 : 1**. Dengan rasio itu titik impas win rate
  sekitar 76%, jadi 72% masih sedikit di bawah impas (rata-rata R `-0,032`). Ini sejalan dengan kesimpulan sebelumnya: tidak ada
  keunggulan statistik yang terbukti.
- **Tidak mengubah keputusan trading.** Gerbang risiko memakai win rate, urutan menang/kalah, dan batas risiko, bukan `avg_r`. `avg_r`
  muncul sebagai informasi (statistik dashboard, teks pelajaran, dan konteks yang dibaca agen). Teks pelajaran per simbol kini memuat
  nilai yang benar; contoh: EURJPY `avgR -0,01 -> +0,12`, XAUUSD `-0,10 -> -0,05`.
- **Snapshot pengetahuan sudah diperbarui** (versi tetap 131, `avg_r` global `-0,04 -> +0,07`). Server melakukannya sendiri saat
  start; kali ini terjadi lebih awal karena `tests/test_core.py` memanggil `learning.maybe_refresh` ke database yang sama. Tidak ada
  tabel lain yang berubah (jumlah baris semua tabel sama dengan cadangan).

## 6. Memeriksa ulang dan membatalkan

Periksa bahwa tidak ada lagi yang perlu diperbaiki (server mati; hasil yang benar: 0 perubahan):

```powershell
.\.venv\Scripts\python.exe scripts\repair_r_multiple.py
```

Membatalkan (hanya bila server mati; semua trade/riwayat yang ditulis SESUDAH 21 Des 09:53 ikut hilang):

```powershell
Remove-Item data\ototrade.db-wal, data\ototrade.db-shm -ErrorAction SilentlyContinue
Copy-Item data\ototrade.db.bak-prer-20261221-095309 data\ototrade.db -Force
```

Kalibrasi tick value 17 Des berlaku untuk trade berikutnya (belum ada trade baru sejak itu, server mati), jadi masalah #1 tidak
seharusnya terulang. Skrip ini aman dijalankan ulang bila suatu saat ada data yang salah skala lagi: ia hanya menyentuh baris yang
melewati ambang di atas.
