# Validasi Out-of-Sample ORB60 (M5, RR3, TS 4 jam)

> **DIGANTIKAN (21 Des 2026):** pada data panjang sel ini rugi (−0,051R, n=460 di M5; −0,081R, n=4.283 di M15). Lihat `docs/analisis_trend_orb_long.md`.

Dibuat: 2026-12-07T01:19:00.688315+00:00

Riset terisolasi. Tidak ada order, tidak ada perubahan config live.

## Aturan

- Opening range: 12 bar M5 (60 menit) pertama sesi.
- Sesi: London 07:00-16:00 UTC, New York 13:00-21:00 UTC.
- Breakout: close M5 pertama melewati batas range + 0.2 x ATR M5.
- Filter lebar range: 0.2 .. 1.5 x ATR H1.
- Stop: sisi seberang range, wajib 0.5 .. 2.0 x ATR M5.
- Target 3R, time stop 4 jam, satu trade per simbol/sesi/hari.
- Biaya: spread bar entry dalam satuan R.

## Hasil utama

| Metrik | Nilai |
|---|---|
| Trade | 716 |
| Win rate | 34.78% |
| Avg R setelah biaya | 0.0283R |
| Avg R biaya 2x | -0.0722R |
| Total R | 20.29R |
| Max drawdown | 40.96R |
| Rata-rata biaya | 0.1005R |
| Distribusi exit | {'time_stop': 154, 'tp': 129, 'sl': 433} |

## Uji plasebo (entry waktu dan arah acak, exit identik)

- Iterasi: 200
- Rata-rata EV plasebo: -0.2241R
- Persentil 5 / 50 / 95: -0.3392 / -0.2243 / -0.1282
- EV nyata berada di persentil **100.0** dari distribusi plasebo
- Min / max plasebo: -0.3675 / -0.0729

## Uji geser jam sesi

| Geser (menit) | Trade | Win rate | Avg R |
|---|---|---|---|
| -60 | 582 | 35.1% | 0.0064R |
| -30 | 703 | 34.3% | 0.0082R |
| 0 | 716 | 34.8% | 0.0283R |
| 30 | 607 | 36.6% | 0.0500R |
| 60 | 488 | 32.8% | -0.0442R |

## Per bulan

| Bulan | Trade | Win rate | Avg R | Max DD |
|---|---|---|---|---|
| 2026-03 | 16 | 37.5% | -0.0151R | 6.93R |
| 2026-04 | 107 | 33.6% | 0.0511R | 17.74R |
| 2026-05 | 68 | 35.3% | -0.0087R | 11.40R |
| 2026-06 | 93 | 36.6% | 0.0532R | 8.40R |
| 2026-07 | 96 | 20.8% | -0.3890R | 42.53R |
| 2026-08 | 111 | 40.5% | 0.1355R | 16.17R |
| 2026-09 | 83 | 32.5% | 0.0128R | 13.25R |
| 2026-10 | 80 | 38.8% | 0.1789R | 11.29R |
| 2026-11 | 52 | 42.3% | 0.3028R | 4.51R |
| 2026-12 | 10 | 40.0% | 0.1876R | 3.36R |

## Per sesi

| Sesi | Trade | Win rate | Avg R |
|---|---|---|---|
| london | 396 | 32.6% | 0.0309R |
| new_york | 320 | 37.5% | 0.0252R |

## Per simbol

| Simbol | Trade | Win rate | Avg R |
|---|---|---|---|
| AUDUSD | 36 | 47.2% | 0.3272R |
| EURJPY | 44 | 22.7% | -0.3564R |
| EURUSD | 69 | 30.4% | -0.0541R |
| GBPJPY | 49 | 63.3% | 1.0274R |
| GBPUSD | 67 | 32.8% | 0.0213R |
| NZDUSD | 26 | 19.2% | -0.4475R |
| US30 | 106 | 33.0% | -0.0298R |
| US500 | 84 | 39.3% | 0.0963R |
| USDCAD | 85 | 28.2% | -0.1979R |
| USDJPY | 44 | 34.1% | 0.0485R |
| XAGUSD | 62 | 33.9% | -0.0707R |
| XAUUSD | 44 | 34.1% | 0.0437R |

## Penolakan

- no_breakout_passing_stop: 3384
- range_incomplete: 1750
- range_width_filter: 258

## Konsentrasi hasil

Total 20.29R tidak tersebar merata. Kontributor terbesar: GBPJPY 49 trade x 1.027R = 50.34R.
Tanpa GBPJPY: 667 trade, rata-rata **-0.0451R per trade** (total -30.05R).
Artinya hasil agregat ditopang satu simbol dengan sampel kecil, bukan keunggulan yang menyebar.
Simbol dikeluarkan karena `symbol_info` kosong: DE40.
Stabilitas per bulan tidak konsisten: 2026-07 -0.389R, 2026-11 0.303R.

## Kesimpulan

**TIDAK LAYAK (tidak tahan biaya dua kali lipat)**

Catatan metodologi: satu sel grid dipilih dari uji sebelumnya, sehingga hasil ini tetap harus dibaca sebagai hipotesis. Plasebo dan uji geser jam dipakai untuk mendeteksi artefak, bukan untuk membuktikan keunggulan. Backtest bukan jaminan masa depan; slippage dan spread broker bisa lebih buruk dari data historis.
