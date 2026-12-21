# Virtual Office 3D — Lewu Betang Nansarunai: laporan pengerjaan

Tanggal verifikasi: 7 Desember 2026 (jam lokal browser ~09.05–09.13).
Halaman: `frontend/virtual-office.html`, disalin byte-identik ke
`frontend/dist/virtual-office.html` (terverifikasi `identical True`).
`frontend/dist/vo.html` sekarang halaman pengalihan ke `virtual-office.html`
(terverifikasi: membuka `/vo.html` berakhir di `/virtual-office.html`).

## Bagian 1 — Realisme tampilan (yang benar-benar diubah)

### Manusia bersendi baru (pengganti silinder/ball lama)
- Kerangka hierarkis: panggul → tulang belakang (dada bernafas) → bahu →
  siku → tangan; panggul → paha → lutut → betis → sepatu. Proporsi total
  ~1,7 m: tungkai 0,86 m, torso, leher, kepala dengan rahang, telinga,
  hidung, alis, mata (putih+iris) yang bisa berkedip, mulut senyum yang
  terbuka saat bicara. Tinggi pinggul berdiri/duduk berinterpolasi halus.
- Identitas per agen: Budi rambut abu + kacamata, Andi rambut pendek,
  Siti rambut panjang + sanggul + kacamata, Rudi topi/cap. Warna kulit,
  baju, dan celana berbeda per agen.
- Animasi satu sumbu waktu (`clock.elapsedTime` + `dt` yang sama):
  - napas halus (dada membesar ±2,8%, bahu naik-turun) saat diam,
  - kedip berkala (timer acak 2,2–5,2 dtk, durasi 0,14 dtk),
  - kepala menoleh ke lawan bicara (yaw dibatasi ±1 rad, pitch halus),
    ke monitor saat bekerja, menyapu pelan saat idle,
  - langkah kaki saat berjalan (ayunan paha berlawanan, lutut menekuk
    saat fase swing, ayunan lengan berlawanan, bob badan, kecepatan
    berakselerasi halus, badan berputar mulus mengikuti arah jalan),
  - duduk di kursi meja (paha horizontal, betis vertikal, transisi
    berdiri↔duduk halus) dan mengetik (siku menekuk + jitter kecil),
  - gestur bicara: lengan dominan terangkat, siku melipat dengan ritme
    `sin`, anggukan kepala kecil, mulut membuka/menutup mengikuti bicara,
  - pose berpikir: tangan terangkat ke dagu selama indikator "sedang
    menulis" tampil.

### Ruangan Lewu Betang (identitas rumah panjang dipertahankan)
- Lantai dan dinding bertekstur kayu prosedural (canvas: papan, urat kayu,
  paku) dan dinding anyaman; karpet tengah bermotif geometris
  Dayak (canvas) + runner lorong; tiang panggung di bawah rumah
  (instanced), tangga depan tengah, papan nama "LEWU BETANG NANSARUNAI",
  pilar dalam dengan cincin warna merah/emas/hijau, perisai motif di
  dinding, atap ijuk: lereng belakang penuh, depan terbuka (cutaway)
  dengan kasau hanya di ujung, gable segitiga di kedua ujung.
- Perabot: 4 meja kerja (monitor menyala dengan grafik bergerak +
  label mode, keyboard, mouse, kertas, mug, lampu meja, bayangan kontak),
  kursi kayu, sofa + meja kopi, dapur kecil (counter, bak cuci, ketel,
  rak toples, kulkas), rak buku (instanced, warna-warni), tanaman pot,
  keranjang buah, tikar gulung, lentera gantung.
- Papan pasar besar di dinding belakang berisi data API sungguhan:
  status paused, mode, can-trade, equity/balance, posisi terbuka,
  keputusan terakhir, scan terakhir, judul berita terbaru.
- Bayangan: satu directional light dengan shadow map 2048 (PCFSoft),
  bayangan kontak radial palsu (ambient occlusion sederhana) di bawah
  agen/meja/sofa/dapur; hanya **satu** lampu yang menghasilkan bayangan.

### Pencahayaan mengikuti jam sungguhan
- Keyframe per jam (malam/pagi/siang/sore/senja): warna + intensitas
  matahari, posisi matahari melintasi langit (timur→barat), warna
  latar/langit + fog, emissivity kaca jendela, dan intensitas lampu
  lentera dalam ruangan berinterpolasi. Chip jam di toolbar menampilkan
  waktu lokal + nama fase (Pagi/Siang/Sore/Senja/Malam).

### Kamera
- Orbit halus dengan inersia (posisi & target di-lerp eksponensial,
  tidak ada lompatan): seret untuk memutar, roda untuk zoom (6–44 m),
  auto-orbit pelan setelah 7 detik tanpa interaksi.
- Mode **Ikuti pembicara** (default): target kamera beralih mulus ke
  agen yang sedang bicara; mode **Orbit bebas** mengelilingi rumah.
- Klik agen (raycast, dibedakan dari drag) → fokus: kamera mendekat
  (radius 7,2 m) dan kartu info nama/peran/kegiatan tampil; kartu agen
  di panel kanan juga bisa diklik. Esc / tombol × menutup fokus.

### Kinerja (yang diterapkan)
- Geometri unit dipakai ulang (box/sphere), segmen silinder 10–16,
  sphere 14–20; instancing untuk tiang panggung, pohon, dan buku;
  `pixelRatio` dibatasi 1,75; tekstur monitor diperbarui bergiliran
  (1 meja per 1,4 dtk); papan pasar diperbarui saat data berubah.
- **Batasan jujur:** angka "60 fps di 1080p" **tidak terverifikasi** di
  lingkungan ini — browser headless dengan render GPU perangkat lunak
  (SwiftShader) hanya ~1 fps pada 1836×928 sehingga tidak mewakili
  GPU asli. Mitigasi di atas diterapkan, tetapi klaim 60 fps perlu
  diukur di mesin ber-GPU.

## Bagian 2 — Komunikasi antar agen yang natural

- Mesin giliran (turn-taking) baru: satu sesi = pasangan agen berjalan
  ke titik temu di tengah ruangan (titik tengah posisi keduanya),
  saling berhadapan, lalu berbicara bergantian: pembuka → tanggapan
  (setuju / mempertanyakan / melaporkan) → kadang penutup. Tidak ada
  agen yang bicara serentak; ada jeda berpikir dengan indikator
  "sedang menulis" di panel + pose berpikir + bubble "•••", baru pesan
  muncul. Durasi tampil pesan proporsional dengan panjang kalimat.
- Bahasa: Indonesia percakapan sopan, 1–3 kalimat per pesan, sapaan
  waktu (pagi/siang/sore/malam), saling memanggil nama, variasi pembuka/
  penangggapan/penutup dengan anti-pengulangan (template yang baru
  dipakai dikeluarkan dari pilihan sampai habis). Kadang ada kalimat
  santai singkat (kopi/istirahat) sebagai penutup.
- Isi hanya dari API (semua diverifikasi dari respons sungguhan):
  `/api/status` (paused, mode paper, balance/equity, posisi terbuka,
  win rate statistik, rentetan kalah, waktu scan terakhir, koneksi
  terminal), `/api/decisions` (keputusan terakhir: simbol + keputusan +
  keyakinan bila ada), `/api/news` (judul berita terbaru dikutip apa
  adanya), `/api/positions` (cadangan hitung posisi). Refresh status
  8 detik; decisions/news/positions 60 detik.
- Pengaman isi: tidak ada template yang mengklaim order dieksekusi,
  posisi dibuka, atau profit didapat. Keputusan selain `NO_TRADE`
  selalu dibingkai "catatan keputusan, bukan eksekusi". Ada penyaring
  akhir `sanitizeText` yang mengganti kalimat berbahaya menjadi
  pernyataan status aman (mis. pola "order terkirim", "profit hari ini",
  "eksekusi berhasil"). Rudi secara berkala menegaskan status paused.
  Panel status tetap menampilkan "PnL Tercatat Hari Ini" apa adanya
  dari API (saat verifikasi $0.00) — itu data status, bukan klaim agen.
- Bubble 3D tersinkron: diperbarui **setiap frame** mengikuti posisi
  kepala agen (bug lama: posisi dibekukan sekali saat muncul), muncul
  saat berpikir ("•••") dan bicara, hilang setelah durasi baca, dan
  di-clamp agar tidak terpotong tepi layar.
- Mode luring: bila fetch gagal, halaman tetap berjalan penuh —
  chip "Mode luring — backend belum terhubung" / "Luring · data terakhir
  HH:MM:SS", pesan agen memakai template luring eksplisit dan ditandai
  "(luring)", tidak ada angka status yang dipakai, dan kegagalan fetch
  **tidak** menulis error ke konsol.
- LLM: **tidak dipakai dari halaman** (alasan di bagian keterbatasan).
  Jalur template kontekstual di atas adalah jalur utama sekaligus
  fallback; biaya LLM dari halaman = 0.
- Sesi pertama menunggu refresh data pertama selesai (+ timeout 8 dtk)
  agar tidak ada pesan luring palsu saat backend sebenarnya daring
  (bug ini ditemukan saat verifikasi dan sudah diperbaiki).

## three.js lokal
- `frontend/vendor/three.min.js` dan `frontend/dist/vendor/three.min.js`
  (651.423 byte, identik) dimuat lebih dulu; CDN jsDelivr hanya sebagai
  cadangan bila vendor gagal/timeout. Satu-satunya modifikasi salinan:
  peringatan deprecation di baris pertama diganti `void 0,` agar konsol
  bersih. Bila keduanya gagal, halaman menampilkan pesan jelas dan
  percakapan teks tetap berjalan tanpa layar kosong.

## Bukti verifikasi
- Screenshot (browser Orca, halaman dari http://127.0.0.1:8010/virtual-office.html):
  - `docs/virtual-office-3d.png` — tampak keseluruhan rumah panjang,
    agen berjalan ke titik temu, bubble Rudi, panel status daring paused/paper.
  - `docs/virtual-office-3d-desk.png` — papan pasar terbaca (Paused, paper,
    $11.26/$11.26, 0 posisi, GBPJPY NO_TRADE, berita), Siti duduk di meja,
    kartu fokus Rudi tampil.
  - `docs/virtual-office-3d-offline.png` — hasil uji luring (lihat bawah).
- Uji luring dilakukan dengan menimpa `window.fetch` menjadi reject di
  tab uji (backend **tidak** dihentikan/diubah): chip berubah menjadi
  "Luring · data terakhir 09.12.21", pesan agen muncul berbunyi
  "…halaman sedang mode luring… (luring)", dan konsol browser bersih.
- Klik kartu agen Andi → mode fokus + kartu info tampil (terverifikasi
  via eval main-world: `mode=focus`, radius kamera menyusut ke 7,5 m).
- Konsol browser: tidak ada entry error selama load, percakapan, fokus,
  maupun mode luring.
- `node --check` pada skrip utama halaman: lolos.

## Hasil pytest
```
64 passed in 7.54s
```
(dijalankan dengan `.venv\Scripts\python.exe -m pytest -q`; catatan:
`python` sistem tanpa venv gagal di *collection* karena
`pydantic_settings` tidak terpasang di interpreter sistem — itu kondisi
lingkungan sebelum perubahan ini, bukan regresi.)

## Konfirmasi keamanan
- Status API saat selesai: `mode=paper`, `execution_mode=paper`,
  `allow_live=false`, `start_paused=true`, `paused=true`,
  `can_trade=false`, `open_trades=0`. File `.env` tidak diubah.
- Halaman hanya melakukan GET ke `/api/status`, `/api/decisions`,
  `/api/news`, `/api/positions` (terverifikasi dari isi file). Tidak ada
  `order_send`, tidak ada POST, tidak ada panggilan `/api/control`.
- Backend tidak dihentikan, tidak diubah, dan tidak di-restart; file
  yang diubah hanya di `frontend/` dan `docs/`.

## Yang tidak bisa dikerjakan dengan baik (terus terang)
1. **Angka 60 fps belum terbukti** — lingkungan verifikasi memakai
   render perangkat lunak ~1 fps; mitigasi performa sudah diterapkan
   tetapi klaim fps GPU asli belum diukur.
2. **LLM tidak dihubungkan dari halaman.** Proyek memang punya
   `LLMClient` (budget harian di backend), tetapi tidak ada endpoint
   backend untuk chat sehingga menghubungkannya berarti mengubah backend
   (di luar izin tugas) atau mengirim kredensial dari browser (dilarang).
   Sesuai klausul tugas, generator template dipakai sebagai jalur
   utama — percakapan tetap kontekstual terhadap data API tanpa biaya.
3. **Manusia masih model prosedural primitif bersendi**, bukan mesh
   manusia fotorealistik: proporsi, pakaian, rambut, dan animasi sudah
   jauh lebih manusiawi daripada tabung lama, tetapi wajah/tangan tetap
   sederhana. Ini keterbatasan pendekatan single-file tanpa aset model.
4. Jam pencahayaan memakai waktu lokal browser yang membuka halaman,
   bukan jam server/timezone lain.
5. Judul berita dari feed berbahasa Inggris dikutip apa adanya
   (dipotong maks. 110 karakter); tidak diterjemahkan.
6. Di tab yang tidak terlihat (background), `requestAnimationFrame`
   dapat ter-throttle browser sehingga animasi melambat (dt dibatasi);
   percakapan berbasis timer tetap berjalan.
