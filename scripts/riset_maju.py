"""Uji maju TANPA ORDER untuk dua aturan dari riset besar (docs/riset_besar.md). Disetujui pengguna 30-12-2026.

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

DATA: hanya sinyal pada candle yang dibuka pada/setelah 2026-12-24 00:00 UTC (sesudah 23 Desember, belum dipakai riset).
 Bar M5 broker (baca-saja) digabung menjadi M15/H1, spread = candle M5 pertama. Cache sendiri di data/lab/maju (benih = cache
 riset; data riset tidak diubah). Candle belum lengkap tidak dipakai; posisi dicatat setelah tertutup.

VONIS (ditetapkan sekarang, trade diurutkan menurut waktu masuk):
 * trade ke-50  : rata-rata R <= 0 -> DIHENTIKAN.
 * trade ke-100 : rata-rata R > 0 dan t >= 2.3 -> LULUS (baru dibicarakan untuk dipasang), selain itu TIDAK LULUS.
 * sebelum itu  : BERJALAN. t dihitung dengan klaster per hari trading (batas 17:00 New York).

Tidak ada order yang dikirim. Tidak menyalakan MT5.

    python scripts/riset_maju.py             # perbarui data (bila MT5 jalan), hitung, tulis laporan
    python scripts/riset_maju.py --run       # hitung dari cache saja
    python scripts/riset_maju.py --selftest
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import hashlib
import inspect
import json
import math
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import riset_besar as RB  # noqa: E402
import riset_sinyal as RS  # noqa: E402
import scalp_lab as SL  # noqa: E402

DIR = SL.LAB_DIR / "maju"
LEDGER = DIR / "ledger.csv"
STATE = DIR / "state.json"
SEED_DIR = SL.LAB_DIR / "bars_m5"
REPORT = ROOT / "docs" / "uji_maju.md"

FREEZE_AT = pd.Timestamp("2026-12-24 00:00")
CEK_HENTI, CEK_LULUS, T_LULUS = 50, 100, 2.3
TF_RULE = {"M15": "15min", "H1": "1h"}
RULES = {
    "A": dict(nama="GBPUSD M15, lawan tembusan range Asia", sym="GBPUSD", tf="M15", keluar="E5", jenis="kandidat"),
    "B": dict(nama="Emas H1, ikut tembusan 10 candle", sym="XAUUSD", tf="H1", keluar="E6", jenis="pengamatan"),
}
KOLOM = ["aturan", "sinyal_utc", "arah", "masuk_utc", "harga", "sl", "keluar_utc", "r", "r_kotor", "spread_pt", "hari",
         "sinyal_ts", "keluar_ts"]


def _epoch(t: pd.Timestamp) -> int:
    return int(t.tz_localize("UTC").timestamp())


def _jam(ts: int) -> str:
    return f"{pd.to_datetime(int(ts), unit='s'):%Y-%m-%d %H:%M}"


# ----------------------------------------------------------------------------- data
def muat_m5(sym: str):
    """(M5 berindeks UTC, point): cache uji maju, atau benih dari cache riset."""
    p = DIR / f"{sym}_M5.pkl"
    if not p.exists():
        p = SEED_DIR / f"{sym}.pkl"
    if not p.exists():
        return None
    with open(p, "rb") as f:
        d = pickle.load(f)
    return RB._utc(d["M5"]), float(d["point"])


def perbarui(syms: list[str], log=print) -> bool:
    """Tarik bar M5 terbaru (baca-saja) ke cache uji maju. Tidak menyalakan MT5."""
    if not SL.terminal_running():
        log("  uji maju: MT5 tidak berjalan, data tidak diperbarui.")
        return False
    import MetaTrader5 as mt5
    import long_data as LD

    if not mt5.initialize():
        log("  uji maju: MT5 tidak bisa dibaca, data tidak diperbarui.")
        return False
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        now = pd.Timestamp.now("UTC").tz_localize(None)
        for s in syms:
            got = LD.fetch(s, "M5")
            if got is None:
                log(f"  ! {s}: tidak ada data M5")
                continue
            df, point, _ = got
            df.index = SL._ns(df.index)
            df = df[df.index + pd.Timedelta("5min") <= now]
            lama = muat_m5(s)
            if lama is not None:
                df = pd.concat([lama[0], df])
                df = df[~df.index.duplicated(keep="first")].sort_index()     # bar yang sudah pernah dilihat tidak diganti
            with open(DIR / f"{s}_M5.pkl", "wb") as f:
                pickle.dump({"M5": df, "point": point}, f)
            log(f"  uji maju {s:7s} {len(df):7d} bar M5 s/d {str(df.index[-1])[:16]} UTC")
    finally:
        mt5.shutdown()
    return True


def bingkai(m5: pd.DataFrame, point: float, sym: str, tf: str):
    """M5 -> Frame riset (M15/H1). Candle terakhir yang belum lengkap dibuang."""
    df = RB._fill_spread(RB._utc(m5))
    akhir = df.index[-1] + pd.Timedelta("5min")
    g = df.resample(TF_RULE[tf], label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "tick_volume": "sum", "spread": "first"})
    g = g.dropna(subset=["open"])
    g = g[g.index + pd.Timedelta(TF_RULE[tf]) <= akhir]
    g.index = g.index.as_unit("ns")
    return RB.Frame(sym, tf, g, point)


# ----------------------------------------------------------------------------- aturan
def sinyal(rid: str, P) -> tuple[np.ndarray, np.ndarray]:
    """Mask (beli, jual) per candle sinyal, sudah lewat gerbang dan filter. Sama dengan riset (diperiksa --selftest)."""
    mL, mS = P.masks()
    if rid == "A":
        T = P.T
        ah, al = RS.session_range(T["ldn_day"], T["ldn_min"], 0, 420, P.h, P.l)
        (atas, bawah), _ = RS.range_break(T["ldn_day"], T["ldn_min"], ah, al, P.c, 420, 720)
        fi = RB.FILTERS.index("bot")
        beli, jual = bawah & mL[fi], atas & mS[fi]                      # dilawan
    else:
        hi, lo = RS.prev(RB.IT.rmax(P.h, 10)), RS.prev(RB.IT.rmin(P.l, 10))
        fi = RB.FILTERS.index("semua")
        beli, jual = RS.first_of(P.c > hi) & mL[fi], RS.first_of(P.c < lo) & mS[fi]
    dua = beli & jual
    return beli & ~dua, jual & ~dua


def trades(rid: str, P, mulai_ts: int, mulai_bar: int = 0) -> tuple[list[dict], dict | None]:
    """Trade tertutup berurutan dari candle sinyal >= mulai_ts dan >= mulai_bar (satu posisi; jeda setelah rugi).
    Posisi yang belum tertutup menghentikan daftar, karena sinyal sesudahnya belum bisa dinilai."""
    ex = dict(RB.EXITS)[RULES[rid]["keluar"]]
    beli, jual = sinyal(rid, P)
    idx = np.flatnonzero((beli | jual) & (P.ts >= mulai_ts))
    if not len(idx):
        return [], None
    isb = beli[idx]
    rb, _, xb = RB.outcomes(P, ex, True, idx)
    rs, _, xs = RB.outcomes(P, ex, False, idx)
    gb = RB.outcomes(P, ex, True, idx, 0.0)[0]
    gs = RB.outcomes(P, ex, False, idx, 0.0)[0]
    r, g, xi = np.where(isb, rb, rs), np.where(isb, gb, gs), np.where(isb, xb, xs)
    cd = max(900, RB.TF_MIN[P.tf] * 60)
    digit = max(0, int(round(-math.log10(P.point))))
    busy, out = int(mulai_bar), []
    for k, i in enumerate(idx):
        if i < busy:
            continue
        m = i + 1
        naik = bool(isb[k])
        harga = P.o[m] + (P.spr[m] if naik else 0.0)
        jarak = ex["sl"] * P.atr[i]
        dasar = dict(aturan=rid, sinyal_utc=_jam(P.ts[i]), arah="beli" if naik else "jual", masuk_utc=_jam(P.ts[m]),
                     harga=round(float(harga), digit), sl=round(float(harga - jarak if naik else harga + jarak), digit),
                     spread_pt=round(float(P.spr[m] / P.point), 1), hari=int(P.T["tday"][m]), sinyal_ts=int(P.ts[i]))
        if xi[k] < 0:
            kini = (P.c[-1] - harga) if naik else (harga - (P.c[-1] + P.spr[-1]))
            return out, dict(dasar, r_sementara=round(float(kini / jarak), 3))
        e = int(xi[k])
        out.append(dict(dasar, keluar_utc=_jam(P.ts[e]), keluar_ts=int(P.ts[e]), r=float(r[k]), r_kotor=float(g[k])))
        busy = e
        if r[k] < 0:
            busy = max(e, int(np.searchsorted(P.ts, P.ts[e] + cd, side="left")))
    return out, None


def catat(lama: pd.DataFrame, frames: dict, mulai_ts: int, log=print) -> tuple[pd.DataFrame, dict]:
    """Tambahkan trade yang baru tertutup ke buku. Baris lama TIDAK diubah; perbedaan hanya diperingatkan."""
    baru, terbuka = [], {}
    for rid, P in frames.items():
        punya = lama[lama.aturan == rid].sort_values("sinyal_ts")
        lanjut, buka = trades(rid, P, mulai_ts)
        if len(punya):
            ulang = {x["sinyal_ts"]: x["r"] for x in lanjut}
            beda = sum(1 for t, r in zip(punya.sinyal_ts, punya.r) if abs(ulang.get(int(t), np.inf) - r) > 1e-6)
            if beda:
                log(f"  PERINGATAN uji maju {rid}: {beda} trade di buku berbeda dari hitung ulang (data broker berubah?); "
                    "buku dipertahankan.")
            akhir = punya.iloc[-1]
            cd = max(900, RB.TF_MIN[P.tf] * 60)
            bar = int(np.searchsorted(P.ts, int(akhir.keluar_ts), side="left"))
            if akhir.r < 0:
                bar = max(bar, int(np.searchsorted(P.ts, int(akhir.keluar_ts) + cd, side="left")))
            lanjut, buka = trades(rid, P, int(akhir.sinyal_ts) + 1, bar)
        baru += lanjut
        terbuka[rid] = buka
    if baru:
        tambah = pd.DataFrame(baru)[KOLOM]
        lama = tambah if not len(lama) else pd.concat([lama, tambah], ignore_index=True)
    return lama.sort_values(["sinyal_ts", "aturan"]).reset_index(drop=True), terbuka


def baca_buku() -> pd.DataFrame:
    if LEDGER.exists():
        return pd.read_csv(LEDGER)
    return pd.DataFrame(columns=KOLOM)


# ----------------------------------------------------------------------------- penilaian
def klaster_t(r: np.ndarray, hari: np.ndarray) -> float:
    d, kode = np.unique(hari, return_inverse=True)
    S = np.bincount(kode, weights=r, minlength=len(d))[None, :]
    N = np.bincount(kode, minlength=len(d))[None, :]
    return float(RB.split_stats(S, N, 0, len(d)).t.iloc[0])


def vonis(baris: pd.DataFrame) -> tuple[str, str]:
    """Dua titik periksa yang ditetapkan di muka; baris sudah diurutkan menurut waktu masuk."""
    r = baris.r.to_numpy(float)
    n = len(r)
    if n >= CEK_HENTI and r[:CEK_HENTI].mean() <= 0:
        return "DIHENTIKAN", f"rata-rata {CEK_HENTI} trade pertama {r[:CEK_HENTI].mean():+.3f} R"
    if n >= CEK_LULUS:
        m, t = r[:CEK_LULUS].mean(), klaster_t(r[:CEK_LULUS], baris.hari.to_numpy()[:CEK_LULUS])
        ket = f"{CEK_LULUS} trade pertama: {m:+.3f} R, t {t:+.2f}"
        return ("LULUS", ket) if m > 0 and t >= T_LULUS else ("TIDAK LULUS", ket)
    target = CEK_HENTI if n < CEK_HENTI else CEK_LULUS
    return "BERJALAN", f"{n} dari {target} trade untuk titik periksa berikutnya"


def code_hash() -> str:
    fungsi = (sinyal, trades, vonis, klaster_t, bingkai, RS.session_range, RS.range_break, RS.first_of, RS.prev, RS.time_ctx,
              RB.IT.rmax, RB.IT.rmin, RB.Frame, RB.outcomes, RB._fill_spread)
    tetap = dict(freeze=str(FREEZE_AT), cek=[CEK_HENTI, CEK_LULUS, T_LULUS], rules=RULES, gate=RB.GATE, warm=RB.WARM,
                 keluar={k: dict(RB.EXITS)[k] for k in ("E5", "E6")})
    teks = "".join(inspect.getsource(f) for f in fungsi) + json.dumps(tetap, sort_keys=True)
    return hashlib.sha256(teks.encode("utf-8")).hexdigest()[:16]


def ringkas(buku: pd.DataFrame, terbuka: dict, frames: dict) -> dict:
    out = {}
    for rid, rule in RULES.items():
        g = buku[buku.aturan == rid].sort_values("sinyal_ts")
        r = g.r.to_numpy(float)
        status, ket = vonis(g)
        # t tidak bermakna (bisa meledak) bila rata-rata tiap hari sama, mis. trade-trade awal sama-sama kena SL
        beda = len(r) > 1 and float(np.ptp(g.groupby("hari").r.mean().to_numpy())) > 1e-9
        out[rid] = dict(rule, n=len(g), win=float((r > 0).mean()) if len(r) else None, net=float(r.mean()) if len(r) else None,
                        total=float(r.sum()), t=klaster_t(r, g.hari.to_numpy()) if beda else None, status=status, ket=ket,
                        terbuka=terbuka.get(rid),
                        data_akhir=_jam(frames[rid].ts[-1]) if rid in frames else None)
    return out


def _angka(x, pola: str) -> str:
    return "-" if x is None or not np.isfinite(x) else format(x, pola)


def tulis_laporan(buku: pd.DataFrame, rk: dict, run_at: str, h: str) -> None:
    L = ["# Uji maju tanpa order\n",
         f"_Dibuat otomatis oleh `scripts/riset_maju.py` pada {run_at} UTC (kode `{h}`). Jangan diedit manual._\n",
         "**Tidak ada order yang dikirim ke akun.** Sinyal dicatat dari harga yang sudah terjadi, hasilnya dihitung setelah spread. "
         f"Hanya sinyal sejak {FREEZE_AT:%Y-%m-%d} (UTC), yaitu data yang belum dipakai riset. Alasan dan batasannya ada di "
         "`docs/riset_besar.md`.\n",
         "## Status\n",
         "| aturan | jenis | status | trade | win | rata-rata (R) | total (R) | t | data sampai (UTC) |",
         "|---|---|---|---:|---:|---:|---:|---:|---|"]
    for rid, s in rk.items():
        L.append(f"| {rid}. {s['nama']} | {s['jenis']} | **{s['status']}** | {s['n']} | "
                 f"{_angka(None if s['win'] is None else 100 * s['win'], '.0f')}{'%' if s['win'] is not None else ''} | "
                 f"{_angka(s['net'], '+.3f')} | {_angka(s['total'] if s['n'] else None, '+.2f')} | {_angka(s['t'], '+.2f')} | "
                 f"{s['data_akhir'] or '-'} |")
    L.append("")
    for rid, s in rk.items():
        L.append(f"* {rid}: {s['ket']}.")
        b = s["terbuka"]
        if b:
            L.append(f"  Posisi bayangan masih terbuka: {b['arah']} sejak {b['masuk_utc']} UTC di {b['harga']} (SL awal {b['sl']}), "
                     f"sementara {b['r_sementara']:+.2f} R.")
    L += ["",
          f"Vonis ditetapkan di muka: pada trade ke-{CEK_HENTI} dihentikan bila rata-rata <= 0; pada trade ke-{CEK_LULUS} lulus "
          f"bila rata-rata > 0 dan t >= {T_LULUS}. Angka sebelum itu belum berarti apa-apa.\n",
          "## Trade tercatat (terbaru di atas, paling banyak 40)\n",
          "| aturan | sinyal (UTC) | arah | harga masuk | SL awal | keluar (UTC) | hasil (R) |",
          "|---|---|---|---:|---:|---|---:|"]
    for x in buku.sort_values("sinyal_ts", ascending=False).head(40).itertuples():
        L.append(f"| {x.aturan} | {x.sinyal_utc} | {x.arah} | {x.harga} | {x.sl} | {x.keluar_utc} | {x.r:+.2f} |")
    if not len(buku):
        L.append("| - | belum ada trade tertutup | | | | | |")
    L += ["", "## Aturan (dibekukan 30 Desember 2026)\n", "```", __doc__.split("DATA:")[0].split("\n", 2)[2].rstrip(), "```", ""]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L), encoding="utf-8")


def baris_skill(rk: dict) -> list[str]:
    isi = "; ".join(f"{rid} {s['nama']}: "
                    + (f"{s['n']} trade, rata-rata {_angka(s['net'], '+.3f')} R" if s["n"] else "belum ada trade tertutup")
                    + f", {s['status']}" for rid, s in rk.items())
    return [f"* Uji maju tanpa order sejak {FREEZE_AT:%Y-%m-%d} (`docs/uji_maju.md`, bukan pemicu masuk): {isi}."]


# ----------------------------------------------------------------------------- jalankan
def daily(log=print, update: bool = True) -> dict:
    RB.lower_priority()
    if update:
        perbarui([r["sym"] for r in RULES.values()], log)
    frames = {}
    for rid, rule in RULES.items():
        got = muat_m5(rule["sym"])
        if got is None:
            log(f"  ! uji maju {rid}: tidak ada data M5 {rule['sym']}")
            continue
        frames[rid] = bingkai(*got, rule["sym"], rule["tf"])
    h = code_hash()
    st = {}
    if STATE.exists():
        try:
            st = json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            st = {}
    if st.get("registered_hash") and st["registered_hash"] != h:
        log(f"  PERINGATAN: kode uji maju berubah ({st['registered_hash']} -> {h}); catatan lama dibuat dengan kode berbeda.")
    buku, terbuka = catat(baca_buku(), frames, _epoch(FREEZE_AT), log)
    DIR.mkdir(parents=True, exist_ok=True)
    buku.to_csv(LEDGER, index=False)
    rk = ringkas(buku, terbuka, frames)
    run_at = f"{pd.Timestamp.now('UTC'):%Y-%m-%d %H:%M}"
    st = dict(registered_hash=st.get("registered_hash") or h, hash_now=h, freeze_at=str(FREEZE_AT), last_run=run_at,
              rules=rk, skill_lines=baris_skill(rk))
    STATE.write_text(json.dumps(st, indent=1), encoding="utf-8")
    tulis_laporan(buku, rk, run_at, st["registered_hash"])
    for rid, s in rk.items():
        log(f"  uji maju {rid}: {s['n']} trade, rata-rata {_angka(s['net'], '+.3f')} R, {s['status']}")
    log(f"  Laporan uji maju: {REPORT}")
    return rk


# ----------------------------------------------------------------------------- uji mandiri
def _benih(sym: str) -> pd.DataFrame:
    with open(SEED_DIR / f"{sym}.pkl", "rb") as f:
        return RB._utc(pickle.load(f)["M5"])


def selftest() -> bool:
    ok = True

    def check(name, cond, extra=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"  [{'OK' if cond else 'GAGAL'}] {name} {extra}")

    RB.lower_priority()
    riset = {"A": RB.prepare("GBPUSD", "M15"), "B": RB.prepare("XAUUSD", "H1")}
    # 1. sinyal sama persis dengan mesin riset
    for rid, nama, lawan, flt in (("A", "ASIA_TEMBUS", True, "bot"), ("B", "DONCHIAN_10", False, "semua")):
        P = riset[rid]
        b, s = RB.signals(P)[0][nama]
        if lawan:
            b, s = s, b
        mL, mS = P.masks()
        fi = RB.FILTERS.index(flt)
        lm, sm = b & mL[fi], s & mS[fi]
        dua = lm & sm
        mb, ms = sinyal(rid, P)
        check(f"sinyal {rid} sama dengan riset", np.array_equal(mb, lm & ~dua) and np.array_equal(ms, sm & ~dua),
              f"({int(mb.sum())} beli, {int(ms.sum())} jual)")
    # 2. hasil holdout sama dengan angka di docs/riset_besar.md
    for rid, awal, hold, n_riset, net_riset in (("A", "2025-08-01", "2026-09-01", 26, 0.501), ("B", "2023-10-01", "2026-03-01", 227, 0.139)):
        P = riset[rid]
        ts0 = int(P.ts[np.argmax(P.T["tday"] >= RB.day_code(awal))])
        r = np.array([x["r"] for x in trades(rid, P, ts0)[0] if x["hari"] >= RB.day_code(hold)])
        check(f"{rid}: holdout sama dengan riset", len(r) == n_riset and abs(r.mean() - net_riset) < 0.0006,
              f"(n {len(r)} vs {n_riset}, net {r.mean():+.4f} vs {net_riset:+.3f})")
    # 3. jalur data uji maju (M5 digabung) dibanding data riset
    for rid, hold, akhir_hari in (("A", "2026-09-01", 99999999), ("B", "2026-03-01", 99999999)):
        rule = RULES[rid]
        P = riset[rid]
        point = P.point
        Q = bingkai(_benih(rule["sym"]), point, rule["sym"], rule["tf"])
        a = pd.DataFrame({k: getattr(P, k) for k in ("o", "h", "l", "c")}, index=P.ts)
        b = pd.DataFrame({k: getattr(Q, k) for k in ("o", "h", "l", "c")}, index=Q.ts)
        j = a.merge(b, left_index=True, right_index=True, suffixes=("_a", "_b"))
        d = np.array([np.abs(j[f"{k}_a"] - j[f"{k}_b"]).to_numpy() for k in "ohlc"])
        persis = float((d < point / 2).all(axis=0).mean())
        p99 = float(np.nanquantile(d.max(axis=0) / pd.Series(Q.atr, index=Q.ts).reindex(j.index).to_numpy(), 0.99))
        ts0 = int(Q.ts[np.argmax(Q.T["tday"] >= RB.day_code(hold))])
        ts_end = int(min(P.ts[-1], Q.ts[-1]))
        ra = np.array([x["r"] for x in trades(rid, P, ts0)[0] if x["keluar_ts"] <= ts_end])
        rb = np.array([x["r"] for x in trades(rid, Q, ts0)[0] if x["keluar_ts"] <= ts_end])
        check(f"{rid}: candle dari M5 (nyaris) sama dengan data riset", p99 < 0.05,
              f"({100 * persis:.1f}% persis; 99% selisih <= {p99:.3f} ATR; {len(j)} candle)")
        check(f"{rid}: hasil jalur M5 mendekati riset sejak {hold}", abs(len(ra) - len(rb)) <= 0.05 * len(ra) + 1
              and abs(ra.mean() - rb.mean()) < 0.05, f"(riset n {len(ra)} {ra.mean():+.3f}; M5 n {len(rb)} {rb.mean():+.3f})")
    # 4. buku tambah-saja: pembaruan bertahap (data dipotong-potong) = sekali hitung; tidak ada intip masa depan
    m5 = {rid: _benih(r["sym"]) for rid, r in RULES.items()}
    mulai = _epoch(pd.Timestamp("2026-09-01"))
    potong = [pd.Timestamp(x) for x in ("2026-09-03 09:17", "2026-09-08 14:02", "2026-09-30 23:59", "2026-10-02 10:00",
                                        "2026-10-26 08:31", "2026-11-13 21:55", "2026-12-01 00:00")] + [None]
    buku = pd.DataFrame(columns=KOLOM)
    pesan: list[str] = []
    for t in potong:
        fr = {rid: bingkai(m5[rid] if t is None else m5[rid][m5[rid].index < t], riset[rid].point, r["sym"], r["tf"])
              for rid, r in RULES.items()}
        buku, _ = catat(buku, fr, mulai, pesan.append)
    penuh, _ = catat(pd.DataFrame(columns=KOLOM), fr, mulai, pesan.append)
    sama = len(buku) == len(penuh) and (buku.sinyal_ts.to_numpy() == penuh.sinyal_ts.to_numpy()).all() \
        and np.allclose(buku.r.to_numpy(float), penuh.r.to_numpy(float)) and (buku.keluar_ts.to_numpy() == penuh.keluar_ts.to_numpy()).all()
    check("buku bertahap = sekali hitung", sama and not pesan, f"({len(buku)} vs {len(penuh)} trade, {len(pesan)} peringatan)")
    ulang, _ = catat(buku.copy(), fr, mulai, pesan.append)
    check("dijalankan ulang tidak menambah baris", len(ulang) == len(buku), f"({len(ulang)} vs {len(buku)})")
    for rid in RULES:
        g = buku[buku.aturan == rid].sort_values("sinyal_ts")
        check(f"{rid}: tidak ada posisi bertumpuk", (g.sinyal_ts.to_numpy()[1:] >= g.keluar_ts.to_numpy()[:-1]).all())
    # 5. vonis
    def buat(r):
        return pd.DataFrame({"r": r, "hari": np.arange(len(r))})

    rng = np.random.default_rng(3)
    check("vonis: berjalan", vonis(buat(np.full(10, 0.2)))[0] == "BERJALAN")
    check("vonis: dihentikan di trade 50", vonis(buat(np.r_[np.full(50, -0.1), np.full(60, 1.0)]))[0] == "DIHENTIKAN")
    check("vonis: lulus", vonis(buat(rng.normal(0.4, 1.0, 100)))[0] == "LULUS")
    check("vonis: tidak lulus", vonis(buat(np.r_[np.tile([1.1, -1.0], 50)]))[0] == "TIDAK LULUS")
    print("UJI MANDIRI:", "LULUS" if ok else "ADA YANG GAGAL", "| hash", code_hash())
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true", help="hitung dari cache tanpa membaca MT5")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return 0 if selftest() else 1
    daily(update=not a.run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
