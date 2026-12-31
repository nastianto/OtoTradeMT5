# Uji maju tanpa order

_Dibuat otomatis oleh `scripts/riset_maju.py` pada 2026-12-30 17:02 UTC (kode `027597cfdc08add2`). Jangan diedit manual._

**Tidak ada order yang dikirim ke akun.** Sinyal dicatat dari harga yang sudah terjadi, hasilnya dihitung setelah spread. Hanya sinyal sejak 2026-12-24 (UTC), yaitu data yang belum dipakai riset. Alasan dan batasannya ada di `docs/riset_besar.md`.

## Status

| aturan | jenis | status | trade | win | rata-rata (R) | total (R) | t | data sampai (UTC) |
|---|---|---|---:|---:|---:|---:|---:|---|
| A. GBPUSD M15, lawan tembusan range Asia | kandidat | **BERJALAN** | 0 | - | - | - | - | 2026-12-23 01:15 |
| B. Emas H1, ikut tembusan 10 candle | pengamatan | **BERJALAN** | 0 | - | - | - | - | 2026-12-23 00:00 |

* A: 0 dari 50 trade untuk titik periksa berikutnya.
* B: 0 dari 50 trade untuk titik periksa berikutnya.

Vonis ditetapkan di muka: pada trade ke-50 dihentikan bila rata-rata <= 0; pada trade ke-100 lulus bila rata-rata > 0 dan t >= 2.3. Angka sebelum itu belum berarti apa-apa.

## Trade tercatat (terbaru di atas, paling banyak 40)

| aturan | sinyal (UTC) | arah | harga masuk | SL awal | keluar (UTC) | hasil (R) |
|---|---|---|---:|---:|---|---:|
| - | belum ada trade tertutup | | | | | |

## Aturan (dibekukan 30 Desember 2026)

```
ATURAN DIBEKUKAN sebelum data uji maju dilihat (jangan diubah; perubahan mengubah hash kode dan memunculkan peringatan):

 A  GBPUSD M15, lawan tembusan range Asia (riset: ASIA_TEMBUS / balik / bot / E5). Satu-satunya "kandidat" menurut aturan riset.
    * Range Asia = high/low pukul 00:00-07:00 London.
    * Pukul 07:00-12:00 London: close M15 pertama di ATAS range -> JUAL; pertama di BAWAH range -> BELI (satu kali per arah per hari).
    * Hanya 07:00-20:00 UTC, ATR14 / rata-rata 20 ATR = 0.8-1.6, spread <= 10% ATR, bukan 20:45-23:15 UTC.
    * Masuk di open candle berikutnya. SL 1.5 ATR, trailing 2 ATR, paling lama 96 candle.
 B  XAUUSD H1, ikut tembusan 10 candle (riset: DONCHIAN_10 / ikut / semua / E6). PENGAMATAN, bukan kandidat.
    * Close pertama di atas high tertinggi 10 candle sebelumnya -> BELI; pertama di bawah low terendah -> JUAL.
    * Spread <= 10% ATR, bukan 20:45-23:15 UTC. Masuk di open candle berikutnya. SL 3 ATR, keluar setelah 12 candle.
 Umum: ATR14 (rata-rata sederhana) pada time frame sinyal; satu posisi per aturan; setelah rugi jeda maks(15 menit, 1 candle);
 BELI bayar ask, JUAL di bid; hasil dalam R (jarak SL awal) setelah spread. Komisi, slippage, dan swap tidak dihitung.
```
