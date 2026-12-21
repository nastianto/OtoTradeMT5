# Grid Keluar (Exit Grid) — Deskriptif, Bukan Pemilihan Pemenang

Run: 2026-12-06T16:54:08.997316+00:00 | Cache data nyata 50000 bar (M5/M1), kohort sama persis dengan `docs/ENTRY_AUDIT.md`.

> **PERINGATAN MULTIPLE-TESTING:** grid ini menguji 16 sel target×horizon pada 3 kohort (sel-selnya tidak independen). Sel positif mana pun — bila ada — hanya **hipotesis untuk uji forward**, bukan bukti edge. Laporan ini **tidak memilih pemenang** dan **tidak mengubah config live**.

> **SELURUH GRID NEGATIF setelah biaya pada ketiga kohort.** Pernyataan tegasnya: **trigger ini tidak layak dilanjutkan apa adanya.**

## Definisi beku (tidak diubah setelah melihat hasil)

- Kohort A: setup penuh config sekarang (gate 1–5, skor ≥60).
- Kohort B (sampel utama): trigger M1 saja tanpa filter arah H1/M5 dan tanpa skor (tahap 1+4+geometri).
- Kohort C: trigger berlawanan arah H1 dengan M5 searah H1 (pembanding kecil).
- Sampel kohort: A=67, B=1068, C=88.
- Grid: target 0.5R, 1R, 1.5R, 2R dengan SL tetap 1R, dikali time stop 12m, 30m, 60m, 120m; keluar pada close horizon bila barrier belum kena. SL didahulukan bila SL dan TP sama-sama kena dalam satu bar M1 yang sama.
- Seri simetris 1R lawan 1R pada tiap horizon adalah sel target 1.0R itu sendiri (SL 1R, TP 1R, keluar pada horizon bila belum kena) — ditampilkan sebagai baris referensi eksplisit di bawah.
- Biaya normal per sampel = spread_pips/sl_pips; uji ketahanan memakai biaya dua kali lipat.

## A_full_setup (n kohort=67)

EV setelah biaya (R per trade):

| Target \ Horizon | 12m | 30m | 60m | 120m |
|---|---|---|---|---|
| 0.5R | -0.245627 | -0.23585 | -0.214573 | -0.229092 |
| 1R | -0.228176 | -0.314819 | -0.33842 | -0.313163 |
| 1.5R | -0.222247 | -0.233415 | -0.236646 | -0.302958 |
| 2R | -0.217836 | -0.218788 | -0.2459 | -0.262958 |

Peluang TP kena lebih dulu:

| Target \ Horizon | 12m | 30m | 60m | 120m |
|---|---|---|---|---|
| 0.5R | 0.3433 | 0.4776 | 0.6119 | 0.6567 |
| 1R | 0.1045 | 0.194 | 0.2985 | 0.3731 |
| 1.5R | 0.0597 | 0.1642 | 0.2239 | 0.2687 |
| 2R | 0.0299 | 0.1194 | 0.1642 | 0.209 |

EV pada biaya dua kali lipat (uji ketahanan):

| Target \ Horizon | 12m | 30m | 60m | 120m |
|---|---|---|---|---|
| 0.5R | -0.459794 | -0.450017 | -0.42874 | -0.443259 |
| 1R | -0.442343 | -0.528986 | -0.552587 | -0.52733 |
| 1.5R | -0.436414 | -0.447581 | -0.450813 | -0.517124 |
| 2R | -0.432003 | -0.432955 | -0.460067 | -0.477124 |

Jumlah trade per sel (n berkurang pada horizon panjang di dekat akhir data):

| Target \ Horizon | 12m | 30m | 60m | 120m |
|---|---|---|---|---|
| 0.5R | 67 | 67 | 67 | 67 |
| 1R | 67 | 67 | 67 | 67 |
| 1.5R | 67 | 67 | 67 | 67 |
| 2R | 67 | 67 | 67 | 67 |

## B_trigger_only (n kohort=1068)

EV setelah biaya (R per trade):

| Target \ Horizon | 12m | 30m | 60m | 120m |
|---|---|---|---|---|
| 0.5R | -0.160221 | -0.151258 | -0.149831 | -0.150647 |
| 1R | -0.141951 | -0.130421 | -0.125 | -0.131169 |
| 1.5R | -0.140659 | -0.14227 | -0.126686 | -0.130986 |
| 2R | -0.141687 | -0.139967 | -0.126538 | -0.148181 |

Peluang TP kena lebih dulu:

| Target \ Horizon | 12m | 30m | 60m | 120m |
|---|---|---|---|---|
| 0.5R | 0.4466 | 0.588 | 0.647 | 0.6639 |
| 1R | 0.1985 | 0.3408 | 0.4419 | 0.486 |
| 1.5R | 0.0908 | 0.1957 | 0.2996 | 0.3689 |
| 2R | 0.0496 | 0.1227 | 0.2041 | 0.2743 |

EV pada biaya dua kali lipat (uji ketahanan):

| Target \ Horizon | 12m | 30m | 60m | 120m |
|---|---|---|---|---|
| 0.5R | -0.313826 | -0.304863 | -0.303437 | -0.304252 |
| 1R | -0.295556 | -0.284027 | -0.278606 | -0.284775 |
| 1.5R | -0.294265 | -0.295875 | -0.280291 | -0.284592 |
| 2R | -0.295293 | -0.293573 | -0.280144 | -0.301786 |

Jumlah trade per sel (n berkurang pada horizon panjang di dekat akhir data):

| Target \ Horizon | 12m | 30m | 60m | 120m |
|---|---|---|---|---|
| 0.5R | 1068 | 1068 | 1068 | 1068 |
| 1R | 1068 | 1068 | 1068 | 1068 |
| 1.5R | 1068 | 1068 | 1068 | 1068 |
| 2R | 1068 | 1068 | 1068 | 1068 |

## C_counter_h1_m5 (n kohort=88)

EV setelah biaya (R per trade):

| Target \ Horizon | 12m | 30m | 60m | 120m |
|---|---|---|---|---|
| 0.5R | -0.089581 | -0.071222 | -0.070663 | -0.069981 |
| 1R | -0.100812 | -0.013562 | -0.009774 | -0.03839 |
| 1.5R | -0.120075 | -0.131672 | -0.109762 | -0.169754 |
| 2R | -0.089898 | -0.109374 | -0.025795 | -0.074375 |

Peluang TP kena lebih dulu:

| Target \ Horizon | 12m | 30m | 60m | 120m |
|---|---|---|---|---|
| 0.5R | 0.5568 | 0.6705 | 0.7159 | 0.7159 |
| 1R | 0.2727 | 0.4432 | 0.5114 | 0.5341 |
| 1.5R | 0.0795 | 0.1932 | 0.3295 | 0.3523 |
| 2R | 0.0682 | 0.1477 | 0.2614 | 0.3182 |

EV pada biaya dua kali lipat (uji ketahanan):

| Target \ Horizon | 12m | 30m | 60m | 120m |
|---|---|---|---|---|
| 0.5R | -0.242971 | -0.224612 | -0.224053 | -0.223371 |
| 1R | -0.254202 | -0.166952 | -0.163164 | -0.19178 |
| 1.5R | -0.273465 | -0.285062 | -0.263152 | -0.323144 |
| 2R | -0.243288 | -0.262764 | -0.179185 | -0.227765 |

Jumlah trade per sel (n berkurang pada horizon panjang di dekat akhir data):

| Target \ Horizon | 12m | 30m | 60m | 120m |
|---|---|---|---|---|
| 0.5R | 88 | 88 | 88 | 88 |
| 1R | 88 | 88 | 88 | 88 |
| 1.5R | 88 | 88 | 88 | 88 |
| 2R | 88 | 88 | 88 | 88 |

## Seri simetris 1R lawan 1R (referensi = sel target 1.0R)

| Kohort | Horizon | n | P(TP dulu) | EV setelah biaya | EV biaya 2× |
|---|---|---|---|---|---|
| A_full_setup | 12m | 67 | 0.1045 | -0.228176 | -0.442343 |
| A_full_setup | 30m | 67 | 0.194 | -0.314819 | -0.528986 |
| A_full_setup | 60m | 67 | 0.2985 | -0.33842 | -0.552587 |
| A_full_setup | 120m | 67 | 0.3731 | -0.313163 | -0.52733 |
| B_trigger_only | 12m | 1068 | 0.1985 | -0.141951 | -0.295556 |
| B_trigger_only | 30m | 1068 | 0.3408 | -0.130421 | -0.284027 |
| B_trigger_only | 60m | 1068 | 0.4419 | -0.125 | -0.278606 |
| B_trigger_only | 120m | 1068 | 0.486 | -0.131169 | -0.284775 |
| C_counter_h1_m5 | 12m | 88 | 0.2727 | -0.100812 | -0.254202 |
| C_counter_h1_m5 | 30m | 88 | 0.4432 | -0.013562 | -0.166952 |
| C_counter_h1_m5 | 60m | 88 | 0.5114 | -0.009774 | -0.163164 |
| C_counter_h1_m5 | 120m | 88 | 0.5341 | -0.03839 | -0.19178 |

## Kesimpulan

Seluruh sel grid (semua target, semua horizon, ketiga kohort) memiliki EV negatif setelah biaya. **Trigger ini tidak layak dilanjutkan apa adanya.** Ini pernyataan deskriptif atas grid yang dibekukan; tidak ada config yang diubah dan bot tetap paused/paper.

## Caveat

- Sel-sel grid dan ketiga kohort saling tumpang tindih; hitungan 'sel positif' tidak boleh dibaca sebagai bukti statistik.
- Kohort B adalah sampel utama sesuai definisi beku audit sebelumnya; A referensi dan C pembanding kecil.
- Urutan intrabar SL/TP dalam satu bar M1 tidak diketahui: dipakai SL-dulu yang konservatif.
- Biaya dua kali lipat adalah stres mekanis (2× spread/sl_pips), bukan taksiran biaya nyata.
- Satu jendela data yang sama dengan audit ekskursi; regime lain bisa berbeda.

## JSON mentah

```json
{
  "all_grid_negative": true,
  "cells": {
    "A_full_setup": {
      "0.5R@120m": {
        "ev_r_after_cost": -0.229092,
        "ev_r_double_cost": -0.443259,
        "ev_r_gross": -0.014925,
        "horizon_min": 120,
        "n": 67,
        "p_tp_first": 0.6567,
        "target_r": 0.5
      },
      "0.5R@12m": {
        "ev_r_after_cost": -0.245627,
        "ev_r_double_cost": -0.459794,
        "ev_r_gross": -0.031461,
        "horizon_min": 12,
        "n": 67,
        "p_tp_first": 0.3433,
        "target_r": 0.5
      },
      "0.5R@30m": {
        "ev_r_after_cost": -0.23585,
        "ev_r_double_cost": -0.450017,
        "ev_r_gross": -0.021684,
        "horizon_min": 30,
        "n": 67,
        "p_tp_first": 0.4776,
        "target_r": 0.5
      },
      "0.5R@60m": {
        "ev_r_after_cost": -0.214573,
        "ev_r_double_cost": -0.42874,
        "ev_r_gross": -0.000407,
        "horizon_min": 60,
        "n": 67,
        "p_tp_first": 0.6119,
        "target_r": 0.5
      },
      "1.5R@120m": {
        "ev_r_after_cost": -0.302958,
        "ev_r_double_cost": -0.517124,
        "ev_r_gross": -0.088791,
        "horizon_min": 120,
        "n": 67,
        "p_tp_first": 0.2687,
        "target_r": 1.5
      },
      "1.5R@12m": {
        "ev_r_after_cost": -0.222247,
        "ev_r_double_cost": -0.436414,
        "ev_r_gross": -0.00808,
        "horizon_min": 12,
        "n": 67,
        "p_tp_first": 0.0597,
        "target_r": 1.5
      },
      "1.5R@30m": {
        "ev_r_after_cost": -0.233415,
        "ev_r_double_cost": -0.447581,
        "ev_r_gross": -0.019248,
        "horizon_min": 30,
        "n": 67,
        "p_tp_first": 0.1642,
        "target_r": 1.5
      },
      "1.5R@60m": {
        "ev_r_after_cost": -0.236646,
        "ev_r_double_cost": -0.450813,
        "ev_r_gross": -0.022479,
        "horizon_min": 60,
        "n": 67,
        "p_tp_first": 0.2239,
        "target_r": 1.5
      },
      "1R@120m": {
        "ev_r_after_cost": -0.313163,
        "ev_r_double_cost": -0.52733,
        "ev_r_gross": -0.098996,
        "horizon_min": 120,
        "n": 67,
        "p_tp_first": 0.3731,
        "target_r": 1.0
      },
      "1R@12m": {
        "ev_r_after_cost": -0.228176,
        "ev_r_double_cost": -0.442343,
        "ev_r_gross": -0.014009,
        "horizon_min": 12,
        "n": 67,
        "p_tp_first": 0.1045,
        "target_r": 1.0
      },
      "1R@30m": {
        "ev_r_after_cost": -0.314819,
        "ev_r_double_cost": -0.528986,
        "ev_r_gross": -0.100652,
        "horizon_min": 30,
        "n": 67,
        "p_tp_first": 0.194,
        "target_r": 1.0
      },
      "1R@60m": {
        "ev_r_after_cost": -0.33842,
        "ev_r_double_cost": -0.552587,
        "ev_r_gross": -0.124253,
        "horizon_min": 60,
        "n": 67,
        "p_tp_first": 0.2985,
        "target_r": 1.0
      },
      "2R@120m": {
        "ev_r_after_cost": -0.262958,
        "ev_r_double_cost": -0.477124,
        "ev_r_gross": -0.048791,
        "horizon_min": 120,
        "n": 67,
        "p_tp_first": 0.209,
        "target_r": 2.0
      },
      "2R@12m": {
        "ev_r_after_cost": -0.217836,
        "ev_r_double_cost": -0.432003,
        "ev_r_gross": -0.00367,
        "horizon_min": 12,
        "n": 67,
        "p_tp_first": 0.0299,
        "target_r": 2.0
      },
      "2R@30m": {
        "ev_r_after_cost": -0.218788,
        "ev_r_double_cost": -0.432955,
        "ev_r_gross": -0.004621,
        "horizon_min": 30,
        "n": 67,
        "p_tp_first": 0.1194,
        "target_r": 2.0
      },
      "2R@60m": {
        "ev_r_after_cost": -0.2459,
        "ev_r_double_cost": -0.460067,
        "ev_r_gross": -0.031733,
        "horizon_min": 60,
        "n": 67,
        "p_tp_first": 0.1642,
        "target_r": 2.0
      }
    },
    "B_trigger_only": {
      "0.5R@120m": {
        "ev_r_after_cost": -0.150647,
        "ev_r_double_cost": -0.304252,
        "ev_r_gross": 0.002959,
        "horizon_min": 120,
        "n": 1068,
        "p_tp_first": 0.6639,
        "target_r": 0.5
      },
      "0.5R@12m": {
        "ev_r_after_cost": -0.160221,
        "ev_r_double_cost": -0.313826,
        "ev_r_gross": -0.006615,
        "horizon_min": 12,
        "n": 1068,
        "p_tp_first": 0.4466,
        "target_r": 0.5
      },
      "0.5R@30m": {
        "ev_r_after_cost": -0.151258,
        "ev_r_double_cost": -0.304863,
        "ev_r_gross": 0.002348,
        "horizon_min": 30,
        "n": 1068,
        "p_tp_first": 0.588,
        "target_r": 0.5
      },
      "0.5R@60m": {
        "ev_r_after_cost": -0.149831,
        "ev_r_double_cost": -0.303437,
        "ev_r_gross": 0.003774,
        "horizon_min": 60,
        "n": 1068,
        "p_tp_first": 0.647,
        "target_r": 0.5
      },
      "1.5R@120m": {
        "ev_r_after_cost": -0.130986,
        "ev_r_double_cost": -0.284592,
        "ev_r_gross": 0.02262,
        "horizon_min": 120,
        "n": 1068,
        "p_tp_first": 0.3689,
        "target_r": 1.5
      },
      "1.5R@12m": {
        "ev_r_after_cost": -0.140659,
        "ev_r_double_cost": -0.294265,
        "ev_r_gross": 0.012946,
        "horizon_min": 12,
        "n": 1068,
        "p_tp_first": 0.0908,
        "target_r": 1.5
      },
      "1.5R@30m": {
        "ev_r_after_cost": -0.14227,
        "ev_r_double_cost": -0.295875,
        "ev_r_gross": 0.011336,
        "horizon_min": 30,
        "n": 1068,
        "p_tp_first": 0.1957,
        "target_r": 1.5
      },
      "1.5R@60m": {
        "ev_r_after_cost": -0.126686,
        "ev_r_double_cost": -0.280291,
        "ev_r_gross": 0.02692,
        "horizon_min": 60,
        "n": 1068,
        "p_tp_first": 0.2996,
        "target_r": 1.5
      },
      "1R@120m": {
        "ev_r_after_cost": -0.131169,
        "ev_r_double_cost": -0.284775,
        "ev_r_gross": 0.022436,
        "horizon_min": 120,
        "n": 1068,
        "p_tp_first": 0.486,
        "target_r": 1.0
      },
      "1R@12m": {
        "ev_r_after_cost": -0.141951,
        "ev_r_double_cost": -0.295556,
        "ev_r_gross": 0.011655,
        "horizon_min": 12,
        "n": 1068,
        "p_tp_first": 0.1985,
        "target_r": 1.0
      },
      "1R@30m": {
        "ev_r_after_cost": -0.130421,
        "ev_r_double_cost": -0.284027,
        "ev_r_gross": 0.023184,
        "horizon_min": 30,
        "n": 1068,
        "p_tp_first": 0.3408,
        "target_r": 1.0
      },
      "1R@60m": {
        "ev_r_after_cost": -0.125,
        "ev_r_double_cost": -0.278606,
        "ev_r_gross": 0.028605,
        "horizon_min": 60,
        "n": 1068,
        "p_tp_first": 0.4419,
        "target_r": 1.0
      },
      "2R@120m": {
        "ev_r_after_cost": -0.148181,
        "ev_r_double_cost": -0.301786,
        "ev_r_gross": 0.005425,
        "horizon_min": 120,
        "n": 1068,
        "p_tp_first": 0.2743,
        "target_r": 2.0
      },
      "2R@12m": {
        "ev_r_after_cost": -0.141687,
        "ev_r_double_cost": -0.295293,
        "ev_r_gross": 0.011918,
        "horizon_min": 12,
        "n": 1068,
        "p_tp_first": 0.0496,
        "target_r": 2.0
      },
      "2R@30m": {
        "ev_r_after_cost": -0.139967,
        "ev_r_double_cost": -0.293573,
        "ev_r_gross": 0.013638,
        "horizon_min": 30,
        "n": 1068,
        "p_tp_first": 0.1227,
        "target_r": 2.0
      },
      "2R@60m": {
        "ev_r_after_cost": -0.126538,
        "ev_r_double_cost": -0.280144,
        "ev_r_gross": 0.027067,
        "horizon_min": 60,
        "n": 1068,
        "p_tp_first": 0.2041,
        "target_r": 2.0
      }
    },
    "C_counter_h1_m5": {
      "0.5R@120m": {
        "ev_r_after_cost": -0.069981,
        "ev_r_double_cost": -0.223371,
        "ev_r_gross": 0.083409,
        "horizon_min": 120,
        "n": 88,
        "p_tp_first": 0.7159,
        "target_r": 0.5
      },
      "0.5R@12m": {
        "ev_r_after_cost": -0.089581,
        "ev_r_double_cost": -0.242971,
        "ev_r_gross": 0.063809,
        "horizon_min": 12,
        "n": 88,
        "p_tp_first": 0.5568,
        "target_r": 0.5
      },
      "0.5R@30m": {
        "ev_r_after_cost": -0.071222,
        "ev_r_double_cost": -0.224612,
        "ev_r_gross": 0.082168,
        "horizon_min": 30,
        "n": 88,
        "p_tp_first": 0.6705,
        "target_r": 0.5
      },
      "0.5R@60m": {
        "ev_r_after_cost": -0.070663,
        "ev_r_double_cost": -0.224053,
        "ev_r_gross": 0.082727,
        "horizon_min": 60,
        "n": 88,
        "p_tp_first": 0.7159,
        "target_r": 0.5
      },
      "1.5R@120m": {
        "ev_r_after_cost": -0.169754,
        "ev_r_double_cost": -0.323144,
        "ev_r_gross": -0.016364,
        "horizon_min": 120,
        "n": 88,
        "p_tp_first": 0.3523,
        "target_r": 1.5
      },
      "1.5R@12m": {
        "ev_r_after_cost": -0.120075,
        "ev_r_double_cost": -0.273465,
        "ev_r_gross": 0.033315,
        "horizon_min": 12,
        "n": 88,
        "p_tp_first": 0.0795,
        "target_r": 1.5
      },
      "1.5R@30m": {
        "ev_r_after_cost": -0.131672,
        "ev_r_double_cost": -0.285062,
        "ev_r_gross": 0.021718,
        "horizon_min": 30,
        "n": 88,
        "p_tp_first": 0.1932,
        "target_r": 1.5
      },
      "1.5R@60m": {
        "ev_r_after_cost": -0.109762,
        "ev_r_double_cost": -0.263152,
        "ev_r_gross": 0.043628,
        "horizon_min": 60,
        "n": 88,
        "p_tp_first": 0.3295,
        "target_r": 1.5
      },
      "1R@120m": {
        "ev_r_after_cost": -0.03839,
        "ev_r_double_cost": -0.19178,
        "ev_r_gross": 0.115,
        "horizon_min": 120,
        "n": 88,
        "p_tp_first": 0.5341,
        "target_r": 1.0
      },
      "1R@12m": {
        "ev_r_after_cost": -0.100812,
        "ev_r_double_cost": -0.254202,
        "ev_r_gross": 0.052578,
        "horizon_min": 12,
        "n": 88,
        "p_tp_first": 0.2727,
        "target_r": 1.0
      },
      "1R@30m": {
        "ev_r_after_cost": -0.013562,
        "ev_r_double_cost": -0.166952,
        "ev_r_gross": 0.139828,
        "horizon_min": 30,
        "n": 88,
        "p_tp_first": 0.4432,
        "target_r": 1.0
      },
      "1R@60m": {
        "ev_r_after_cost": -0.009774,
        "ev_r_double_cost": -0.163164,
        "ev_r_gross": 0.143616,
        "horizon_min": 60,
        "n": 88,
        "p_tp_first": 0.5114,
        "target_r": 1.0
      },
      "2R@120m": {
        "ev_r_after_cost": -0.074375,
        "ev_r_double_cost": -0.227765,
        "ev_r_gross": 0.079015,
        "horizon_min": 120,
        "n": 88,
        "p_tp_first": 0.3182,
        "target_r": 2.0
      },
      "2R@12m": {
        "ev_r_after_cost": -0.089898,
        "ev_r_double_cost": -0.243288,
        "ev_r_gross": 0.063492,
        "horizon_min": 12,
        "n": 88,
        "p_tp_first": 0.0682,
        "target_r": 2.0
      },
      "2R@30m": {
        "ev_r_after_cost": -0.109374,
        "ev_r_double_cost": -0.262764,
        "ev_r_gross": 0.044016,
        "horizon_min": 30,
        "n": 88,
        "p_tp_first": 0.1477,
        "target_r": 2.0
      },
      "2R@60m": {
        "ev_r_after_cost": -0.025795,
        "ev_r_double_cost": -0.179185,
        "ev_r_gross": 0.127595,
        "horizon_min": 60,
        "n": 88,
        "p_tp_first": 0.2614,
        "target_r": 2.0
      }
    }
  },
  "cohort_counts": {
    "A_full_setup": 67,
    "B_trigger_only": 1068,
    "C_counter_h1_m5": 88
  }
}
```
