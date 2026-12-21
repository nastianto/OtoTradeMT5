# OtoTrade MT5

Sistem trading forex multi-agen untuk MetaTrader 5: **Agent 1 Macro & Regime → Agent 2 Signal Hunter → Agent 3 Portfolio Manager → Agent 4 Execution Supervisor**, dengan dashboard React, risk engine deterministik, formula scalping 6 tahap, dan notifikasi Telegram. Model tiap agen dikonfigurasi di `config/agents.yaml`.

> **Status:** mode **paper** dan **paused** secara default (`EXECUTION_MODE=paper`, `ALLOW_LIVE=false`, `START_PAUSED=true`). Tidak ada jaminan profit.
>
> ⚠️ **Peringatan akun real:** terminal yang terhubung adalah akun REAL (trade_mode=2). Guard di risk engine dan execution engine menolak semua eksekusi non-paper ke akun real selama `ALLOW_LIVE=false`, walau `AUTO_EXECUTE=true`. Jangan menyalakan live tanpa keputusan sadar dan modal yang memadai — pada saldo ±11 USD, lot minimum broker 0.01 sudah berisiko ±7% equity per posisi (SL 8 pip EURUSD), sehingga sistem menolak trade. Lihat `docs/SCALPING_FORMULA.md`.

---

## 1. Arsitektur

```
MT5 Terminal (akun terhubung; eksekusi real diblokir guard)
   │  OHLC multi-timeframe, tick, posisi, order
   ▼
MarketData + Indicators + News/Calendar
   │
   ▼
Agent 1 — Macro & Regime  (config/agents.yaml)
   │  brief: bias, regime, levels, skenario, confidence
   ▼
Agent 2 — Signal Hunter   (config/agents.yaml)
   │  kandidat + skor kualitas 6 tahap (grade A/B/C)
   ▼
Agent 3 — Portfolio Mgr   (config/agents.yaml)
   │  keputusan BUY/SELL/WAIT/NO_TRADE + entry/SL/TP/RR
   ▼
Risk Engine (deterministik, tidak bisa dilawan LLM)
   │  persen equity per grade (A 1.5% / B 0.75% / C 0%), hard cap 3%,
   │  daily loss 3%, profit lock 4%, max 10 trade & 2 loss per hari,
   │  RR ≥ 1.4, news blackout 20 mnt, gerbang EV > 0.05R
   ▼
Agent 4 — Execution Sup.  (config/agents.yaml, advisory only)
   │  verdict proceed / wait / abort
   ▼
Execution Engine → MT5 order_send + SL/TP server-side  (hanya bila
   │                mode non-paper DAN guard akun real lolos;
   │                mode paper tidak pernah memanggil order_send)
   ▼
Monitoring 3 detik: BE 0.5R+buffer, partial 50% di 0.7R, trailing
setelah 1R, invalidation, time stop 12 mnt, hard stop 20 mnt,
weekend close. Tanpa averaging/martingale.
```

**Prinsip keselamatan:**

- LLM **tidak pernah** memanggil `order_send`. Hanya `ExecutionEngine` yang boleh.
- Lot dihitung risk engine; angka lot dari LLM diabaikan.
- SL/TP dipasang langsung di server setelah fill. SL hanya boleh dipertahankan atau diperketat.
- `AUTO_EXECUTE=false` → sinyal tetap dicatat tetapi tidak dieksekusi.
- `AutoTrading` MT5 OFF → eksekusi demo ditolak dengan pesan jelas.
- Kill switch menutup semua posisi jika drawdown melewati batas.

---

## 2. Kebutuhan

- Windows (MetaTrader5 Python package hanya Windows)
- MetaTrader 5 terminal + akun (default sistem paper/paused; akun real terhubung akan diblokir guard)
- Python 3.13 (venv sudah disiapkan di `.venv`)
- Node.js 20+ (untuk build dashboard)
- API key OpenCode + bot Telegram (opsional)

---

## 3. Setup

> **Pasang di PC/laptop lain:** buat paket dengan `.\.venv\Scripts\python.exe scripts\make_release.py` (hasil di `release\`). Di PC tujuan: ekstrak, jalankan `setup.bat`, isi `.env`, lalu `run_backend.bat`. Langkah lengkap ada di `PANDUAN_INSTALASI.txt` (ikut di dalam zip). `.env`, `.venv`, dan `data\` tidak ikut dikemas.
>
> **Keep-awake:** `KEEP_AWAKE=true` (default) mencegah PC/laptop sleep selama server berjalan; layar tetap boleh mati dan pengaturan daya kembali normal saat server berhenti.

### 3.1 Backend

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Opsional untuk aplikasi desktop (`run_desktop.py` / build `.exe` via `OtoTradeMT5.spec`):

```powershell
.\.venv\Scripts\python.exe -m pip install pywebview pyinstaller
```

### 3.2 Konfigurasi `.env`

Salin `.env.example` menjadi `.env`, lalu isi:

| Variabel | Arti |
|---|---|
| `EXECUTION_MODE` | `paper` (simulasi) / `demo` / `live` |
| `AUTO_EXECUTE` | `true` untuk eksekusi otomatis |
| `ALLOW_LIVE` | harus `false` sampai Anda benar-benar siap |
| `START_PAUSED` | `true` = selalu mulai dalam keadaan pause; `false` = mengikuti status Pause terakhir yang tersimpan (bila belum pernah di-Pause, langsung aktif dan, dengan `AUTO_EXECUTE=true`, order otomatis jalan). Banner di jendela `run_backend.bat` menuliskan status mulai yang sebenarnya |
| `OPENCODE_API_KEY` | API key OpenCode |
| `DEMO_PERMISSIVE` / `DEMO_FORCE_ENTRY` | mode uji khusus akun demo (default `0`) |
| `TELEGRAM_ENABLED` / `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | notifikasi |
| `MAX_LLM_CALLS_PER_DAY` | pagar biaya harian |
| `PAPER_STARTING_BALANCE` | saldo awal simulasi mode paper |
| `MT5_MAGIC` | penanda order milik bot |

Jangan pernah commit `.env`.

### 3.3 Frontend

```powershell
cd frontend
npm install
npm run build      # menghasilkan frontend/dist yang dilayani backend
```

Untuk pengembangan: `npm run dev` (Vite di port 5173, proxy ke backend 8010).

---

## 4. Menjalankan

1. **Buka MetaTrader 5** dan login. Perhatikan banner startup backend: server akun, `trade_mode` (2 = REAL), dan status `ALLOW_LIVE`.
2. Klik tombol **Algo Trading** di toolbar sampai berstatus hijau (`trade_allowed=true`) — hanya relevan bila suatu saat mode non-paper dipakai secara sadar.
3. Jalankan:

```powershell
.\run_backend.bat
```

Skrip membuka dashboard dan menjalankan server dalam keadaan **paused** (dari `.env`); skrip tidak mengaktifkan trading.

atau manual:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8010
```

4. Buka `http://127.0.0.1:8010` (dashboard) atau `http://127.0.0.1:8010/docs` (API). Virtual Office 3D ada di tombol **Virtual Office 3D** pada dashboard, atau langsung di `http://127.0.0.1:8010/virtual-office.html`.
5. Cek `/api/status`: `paused`, `mode`, `allow_live`, dan `real_account_guard_active` harus sesuai harapan sebelum melakukan apa pun. Jika **AutoTrading MT5 OFF**, order non-paper akan ditolak sampai tombol dinyalakan.

### Jalankan atau matikan dari Desktop (Windows)

File pintasan di Desktop, **`OtoTrade MT5 - Jalankan atau Matikan Server.bat`**, memanggil `kontrol_server.bat` di folder proyek (logikanya ada di `server_control.ps1`). Klik dua kali:

- **Server belum jalan** → MetaTrader 5 dinyalakan bila belum berjalan (menunggu 20 detik agar login), lalu server dijalankan lewat `run_backend.bat` dalam jendela yang diminimalkan di taskbar, dan skrip menunggu sampai `/api/ping` menjawab.
- **Server sedang jalan** → muncul menu: `D` buka dashboard (Enter), `M` matikan, `R` mulai ulang, `K` keluar.

Dari terminal: `.\kontrol_server.bat start | stop | restart | status` (opsi tambahan: `-Yes` tanpa konfirmasi, `-DryRun` hanya menampilkan rencana, `-NoMt5` tanpa menyalakan MT5, `-NoBrowser`).

Cara kerjanya, agar aman dipakai berulang:

- **Tidak pernah membuat server kedua.** Server kedua akan memulai bot kedua pada akun yang sama sebelum gagal terkunci di port 8010, jadi `start` menolak bila sudah ada proses `uvicorn … app.main:app` atau port 8010 dipakai program lain (kode keluar 2 dan 3), dan dua klik bersamaan dicegah dengan kunci (kode 5).
- **Mati dengan rapi.** `stop` mengirim Ctrl+C ke konsol server, sama seperti menekan Ctrl+C sendiri, sehingga bot, koneksi MT5, dan database ditutup normal. Hanya bila tidak berhenti dalam 40 detik, proses server dihentikan paksa. Yang disentuh hanya proses server OtoTrade (dikenali dari `uvicorn` + `app.main:app`) dan jendela cmd pembungkusnya; program lain, termasuk MetaTrader 5, tidak.
- **Posisi terbuka.** Bila ada posisi terbuka, `stop` menampilkan daftarnya dan meminta konfirmasi: SL/TP tetap dijaga broker, tetapi bot tidak mengelola posisi (trailing/breakeven) selama server mati.
- Jangan menutup jendela server dengan tombol X (itu mematikan paksa); pakai file ini.

### Mode LAN (dibuka dari HP/laptop lain di WiFi yang sama)

```powershell
.\run_backend_lan.bat
```

Skrip ini menjalankan backend yang sama tetapi bind ke `0.0.0.0:8010` (bukan `127.0.0.1`) dan mencetak alamat LAN yang bisa dibuka dari perangkat lain, misalnya `http://10.191.250.16:8010`. IP LAN dideteksi otomatis; alamatnya bisa berubah karena DHCP, jadi jalankan ulang skrip bila berubah. `run_backend.bat` yang lama tetap localhost-only.

- **Windows Firewall:** koneksi masuk dari perangkat lain mungkin diblokir. Izinkan `python.exe` pada jaringan **Privat** lewat Windows Security → Firewall & network protection → *Allow an app through firewall*. Skrip tidak mengubah firewall secara otomatis.
- **Keamanan:** dari perangkat lain dashboard bersifat **baca-saja**. Endpoint GET (status, posisi, berita, equity, dst.) tetap bisa diakses, tetapi endpoint yang mengubah state (`POST /api/control/*`, `/api/config/*`) menolak klien non-loopback dengan **403**, dan tombol Pause/Resume/Kill/Config dinonaktifkan di halaman. Kontrol tetap hanya dari mesin server: `http://127.0.0.1:8010`.
- **Virtual Office:** `virtual-office.html` menentukan alamat API dari origin halaman itu sendiri, jadi otomatis benar baik dibuka dari `127.0.0.1` maupun dari IP LAN (fallback `http://127.0.0.1:8010` hanya untuk `file://`).
- Jangan pernah expose port ini ke internet; ini hanya untuk jaringan lokal tepercaya.

Health check:

```powershell
.\.venv\Scripts\python.exe backend\scripts\doctor.py
.\.venv\Scripts\python.exe backend\scripts\smoke_llm.py
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe scripts\backtest_replication.py --trades 400
```

Hasil backtest hipotetis terakhir: `docs/BACKTEST_REPORT.md`. Rumus final: `docs/SCALPING_FORMULA.md`.

---

## 5. Jadwal engine

| Job | Interval |
|---|---|
| Monitor posisi & order | 3 detik |
| Equity snapshot + kill switch | 60 detik |
| Scan kandidat | 15 detik (`scan_interval_seconds`) |
| Riset H1 | interval 5 menit (job `h1_research`) |
| Refresh berita/kalender | 10 menit |
| Post-trade notes | 10 menit |
| Knowledge refresh | 5 menit |
| Daily review | 21:00 UTC |
| Housekeeping | 1 jam |
| Telegram command poll/listener | long-poll realtime + jaring pengaman 4 detik |

Saat `paused=true`, scan pipeline tidak berjalan (monitoring posisi tetap berjalan).

Pipeline hanya berjalan pada sesi yang diizinkan per simbol, dengan cooldown dan batas keputusan harian.

---

## 6. Perintah Telegram

Kirim ke bot `OtoTradeMT5_Anas_bot`:

```
/status            ringkasan akun, terminal, LLM budget
/positions         posisi terbuka
/pause             hentikan entry baru (monitoring tetap)
/resume            lanjutkan trading
/scan              paksa analisa semua simbol (memakai kuota LLM)
/news              berita terbaru
/models            pemakaian model hari ini
/closeall confirm  tutup semua posisi
/kill              kill switch: tutup semua + berhenti
/unkill            reset kill switch
/help              daftar perintah
```

---

## 7. Konfigurasi trading

- `config/symbols.yaml` — simbol, spread maksimum, sesi, cluster, `min_rr` ≥ 1.4 (risiko per simbol dihapus).
- `config/risk.yaml` — semua batas keras, ladder risiko per grade, manajemen posisi, sesi UTC.
- `config/agents.yaml` — model, fallback, temperature, pipeline threshold.
- `docs/SCALPING_FORMULA.md` — rumus final 6 tahap dalam bahasa Indonesia.

Profil risiko **persen equity per grade** (detail di `docs/SCALPING_FORMULA.md`):

| Parameter | Nilai |
|---|---|
| Risk per trade | Grade A 1.5% / Grade B 0.75% / Grade C 0% (skip) |
| Batas keras per trade | 3% equity — lot minimum di atas ini ditolak |
| Max daily loss / profit lock | 3% / 4% |
| Max trade & loss per hari | 10 trade, 2 loss (3 loss beruntun = stop hari) |
| Max open positions | 2 (1 per simbol) |
| Min RR | 1.4 (TP1 0.7R ×50% + final ≥1.4R ×50%) |
| Max spread | 1.2× batas simbol; SL ≥ 2.2× spread, target ≥ 4× spread |
| News blackout | 20 menit (high impact) |
| EV minimum | > 0.05R setelah biaya |
| Breakeven | 0.5R + buffer 0.5 pip |
| Partial TP | 50% di 0.7R |
| Trailing | setelah 1.0R, 1.1× ATR M5, hanya maju |
| Time stop / hard stop | 12 menit bila progress <0.35R / 20 menit |
| Kill switch | drawdown 10% |

---

## 8. API utama

| Method | Endpoint | Fungsi |
|---|---|---|
| GET | `/api/status` | status lengkap engine |
| GET | `/api/positions` | posisi MT5 |
| GET | `/api/trades` | riwayat trade |
| GET | `/api/decisions` / `/api/briefs` | output Agent 2 / Agent 1 |
| GET | `/api/events` | audit log |
| GET | `/api/equity` | kurva equity |
| GET | `/api/symbols` / `/api/symbols/{s}` | watchlist + detail multi-TF |
| GET | `/api/news` | berita + kalender |
| GET | `/api/entry-conditions` | kondisi masuk (spread vs ATR, gerbang biaya, jam termurah) per simbol; baca-saja |
| POST | `/api/control/{pause\|resume\|scan\|closeall\|kill}` | kontrol (closeall/kill butuh `?confirm=true`) |
| WS | `/api/ws` | status realtime |

---

## 9. Struktur proyek

```
backend/app/
  main.py           FastAPI + lifespan
  api.py            REST + WebSocket
  orchestrator.py   scheduler, pipeline 4 agen, state, Telegram commands
  execution.py      order, SL/TP, BE, trailing, partial, reconcile, paper
  risk.py           hard risk checks + position sizing + gerbang EV
  scalping.py       formula 6 tahap murni (grade, sizing, skor, EV, manajemen)
  backtest.py       simulator hipotetis untuk replikasi backtest
  mt5_client.py     wrapper MetaTrader5 (filling fallback, offset server)
  market.py         multi-TF context, DXY proxy, chart
  indicators.py     EMA/RSI/MACD/ATR/ADX, swing, pattern, candidate score
  news.py           RSS + ForexFactory calendar + blackout
  entry_conditions.py  panel "Kondisi masuk": biaya masuk per simbol (baca-saja, tidak mengubah aturan bot)
  llm.py            OpenCode Responses API, retry, fallback, audit log
  db.py             SQLite (WAL) models
  telegram.py       notifier + command polling
  stats.py          PnL/R/DD/PF
  agents/           macro.py, hunter.py, manager.py, executor.py, prompts.py
scripts/            backtest, walk-forward, ORB/trend/exit-grid/entry-audit (CLI)
docs/               SCALPING_FORMULA.md, BACKTEST_REPORT.md, laporan uji lain
config/             symbols.yaml, risk.yaml, agents.yaml
backend/scripts/    doctor.py, smoke_llm.py
frontend/           React + Vite dashboard
kontrol_server.bat, server_control.ps1   jalankan/matikan server dari Desktop Windows (lihat bagian 4)
tests/              unit test inti
data/               SQLite, log, chart (di-ignore git)
```

---

## 10. Troubleshooting

| Gejala | Solusi |
|---|---|
| `AutoTrading MT5 OFF` | klik tombol **Algo Trading** di terminal |
| `10030 Unsupported filling mode` | klien mencoba FOK → IOC → RETURN otomatis; broker ini memakai FOK untuk FX |
| Bid/ask XAUUSD = 0 | harga jatuh ke close M15; eksekusi tetap memvalidasi bid/ask > 0 |
| LLM 429 | model free harus lewat prefix `opencode-go/`; klien retry + fallback |
| `No module named six` | `pip install six` (dependensi mplfinance) |
| Dashboard kosong | jalankan `npm run build` di `frontend/`, lalu restart backend |
| MT5 disconnect | engine reconnect otomatis; cek terminal login |

---

## 11. Keamanan

- Kredensial yang pernah dikirim lewat chat sebaiknya **dirotasi**: ganti API key OpenCode dan token bot Telegram, lalu perbarui `.env` (jangan lewat chat).
- Dashboard tidak memiliki autentikasi password. Bind default hanya `127.0.0.1`; mode LAN (`run_backend_lan.bat`) membuka endpoint **baca** ke jaringan privat, sedangkan endpoint yang mengubah state (kontrol/config) hanya menerima loopback dan menolak klien LAN dengan 403. Jangan expose ke internet tanpa reverse proxy + autentikasi.
- `ALLOW_LIVE=false`, `EXECUTION_MODE=paper`, dan `START_PAUSED=true`. Guard akun real (trade_mode=2) menolak eksekusi non-paper walau `AUTO_EXECUTE=true`. Jangan ubah sampai forward test paper/demo berjalan konsisten **dan** EV setelah biaya terbukti positif pada sampel baru.
- Pada saldo sekitar 11 USD standar, lot minimum 0.01 dengan SL 8 pip EURUSD = ±7% equity, sehingga sizing menolak trade. Keputusan owner: **akun cent**. Nilai pip diukur dari `trade_tick_value`/`trade_tick_size` broker (fail-closed bila kosong) dan jenis akun dideteksi dari `account_info.currency` (mis. USC), bukan nama server. Pada akun cent, 0.01 lot/SL 8 pip jauh di bawah 1.5% sehingga lot minimum boleh jalan — hard cap 3% tetap berlaku. Bot tidak mengganti login akun MT5; owner yang login ke akun cent di terminal. Khusus **mode paper**, `paper_allow_min_lot: true` mengizinkan lot minimum pada saldo kecil apa adanya (peringatan `paper_min_lot_override`) agar forward-test simulasi tetap bisa jalan dengan saldo yang ada; jalur demo/live tetap menolak di atas 3% tanpa pengecualian.
