"""Riset terisolasi ORB per sesi + investigasi kelayakan data berita.

Read-only terhadap MT5 (rates/symbol_spec) dan sumber kalender
publik yang sama dengan modul news. Tidak ada order_send dan
tidak ada perubahan config live.
"""
from __future__ import annotations

import json
import pickle
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import httpx  # noqa: E402
import pandas as pd  # noqa: E402

from app.config import get_symbols_config, target_symbols  # noqa: E402
from app.mt5_client import MT5Client  # noqa: E402
from app.news import CALENDAR_URL, FEEDS  # noqa: E402
from app.orb import find_orb_setups, orb_outcomes_for_candidate, prepare_orb_frames, summarize_orb_cells  # noqa: E402

CACHE_DIR = ROOT / "data" / "walkforward_cache"
TF_BARS = {"H1": 20000, "M5": 50000, "M1": 50000}


def _pull_staged(client, symbol: str, tf: str, bars: int):
    first = client.rates(symbol, tf, int(bars))
    n0 = 0 if first is None else len(first)
    if n0 >= bars * 0.98:
        return first.tail(bars) if n0 > bars else first
    frames = [first] if n0 else []
    offset = n0
    while offset < bars:
        part = client.rates(symbol, tf, 25000, start_pos=offset)
        if part is None or len(part) == 0:
            break
        frames.append(part)
        offset += len(part)
        if len(part) < 25000:
            break
    if not frames:
        return first
    merged = pd.concat(frames).sort_index()
    merged = merged[~merged.index.duplicated(keep="first")].sort_index()
    return merged.tail(bars)


def _load_frame(client, symbol: str, tf: str, bars: int):
    cache = CACHE_DIR / f"{symbol}_{tf}_{int(bars)}.pkl"
    if cache.exists():
        with cache.open("rb") as fh:
            return pickle.load(fh), "cache"
    df = _pull_staged(client, symbol, tf, int(bars))
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with cache.open("wb") as fh:
        pickle.dump(df, fh, protocol=4)
    return df, "pulled"


def investigate_news() -> dict:
    """Periksa timestamp berita high-impact historis 2026 yang tersedia.

    Sumber: DB lokal (read-only), file di data/, dan URL kalender
    yang sama dengan modul news (ff_calendar_thisweek). Semua
    temuan dicatat apa adanya; tidak ada timestamp yang dikarang.
    """
    result: dict = {"db": {}, "files": [], "sources": {}, "conclusion_2026_historical_available": False}
    db_path = ROOT / "data" / "ototrade.db"
    days_2026: set[str] = set()
    if db_path.exists():
        try:
            con = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
            cur = con.cursor()
            for table in ("calendar_events", "news_items"):
                try:
                    n = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    result["db"][table] = {"rows": int(n)}
                except Exception as exc:  # noqa: BLE001
                    result["db"][table] = {"error": str(exc)[:200]}
            try:
                rows = cur.execute(
                    "SELECT substr(event_time,1,10) d, COUNT(*) FROM calendar_events "
                    "WHERE substr(event_time,1,4)='2026' AND lower(impact)='high' GROUP BY d").fetchall()
                days_2026.update(r[0] for r in rows)
                rng = cur.execute("SELECT MIN(event_time), MAX(event_time) FROM calendar_events").fetchone()
                result["db"]["calendar_events"]["range"] = [rng[0], rng[1]]
                result["db"]["calendar_events"]["high_impact_2026_days"] = len(rows)
                result["db"]["calendar_events"]["high_impact_2026_events"] = int(sum(r[1] for r in rows))
            except Exception as exc:  # noqa: BLE001
                result["db"]["calendar_error"] = str(exc)[:200]
            con.close()
        except Exception as exc:  # noqa: BLE001
            result["db"]["error"] = str(exc)[:200]
    data_dir = ROOT / "data"
    if data_dir.exists():
        result["files"] = sorted(
            p.name for p in data_dir.iterdir()
            if p.is_file() and any(k in p.name.lower() for k in ("calendar", "news", "berita"))
        )
    # Sumber yang dipakai modul news (thisweek) + probe nextweek.
    result["sources"]["module_calendar_url"] = CALENDAR_URL
    result["sources"]["module_rss_feeds"] = [name for name, _url in FEEDS]
    for label, url in (("thisweek", CALENDAR_URL),
                       ("nextweek_probe", CALENDAR_URL.replace("thisweek", "nextweek"))):
        info: dict = {"url": url}
        try:
            r = httpx.get(url, timeout=20, headers={"user-agent": "Mozilla/5.0 (compatible; OtoTradeMT5/1.0)"})
            info["status"] = r.status_code
            if r.status_code == 200:
                data = r.json()
                dates = sorted(str(x.get("date") or "") for x in data if x.get("date"))
                highs = [x for x in data if str(x.get("impact") or "").lower() == "high"]
                info["count"] = len(data)
                info["high_impact_count"] = len(highs)
                info["range"] = [dates[0], dates[-1]] if dates else [None, None]
                info["distinct_days"] = len({d[:10] for d in dates})
                for x in highs:
                    d = str(x.get("date") or "")[:10]
                    if d.startswith("2026"):
                        days_2026.add(d)
        except Exception as exc:  # noqa: BLE001
            info["error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
        result["sources"][label] = info
    result["high_impact_2026_distinct_days"] = len(days_2026)
    result["high_impact_2026_days_sample"] = sorted(days_2026)[:10]
    # Tersedia historis 2026 hanya bila menutup nyaris seluruh tahun.
    result["conclusion_2026_historical_available"] = len(days_2026) >= 250
    return result


def main() -> int:
    cfg = get_symbols_config()
    symbols = target_symbols()
    client = MT5Client()
    if not client.connect(retries=2):
        print("ERROR: MT5 connect gagal", file=sys.stderr)
        return 1
    coverage: list[dict] = []
    rejections: Counter = Counter()
    funnel: Counter = Counter()
    outcomes: list[dict] = []
    total_setups = 0
    try:
        for symbol in symbols:
            spec = client.symbol_spec(symbol)
            if spec is None:
                continue
            frames = {}
            for tf, bars in TF_BARS.items():
                df, src = _load_frame(client, symbol, tf, bars)
                frames[tf] = df
                coverage.append({
                    "symbol": symbol, "tf": tf, "requested": int(bars),
                    "actual": 0 if df is None else int(len(df)),
                    "first": "-" if df is None or len(df) == 0 else df.index[0].isoformat(),
                    "last": "-" if df is None or len(df) == 0 else df.index[-1].isoformat(),
                    "source": src,
                })
            if any(frames[tf] is None or len(frames[tf]) < 200 for tf in TF_BARS):
                continue
            prepared = prepare_orb_frames(frames["H1"], frames["M5"], frames["M1"])
            setups, rej, stats = find_orb_setups(prepared, symbol=symbol, point=float(spec.point or 0.0))
            total_setups += len(setups)
            rejections.update(rej)
            for k, v in stats.items():
                funnel[k] += int(v)
            for cand in setups:
                outcomes.extend(orb_outcomes_for_candidate(prepared, cand))
            print(f"{symbol}: setups={len(setups)} rejections={dict(rej)} stats={stats}", flush=True)
    finally:
        client.shutdown()

    news = investigate_news()
    cells = summarize_orb_cells(outcomes)
    inconclusive = total_setups < 100
    md = _render(symbols, coverage, rejections, funnel, total_setups, cells, inconclusive, news)
    out = ROOT / "docs" / "ORB_TEST.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(json.dumps({"total_setups": total_setups, "inconclusive_lt100": inconclusive,
                      "cells": cells, "news": news}, indent=2, sort_keys=True, default=str))
    print(f"Report written: {out}")
    return 0


def _render(symbols, coverage, rejections, funnel, total_setups, cells, inconclusive, news) -> str:
    run_at = datetime.now(timezone.utc).isoformat()
    lines: list[str] = []
    lines.append("# Uji Riset Terisolasi: Opening Range Breakout (ORB) per Sesi + Kelayakan Uji Berita")
    lines.append("")
    lines.append(f"Run: {run_at} | Data: H1 {TF_BARS['H1']} + M5/M1 {TF_BARS['M5']} bar per simbol aktif ({len(symbols)} simbol).")
    lines.append("")
    lines.append("> **PERINGATAN MULTIPLE TESTING:** grid ini menguji 18 sel (lebar 15/30/60 × RR 1/2/3 × "
                 "time stop sesi/4 jam) yang tidak independen. Sel positif mana pun hanya **hipotesis untuk uji "
                 "forward**, bukan bukti edge. Tidak ada pemenang yang dipilih dan config live tidak diubah.")
    lines.append("")
    if inconclusive:
        lines.append(f"> **TIDAK KONKLUSIF:** total setup unik hanya {total_setups} (<100).")
        lines.append("")
    lines.append("## BAGIAN 1 — Definisi ORB terpreregistrasi")
    lines.append("")
    lines.append("- Sesi: London mulai 07:00 UTC (akhir 16:00), New York mulai 13:00 UTC (akhir 21:00).")
    lines.append("- Opening range per simbol/hari/lebar (15/30/60 menit): high–low bar M1 pada menit-menit pertama sesi itu.")
    lines.append("- Entry: breakout pertama yang lolos — candle M5 close melewati batas OR + buffer 0.2×ATR M5; "
                 "entry pada open bar M1 berikutnya. Satu trade per simbol/sesi/hari; tidak ada re-entry setelah stop.")
    lines.append("- Filter lebar OR: lewati bila >1.5×ATR H1 atau <0.2×ATR H1 (ATR H1 terakhir selesai sebelum sesi).")
    lines.append("- Stop di sisi berlawanan OR + buffer yang sama; jarak entry-stop harus 0.5–2.0×ATR M5, selain itu lewati.")
    lines.append("- Grid: lebar {15,30,60} × RR {1,2,3} × time stop {akhir sesi, 4 jam}; SL tetap 1R oleh konstruksi, "
                 "SL didahulukan bila SL dan TP sama-sama kena dalam satu bar M1. Biaya dari spread historis per bar M5.")
    lines.append("")
    lines.append("## Cakupan data")
    lines.append("")
    lines.append("| Simbol | TF | Diminta | Aktual | Pertama | Terakhir | Sumber |")
    lines.append("|---|---|---|---|---|---|---|")
    for c in coverage:
        lines.append(f"| {c['symbol']} | {c['tf']} | {c['requested']} | {c['actual']} | {c['first']} | {c['last']} | {c['source']} |")
    lines.append("")
    lines.append("## Hasil ORB per sel")
    lines.append("")
    lines.append(f"Total setup unik: **{total_setups}** | Hari-sesi dipindai: {funnel.get('session_days', 0)} | "
                 f"Range tidak lengkap: {funnel.get('incomplete_range', 0)} | Warmup: {funnel.get('warmup_skipped', 0)}")
    lines.append("")
    lines.append("| Penolakan | Jumlah |")
    lines.append("|---|---|")
    for k, v in sorted(rejections.items(), key=lambda kv: -kv[1]):
        lines.append(f"| {k} | {v} |")
    lines.append("")
    lines.append("| Sel | n | Win rate | EV setelah biaya | EV biaya 2× | Max DD (R) | Total R | Alasan keluar |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for cell_id, c in cells.items():
        lines.append(f"| {cell_id} | {c['n']} | {c['win_rate'] * 100:.1f}% | {c['ev_r_after_cost']} | "
                     f"{c['ev_r_double_cost']} | {c['max_drawdown_r']} | {c['total_r']} | "
                     f"{json.dumps(c['exit_reasons'], sort_keys=True)} |")
    lines.append("")
    lines.append("## Breakdown per simbol (per sel)")
    lines.append("")
    for cell_id, c in cells.items():
        lines.append(f"### {cell_id}")
        lines.append("")
        lines.append("| Simbol | n | Win rate | EV (R/trade) | Total R |")
        lines.append("|---|---|---|---|---|")
        for sym in symbols:
            v = c["per_symbol"].get(sym)
            if v:
                lines.append(f"| {sym} | {v['n']} | {v['win_rate'] * 100:.1f}% | {v['ev_r']} | {v['total_r']} |")
            else:
                lines.append(f"| {sym} | 0 | - | - | 0 |")
        lines.append("")
    lines.append("## BAGIAN 2 — Kelayakan uji reaksi berita historis 2026")
    lines.append("")
    db = news.get("db", {})
    src = news.get("sources", {})
    lines.append(f"- Database lokal (`data/ototrade.db`, dibaca read-only): " +
                 "; ".join(f"{k}={v.get('rows', v)}" for k, v in db.items() if isinstance(v, dict)) + ".")
    if db.get("calendar_events", {}).get("range"):
        lines.append(f"- Rentang `calendar_events` di DB: {db['calendar_events'].get('range')}; "
                     f"hari high-impact 2026 di DB: {db.get('calendar_events', {}).get('high_impact_2026_days', 0)}.")
    lines.append(f"- File kalender/berita di `data/`: {news.get('files') or 'tidak ada'}.")
    for label in ("thisweek", "nextweek_probe"):
        s = src.get(label, {})
        if s:
            lines.append(f"- Sumber modul news `{label}` ({s.get('url')}): status={s.get('status')}, "
                         f"jumlah={s.get('count', '-')}, high-impact={s.get('high_impact_count', '-')}, "
                         f"rentang={s.get('range')}, hari berbeda={s.get('distinct_days', '-')}" +
                         (f", error={s.get('error')}" if s.get("error") else "") + ".")
    lines.append(f"- Total hari berbeda high-impact 2026 yang benar-benar ditemukan pada sumber-sumber di atas: "
                 f"**{news.get('high_impact_2026_distinct_days', 0)}** (contoh awal: {news.get('high_impact_2026_days_sample', [])}).")
    lines.append("")
    if news.get("conclusion_2026_historical_available"):
        lines.append("**Kesimpulan Bagian 2:** timestamp historis 2026 tersedia pada sumber di atas untuk cakupan yang tercatat; "
                     "uji reaksi berita masih memerlukan definisi event/jendela reaksi terpisah sebelum dijalankan.")
    else:
        lines.append("**Kesimpulan Bagian 2: uji reaksi berita TIDAK BISA dilakukan dengan data ini.** Sumber yang "
                     "tersedia hanya kalender minggu berjalan (dan tabel DB lokal kosong), bukan arsip historis 2026. "
                     "Tidak ada timestamp yang dikarang.")
        lines.append("")
        lines.append("Data yang dibutuhkan untuk uji berita yang valid:")
        lines.append("")
        lines.append("1. Arsip kalender ekonomi historis untuk seluruh jendela uji (2026) dengan timestamp terjadwal "
                     "dalam UTC per event — bukan waktu publikasi artikel RSS dan bukan tanggal rilis aktual sesudahnya.")
        lines.append("2. Per event: mata uang/negara, impact terjadwal (high/medium/low), judul seri, serta actual/forecast/previous bila reaksi terhadap kejutan ingin diuji.")
        lines.append("3. Sumber arsip yang dapat diakses berulang (mis. ekspor kalender bulanan ForexFactory/Investing, arsip "
                     "penyedia data berita terjadwal, atau rekaman kalender broker) dengan lisensi/catatan zona waktu yang jelas.")
        lines.append("4. Definisi uji yang dibekukan sebelum melihat hasil (jendela reaksi, jarak dari timestamp, filter mata uang per simbol).")
    lines.append("")
    lines.append("## Kesimpulan ORB")
    lines.append("")
    if inconclusive:
        lines.append(f"Total setup {total_setups} (<100): **hasil ORB tidak konklusif.** Sel-sel di atas tetap dilaporkan "
                     "penuh sebagai deskriptif; tidak ada klaim edge. Bot tetap paused/paper dan config live tidak diubah.")
    else:
        evs = [float(c["ev_r_after_cost"]) for c in cells.values()]
        if evs and all(e < 0 for e in evs):
            lines.append("Seluruh sel ORB memiliki EV negatif setelah biaya pada data ini: secara angka ORB "
                         "sebagaimana dirumuskan tidak menunjukkan edge. Tidak ada pemenang dipilih; config live "
                         "tidak diubah dan bot tetap paused/paper.")
        else:
            lines.append("Ada sel positif secara deskriptif, tetapi dengan 18 sel yang diuji, sel terbaik hanya "
                         "hipotesis untuk uji forward — bukan bukti dan bukan dasar memilih pemenang atau mengubah "
                         "config live. Bot tetap paused/paper.")
    lines.append("")
    lines.append("## Caveat ORB")
    lines.append("")
    lines.append("- Satu jendela data yang sama dengan riset sebelumnya; regime lain bisa berbeda.")
    lines.append("- Urutan intrabar SL/TP dalam satu bar M1 tidak diketahui: dipakai SL-dulu yang konservatif.")
    lines.append("- Sampel London dan New York pada hari yang sama diperlakukan independen; tumpang tindih posisi antar-sesi tidak disimulasikan sebagai satu portofolio.")
    lines.append("- News blackout tidak diterapkan pada riset ORB ini (tidak ada kalender historis — lihat Bagian 2).")
    lines.append("")
    lines.append("## JSON mentah")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps({"total_setups": total_setups, "inconclusive_lt100": inconclusive,
                             "coverage": coverage, "funnel": dict(funnel), "rejections": dict(rejections),
                             "cells": cells, "news_investigation": news}, indent=2, sort_keys=True, default=str))
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
