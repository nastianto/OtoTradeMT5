# Mode uji `demo_permissive`

> **BUKAN strategi tervalidasi.** Mode ini hanya untuk membuktikan bahwa
> jalur eksekusi bisa membuka posisi di akun DEMO. Riset sebelumnya
> menunjukkan EV negatif; jangan menyimpulkan edge dari hasil mode ini.

## Menyalakan / mematikan

- Default: **OFF** (`config/agents.yaml` → `pipeline.demo_permissive: false`,
  `.env` → `DEMO_PERMISSIVE=0`).
- Nyalakan: `pipeline.demo_permissive: true` **atau** `DEMO_PERMISSIVE=1`
  (env di-OR dengan YAML), lalu restart backend.
- Matikan: `false` / `0` pada keduanya, lalu restart.

## Yang berubah saat AKTIF (hanya bila akun MT5 DEMO)

| Gate | Default | Mode uji |
|---|---|---|
| `min_candidate_score` | 60 | 45 |
| `min_brief_confidence` | 0.45 | 0.30 |
| `min_manager_confidence` | 0.45 | 0.30 |
| Stage 4 (trigger M1) | wajib | opsional bila skor ≥ 45 dan H1/M5 searah |
| Maks posisi terbuka | `risk.yaml` (2) | ditahan di 3, `risk.yaml` yang lebih ketat tetap menang |
| Maks posisi per simbol | 1 | 1 |
| Cooldown per simbol | tetap | tetap |

Stage 1/2/3, guard akun real, sizing, batas risiko harian, dan **EV gate**
tidak diubah.

## Pagar keamanan

- Hanya aktif bila `trade_mode != 2` (bukan akun REAL). Bila akun REAL
  terdeteksi, mode menolak dan mencatat event error, walau
  `DEMO_PERMISSIVE=1`.
- `ALLOW_LIVE=false` tetap berlaku.
- `config/risk.yaml` dan jalur order real tidak disentuh.

## Penanda

- Payload keputusan: `mode` / `strategy_mode` = `demo_permissive`.
- Thesis plan: diawali `[DEMO PERMISSIVE ...]`.
- Record `trades.strategy_mode` dan `orders.strategy_mode`.
- Dashboard menampilkan banner merah dan pill `DEMO PERMISSIVE`.
- Trade mode ini **tidak** dimasukkan ke `trade_memory` (tidak menggeser
  skor/cooldown pembelajaran simbol).

## Entry paksa uji (`demo_force_entry`)

Jalur terpisah untuk membuktikan order bisa dibuka di akun demo:

- Syarat: `EXECUTION_MODE=demo` **dan** `DEMO_FORCE_ENTRY=1` (default 0).
- Akun REAL (`trade_mode=2`) selalu ditolak, walau flag aktif.
- Maksimal **satu** posisi hasil entry paksa dalam satu waktu (bukan per
  simbol). Setelah posisi ditutup, jalur boleh dipakai lagi.
- Kandidat terbaik dari scan terakhir, lot minimum simbol, SL struktur
  kandidat atau 1.0 x ATR M5 (dengan jarak minimum `stops_level`), TP dari
  RR kandidat minimal 1.0.
- Risiko satu trade diperiksa terhadap batas keras **3% equity**.
- Penanda: `decision.source=demo_force_entry`, comment order
  `FORCED-DEMO-...`, `trades.strategy_mode=demo_force_entry`, banner
  dashboard "ENTRY PAKSA UJI".
- EV gate strategi dilewati HANYA di jalur ini. Ini **bukan sinyal
  strategi** dan bukan bukti edge.

### Magic & adopsi posisi

Order entry paksa memakai `MT5_MAGIC` instance yang menjalankannya. Bila
instance produksi menemukan posisi broker ber-comment `FORCED-DEMO...`
yang belum ada di database, posisi itu diadopsi dan tetap ditandai
`strategy_mode=demo_force_entry` (bukan trade strategi). Filter magic
tetap eksplisit (int atau daftar magic), bukan wildcard.

