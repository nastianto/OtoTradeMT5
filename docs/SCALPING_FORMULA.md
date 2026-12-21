# Formula Scalping Final OtoTrade MT5

Dokumen ini adalah rumus final yang dipakai kode (`backend/app/scalping.py`,
`risk.py`, `execution.py`, Hunter). Bahasa Indonesia. Semua tahap harus
lolos **berurutan**, termurah dulu. Gagal satu tahap = **NO TRADE**,
tanpa pengecualian dan tanpa “confidence rendah tapi tetap jalan”.

> **Keadaan akhir pekerjaan: paused dan paper.** Trading real tidak
> pernah diaktifkan. Tidak ada rumus yang menjamin setiap trade
> profit. Yang dijamin sistem hanyalah risiko terukur, BE cepat,
> partial profit, dan gerbang yang menolak trade berkualitas rendah.

## 0. Kenapa saldo 11 USD tidak layak untuk lot 0.01

- Akun yang terhubung saat spesifikasi ditulis: saldo sekitar
  **11.26 USD**, akun **REAL** FinexBisnisSolusi-Real, login 92045776.
- Lot minimum broker = **0.01**. Untuk EURUSD, 0.01 lot = **0.10 USD
  per pip**.
- SL 8 pip × 0.10 USD = **0.80 USD = ±7% equity**. Itu bukan “risk
  1%” dengan cara apa pun.

Sistem menghitung lot dari jarak SL dalam uang, bukan dolar tetap:

```
risk_usd  = equity * risk_pct_for_grade        # A 1.5% / B 0.75% / C 0%
lot_raw   = risk_usd / (sl_pips * pip_value_per_lot)
lot       = floor_to_step(lot_raw, volume_step)
bila lot < volume_min:
    implied_pct = volume_min * sl_pips * pip_value / equity
    bila implied_pct > 3% -> SKIP (min_lot_risk_too_high)
```

`pip_value_per_lot` **tidak pernah di-hardcode** (bukan tebakan
“KURUSD 0.01 lot = 0.10 USD/pip”). Sistem mengukurnya dari broker
lewat `symbol_info`:

```
pip_value_per_lot = trade_tick_value * (pip_size / trade_tick_size)
```

dengan `pip_size` jarak harga satu pip simbol itu. Bila
`trade_tick_value`/`trade_tick_size` kosong, nol, atau tidak
valid, sizing **fail-closed** (`tick_value_unavailable`, lot 0).

Konsekuensinya memang benar dan bukan bug: pada saldo 11 USD dengan
SL 8 pip, sistem **menolak hampir semua trade** karena 0.01 lot
sudah ±7%.

Dua jalan keluarnya adalah akun cent atau deposit sampai minimal
sekitar **200 USD** (0.01 lot / SL 8 pip = 0.80 USD ≈ 0.4% equity).
**Owner memutuskan memakai akun cent.** Bot tidak mengubah akun
MT5 mana pun: ia hanya mengukur akun yang sedang terhubung.
Pengukuran itu kini eksplisit:

### Akun standar vs akun cent — dan cara sistem mengukurnya

| Hal | Standar (USD) | Cent (USC) |
|---|---|---|
| `account_info.currency` | `USD` | `USC` |
| Equity untuk uang nyata yang sama | 11.26 | 1126 |
| Contoh tick value EURUSD per lot | 1.0 USD/tick | 1.0 USC/tick |
| Pip value per lot terukur | 10 USD | 10 USC |
| Risiko 0.01 lot, SL 8 pip | 0.80 USD = **7.1%** → ditolak | 0.80 USC = **0.071%** → boleh |
| Hasil pada saldo kecil di atas | `min_lot_risk_too_high` | lot minimum jauh di bawah grade 1.5% |

- Deteksi cent memakai **`account_info.currency`** (mis. `USC`)
  dan/atau konfirmasi tick value terhadap referensi standar —
  **tidak pernah dari tebakan nama server**. Nama server hanya
  untuk banner/guard informasi.
- Equity dan pip value selalu dalam satuan mata uang akun yang
  sama (USD dengan USD, USC dengan USC), jadi rasio risikonya
  konsisten; keunggulan akun cent adalah angka equity-nya 100×
  lebih besar untuk uang nyata yang sama.
- Hard cap **3% tetap berlaku di kedua jenis akun**: bila tick
  value yang terukur membuat lot minimum berisiko > 3%, trade
  tetap ditolak.
- Selama terminal masih login ke akun standar USD, sizing tetap
  menolak pada saldo 11 USD. Manfaat cent berlaku begitu owner
  login ke akun cent di terminal; bot tidak mengganti login.

Bila broker/alat tidak bisa memenuhi, sistem memilih **tidak
trading** daripada mempertaruhkan 7% per posisi. Tidak ada fallback
diam-diam ke lot minimum di luar batas keras 3%.

**Pengecualian paper (simulasi saja):** bila `EXECUTION_MODE=paper`
dan `paper_allow_min_lot: true` di `config/risk.yaml`, lot minimum
boleh dipakai walau risiko aktualnya di atas 3%, dengan warning
eksplisit `paper_min_lot_override` pada keputusan risiko. Ini
hanya mengaktifkan *forward-test simulasi* pada saldo kecil yang
ada (mis. USD 11.26 standar) untuk mengumpulkan sampel; tidak ada
order real yang keluar dalam mode paper. Jalur demo/live tetap
menolak tegas di atas batas keras 3% tanpa pengecualian.

Contoh angka (EURUSD, pip value 10 USD/lot, SL 8 pip → 80 USD/lot):

| Equity | Grade | Risk USD target | Lot raw | Hasil |
|---|---|---|---|---|
| 11.26 | A (1.5%) | 0.17 | 0.0021 → 0 | implied 7.1% > 3% → **SKIP** |
| 100 | B (0.75%) | 0.75 | 0.0094 → 0 | implied 0.8% ≤ 3% → 0.01 lot, risiko aktual 0.8% (dicatat eksplisit) |
| 200 | B (0.75%) | 1.50 | 0.0188 → 0.01 | risiko aktual 0.80/200 = 0.4% |
| 10000 | A (1.5%) | 150 | 1.875 → 1.87 | risiko aktual 1.496% |

## 1. Model risiko (`config/risk.yaml`)

| Parameter | Nilai | Arti |
|---|---|---|
| `risk_mode` | `pct_equity` | risiko dalam persen equity |
| `risk_pct_by_grade` | A 0.015 / B 0.0075 / C 0.0 | ladder grade |
| `max_risk_pct_hard` | 0.03 | batas keras 3% equity per trade |
| `max_open_positions` | 2 | total posisi terbuka |
| `max_positions_per_symbol` | 1 | per simbol (tanpa averaging) |
| `max_daily_loss_pct` | 0.03 | ±2R, berhenti hari itu |
| `max_daily_profit_pct` | 0.04 | kunci profit, berhenti |
| `daily_target_r` | 2.0 | target harian dalam R |
| `max_trades_per_day` | 10 | hanya setup A/B |
| `max_losses_per_day` | 2 | berhenti setelah 2 loss |
| `max_consecutive_losses` | 2 | pause 90 menit; 3 loss → stop hari |
| `cooldown_after_loss_minutes` | 15 | jeda setelah loss |
| `symbol_cooldown_minutes` | 5 | jeda per simbol |
| `min_rr` | 1.4 | RR minimum ke TP final |
| `tp1_r` / `tp1_percent` | 0.7 / 50 | partial pertama |
| `be_at_r` / `be_buffer_pips` | 0.5 / 0.5 | BE di atas entry + buffer |
| `trail_after_r` / `trail_atr_mult` | 1.0 / 1.1 | trailing setelah 1R |
| `time_stop_minutes` | 12 | tutup bila progress < 0.35R |
| `hard_time_stop_minutes` | 20 | tutup semua scalping |
| `min_sl_pips` / `max_sl_pips` | 5 / 9 | FX (XAUUSD 8–16 pip ≈ 0.8–1.6 USD) |
| `min_sl_spread_multiple` | 2.2 | SL ≥ 2.2× spread |
| `min_tp_spread_multiple` | 4.0 | target ≥ 4× spread |
| `min_atr_regime` / `max_atr_regime` | 0.8 / 1.6 | ATR M5 vs rata-rata 20 bar |
| `news_blackout_minutes` | 20 | hindari berita berdampak tinggi |
| `sessions` | london, newyork | sesi Asia hanya grade A |
| `friday_cutoff_utc` | 18:30 | tanpa entry baru setelah itu |
| `kill_switch_drawdown_pct` | 0.10 | kill switch pada drawdown 10% |
| `min_ev_r` | 0.05 | EV minimum 0.05R |

Alasan RR 1.4: TP1 0.7R pada 50% + sisa 1.4R pada 50% memberi
rata-rata win tertimbang **±1.05R**. Dengan win rate historis
55–60%, EV kotor ±0.15–0.22R per trade; dikurangi biaya spread
±0.1R masih positif. Konfigurasi lama (RR 0.9, 44 trade/hari)
menghasilkan EV negatif karena biaya menumpuk.

Di `config/symbols.yaml`: `min_rr` minimal **1.4** per simbol,
`risk_pct` per simbol **dihapus** (diganti ladder grade), dan
`max_spread_points` disetel ulang — EURUSD 12, GBPUSD 15,
USDJPY 12, XAUUSD 45.

Di `config/agents.yaml`: `min_candidate_score: 60`,
`min_brief_confidence: 0.45`, `min_manager_confidence: 0.45`,
`max_decisions_per_day: 40`, `scan_interval_seconds: 15`,
`symbol_cooldown_minutes: 5`, `candidate_cooldown_minutes: 3`.

## 2. Formula entry 6 tahap

### Tahap 1 — Gerbang lingkungan (hard)

```
connected and not paused and not kill_switch
and session in (london, newyork)        # asian hanya grade A
and spread_points <= max_spread_points * 1.2
and no_high_impact_news within 20 min
and atr_m5 within [0.8, 1.6] * sma(atr_m5, 20)
and not (friday and utc_time >= 18:30)
and tick_age < 60s
```

### Tahap 2 — Bias H1 (arah)

```
BUY  : h1.close > h1.ema50 and h1.ema20 > h1.ema50 and h1.rsi14 > 52
SELL : h1.close < h1.ema50 and h1.ema20 < h1.ema50 and h1.rsi14 < 48
lainnya -> NO TRADE (sideways dilarang)
```

### Tahap 3 — Konfirmasi M5 (searah H1)

```
BUY  : m5.close > m5.ema20 and m5.rsi14 > 50 and m5.close > m5.prev_high
SELL : m5.close < m5.ema20 and m5.rsi14 < 50 and m5.close < m5.prev_low
```

`prev_high/prev_low` = high/low bar M5 sebelum bar terakhir.
Konflik H1/M5 = skip.

### Tahap 4 — Trigger M1 (reversal awal, bukan chase)

Blok A *morning star* (BUY) / *evening star* (SELL) atau Blok B
*bullish/bearish engulfing*, dengan tambahan semuanya:

```
volume_m1 > 1.5 * sma(volume_m1, 20)
williams_r_m1 naik untuk BUY (dan >= -60), turun untuk SELL (dan <= -40)
close di sisi benar ema9
anti-chase: |entry - structure_level| <= 1.2 * atr_m5
pullback: harga menyentuh ema9 atau vwap sebelum trigger
```

### Tahap 5 — Skor kualitas 0–100 (≥60 wajib)

| Komponen | Bobot | Isi |
|---|---|---|
| Trend alignment | 25 | H1 bias benar (10) + M5 confirm benar (10) + jarak EMA H1 (5) |
| Kualitas trigger | 20 | pola M1 (8) + volume spike (7) + Williams %R (5) |
| Lokasi entry | 15 | pullback ke EMA9/VWAP (8) + anti-chase (7) |
| Kondisi biaya | 15 | SL terhadap spread (8) + target terhadap spread (7) |
| Konteks | 15 | sesi (6) + tidak ada news (5) + ATR regime (4) |
| Memory | 10 | win rate historis simbol/pola; sampel < 20 → netral 5 |

```
score >= 75 -> grade A (risk 1.5%, full)
60..74      -> grade B (risk 0.75%, setengah)
< 60        -> skip (grade C, risk 0%)
```

### Tahap 6 — Gerbang ekonomi

```
expected_tp_pips >= 4 * spread_pips
sl_pips          >= 2.2 * spread_pips
risk_usd hasil sizing <= 3% * equity
EV = p_win_hist * avg_win_r - (1 - p_win_hist) * avg_loss_r - cost_r
wajib EV > 0.05R
```

`p_win_hist` dari tabel memory per simbol/pola (sampel ≥ 20);
bila belum ada data dipakai prior konservatif **0.50**.
`avg_win_r` default adalah rata-rata tertimbang TP plan
(mis. TP1 0.7R×50% + TP final 1.4R×50% = 1.05R), `avg_loss_r`
default 1.0R, dan `cost_r` default `spread_pips / sl_pips`.

Contoh perhitungan EV:

- p = 0.58, avg_win = 1.05R, avg_loss = 1.0R, cost = 0.10R
  → EV = 0.58×1.05 − 0.42×1.0 − 0.10 = 0.609 − 0.420 − 0.100 = **+0.089R** → lolos.
- p = 0.50 (prior tanpa data), sisanya sama
  → EV = 0.525 − 0.500 − 0.100 = **−0.075R** → ditolak.
  Inilah sebabnya trade tanpa bukti historis harus menunggu
  sampel memory terbangun dari paper forward-test, bukan dipaksa jalan.

## 3. Manajemen posisi (profit-first)

Dievaluasi tiap tick/bar, urutan aksi:

1. `progress_r >= 0.5` → SL ke entry + buffer 0.5 pip (BE bukan loss).
2. `progress_r >= 0.7` → tutup 50% (TP1); sisa dengan SL di BE+.
3. `progress_r >= 1.0` → trailing SL dengan `atr_m5 * 1.1`, hanya boleh maju.
4. Invalidation: harga menembus level struktur trigger → tutup segera.
5. Time stop: umur ≥ 12 menit dan `progress_r < 0.35` → tutup.
6. Hard stop: umur ≥ 20 menit → tutup semua posisi scalping.
7. **Tidak ada averaging, tidak ada penambahan lot saat floating
   minus, tidak ada martingale.**

Efek yang diharapkan: mayoritas trade berakhir di BE+, sebagian
kecil rugi penuh 1R, sebagian menang 1.0–1.5R. Itu definisi
“hampir selalu tidak rugi” yang bisa dicapai sistem.

## 4. Guard akun real

- `backend/app/risk.py`: menolak dengan alasan jelas bila
  `account.trade_mode == 2` (akun REAL) dan `ALLOW_LIVE=false`,
  di semua mode dan walau `AUTO_EXECUTE=true`. Alasan tampil di
  log (`REAL ACCOUNT GUARD`) dan di API (`/api/status`
  `real_account_guard_active`, alasan penolakan di decisions).
- `backend/app/execution.py`: guard kedua tepat sebelum jalur
  non-paper; jalur paper tidak pernah memanggil `order_send`.
- Banner peringatan berisi server akun, `trade_mode`, dan status
  `ALLOW_LIVE` dicetak setiap start (`backend/app/main.py`).
- `.env`: `EXECUTION_MODE=paper`, `ALLOW_LIVE=false`,
  `START_PAUSED=true` (hanya tiga key ini yang diubah).
  `START_PAUSED=true` dipaksa saat init, walaupun state DB lama
  menyatakan resumed.
- `_notify_auto` di orchestrator sekarang benar-benar mengirim ke
  Telegram dengan deduplikasi teks identik 60 detik dan rate
  limit 1.5 detik untuk pesan biasa (warning/error melewati
  rate limit).
- `run_backend.bat` membuka `http://127.0.0.1:8010`, server mulai
  dalam keadaan paused, dan skrip tidak mengaktifkan trading.
  Port default backend di `config.py` dan `.env.example` juga 8010.

## 5. Hasil replikasi backtest hipotetis

Perintah: `scripts/backtest_replication.py --trades 400`
(seed 20261206, biaya 0.10R). Folder `data/` saat ini tidak berisi
CSV OHLC, jadi yang dipakai adalah **simulasi hipotetis nol-drift**
(setup diasumsikan sudah lolos tahap 1–5; tidak ada keunggulan
pasar yang diasumsikan). Detail lengkap dan JSON mentah:
`docs/BACKTEST_REPORT.md`.

| Metrik | Nilai |
|---|---|
| Trade hipotetis | 400 |
| Win rate (setelah biaya) | 39.5% (158 win / 242 loss) |
| Avg R setelah biaya | −0.1116R |
| **EV per trade setelah biaya** | **−0.1116R** |
| Avg R kotor sebelum biaya | −0.0116R |
| Total setelah biaya | −44.62R |
| Max drawdown | 46.63R (≈35.0% pada risiko grade B 0.75%/trade, tanpa jeda harian) |
| BE tercapai | 111 trade |
| Partial tercapai | 75 trade |
| Penolakan sizing, skenario standar 11.26 USD | 400/400 (`min_lot_risk_too_high`) |
| Penolakan sizing, skenario cent 1126 USC | 0/400 — semua diterima (lot raw grade A ±0.21 lot pada SL 8 pip; lot minimum hanya ±0.071%) |

Keluar: time_stop 315, hard_time_stop 44, sl_or_be 36, tp_final 5.

**EV negatif → tidak ada apa pun yang diaktifkan.** Ini hasil
yang diharapkan dari baseline nol-drift dikurangi biaya spread
0.10R (EV kotor ±0 membuktikan simulator tidak mengarang edge).
Usulan penyesuaian sebelum sampel baru dikumpulkan secara paper:

1. Kumpulkan sampel forward paper (paused dari eksekusi real,
   mode paper) sampai memory per simbol/pola ≥ 20 sampel, lalu
   biarkan gerbang EV memakai `p_win_hist` nyata, bukan prior 0.50.
2. Naikkan syarat mutu secara terpisah pada sampel baru
   (mis. hanya grade A) dan ukur ulang; jangan menyetel seed
   atau mengubah data sampai hasil terlihat bagus.
3. Perketat gerbang biaya bila spread broker nyata lebih lebar
   dari asumsi (SL ≥ 2.2× dan target ≥ 4× spread sudah wajib).
4. Keputusan owner sudah dijalankan di kode: pengukuran dari
   tick value broker + deteksi cent dari `currency` akun.
   Skenario cent menerima 400/400 setup secara sizing, tetapi
   EV nol-drift tetap negatif, jadi ini hanya membuka jalan
   *sizing* — bukan izin trading. Terminal tetap harus login
   ke akun cent oleh owner (bot tidak mengganti akun), dan
   selama masih akun standar 11 USD semua trade tetap ditolak.
5. Terapkan batas harian pada evaluasi berikutnya: max drawdown
   kumulatif di atas mengabaikan pause harian (loss 3%/profit
   4%), sehingga DD taktis harian akan jauh lebih kecil.

Sebagai konteks tambahan (bukan backtest formula baru), 246
trade tertutup lama di DB produksi sistem lama mencatat win rate
±39.8% dan avg R ±−0.04 — konsisten dengan kesimpulan bahwa
konfigurasi lama tidak memiliki expectancy positif.

## 6. Batasan yang jujur

- Tidak ada rumus yang menjamin setiap trade profit. Yang bisa
  dijamin: risiko terukur, BE cepat, partial profit, dan gate
  yang menolak trade berkualitas rendah.
- Dengan saldo 11 USD, profit realistis dalam satuan sen;
  kenaikan persentase terlihat besar hanya karena basis kecil.
- Backtest/simulan bukan jaminan masa depan; slippage dan
  spread broker bisa lebih buruk daripada asumsi mana pun.
- Bot tetap paused sampai owner memutuskan sendiri untuk
  mengaktifkan. Keputusan jalan keluar lot minimum sudah diambil
  (akun cent); yang belum terjadi adalah login akun cent di
  terminal oleh owner dan pembuktian EV pada sampel paper nyata.

## 7. Validasi

- `pytest` mencakup: ladder sizing A/B/C, penolakan min-lot,
  gerbang EV, urutan BE/partial/trail/time-stop, penolakan akun
  real saat `ALLOW_LIVE=false` (risk dan execution), nilai
  config baru, determinisme simulator ≥300 trade, serta tiga
  kasus akun cent: standar USD menolak, cent USC menerima lot
  minimum, dan tick value kosong fail-closed.
- Server dijalankan sekali dengan `EXECUTION_MODE=paper` dan
  `START_PAUSED=true`: `/api/status` harus menunjukkan
  `paused: true`, mode paper, guard real aktif bila akun real,
  dan tidak ada order keluar. Lihat laporan akhir pekerjaan.
