# Backtest Walk-Forward Data Nyata MT5 — OtoTrade MT5

Run: 2026-12-06T16:35:14.728385+00:00 | Akun terhubung saat pull: login 92045776 @ FinexBisnisSolusi-Real, currency USD (standard), trade_mode 2.

> **TIDAK KONKLUSIF:** trade varian baseline A kurang dari 100 (`n` lihat tabel). Angka di bawah dilaporkan apa adanya; **jangan mengklaim edge apa pun** dari hasil ini.

## Preregistrasi varian (dibekukan sebelum run penuh)

| Varian | TP1 | TP2 | Time stop | Hard stop | Skor min | Keterangan |
|---|---|---|---|---|---|---|
| A_baseline | 0.7R (50%) | 1.4R | 12m | 20m | 60 | Baseline terpasang: TP1 0.7R/50%, TP2 1.4R, time stop 12m. |
| B_tp05_11_ts15 | 0.5R (50%) | 1.1R | 15m | 20m | 60 | TP1 0.5R/50%, TP2 1.1R, time stop 15m (hard 20m); sisanya baseline. |
| C_gradeA_only | 0.7R (50%) | 1.4R | 12m | 20m | 75 | Hanya grade A (skor >=75); parameter baseline A selain itu. |

Parameter tidak diubah setelah melihat hasil. BE 0.5R+buffer 0.5pip, trailing setelah 1.0R dengan 1.1×ATR M5 (hanya maju), dan hard stop 20 menit sama di ketiga varian kecuali yang tertulis di tabel.

## Metodologi (kausal, tanpa look-ahead)

- Data: `copy_rates_from_pos` via `MT5Client.rates` (M5 dan M1) per simbol aktif di config, diminta 50000 bar per TF; bila panggilan besar terpotong/kosong, dilanjutkan bertahap dengan `start_pos` (chunk 25000) tanpa melebihi batas praktis terminal, lalu digabung dan dideduplikasi.
- Simbol aktif di `config/symbols.yaml`: **13** (EURUSD, GBPUSD, USDJPY, XAUUSD, AUDUSD, USDCAD, NZDUSD, EURJPY, GBPJPY, XAGUSD, US500, US30, DE40). Catatan: brief tugas menyebut 14 simbol, tetapi config aktif berisi 13 — yang ditarik adalah 13 ini.
- Kadence: setiap bar M1 **tertutup** berpola trigger (morning/evening star, engulfing).
- Tahap 1–5 dievaluasi dengan fungsi `scalping` yang sama seperti live, hanya dari bar tertutup (H1 terakhir selesai diturunkan dari M5; M5 terakhir selesai; M1 sampai bar trigger). Indikator trailing dari modul `indicators`. Memory dinetralkan (sampel 0 → 5) untuk walk-forward murni.
- Entry pada **open bar M1 berikutnya**. SL = 1.2×ATR M5 di-clamp rentang config simbol dan ≥2.2×spread. Satu posisi per simbol (sinyal selama jendela 20 bar dilewati).
- Manajemen per bar M1: SL/TP intrabar (SL dulu, konservatif), partial di TP1 intrabar, BE/trailing pada close bar, time/hard stop pada close bar. Biaya = spread_pips/sl_pips.
- Spread per keputusan: kolom `spread` per bar dari `copy_rates` yang sama pada bar M5 terakhir selesai (fallback: snapshot `symbol_info`). Koreksi kualitas data: snapshot `symbol_info` yang ditarik hari Minggu (pasar tutup) terbukti membeku lebar dan tidak representatif historis (mis. GBPJPY snapshot 204 poin vs median historis per bar 14 poin; GBPUSD 38 vs 6), sehingga snapshot hanya ditabelkan sebagai referensi dan kolom historis dipakai untuk gate/biaya. Ini koreksi sumber data, bukan perubahan parameter varian.
- Sizing lot **tidak** disimulasikan: akun terhubung USD standar sehingga sizing live tetap menolak min-lot pada equity kecil. Hasil di sini adalah R per trade, bukan simulasi saldo.

## Cakupan data

| Simbol | TF | Diminta | Aktual | Bar pertama | Bar terakhir |
|---|---|---|---|---|---|
| EURUSD | M5 | 50000 | 50000 | 2026-03-26T18:40:00+00:00 | 2026-12-04T23:55:00+00:00 |
| EURUSD | M1 | 50000 | 50000 | 2026-10-15T17:34:00+00:00 | 2026-12-04T23:58:00+00:00 |
| GBPUSD | M5 | 50000 | 50000 | 2026-03-26T18:35:00+00:00 | 2026-12-04T23:55:00+00:00 |
| GBPUSD | M1 | 50000 | 50000 | 2026-10-15T17:29:00+00:00 | 2026-12-04T23:58:00+00:00 |
| USDJPY | M5 | 50000 | 50000 | 2026-03-26T18:35:00+00:00 | 2026-12-04T23:55:00+00:00 |
| USDJPY | M1 | 50000 | 50000 | 2026-10-15T17:31:00+00:00 | 2026-12-04T23:58:00+00:00 |
| XAUUSD | M5 | 50000 | 50000 | 2026-03-24T05:50:00+00:00 | 2026-12-04T23:50:00+00:00 |
| XAUUSD | M1 | 50000 | 50000 | 2026-10-15T08:45:00+00:00 | 2026-12-04T23:54:00+00:00 |
| AUDUSD | M5 | 50000 | 50000 | 2026-03-26T18:30:00+00:00 | 2026-12-04T23:55:00+00:00 |
| AUDUSD | M1 | 50000 | 50000 | 2026-10-15T17:37:00+00:00 | 2026-12-04T23:58:00+00:00 |
| USDCAD | M5 | 50000 | 50000 | 2026-03-26T18:35:00+00:00 | 2026-12-04T23:55:00+00:00 |
| USDCAD | M1 | 50000 | 50000 | 2026-10-15T17:32:00+00:00 | 2026-12-04T23:58:00+00:00 |
| NZDUSD | M5 | 50000 | 50000 | 2026-03-26T18:40:00+00:00 | 2026-12-04T23:55:00+00:00 |
| NZDUSD | M1 | 50000 | 50000 | 2026-10-15T17:20:00+00:00 | 2026-12-04T23:58:00+00:00 |
| EURJPY | M5 | 50000 | 50000 | 2026-03-26T18:30:00+00:00 | 2026-12-04T23:55:00+00:00 |
| EURJPY | M1 | 50000 | 50000 | 2026-10-15T17:32:00+00:00 | 2026-12-04T23:58:00+00:00 |
| GBPJPY | M5 | 50000 | 50000 | 2026-03-26T18:30:00+00:00 | 2026-12-04T23:55:00+00:00 |
| GBPJPY | M1 | 50000 | 50000 | 2026-10-15T17:40:00+00:00 | 2026-12-04T23:58:00+00:00 |
| XAGUSD | M5 | 50000 | 50000 | 2026-03-24T05:50:00+00:00 | 2026-12-04T23:50:00+00:00 |
| XAGUSD | M1 | 50000 | 50000 | 2026-10-15T08:45:00+00:00 | 2026-12-04T23:54:00+00:00 |
| US500 | M5 | 50000 | 50000 | 2026-03-25T10:15:00+00:00 | 2026-12-04T23:55:00+00:00 |
| US500 | M1 | 50000 | 50000 | 2026-10-15T10:16:00+00:00 | 2026-12-04T23:58:00+00:00 |
| US30 | M5 | 50000 | 50000 | 2026-03-25T10:20:00+00:00 | 2026-12-04T23:55:00+00:00 |
| US30 | M1 | 50000 | 50000 | 2026-10-15T10:12:00+00:00 | 2026-12-04T23:58:00+00:00 |
| DE40 | M5 | 50000 | 50000 | 2026-03-20T17:45:00+00:00 | 2026-12-04T23:55:00+00:00 |
| DE40 | M1 | 50000 | 50000 | 2026-10-15T10:12:00+00:00 | 2026-12-04T23:58:00+00:00 |

Spread snapshot `symbol_info` saat pull (referensi saja; gate/biaya memakai kolom spread historis per bar):

| Simbol | Spread poin | Point | Tick value | Tick size | Vol min |
|---|---|---|---|---|---|
| EURUSD | 14.0 | 1e-05 | 1.0 | 1e-05 | 0.01 |
| GBPUSD | 38.0 | 1e-05 | 1.0 | 1e-05 | 0.01 |
| USDJPY | 46.0 | 0.001 | 0.6221652595362379 | 0.001 | 0.01 |
| XAUUSD | 30.0 | 0.01 | 10.0 | 0.01 | 0.01 |
| AUDUSD | 30.0 | 1e-05 | 1.0 | 1e-05 | 0.01 |
| USDCAD | 50.0 | 1e-05 | 0.7024642445699515 | 1e-05 | 0.01 |
| NZDUSD | 34.0 | 1e-05 | 1.0 | 1e-05 | 0.01 |
| EURJPY | 52.0 | 0.001 | 0.6221652595362379 | 0.001 | 0.01 |
| GBPJPY | 204.0 | 0.001 | 0.6221652595362379 | 0.001 | 0.01 |
| XAGUSD | 21.0 | 0.001 | 0.1 | 0.001 | 0.01 |
| US500 | 110.0 | 0.01 | 0.5 | 0.01 | 0.01 |
| US30 | 513.0 | 0.01 | 0.05 | 0.01 | 0.01 |
| DE40 | 902.0 | 0.01 | 0.25 | 0.01 | 0.01 |

## Hasil per varian

| Varian | Trade | Win rate | Avg R | EV setelah biaya | Total R | Max DD (R) | Skor terfilter |
|---|---|---|---|---|---|---|---|
| A_baseline | 67 | 32.8% (22/45) | -0.246157 | -0.246157 | -16.4926 | 18.6194 | 0 |
| B_tp05_11_ts15 | 67 | 43.3% (29/38) | -0.224041 | -0.224041 | -15.0107 | 17.4897 | 0 |
| C_gradeA_only | 67 | 32.8% (22/45) | -0.246157 | -0.246157 | -16.4926 | 18.6194 | 0 |

### A_baseline

- Avg gross sebelum biaya: -0.031991R | Partial tercapai: 16 | BE tercapai: 23
- Alasan keluar: {"be_exit": 6, "hard_time_stop": 2, "sl": 10, "time_stop": 42, "tp_final": 5, "trailing_exit": 2}

Per simbol:

| Simbol | n | Win rate | Avg R | Total R |
|---|---|---|---|---|
| AUDUSD | 9 | 11.1% | -0.434175 | -3.9076 |
| EURJPY | 3 | 0.0% | -0.852313 | -2.5569 |
| EURUSD | 10 | 60.0% | -0.023215 | -0.2322 |
| GBPJPY | 4 | 50.0% | -0.360052 | -1.4402 |
| GBPUSD | 5 | 20.0% | -0.164 | -0.82 |
| NZDUSD | 14 | 21.4% | -0.319917 | -4.4788 |
| US30 | 1 | 0.0% | -0.284214 | -0.2842 |
| USDCAD | 11 | 36.4% | -0.078182 | -0.86 |
| USDJPY | 5 | 20.0% | -0.495653 | -2.4783 |
| XAGUSD | 4 | 100.0% | 0.419536 | 1.6781 |
| XAUUSD | 1 | 0.0% | -1.1125 | -1.1125 |

Per grade:

| Grade | n | Win rate | Avg R | Total R |
|---|---|---|---|---|
| A | 67 | 32.8% | -0.246157 | -16.4926 |

### B_tp05_11_ts15

- Avg gross sebelum biaya: -0.009874R | Partial tercapai: 29 | BE tercapai: 27
- Alasan keluar: {"be_exit": 8, "hard_time_stop": 5, "sl": 11, "time_stop": 34, "tp_final": 8, "trailing_exit": 1}

Per simbol:

| Simbol | n | Win rate | Avg R | Total R |
|---|---|---|---|---|
| AUDUSD | 9 | 22.2% | -0.335199 | -3.0168 |
| EURJPY | 3 | 33.3% | -0.55898 | -1.6769 |
| EURUSD | 10 | 60.0% | -0.086 | -0.86 |
| GBPJPY | 4 | 50.0% | -0.33826 | -1.353 |
| GBPUSD | 5 | 40.0% | -0.106 | -0.53 |
| NZDUSD | 14 | 35.7% | -0.2787 | -3.9018 |
| US30 | 1 | 0.0% | -0.04956 | -0.0496 |
| USDCAD | 11 | 54.5% | -0.053636 | -0.59 |
| USDJPY | 5 | 20.0% | -0.609653 | -3.0483 |
| XAGUSD | 4 | 100.0% | 0.282035 | 1.1281 |
| XAUUSD | 1 | 0.0% | -1.1125 | -1.1125 |

Per grade:

| Grade | n | Win rate | Avg R | Total R |
|---|---|---|---|---|
| A | 67 | 43.3% | -0.224041 | -15.0107 |

### C_gradeA_only

- Avg gross sebelum biaya: -0.031991R | Partial tercapai: 16 | BE tercapai: 23
- Alasan keluar: {"be_exit": 6, "hard_time_stop": 2, "sl": 10, "time_stop": 42, "tp_final": 5, "trailing_exit": 2}

Per simbol:

| Simbol | n | Win rate | Avg R | Total R |
|---|---|---|---|---|
| AUDUSD | 9 | 11.1% | -0.434175 | -3.9076 |
| EURJPY | 3 | 0.0% | -0.852313 | -2.5569 |
| EURUSD | 10 | 60.0% | -0.023215 | -0.2322 |
| GBPJPY | 4 | 50.0% | -0.360052 | -1.4402 |
| GBPUSD | 5 | 20.0% | -0.164 | -0.82 |
| NZDUSD | 14 | 21.4% | -0.319917 | -4.4788 |
| US30 | 1 | 0.0% | -0.284214 | -0.2842 |
| USDCAD | 11 | 36.4% | -0.078182 | -0.86 |
| USDJPY | 5 | 20.0% | -0.495653 | -2.4783 |
| XAGUSD | 4 | 100.0% | 0.419536 | 1.6781 |
| XAUUSD | 1 | 0.0% | -1.1125 | -1.1125 |

Per grade:

| Grade | n | Win rate | Avg R | Total R |
|---|---|---|---|---|
| A | 67 | 32.8% | -0.246157 | -16.4926 |

## Eksplorasi — BUKAN pemilihan pemenang, BUKAN sinyal mengubah config live

Bagian ini hanya deskriptif pada data yang sama. Ambang/varian di bawah tidak dipilih, tidak dibandingkan sebagai kandidat config, dan tidak mengubah config live apa pun.

### Frekuensi versus ambang skor (populasi: setup yang mencapai tahap 5, n=67)

| Ambang skor | Jumlah setup ≥ ambang |
|---|---|
| 55 | 67 |
| 60 | 67 |
| 65 | 67 |
| 70 | 67 |

### Near-miss: gagal hanya di tahap skor (<60)

Jumlah near-miss (lolos tahap 1–4 + geometri, skor <60): 0. Hasil hipotetis berikut mensimulasikan near-miss itu dengan parameter baseline A seolah-olah mereka diperdagangkan — hanya untuk melihat apa yang terlewat, bukan rekomendasi melonggarkan ambang.

- Tidak ada near-miss pada run ini (semua setup yang mencapai tahap 5 lolos skor, atau tertahan lebih awal).

### Trade per simbol per bulan (baseline A)

| Simbol | 2026-10 | 2026-11 | 2026-12 | Total |
|---|---|---|---|---|
| EURUSD | 3 | 4 | 3 | 10 |
| GBPUSD | 1 | 3 | 1 | 5 |
| USDJPY | 3 | 1 | 1 | 5 |
| XAUUSD | 1 | 0 | 0 | 1 |
| AUDUSD | 2 | 7 | 0 | 9 |
| USDCAD | 6 | 2 | 3 | 11 |
| NZDUSD | 4 | 9 | 1 | 14 |
| EURJPY | 1 | 2 | 0 | 3 |
| GBPJPY | 2 | 2 | 0 | 4 |
| XAGUSD | 0 | 3 | 1 | 4 |
| US500 | 0 | 0 | 0 | 0 |
| US30 | 0 | 1 | 0 | 1 |
| DE40 | 0 | 0 | 0 | 0 |

## Funnel gate & penolakan

Bar M1 berpola: 117021 | Dievaluasi gate: 116754 | Warmup dilewati: 46 | Overlap posisi dilewati: 220 | Spread historis per bar dipakai pada: 116754 evaluasi

| Alasan | Jumlah |
|---|---|
| stage2_pattern_direction_conflict | 29205 |
| stage2_h1_sideways_or_no_bias | 26088 |
| stage1_spread_too_wide | 14624 |
| stage3_m5_sell_confirm_failed | 13572 |
| stage1_outside_session | 13330 |
| stage3_m5_buy_confirm_failed | 10232 |
| stage4_m1_volume_spike_below_1_5x | 5200 |
| stage1_atr_regime_out_of_range | 2213 |
| stage1_friday_cutoff | 1919 |
| stage4_m1_anti_chase_failed | 272 |
| stage4_m1_williams_not_falling_for_sell | 19 |
| stage4_m1_williams_not_rising_for_buy | 12 |
| stage4_m1_close_below_ema9_for_buy | 1 |

## Caveat (jujur)

- Satu jendela data terakhir (M1 sampai 50k bar; M5 sampai 50k bar tumpang tindih dengan jendela M1 di ujung akhir). Ini replay kausal satu jendela, bukan bukti stabilitas lintas rezim.
- Spread historis memakai kolom spread per bar M5 `copy_rates` (nilai pada bar terakhir selesai), bukan tick spread intrabar; saat berita spread nyata intrabar bisa jauh lebih lebar daripada nilai bar.
- Blackout berita historis tidak direplay (dinyatakan lolos pada tahap 1) dan tick age tidak tersedia historis — gate 1 pada replay lebih longgar daripada live pada dua poin ini.
- H1 diturunkan dari M5 yang sama; sesi memakai waktu UTC bar setelah konversi offset server oleh klien MT5.
- Fill intrabar disederhanakan: SL didahulukan (konservatif), partial mengisi tepat di TP1, tanpa slippage selain biaya spread di atas. Urutan intrabar asli tidak diketahui dari OHLC.
- Kapasitas portofolio global (maks 2 posisi) tidak ditegakkan antar-simbol; tiap simbol disimulasikan independen dengan maks 1 posisi.
- Sizing uang tidak disimulasikan (akun USD standar saat pull; R saja yang dilaporkan).
- Konfigurasi simbol (spread/SL) adalah config saat ini, bukan config historis pada tanggal bar.

## Kesimpulan

Baseline A hanya 67 trade (<100): **hasil tidak konklusif, tidak ada klaim edge.** Bot tetap paused/paper; jangan mengaktifkan trading berdasarkan laporan ini.

## JSON mentah

```json
{
  "coverage": [
    {
      "actual": 50000,
      "first": "2026-03-26T18:40:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "symbol": "EURUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:34:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "symbol": "EURUSD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:35:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "symbol": "GBPUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:29:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "symbol": "GBPUSD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:35:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "symbol": "USDJPY",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:31:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "symbol": "USDJPY",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-24T05:50:00+00:00",
      "last": "2026-12-04T23:50:00+00:00",
      "requested": 50000,
      "symbol": "XAUUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T08:45:00+00:00",
      "last": "2026-12-04T23:54:00+00:00",
      "requested": 50000,
      "symbol": "XAUUSD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:30:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "symbol": "AUDUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:37:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "symbol": "AUDUSD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:35:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "symbol": "USDCAD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:32:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "symbol": "USDCAD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:40:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "symbol": "NZDUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:20:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "symbol": "NZDUSD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:30:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "symbol": "EURJPY",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:32:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "symbol": "EURJPY",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:30:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "symbol": "GBPJPY",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:40:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "symbol": "GBPJPY",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-24T05:50:00+00:00",
      "last": "2026-12-04T23:50:00+00:00",
      "requested": 50000,
      "symbol": "XAGUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T08:45:00+00:00",
      "last": "2026-12-04T23:54:00+00:00",
      "requested": 50000,
      "symbol": "XAGUSD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-25T10:15:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "symbol": "US500",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T10:16:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "symbol": "US500",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-25T10:20:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "symbol": "US30",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T10:12:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "symbol": "US30",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-20T17:45:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "requested": 50000,
      "symbol": "DE40",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T10:12:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "requested": 50000,
      "symbol": "DE40",
      "tf": "M1"
    }
  ],
  "eval_stats": {
    "evaluated": 116754,
    "overlap_skipped": 220,
    "pattern_bars": 117021,
    "spread_historical_evaluated": 116754,
    "warmup_skipped": 46
  },
  "exploration": {
    "near_miss_only_score_stage": {
      "avg_gross_r": 0.0,
      "avg_r": 0.0,
      "breakeven_done_count": 0,
      "ev_r_after_cost": 0.0,
      "exit_reasons": {},
      "losses": 0,
      "max_drawdown_r": 0.0,
      "n_trades": 0,
      "partial_done_count": 0,
      "per_grade": {},
      "per_symbol": {},
      "total_r": 0,
      "win_rate": 0.0,
      "wins": 0
    },
    "stage5_passer_count": 67,
    "threshold_counts_stage5_passers": {
      "55": 67,
      "60": 67,
      "65": 67,
      "70": 67
    },
    "trades_per_symbol_month_baseline": {
      "AUDUSD": {
        "2026-10": 2,
        "2026-11": 7
      },
      "EURJPY": {
        "2026-10": 1,
        "2026-11": 2
      },
      "EURUSD": {
        "2026-10": 3,
        "2026-11": 4,
        "2026-12": 3
      },
      "GBPJPY": {
        "2026-10": 2,
        "2026-11": 2
      },
      "GBPUSD": {
        "2026-10": 1,
        "2026-11": 3,
        "2026-12": 1
      },
      "NZDUSD": {
        "2026-10": 4,
        "2026-11": 9,
        "2026-12": 1
      },
      "US30": {
        "2026-11": 1
      },
      "USDCAD": {
        "2026-10": 6,
        "2026-11": 2,
        "2026-12": 3
      },
      "USDJPY": {
        "2026-10": 3,
        "2026-11": 1,
        "2026-12": 1
      },
      "XAGUSD": {
        "2026-11": 3,
        "2026-12": 1
      },
      "XAUUSD": {
        "2026-10": 1
      }
    }
  },
  "inconclusive_baseline_lt_100": true,
  "rejections": {
    "stage1_atr_regime_out_of_range": 2213,
    "stage1_friday_cutoff": 1919,
    "stage1_outside_session": 13330,
    "stage1_spread_too_wide": 14624,
    "stage2_h1_sideways_or_no_bias": 26088,
    "stage2_pattern_direction_conflict": 29205,
    "stage3_m5_buy_confirm_failed": 10232,
    "stage3_m5_sell_confirm_failed": 13572,
    "stage4_m1_anti_chase_failed": 272,
    "stage4_m1_close_below_ema9_for_buy": 1,
    "stage4_m1_volume_spike_below_1_5x": 5200,
    "stage4_m1_williams_not_falling_for_sell": 19,
    "stage4_m1_williams_not_rising_for_buy": 12
  },
  "spec_snapshot": [
    {
      "point": 1e-05,
      "spread_points_snapshot": 14.0,
      "symbol": "EURUSD",
      "tick_size": 1e-05,
      "tick_value": 1.0,
      "volume_min": 0.01
    },
    {
      "point": 1e-05,
      "spread_points_snapshot": 38.0,
      "symbol": "GBPUSD",
      "tick_size": 1e-05,
      "tick_value": 1.0,
      "volume_min": 0.01
    },
    {
      "point": 0.001,
      "spread_points_snapshot": 46.0,
      "symbol": "USDJPY",
      "tick_size": 0.001,
      "tick_value": 0.6221652595362379,
      "volume_min": 0.01
    },
    {
      "point": 0.01,
      "spread_points_snapshot": 30.0,
      "symbol": "XAUUSD",
      "tick_size": 0.01,
      "tick_value": 10.0,
      "volume_min": 0.01
    },
    {
      "point": 1e-05,
      "spread_points_snapshot": 30.0,
      "symbol": "AUDUSD",
      "tick_size": 1e-05,
      "tick_value": 1.0,
      "volume_min": 0.01
    },
    {
      "point": 1e-05,
      "spread_points_snapshot": 50.0,
      "symbol": "USDCAD",
      "tick_size": 1e-05,
      "tick_value": 0.7024642445699515,
      "volume_min": 0.01
    },
    {
      "point": 1e-05,
      "spread_points_snapshot": 34.0,
      "symbol": "NZDUSD",
      "tick_size": 1e-05,
      "tick_value": 1.0,
      "volume_min": 0.01
    },
    {
      "point": 0.001,
      "spread_points_snapshot": 52.0,
      "symbol": "EURJPY",
      "tick_size": 0.001,
      "tick_value": 0.6221652595362379,
      "volume_min": 0.01
    },
    {
      "point": 0.001,
      "spread_points_snapshot": 204.0,
      "symbol": "GBPJPY",
      "tick_size": 0.001,
      "tick_value": 0.6221652595362379,
      "volume_min": 0.01
    },
    {
      "point": 0.001,
      "spread_points_snapshot": 21.0,
      "symbol": "XAGUSD",
      "tick_size": 0.001,
      "tick_value": 0.1,
      "volume_min": 0.01
    },
    {
      "point": 0.01,
      "spread_points_snapshot": 110.0,
      "symbol": "US500",
      "tick_size": 0.01,
      "tick_value": 0.5,
      "volume_min": 0.01
    },
    {
      "point": 0.01,
      "spread_points_snapshot": 513.0,
      "symbol": "US30",
      "tick_size": 0.01,
      "tick_value": 0.05,
      "volume_min": 0.01
    },
    {
      "point": 0.01,
      "spread_points_snapshot": 902.0,
      "symbol": "DE40",
      "tick_size": 0.01,
      "tick_value": 0.25,
      "volume_min": 0.01
    }
  ],
  "symbols": [
    "EURUSD",
    "GBPUSD",
    "USDJPY",
    "XAUUSD",
    "AUDUSD",
    "USDCAD",
    "NZDUSD",
    "EURJPY",
    "GBPJPY",
    "XAGUSD",
    "US500",
    "US30",
    "DE40"
  ],
  "variant_score_filtered": {
    "A_baseline": 0,
    "B_tp05_11_ts15": 0,
    "C_gradeA_only": 0
  },
  "variants": {
    "A_baseline": {
      "avg_gross_r": -0.031991,
      "avg_r": -0.246157,
      "breakeven_done_count": 23,
      "ev_r_after_cost": -0.246157,
      "exit_reasons": {
        "be_exit": 6,
        "hard_time_stop": 2,
        "sl": 10,
        "time_stop": 42,
        "tp_final": 5,
        "trailing_exit": 2
      },
      "losses": 45,
      "max_drawdown_r": 18.6194,
      "n_trades": 67,
      "partial_done_count": 16,
      "per_grade": {
        "A": {
          "avg_r": -0.246157,
          "n": 67,
          "total_r": -16.4926,
          "win_rate": 0.3284
        }
      },
      "per_symbol": {
        "AUDUSD": {
          "avg_r": -0.434175,
          "n": 9,
          "total_r": -3.9076,
          "win_rate": 0.1111
        },
        "EURJPY": {
          "avg_r": -0.852313,
          "n": 3,
          "total_r": -2.5569,
          "win_rate": 0.0
        },
        "EURUSD": {
          "avg_r": -0.023215,
          "n": 10,
          "total_r": -0.2322,
          "win_rate": 0.6
        },
        "GBPJPY": {
          "avg_r": -0.360052,
          "n": 4,
          "total_r": -1.4402,
          "win_rate": 0.5
        },
        "GBPUSD": {
          "avg_r": -0.164,
          "n": 5,
          "total_r": -0.82,
          "win_rate": 0.2
        },
        "NZDUSD": {
          "avg_r": -0.319917,
          "n": 14,
          "total_r": -4.4788,
          "win_rate": 0.2143
        },
        "US30": {
          "avg_r": -0.284214,
          "n": 1,
          "total_r": -0.2842,
          "win_rate": 0.0
        },
        "USDCAD": {
          "avg_r": -0.078182,
          "n": 11,
          "total_r": -0.86,
          "win_rate": 0.3636
        },
        "USDJPY": {
          "avg_r": -0.495653,
          "n": 5,
          "total_r": -2.4783,
          "win_rate": 0.2
        },
        "XAGUSD": {
          "avg_r": 0.419536,
          "n": 4,
          "total_r": 1.6781,
          "win_rate": 1.0
        },
        "XAUUSD": {
          "avg_r": -1.1125,
          "n": 1,
          "total_r": -1.1125,
          "win_rate": 0.0
        }
      },
      "total_r": -16.4926,
      "win_rate": 0.3284,
      "wins": 22
    },
    "B_tp05_11_ts15": {
      "avg_gross_r": -0.009874,
      "avg_r": -0.224041,
      "breakeven_done_count": 27,
      "ev_r_after_cost": -0.224041,
      "exit_reasons": {
        "be_exit": 8,
        "hard_time_stop": 5,
        "sl": 11,
        "time_stop": 34,
        "tp_final": 8,
        "trailing_exit": 1
      },
      "losses": 38,
      "max_drawdown_r": 17.4897,
      "n_trades": 67,
      "partial_done_count": 29,
      "per_grade": {
        "A": {
          "avg_r": -0.224041,
          "n": 67,
          "total_r": -15.0107,
          "win_rate": 0.4328
        }
      },
      "per_symbol": {
        "AUDUSD": {
          "avg_r": -0.335199,
          "n": 9,
          "total_r": -3.0168,
          "win_rate": 0.2222
        },
        "EURJPY": {
          "avg_r": -0.55898,
          "n": 3,
          "total_r": -1.6769,
          "win_rate": 0.3333
        },
        "EURUSD": {
          "avg_r": -0.086,
          "n": 10,
          "total_r": -0.86,
          "win_rate": 0.6
        },
        "GBPJPY": {
          "avg_r": -0.33826,
          "n": 4,
          "total_r": -1.353,
          "win_rate": 0.5
        },
        "GBPUSD": {
          "avg_r": -0.106,
          "n": 5,
          "total_r": -0.53,
          "win_rate": 0.4
        },
        "NZDUSD": {
          "avg_r": -0.2787,
          "n": 14,
          "total_r": -3.9018,
          "win_rate": 0.3571
        },
        "US30": {
          "avg_r": -0.04956,
          "n": 1,
          "total_r": -0.0496,
          "win_rate": 0.0
        },
        "USDCAD": {
          "avg_r": -0.053636,
          "n": 11,
          "total_r": -0.59,
          "win_rate": 0.5455
        },
        "USDJPY": {
          "avg_r": -0.609653,
          "n": 5,
          "total_r": -3.0483,
          "win_rate": 0.2
        },
        "XAGUSD": {
          "avg_r": 0.282035,
          "n": 4,
          "total_r": 1.1281,
          "win_rate": 1.0
        },
        "XAUUSD": {
          "avg_r": -1.1125,
          "n": 1,
          "total_r": -1.1125,
          "win_rate": 0.0
        }
      },
      "total_r": -15.0107,
      "win_rate": 0.4328,
      "wins": 29
    },
    "C_gradeA_only": {
      "avg_gross_r": -0.031991,
      "avg_r": -0.246157,
      "breakeven_done_count": 23,
      "ev_r_after_cost": -0.246157,
      "exit_reasons": {
        "be_exit": 6,
        "hard_time_stop": 2,
        "sl": 10,
        "time_stop": 42,
        "tp_final": 5,
        "trailing_exit": 2
      },
      "losses": 45,
      "max_drawdown_r": 18.6194,
      "n_trades": 67,
      "partial_done_count": 16,
      "per_grade": {
        "A": {
          "avg_r": -0.246157,
          "n": 67,
          "total_r": -16.4926,
          "win_rate": 0.3284
        }
      },
      "per_symbol": {
        "AUDUSD": {
          "avg_r": -0.434175,
          "n": 9,
          "total_r": -3.9076,
          "win_rate": 0.1111
        },
        "EURJPY": {
          "avg_r": -0.852313,
          "n": 3,
          "total_r": -2.5569,
          "win_rate": 0.0
        },
        "EURUSD": {
          "avg_r": -0.023215,
          "n": 10,
          "total_r": -0.2322,
          "win_rate": 0.6
        },
        "GBPJPY": {
          "avg_r": -0.360052,
          "n": 4,
          "total_r": -1.4402,
          "win_rate": 0.5
        },
        "GBPUSD": {
          "avg_r": -0.164,
          "n": 5,
          "total_r": -0.82,
          "win_rate": 0.2
        },
        "NZDUSD": {
          "avg_r": -0.319917,
          "n": 14,
          "total_r": -4.4788,
          "win_rate": 0.2143
        },
        "US30": {
          "avg_r": -0.284214,
          "n": 1,
          "total_r": -0.2842,
          "win_rate": 0.0
        },
        "USDCAD": {
          "avg_r": -0.078182,
          "n": 11,
          "total_r": -0.86,
          "win_rate": 0.3636
        },
        "USDJPY": {
          "avg_r": -0.495653,
          "n": 5,
          "total_r": -2.4783,
          "win_rate": 0.2
        },
        "XAGUSD": {
          "avg_r": 0.419536,
          "n": 4,
          "total_r": 1.6781,
          "win_rate": 1.0
        },
        "XAUUSD": {
          "avg_r": -1.1125,
          "n": 1,
          "total_r": -1.1125,
          "win_rate": 0.0
        }
      },
      "total_r": -16.4926,
      "win_rate": 0.3284,
      "wins": 22
    }
  }
}
```
