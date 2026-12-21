# Audit Ekskursi Entry (MFE/MAE) — Data Nyata 50.000 Bar

Run: 2026-12-06T16:51:31.701706+00:00 | Sumber: cache data nyata MT5 50000 bar (M5/M1) dari run walk-forward sebelumnya.

## Definisi kohort (dibekukan sebelum perhitungan B/C)

- **A_full_setup**: setup penuh sesuai config sekarang — kandidat `evaluate_candidates` (tahap 1–5 lolos, skor ≥60, geometri SL, blocking overlap bawaan).
- **B_trigger_only**: bar M1 berpola yang lolos tahap 1, tahap 4 (trigger), dan geometri SL yang sama, **tanpa** filter arah tahap 2, **tanpa** konfirmasi tahap 3, **tanpa** skor tahap 5. Arah = arah pola. Blocking overlap sendiri (21 bar).
- **C_counter_h1_m5**: subset B yang arah polanya berlawanan dengan bias H1 tahap 2 dan konfirmasi M5 untuk arah H1 lolos tahap 3. Blocking overlap sendiri.

## Metode ekskursi

- Entry = open bar M1 berikutnya setelah bar trigger tertutup; SL rencana = geometri harness (1.2×ATR M5 di-clamp config, ≥2.2×spread historis per bar).
- MFE/MAE dalam R memakai jarak SL rencana itu; MFE/MAE juga dilaporkan dalam ATR M5.
- Barrier 1R lawan 1R: TP-barrier tercapai bila high/low menyentuh ±1R. Bila SL dan TP sama-sama tersentuh dalam satu bar yang sama, dihitung **SL dulu** (konservatif, konsisten simulator).
- EV model barrier: TP-first +1R, SL-first −1R, tidak keduanya → keluar pada close horizon; dikurangi biaya spread (spread_pips/sl_pips) per sampel.
- Kohort tidak saling eksklusif (B memuat A dan C secara konsep; blocking per kohort independen). Ini analisis deskriptif: tidak ada pemilihan pemenang, tidak ada perubahan parameter/config.

## Cakupan data yang dipakai

| Simbol | TF | Aktual | Pertama | Terakhir | Sumber |
|---|---|---|---|---|---|
| EURUSD | M5 | 50000 | 2026-03-26T18:40:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| EURUSD | M1 | 50000 | 2026-10-15T17:34:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| GBPUSD | M5 | 50000 | 2026-03-26T18:35:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| GBPUSD | M1 | 50000 | 2026-10-15T17:29:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| USDJPY | M5 | 50000 | 2026-03-26T18:35:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| USDJPY | M1 | 50000 | 2026-10-15T17:31:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| XAUUSD | M5 | 50000 | 2026-03-24T05:50:00+00:00 | 2026-12-04T23:50:00+00:00 | cache |
| XAUUSD | M1 | 50000 | 2026-10-15T08:45:00+00:00 | 2026-12-04T23:54:00+00:00 | cache |
| AUDUSD | M5 | 50000 | 2026-03-26T18:30:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| AUDUSD | M1 | 50000 | 2026-10-15T17:37:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| USDCAD | M5 | 50000 | 2026-03-26T18:35:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| USDCAD | M1 | 50000 | 2026-10-15T17:32:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| NZDUSD | M5 | 50000 | 2026-03-26T18:40:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| NZDUSD | M1 | 50000 | 2026-10-15T17:20:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| EURJPY | M5 | 50000 | 2026-03-26T18:30:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| EURJPY | M1 | 50000 | 2026-10-15T17:32:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| GBPJPY | M5 | 50000 | 2026-03-26T18:30:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| GBPJPY | M1 | 50000 | 2026-10-15T17:40:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| XAGUSD | M5 | 50000 | 2026-03-24T05:50:00+00:00 | 2026-12-04T23:50:00+00:00 | cache |
| XAGUSD | M1 | 50000 | 2026-10-15T08:45:00+00:00 | 2026-12-04T23:54:00+00:00 | cache |
| US500 | M5 | 50000 | 2026-03-25T10:15:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| US500 | M1 | 50000 | 2026-10-15T10:16:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| US30 | M5 | 50000 | 2026-03-25T10:20:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| US30 | M1 | 50000 | 2026-10-15T10:12:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |
| DE40 | M5 | 50000 | 2026-03-20T17:45:00+00:00 | 2026-12-04T23:55:00+00:00 | cache |
| DE40 | M1 | 50000 | 2026-10-15T10:12:00+00:00 | 2026-12-04T23:58:00+00:00 | cache |

Bar M1 berpola (jalur B/C): 117021 | Dievaluasi: 116974

## Ringkasan per kohort

| Kohort | n (60m) | P(TP dulu) 12m | P(TP dulu) 30m | P(TP dulu) 60m | Median MFE 12m (R) | Median MFE 12m (ATR) | EV barrier 12m | EV barrier 30m |
|---|---|---|---|---|---|---|---|---|
| A_full_setup | 67 | 0.1045 | 0.194 | 0.2985 | 0.264422 | 0.491749 | -0.228176 | -0.314819 |
| B_trigger_only | 1068 | 0.1985 | 0.3408 | 0.4419 | 0.476678 | 0.790656 | -0.141951 | -0.130421 |
| C_counter_h1_m5 | 88 | 0.2727 | 0.4432 | 0.5114 | 0.68 | 1.01691 | -0.100812 | -0.013562 |

## Detail per horizon

### A_full_setup (n60=67)

| Horizon | n | P(TP dulu) | P(SL dulu) | P(neither) | Mean MFE R | Mean MAE R | Median MFE R | Median MAE R | Median MFE ATR | Median waktu ke MFE | Median waktu ke MAE | EV barrier (setelah biaya) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12m | 67 | 0.1045 | 0.1493 | 0.7463 | 0.464945 | 0.506492 | 0.264422 | 0.28 | 0.491749 | 7.0m | 7.0m | -0.228176 |
| 30m | 67 | 0.194 | 0.2985 | 0.5075 | 0.788175 | 0.827783 | 0.58 | 0.56 | 1.314469 | 13.0m | 18.0m | -0.314819 |
| 60m | 67 | 0.2985 | 0.403 | 0.2985 | 1.033494 | 1.401219 | 0.66 | 0.88 | 1.686736 | 26.0m | 32.0m | -0.33842 |

### B_trigger_only (n60=1068)

| Horizon | n | P(TP dulu) | P(SL dulu) | P(neither) | Mean MFE R | Mean MAE R | Median MFE R | Median MAE R | Median MFE ATR | Median waktu ke MFE | Median waktu ke MAE | EV barrier (setelah biaya) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12m | 1068 | 0.1985 | 0.1929 | 0.6086 | 0.737345 | 0.697023 | 0.476678 | 0.46 | 0.790656 | 6.0m | 6.0m | -0.141951 |
| 30m | 1068 | 0.3408 | 0.324 | 0.3352 | 1.123521 | 1.152783 | 0.759536 | 0.74 | 1.277512 | 14.0m | 14.0m | -0.130421 |
| 60m | 1068 | 0.4419 | 0.4167 | 0.1414 | 1.62671 | 1.697324 | 1.14 | 1.08 | 1.738052 | 26.0m | 30.0m | -0.125 |

### C_counter_h1_m5 (n60=88)

| Horizon | n | P(TP dulu) | P(SL dulu) | P(neither) | Mean MFE R | Mean MAE R | Median MFE R | Median MAE R | Median MFE ATR | Median waktu ke MFE | Median waktu ke MAE | EV barrier (setelah biaya) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12m | 88 | 0.2727 | 0.2273 | 0.5 | 0.844284 | 0.694415 | 0.68 | 0.42 | 1.01691 | 5.0m | 4.0m | -0.100812 |
| 30m | 88 | 0.4432 | 0.3182 | 0.2386 | 1.197368 | 1.091399 | 0.95 | 0.68 | 1.408718 | 13.0m | 13.0m | -0.013562 |
| 60m | 88 | 0.5114 | 0.375 | 0.1136 | 1.56417 | 1.676752 | 1.167484 | 1.16 | 1.724096 | 26.5m | 29.0m | -0.009774 |

## Perbedaan deskriptif antar-kohort (bukan uji signifikansi)

| Perbandingan | ΔP(TP dulu) 12m | ΔP(TP dulu) 30m | ΔP(TP dulu) 60m | ΔEV barrier 12m | ΔEV barrier 30m |
|---|---|---|---|---|---|
| A − B | -0.094 | -0.1468 | -0.1434 | -0.086225 | -0.184398 |
| A − C | -0.1682 | -0.2492 | -0.2129 | -0.127364 | -0.301257 |
| B − C | -0.0742 | -0.1024 | -0.0695 | -0.041139 | -0.116859 |

## Caveat

- Sampel dalam satu simbol berurutan dan antar-kohort tumpang tindih; observasi tidak independen. Blocking 21 bar mengurangi tetapi tidak menghilangkan korelasi itu.
- Urutan intrabar SL/TP dalam satu bar M1 tidak diketahui dari OHLC: dipakai SL-dulu yang konservatif.
- Kohort B/C sengaja tanpa skor dan tanpa filter arah; keduanya bukan strategi yang bisa langsung di-trading-kan, hanya alat ukur apakah filter arah menambah nilai pada sampel ini.
- Satu jendela data yang sama dengan walk-forward sebelumnya; regime lain bisa berbeda.
- Entry diasumsikan mengisi tepat di open bar berikutnya tanpa slippage selain biaya spread model.

## Kesimpulan

Semua kohort ≥50 sampel pada horizon 60 menit secara hitungan, tetapi ini tetap deskriptif satu jendela tanpa uji signifikansi. Tidak ada parameter atau config yang diubah; bot tetap paused/paper.

Secara deskriptif pada jendela ini setup terfilter-penuh A tidak memiliki median MFE 12 menit maupun EV barrier yang lebih baik daripada trigger-saja B maupun counter-trend C, dan EV barrier ketiga kohort setelah biaya tetap negatif pada 12 dan 30 menit. Ini bukan bukti kausal bahwa filter arah merugikan di regime lain, dan bukan dasar mengubah parameter — hanya bukti bahwa pada sampel ini filter arah tidak menambah nilai ekskursi yang terukur.

## JSON mentah

```json
{
  "cohorts": {
    "A_full_setup": {
      "horizons": {
        "12": {
          "ev_barrier_r_after_cost": -0.228176,
          "ev_barrier_r_gross": -0.014009,
          "mean_barrier_final_r": -0.228176,
          "mean_mae_r": 0.506492,
          "mean_mfe_r": 0.464945,
          "median_mae_atr": 0.751939,
          "median_mae_r": 0.28,
          "median_mfe_atr": 0.491749,
          "median_mfe_r": 0.264422,
          "median_time_to_mae_min": 7.0,
          "median_time_to_mfe_min": 7.0,
          "n": 67,
          "p_neither": 0.7463,
          "p_sl_first": 0.1493,
          "p_tp_first": 0.1045
        },
        "30": {
          "ev_barrier_r_after_cost": -0.314819,
          "ev_barrier_r_gross": -0.100652,
          "mean_barrier_final_r": -0.314819,
          "mean_mae_r": 0.827783,
          "mean_mfe_r": 0.788175,
          "median_mae_atr": 1.378857,
          "median_mae_r": 0.56,
          "median_mfe_atr": 1.314469,
          "median_mfe_r": 0.58,
          "median_time_to_mae_min": 18.0,
          "median_time_to_mfe_min": 13.0,
          "n": 67,
          "p_neither": 0.5075,
          "p_sl_first": 0.2985,
          "p_tp_first": 0.194
        },
        "60": {
          "ev_barrier_r_after_cost": -0.33842,
          "ev_barrier_r_gross": -0.124253,
          "mean_barrier_final_r": -0.33842,
          "mean_mae_r": 1.401219,
          "mean_mfe_r": 1.033494,
          "median_mae_atr": 1.912608,
          "median_mae_r": 0.88,
          "median_mfe_atr": 1.686736,
          "median_mfe_r": 0.66,
          "median_time_to_mae_min": 32.0,
          "median_time_to_mfe_min": 26.0,
          "n": 67,
          "p_neither": 0.2985,
          "p_sl_first": 0.403,
          "p_tp_first": 0.2985
        }
      },
      "n_60": 67,
      "n_samples": 67
    },
    "B_trigger_only": {
      "horizons": {
        "12": {
          "ev_barrier_r_after_cost": -0.141951,
          "ev_barrier_r_gross": 0.011655,
          "mean_barrier_final_r": -0.141951,
          "mean_mae_r": 0.697023,
          "mean_mfe_r": 0.737345,
          "median_mae_atr": 0.745576,
          "median_mae_r": 0.46,
          "median_mfe_atr": 0.790656,
          "median_mfe_r": 0.476678,
          "median_time_to_mae_min": 6.0,
          "median_time_to_mfe_min": 6.0,
          "n": 1068,
          "p_neither": 0.6086,
          "p_sl_first": 0.1929,
          "p_tp_first": 0.1985
        },
        "30": {
          "ev_barrier_r_after_cost": -0.130421,
          "ev_barrier_r_gross": 0.023184,
          "mean_barrier_final_r": -0.130421,
          "mean_mae_r": 1.152783,
          "mean_mfe_r": 1.123521,
          "median_mae_atr": 1.162081,
          "median_mae_r": 0.74,
          "median_mfe_atr": 1.277512,
          "median_mfe_r": 0.759536,
          "median_time_to_mae_min": 14.0,
          "median_time_to_mfe_min": 14.0,
          "n": 1068,
          "p_neither": 0.3352,
          "p_sl_first": 0.324,
          "p_tp_first": 0.3408
        },
        "60": {
          "ev_barrier_r_after_cost": -0.125,
          "ev_barrier_r_gross": 0.028605,
          "mean_barrier_final_r": -0.125,
          "mean_mae_r": 1.697324,
          "mean_mfe_r": 1.62671,
          "median_mae_atr": 1.698325,
          "median_mae_r": 1.08,
          "median_mfe_atr": 1.738052,
          "median_mfe_r": 1.14,
          "median_time_to_mae_min": 30.0,
          "median_time_to_mfe_min": 26.0,
          "n": 1068,
          "p_neither": 0.1414,
          "p_sl_first": 0.4167,
          "p_tp_first": 0.4419
        }
      },
      "n_60": 1068,
      "n_samples": 1068
    },
    "C_counter_h1_m5": {
      "horizons": {
        "12": {
          "ev_barrier_r_after_cost": -0.100812,
          "ev_barrier_r_gross": 0.052578,
          "mean_barrier_final_r": -0.100812,
          "mean_mae_r": 0.694415,
          "mean_mfe_r": 0.844284,
          "median_mae_atr": 0.909692,
          "median_mae_r": 0.42,
          "median_mfe_atr": 1.01691,
          "median_mfe_r": 0.68,
          "median_time_to_mae_min": 4.0,
          "median_time_to_mfe_min": 5.0,
          "n": 88,
          "p_neither": 0.5,
          "p_sl_first": 0.2273,
          "p_tp_first": 0.2727
        },
        "30": {
          "ev_barrier_r_after_cost": -0.013562,
          "ev_barrier_r_gross": 0.139828,
          "mean_barrier_final_r": -0.013562,
          "mean_mae_r": 1.091399,
          "mean_mfe_r": 1.197368,
          "median_mae_atr": 1.112032,
          "median_mae_r": 0.68,
          "median_mfe_atr": 1.408718,
          "median_mfe_r": 0.95,
          "median_time_to_mae_min": 13.0,
          "median_time_to_mfe_min": 13.0,
          "n": 88,
          "p_neither": 0.2386,
          "p_sl_first": 0.3182,
          "p_tp_first": 0.4432
        },
        "60": {
          "ev_barrier_r_after_cost": -0.009774,
          "ev_barrier_r_gross": 0.143616,
          "mean_barrier_final_r": -0.009774,
          "mean_mae_r": 1.676752,
          "mean_mfe_r": 1.56417,
          "median_mae_atr": 1.677623,
          "median_mae_r": 1.16,
          "median_mfe_atr": 1.724096,
          "median_mfe_r": 1.167484,
          "median_time_to_mae_min": 29.0,
          "median_time_to_mfe_min": 26.5,
          "n": 88,
          "p_neither": 0.1136,
          "p_sl_first": 0.375,
          "p_tp_first": 0.5114
        }
      },
      "n_60": 88,
      "n_samples": 88
    }
  },
  "coverage": [
    {
      "actual": 50000,
      "first": "2026-03-26T18:40:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "source": "cache",
      "symbol": "EURUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:34:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "source": "cache",
      "symbol": "EURUSD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:35:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "source": "cache",
      "symbol": "GBPUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:29:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "source": "cache",
      "symbol": "GBPUSD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:35:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "source": "cache",
      "symbol": "USDJPY",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:31:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "source": "cache",
      "symbol": "USDJPY",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-24T05:50:00+00:00",
      "last": "2026-12-04T23:50:00+00:00",
      "source": "cache",
      "symbol": "XAUUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T08:45:00+00:00",
      "last": "2026-12-04T23:54:00+00:00",
      "source": "cache",
      "symbol": "XAUUSD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:30:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "source": "cache",
      "symbol": "AUDUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:37:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "source": "cache",
      "symbol": "AUDUSD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:35:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "source": "cache",
      "symbol": "USDCAD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:32:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "source": "cache",
      "symbol": "USDCAD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:40:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "source": "cache",
      "symbol": "NZDUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:20:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "source": "cache",
      "symbol": "NZDUSD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:30:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "source": "cache",
      "symbol": "EURJPY",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:32:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "source": "cache",
      "symbol": "EURJPY",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-26T18:30:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "source": "cache",
      "symbol": "GBPJPY",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T17:40:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "source": "cache",
      "symbol": "GBPJPY",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-24T05:50:00+00:00",
      "last": "2026-12-04T23:50:00+00:00",
      "source": "cache",
      "symbol": "XAGUSD",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T08:45:00+00:00",
      "last": "2026-12-04T23:54:00+00:00",
      "source": "cache",
      "symbol": "XAGUSD",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-25T10:15:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "source": "cache",
      "symbol": "US500",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T10:16:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "source": "cache",
      "symbol": "US500",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-25T10:20:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "source": "cache",
      "symbol": "US30",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T10:12:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "source": "cache",
      "symbol": "US30",
      "tf": "M1"
    },
    {
      "actual": 50000,
      "first": "2026-03-20T17:45:00+00:00",
      "last": "2026-12-04T23:55:00+00:00",
      "source": "cache",
      "symbol": "DE40",
      "tf": "M5"
    },
    {
      "actual": 50000,
      "first": "2026-10-15T10:12:00+00:00",
      "last": "2026-12-04T23:58:00+00:00",
      "source": "cache",
      "symbol": "DE40",
      "tf": "M1"
    }
  ],
  "funnel": {
    "evaluated_trigger_cohorts": 116974,
    "pattern_bars": 117021
  },
  "inconclusive_any_cohort_lt50": false
}
```
