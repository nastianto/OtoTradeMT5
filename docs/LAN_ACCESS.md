# OtoTrade MT5 - Laporan Mode LAN + Keamanan Kontrol

Tanggal: 2026-12-08
Mesin: Windows, Wi-Fi DHCP, IP LAN saat pengujian: 10.191.250.16

## Perubahan

### 1. Halaman (API mengikuti origin)
- `frontend/public/virtual-office.html` (source) dan `frontend/dist/virtual-office.html`:
  - Sebelum: `const API=(location.protocol.startsWith("http")&&location.port==="8010")?"":"http://127.0.0.1:8010";`
  - Sesudah: `const API=(location.protocol==="http:"||location.protocol==="https:")?location.origin:"http://127.0.0.1:8010";`
  - Artinya: http/https -> origin halaman sendiri (protocol+host+port, benar untuk localhost maupun IP LAN); file:// -> fallback http://127.0.0.1:8010.
- Kedua salinan identik (SHA256 sama: 4B07A3EE0BD4D4DA57131EAD657636A4AD0E9FE478D2536E1C384998F1BA77D7).

### 2. CORS (`backend/app/main.py`)
- Daftar origin eksplisit dipertahankan (localhost/127.0.0.1:5173 dan :8010, "null" untuk file://).
- Ditambah origin `http://<IP-LAN>:<PORT>` yang dideteksi otomatis (`detect_lan_ip()`).
- Ditambah `allow_origin_regex` khusus private range RFC1918 (10.x, 172.16-31.x, 192.168.x) pada port aplikasi.
- Tetap `allow_credentials=True`, TIDAK memakai `allow_origins=["*"]`.

### 3. Peluncuran
- Baru: `run_backend_lan.bat` -> bind `0.0.0.0:8010`, mencetak `http://<IP-LAN>:8010`, membuka localhost di browser mesin ini.
- Baru: `backend/scripts/lan_ip.py` (deteksi IP LAN otomatis, tanpa hardcode).
- `run_backend.bat` TIDAK diubah (tetap 127.0.0.1:8010).
- README: bagian "Mode LAN" + catatan Windows Firewall (didokumentasikan, tidak diubah otomatis) dan pembaruan bagian Keamanan.

### 4. Keamanan endpoint state-changing
- Baru: `backend/app/security.py` -> `LocalOnlyControlMiddleware` (ASGI murni) + `is_loopback_host()`.
- Semua POST/PUT/PATCH/DELETE di bawah `/api/` dari klien non-loopback -> 403 dengan detail:
  "Endpoint kontrol hanya bisa dipanggil dari mesin lokal (loopback). Akses dari perangkat lain di LAN bersifat baca-saja; buka dashboard di http://127.0.0.1 untuk pause/resume/kill atau mengubah config."
- Selalu aktif (tidak bergantung env var / alamat bind), fail-closed untuk host tak dikenal, tidak mempercayai X-Forwarded-For.
- GET (status, positions, events, decisions, news, equity, trades, agents, config baca) tetap bebas dari LAN.
- `frontend/src/App.jsx`: tombol Pause/Resume, Scan, Telegram test, Close all, Kill switch, Hold all, Reset limit, Tutup posisi, Hold posisi, dan Simpan config dinonaktifkan bila host bukan localhost/127.0.0.1/::1; banner "Mode baca-saja dari LAN" ditampilkan. (Sekaligus memperbaiki bug lama: `control`/`busy` kini diteruskan ke komponen Trades.)
- Tidak ada autentikasi password/token yang disimpan di repo; `.env` tidak disentuh.

### 5. Tes
- Baru: `tests/test_api_security.py` (loopback diterima, LAN ditolak untuk kontrol/config, GET tetap boleh dari LAN, regex CORS privat).
- Hasil: `75 passed, 1 warning in 30.80s` (warning deprecation httpx dari lingkungan, bukan kegagalan).

## Bukti akses dari "perangkat lain"

Instance uji KEDUA dijalankan di `0.0.0.0:8011` (bukan 8010; instance 8010 tidak disentuh - saat itu tidak ada listener OtoTrade di 8010).
Catatan jujur: tidak ada perangkat fisik kedua; request dikirim dari mesin ini ke alamat LAN-nya sendiri sehingga alamat sumber yang dilihat server adalah 10.191.250.16 (bukan loopback), setara dengan klien LAN untuk aturan ini.

```
GET  http://10.191.250.16:8011/api/status          -> HTTP 200
     {"mode":"paper","execution_mode":"paper","paused":true,"open_trades":0,...}

POST http://10.191.250.16:8011/api/control/pause   -> HTTP 403
     {"detail":"Endpoint kontrol hanya bisa dipanggil dari mesin lokal (loopback)..."

POST http://127.0.0.1:8011/api/control/pause       -> HTTP 200
     {"ok":true,"action":"pause","paused":true}

GET  http://127.0.0.1:8011/api/status              -> HTTP 200
```

CORS (instance uji):
```
OPTIONS /api/control/pause  Origin: http://10.191.250.16:8010
  -> 200, access-control-allow-origin: http://10.191.250.16:8010, allow-credentials: true
GET /api/status            Origin: http://10.191.250.16:8010
  -> access-control-allow-origin: http://10.191.250.16:8010
GET /api/status            Origin: http://8.8.8.8:8010
  -> tanpa header access-control-allow-origin
```

Halaman via LAN:
```
GET http://10.191.250.16:8011/virtual-office.html -> 200, berisi
const API=(location.protocol==="http:"||location.protocol==="https:")?location.origin:"http://127.0.0.1:8010";
```

## Status trading
- `/api/status`: `mode=paper`, `execution_mode=paper`, `paused=true`, `kill_switch=false`, `open_trades=0`, `trades_today=0`.
- Banner startup: "tidak berlaku (paper: simulasi lokal tanpa order_send)".
- Instance uji dihentikan setelah pengujian (port 8011); tidak ada order yang dibuat.

## Yang belum bisa dibuktikan
- Akses dari perangkat fisik lain (HP/laptop) belum dicoba; bukti di atas memakai alamat LAN sebagai tujuan dan sumber dari mesin yang sama.
- Izin Windows Firewall untuk python.exe di jaringan privat tidak diubah/diuji otomatis; hanya didokumentasikan di README.
