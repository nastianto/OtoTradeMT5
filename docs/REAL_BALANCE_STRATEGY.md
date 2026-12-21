# Strategi Berbasis Saldo Real yang Ada — Keputusan & Rencana

Dokumen ini menyiapkan strategi berdasarkan saldo akun yang benar-benar
terhubung dan seluruh hasil riset item 4 sejauh ini. Riset terisolasi;
tidak ada perubahan config live selain mode paper yang memang sudah jalan.

## 1. Keadaan saat ini (terverifikasi)

- Akun terhubung: **USD standar, equity/balance 11.26 USD**,
  trade_mode=2 (REAL), login 92045776 @ FinexBisnisSolusi-Real.
- Server backend **berjalan dalam mode paper dan sudah di-resume**:
  `paused=false`, `can_trade=true`, `EXECUTION_MODE=paper`,
  `ALLOW_LIVE=false`. Paper tidak pernah memanggil `order_send`.
- Sizing paper memakai override lot-minimum (`paper_min_lot_override`)
  agar forward-test simulasi bisa jalan pada saldo sekecil ini;
  jalur demo/live tetap menolak risiko di atas hard cap 3%.

## 2. Matematika saldo real 11.26 USD (lot minimum broker 0.01)

Pip value diukur live dari `trade_tick_value/trade_tick_size` broker.
Risiko lot minimum pada SL minimum config per simbol:

| Simbol | Pip value /lot | SL min | Risiko 0.01 lot @SL min | % equity | Lolos hard cap 3%? |
|---|---|---|---|---|---|
| EURUSD | 10.00 USD | 5 pip | 0.50 USD | 4.4% | tidak |
| GBPUSD | 10.00 USD | 5 pip | 0.50 USD | 4.4% | tidak |
| USDJPY | 6.21 USD | 5 pip | 0.31 USD | 2.8% | ya (di dalam cap) |
| XAUUSD | 100.00 USD | 8 pip | 8.00 USD | 71.0% | tidak |
| AUDUSD | 10.00 USD | 5 pip | 0.50 USD | 4.4% | tidak |
| USDCAD | 7.03 USD | 5 pip | 0.35 USD | 3.1% | tidak (tipis) |
| NZDUSD | 10.00 USD | 5 pip | 0.50 USD | 4.4% | tidak |
| EURJPY | 6.21 USD | 5 pip | 0.31 USD | 2.8% | ya |
| GBPJPY | 6.21 USD | 5 pip | 0.31 USD | 2.8% | ya |
| XAGUSD | 1.00 USD | 8 pip | 0.08 USD | 0.7% | ya, bahkan dalam grade B |
| US500 | 50.00 USD | 5 pt | 2.50 USD | 22.2% | tidak |
| US30 | 5.00 USD | 8 pt | 0.40 USD | 3.6% | tidak |
| DE40 | 25.00 USD | 5 pt | 1.25 USD | 11.1% | tidak |

Pada SL yang lebih realistis (8 pip untuk major), EURUSD menjadi
0.80 USD = **7.1%** equity. Kesimpulan matematisnya tidak berubah:

- Trading **real** pada saldo ini hanya mungkin secara ukuran pada
  USDJPY/EURJPY/GBPJPY (2.8% > budget grade A 1.5% tetapi di dalam
  hard cap 3%) dan XAGUSD (0.7%). Simbol lain tertolak sizing.
- Itu pun hanya layak bila strateginya terbukti ber-EV positif —
  dan di bawah ini tidak ada yang terbukti.

## 3. Bukti angka dari seluruh riset item 4

| Strategi | Sampel | EV setelah biaya | Putusan angka |
|---|---|---|---|
| Scalping 6 tahap (walk-forward 50k) | 67 trade (<100) | −0.246R/trade | tidak konklusif, condong negatif |
| Audit ekskursi kohort A (setup penuh) | 67 | barrier −0.228R (12m) | filter arah tidak menambah nilai |
| Exit grid scalping (semua sel) | 67/entry | seluruh sel negatif | trigger tidak layak apa adanya |
| Tren H1 pullback (grid 10 sel) | 438 setup | semua sel −0.039R s.d. −0.095R | tidak layak apa adanya |
| ORB asli (M1, 18 sel) | 1023 setup | mayoritas negatif; hanya ORB60 sebagian positif | hipotesis saja |
| ORB60 RR3 TS4h validasi M5 panjang | 716 trade | +0.028R; biaya 2× −0.072R; tanpa GBPJPY −0.045R | **TIDAK LAYAK** (validasi belum lolos biaya ganda & konsentrasi satu simbol) |

Tidak ada strategi dengan EV positif yang tahan biaya ganda dan
tersebar merata. Karena itu "mengoptimalkan profit" dengan menyalakan
real sekarang berarti mengoptimalkan kerugian yang diharapkan.

## 4. Strategi yang disiapkan (urutan berbasis angka)

### Jalur yang berjalan sekarang — paper forward-test
- Bot paper terpasang **sudah resumed** dengan skema saldo real
  (lot minimum paper). Ini mengumpulkan sampel forward nyata tanpa
  risiko uang: entry hanya lewat gate tahap 1–6 yang ada.
- Kriteria lanjut paper: tidak ada perubahan parameter; keputusan
  dievaluasi dari data forward itu sendiri (≥200 trade paper,
  EV>0 setelah biaya dan biaya ganda, max drawdown terkendali),
  bukan dari backtest ini.

### Satu-satunya hipotesis kandidat — ORB60 hanya sebagai uji forward terisolasi
- ORB60 RR3 TS4h adalah satu-satunya sel positif, tetapi validasinya
  gagal dua uji ketahanan (biaya 2× negatif; tanpa GBPJPY negatif).
  Statusnya: **hipotesis ditolak untuk live, boleh diuji forward-paper
  terisolasi** bila owner mau data tambahan, dengan kriteria lolos
  yang sama: n≥200 forward, EV>0 pada biaya normal DAN ganda,
  EV>0 juga tanpa simbol terbaiknya, dan tidak bergantung satu bulan.
- Tidak diintegrasikan ke bot live pada tahap ini.

### Syarat aktivasi real (checklist eksplisit, belum terpenuhi)
1. Akun cent terhubung (USC ±1126 untuk uang yang sama) **atau**
   deposit hingga ≥ ±200 USD pada akun standar — sehingga lot
   minimum berada dalam budget grade, bukan sekadar hard cap.
2. Satu strategi lulus kriteria forward-paper di atas pada data di
   luar jendela riset ini.
3. Owner secara eksplisit mengaktifkan `EXECUTION_MODE=live` dan
   `ALLOW_LIVE=true` dengan memahami bahwa guard saat ini sengaja
   memblokir akun real selama keduanya false.
4. SL/TP server-side, kill-switch, dan batas harian terpasang
   (semuanya sudah ada di kode) diverifikasi sekali jalan paper.

## 5. Rekomendasi berbasis angka

**Jangan trading real dengan saldo USD 11.26 saat ini.** Jalankan
paper forward-test yang sudah berjalan, kumpulkan sampel di luar
jendela riset, dan hanya pertimbangkan real setelah akun cent/deposit
memadai **dan** satu strategi lulus kriteria forward di atas.
Memaksimalkan profit pada bukti saat ini berarti *tidak* mempertaruhkan
7% saldo per posisi pada strategi ber-EV negatif.

## 6. Keputusan owner 2026-12-07: tidak memakai akun cent

Owner memutuskan **tidak memakai akun cent** dan meminta trading
dilanjutkan pada akun dan saldo yang ada. Konsekuensinya dicatat apa
adanya:

- Trading dilanjutkan pada akun USD standar yang terhubung dalam
  **mode paper** (sudah di-resume; `can_trade=true`). Sizing paper
  memakai saldo akun sebenarnya dengan override lot-minimum khusus
  paper, sehingga tidak perlu akun cent untuk forward-test simulasi.
- **Trading real tidak dinyalakan**: `ALLOW_LIVE=false` dipertahankan.
  Guard akun real tetap memblokir demo/live; mode paper tidak pernah
  memanggil `order_send`.
- Pemeriksaan terakhir pada hari yang sama menunjukkan saldo akun
  USD standar tersebut terbaca **0.26 USD** (sebelumnya pada hari yang
  sama terukur 11.26 USD; tidak ada posisi terbuka saat pemeriksaan
  terakhir). Dengan saldo sebesar itu trading real dalam ukuran apa
  pun yang masuk akal tidak mungkin, dan keputusan ini tidak mengubah
  kesimpulan di atas.
- Bila owner kelak mengaktifkan real sendiri pada akun standar ini,
  satu-satunya simbol yang lot minimumnya masuk hard cap 3% pada SL
  minimum config adalah USDJPY, EURJPY, GBPJPY (±2.8%) dan XAGUSD
  (0.7%); simbol lain akan tertolak sizing secara otomatis. Aktivasi
  real tetap memerlukan bukti EV forward positif yang sampai hari ini
  belum ada pada strategi mana pun yang diuji.
