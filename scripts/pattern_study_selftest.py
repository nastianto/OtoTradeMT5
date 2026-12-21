r"""Self-test scripts/pattern_study.py (dan pattern_omnibus / pattern_placebo bila ada) pada data SINTETIK.

Tujuan: membuktikan bahwa mesin ujinya (a) tidak mengintip masa depan, (b) berukuran benar pada data tanpa pola
(tidak mengarang pola), dan (c) peka terhadap pola yang SENGAJA ditanam. Tanpa bukti ini, hasil "tidak ada pola" pada
data nyata tidak berarti apa-apa.

    .venv\Scripts\python.exe scripts\pattern_study_selftest.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pattern_study as ps  # noqa: E402

FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not cond:
        FAILS.append(name)


# --------------------------------------------------------------------------- generator sintetis
def make_grid(start: str, end: str, freq: str) -> pd.DatetimeIndex:
    """Grid ala FX: tutup Sabtu, buka Minggu 17:00 NY, tutup Jumat 17:00 NY, jeda harian 17:00-18:00 NY."""
    idx = pd.date_range(start, end, freq=freq)
    ny = idx.tz_localize("UTC").tz_convert("America/New_York")
    wd, hr = np.asarray(ny.day_of_week), np.asarray(ny.hour)
    keep = ~(wd == 5)
    keep &= ~((wd == 6) & (hr < 17))
    keep &= ~((wd == 4) & (hr >= 17))
    keep &= ~((hr == 17) & (wd != 6))
    return idx[keep]


def synth_symbol(idx: pd.DatetimeIndex, seed: int, sigma0: float, plant: str | None = None, beta: float = 0.3,
                 point: float = 1e-5, spread_pts: int = 7, gap_sigma: float = 1.5) -> pd.DataFrame:
    """Random walk dengan musiman volatilitas per jam NY, klaster volatilitas dan celah pembukaan pekan.
    plant: None | 'cont' (lanjut setelah bar besar) | 'hour' (drift jam NY 10) | 'gapfade' (celah terisi)."""
    rng = np.random.default_rng(seed)
    n = len(idx)
    hr = np.asarray(idx.tz_localize("UTC").tz_convert("America/New_York").hour)
    prof = 0.6 + 0.8 * np.exp(-(((hr - 9) / 3.0) ** 2))
    z = np.zeros(n)
    ev = rng.normal(0, 0.03, n)
    for i in range(1, n):
        z[i] = 0.995 * z[i - 1] + ev[i]
    sig = sigma0 * prof * np.exp(z)
    e = rng.standard_normal(n)
    r = sig * e
    tt = idx.values.astype("datetime64[s]").astype("int64")
    wk = np.zeros(n, bool)
    wk[1:] = (tt[1:] - tt[:-1]) > 24 * 3600
    gap = np.where(wk, gap_sigma * sig * rng.standard_normal(n), 0.0)
    if plant == "cont":  # setelah bar besar (|e| >= 1.5 sigma) bar berikutnya lanjut searah
        big = np.abs(e[:-1]) >= 1.5
        r[1:] += sig[1:] * beta * np.sign(e[:-1]) * big
    elif plant == "hour":  # drift positif tiap hari pada jam NY 10
        r += sig * beta * (hr == 10)
    elif plant == "gapfade":  # 4 bar pertama setelah buka pekan bergerak MELAWAN arah celah
        for k in range(4):
            src = np.flatnonzero(wk)
            dst = src + k
            keep = dst < n
            r[dst[keep]] += -beta * np.sign(gap[src[keep]]) * sig[dst[keep]]
    logc = np.cumsum(gap + r)
    close = 1.1 * np.exp(logc)
    open_ = np.empty(n)
    open_[0] = 1.1
    open_[1:] = 1.1 * np.exp(logc[:-1] + gap[1:])
    u1, u2 = np.abs(rng.standard_normal(n)), np.abs(rng.standard_normal(n))
    high = np.maximum(open_, close) * np.exp(0.5 * sig * u1)
    low = np.minimum(open_, close) * np.exp(-0.5 * sig * u2)
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close,
                         "tick_volume": rng.integers(50, 500, n).astype(float),
                         "spread": np.full(n, spread_pts)}, index=idx)


def synth_data(seed: int = 1, plant: str | None = None, nsym: int = 3, h1_end: str = "2025-12-31",
               with_m5: bool = False, beta: float = 0.3) -> dict:
    data = {}
    gh = make_grid("2012-01-01", h1_end, "1h")
    gm = make_grid("2025-09-01", "2026-12-18", "5min") if with_m5 else None
    for k in range(nsym):
        s = f"SYN{k}"
        entry = {"point": 1e-5, "H1": synth_symbol(gh, seed * 100 + k, 0.0009, plant, beta)}
        if with_m5:
            entry["M5"] = synth_symbol(gm, seed * 100 + 50 + k, 0.00026, plant if plant != "hour" else None, beta)
        else:  # M5 minimal supaya spread_table bekerja
            gm2 = make_grid("2026-10-01", "2026-12-18", "5min")
            entry["M5"] = synth_symbol(gm2, seed * 100 + 70 + k, 0.00026)
        data[s] = entry
    return data


# --------------------------------------------------------------------------- tes
def test_clock():
    ck = ps.clock(pd.DatetimeIndex(["2026-12-21 07:00", "2026-07-15 07:00", "2026-12-21 22:00", "2026-12-22 21:00"]))
    check("clock: 07:00 UTC musim dingin = jam NY 2", int(ck["nyh"][0]) == 2, str(ck["nyh"].tolist()))
    check("clock: 07:00 UTC musim panas = jam NY 3", int(ck["nyh"][1]) == 3)
    check("clock: NY 17:00 (22:00 UTC) jatuh ke hari server BERIKUTNYA", int(ck["day"][2]) - int(ck["day"][0]) == 1,
          f"hari {ck['day'].tolist()}")
    check("clock: NY 16:00 (21:00 UTC) masih hari server yang sama dengan pagi harinya",
          int(ck["day"][3]) == int(ck["day"][2]), f"{ck['day'].tolist()}")
    check("clock: pekan Senin-berbasis (2026-12-21 = Senin server)", int(ck["dow"][0]) == 0, str(ck["dow"].tolist()))


def toy_bars(n: int = 40, gap_after: int | None = None, drop_one_at: int | None = None) -> ps.Bars:
    idx = list(pd.date_range("2024-03-04 00:00", periods=n + 1, freq="1h"))
    if drop_one_at is not None:  # satu bar hilang (jeda harian) setelah indeks tertentu
        idx = [t if k <= drop_one_at else t + pd.Timedelta(hours=1) for k, t in enumerate(idx)]
    if gap_after is not None:    # celah 2 hari (akhir pekan)
        idx = [t if k <= gap_after else t + pd.Timedelta(days=2) for k, t in enumerate(idx)]
    rng = np.random.default_rng(0)
    c = 100 + np.cumsum(rng.normal(0, 1, len(idx)))
    o = np.concatenate(([100.0], c[:-1]))
    df = pd.DataFrame({"open": o, "high": np.maximum(o, c) + 0.5, "low": np.minimum(o, c) - 0.5, "close": c,
                       "tick_volume": 100.0, "spread": 7}, index=pd.DatetimeIndex(idx))
    return ps.Bars(df, "H1", sym="TOY", start="2000-01-01")


def test_fwd():
    b = toy_bars(40)
    for h in (1, 4):
        ret, ok = b.fwd(h)
        i = 5
        exp = b.C[i + h] - b.O[i + 1]
        check(f"fwd: h={h} = close[i+h] - open[i+1]", abs(ret[i] - exp) < 1e-12 and ok[i])
        check(f"fwd: h={h} bar terakhir tidak valid (tanpa masa depan)", not ok[b.n - 1] and not ok[b.n - h])
    bg = toy_bars(40, gap_after=20)
    ret, ok = bg.fwd(4)
    check("fwd: jendela yang melintasi celah akhir pekan ditandai tidak valid", not ok[18] and not ok[19] and not ok[20])
    check("fwd: jendela yang tidak melintasi celah tetap valid", ok[5] and ok[22])
    bd = toy_bars(40, drop_one_at=10)
    ret, ok = bd.fwd(4)
    check("fwd: satu bar hilang (jeda harian) masih diterima", ok[8] and ok[9])
    ret0, ok0 = bd.fwd(2, entry_offset=0)
    check("fwd: entry_offset=0 -> exit = close[i+h-1]", abs(ret0[5] - (bd.C[6] - bd.O[5])) < 1e-12)


def test_mean_t():
    rng = np.random.default_rng(3)
    ts = []
    for _ in range(600):
        wk = np.repeat(np.arange(60), 20)
        re = np.repeat(rng.normal(0, 1, 60), 20)       # efek acak per klaster (korelasi dalam klaster)
        x = re + rng.normal(0, 1, wk.size)
        ts.append(ps.mean_t(x, wk)["t"])
    ts = np.array(ts)
    rate = float(np.mean(np.abs(ts) > 1.96))
    check("mean_t: ukuran uji (|t|>1,96) ~5% pada data berklaster", 0.025 < rate < 0.085, f"{rate:.3f}")
    rate2 = float(np.mean(np.abs(ts) > 3.29))
    check("mean_t: |t|>3,29 jarang (<=1,5%)", rate2 <= 0.015, f"{rate2:.4f}")
    x = rng.normal(0.3, 1, 4000)
    r = ps.mean_t(x, np.arange(4000) // 20)
    check("mean_t: mendeteksi rata-rata nyata (t>5)", r["t"] > 5, f"t={r['t']:.1f}")
    check("mean_t: sampel terlalu kecil -> NaN", np.isnan(ps.mean_t([1.0, 2.0], [0, 1])["t"]))


def test_classify():
    base = dict(d_n=500, v_n=500, d_t=4.0, d_mean=0.05, v_t=2.5, v_mean=0.04, v_net=0.01, t=4.5)
    check("classify: kandidat-kuat", ps.classify(base) == "kandidat-kuat")
    check("classify: kandidat (t penuh di bawah Bonferroni)", ps.classify(dict(base, t=3.9)) == "kandidat")
    check("classify: tanda validasi berlawanan -> bukan kandidat", ps.classify(dict(base, v_mean=-0.04)) == "-")
    check("classify: ekses-netto validasi <= 0 -> bukan kandidat", ps.classify(dict(base, v_net=-0.01)) == "-")
    check("classify: n kurang", ps.classify(dict(base, v_n=50)) == "n-kurang")
    check("classify: arah negatif konsisten (kebalikan pola) tetap kandidat",
          ps.classify(dict(base, d_t=-4.0, d_mean=-0.05, v_t=-2.5, v_mean=-0.04)) == "kandidat-kuat")


def test_no_lookahead():
    gh = make_grid("2013-01-01", "2014-12-31", "1h")
    df = synth_symbol(gh, 11, 0.0009)
    b1 = ps.Bars(df, "H1", sym="EURUSD", start="2013-01-05")
    cut = int(len(df) * 0.6)
    df2 = df.copy()
    rng = np.random.default_rng(5)
    noise = np.exp(rng.normal(0, 0.01, (len(df) - cut, 4)).cumsum(axis=0))
    for k, col in enumerate(("open", "high", "low", "close")):
        df2.iloc[cut:, df2.columns.get_loc(col)] = df.iloc[cut:][col].to_numpy() * noise[:, k]
    b2 = ps.Bars(df2, "H1", sym="EURUSD", start="2013-01-05")
    bad = []
    for fam, prms, fn in ps.registry("H1"):
        for prm in prms:
            m1, s1 = fn(b1, prm)
            m2, s2 = fn(b2, prm)
            if not (np.array_equal(m1[:cut], m2[:cut]) and np.array_equal(s1[:cut], s2[:cut])):
                bad.append(f"{fam}{prm}")
    check("tanpa-intip: sinyal semua keluarga F1-F7 tidak berubah bila bar SETELAH t diubah", not bad, ",".join(bad))
    check("tanpa-intip: ATR sebelum bar (a) tidak berubah", np.allclose(b1.a[:cut], b2.a[:cut], equal_nan=True))


def test_event_semantics():
    # bar besar: tepat satu bar dengan body 3 ATR harus terdeteksi, searah bar
    gh = make_grid("2013-01-01", "2013-06-30", "1h")
    df = synth_symbol(gh, 21, 0.0003)
    k = 800
    df.iloc[k, df.columns.get_loc("close")] = df.iloc[k]["open"] * 1.02
    df.iloc[k, df.columns.get_loc("high")] = df.iloc[k]["close"] * 1.0001
    b = ps.Bars(df, "H1", sym="EURUSD", start="2013-01-02")
    m, s = ps.ev_bigbar(b, 2.0)
    check("ev_bigbar: bar yang disuntik terdeteksi long", bool(m[k]) and s[k] == 1.0)
    # RSI: harga naik terus -> RSI ekstrem atas -> sinyal jual pertama kali
    n = 400
    c = 100 + np.arange(n) * 0.5
    df3 = pd.DataFrame({"open": np.r_[100.0, c[:-1]], "high": c + 0.1, "low": np.r_[100.0, c[:-1]] - 0.1, "close": c,
                        "tick_volume": 1.0, "spread": 7},
                       index=pd.date_range("2024-03-04", periods=n, freq="1h"))
    b3 = ps.Bars(pd.concat([df3, df3.iloc[-1:]]), "H1", sym="TOY", start="2000-01-01")
    m3, s3 = ps.ev_rsi(b3, (30, 70))
    first = int(np.flatnonzero(m3)[0]) if m3.any() else -1
    check("ev_rsi: tren naik murni memicu SELL (balik) hanya pada penembusan pertama",
          first >= 0 and s3[first] == -1.0 and int(m3.sum()) == 1, f"first={first}, n={int(m3.sum())}")
    # level PD: sentuhan pertama high hari sebelumnya dari bawah -> sinyal jual
    hrs = pd.date_range("2024-03-05 00:00", periods=48, freq="1h")  # dua hari server
    idx = [t for t in hrs if t.hour != 22]  # buang satu jam agar mirip jeda
    n2 = len(idx)
    base = np.full(n2, 100.0)
    h = base + 0.2
    l = base - 0.2
    ser = pd.DataFrame({"open": base, "high": h, "low": l, "close": base, "tick_volume": 1.0, "spread": 7},
                       index=pd.DatetimeIndex(idx))
    ck = ps.clock(ser.index)
    d0 = ck["day"][0]
    first_day2 = int(np.flatnonzero(ck["day"] > d0)[0])
    ser.iloc[:first_day2, ser.columns.get_loc("high")] = 101.0   # high hari 1 = 101
    ser.iloc[:first_day2, ser.columns.get_loc("low")] = 99.0     # low hari 1 jauh di bawah: tidak tersentuh hari 2
    ser.iloc[first_day2 + 3, ser.columns.get_loc("high")] = 101.2  # hari 2: sentuh dan lewati 101 dari bawah
    ser.iloc[first_day2 + 3, ser.columns.get_loc("close")] = 100.9
    b4 = ps.Bars(pd.concat([ser, ser.iloc[-1:]]), "H1", sym="TOY", start="2000-01-01")
    m4, s4 = ps.ev_level(b4, "PD")
    check("ev_level PD: sentuhan pertama PDH dari bawah = SELL tepat di bar itu", bool(m4[first_day2 + 3]) and s4[first_day2 + 3] == -1.0,
          f"events={np.flatnonzero(m4).tolist()}")
    check("ev_level PD: hanya sentuhan pertama (tidak berulang)", int(m4.sum()) == 1)


def planted_cell(df: pd.DataFrame, fam: str, prm: str, h: int, sym: str = "ALL"):
    r = df[(df["fam"] == fam) & (df["prm"] == prm) & (df["h"] == h) & (df["sym"] == sym)]
    return None if r.empty else r.iloc[0]


def test_null_calibration():
    t0 = time.time()
    data = synth_data(seed=1, plant=None)
    df = ps.run_scan(data, "H1", log=lambda *_: None)
    tt = df["t"].dropna()
    frac2, frac33 = float((tt.abs() > 1.96).mean()), float((tt.abs() > 3.29).mean())
    check("null: fraksi sel |t|>1,96 wajar pada data TANPA pola (1%-10%)", 0.01 <= frac2 <= 0.10,
          f"{frac2:.3f} dari {len(tt)} sel")
    check("null: |t|>3,29 sangat jarang (<=1,5%)", frac33 <= 0.015, f"{frac33:.4f}")
    n_cand = int(df["cls"].isin(["kandidat", "kandidat-kuat"]).sum())
    check("null: tidak ada 'kandidat' yang dikarang pada data tanpa pola", n_cand <= 1, f"{n_cand} kandidat")
    check("null: tidak ada 'kandidat-kuat'", int((df['cls'] == 'kandidat-kuat').sum()) == 0)
    fam = set(df["fam"])
    check("null: semua keluarga F1-F11 muncul di H1", {"F1_barbesar", "F2_breakout", "F3_pullback", "F4_jauhEMA", "F5_RSI",
          "F6_candle", "F7_level", "F8_jamNY", "F9_hari", "F10_momHari", "F11_celah"} <= fam, ",".join(sorted(fam)))
    print(f"   (null: {len(df)} sel, {time.time() - t0:.1f}s)")


def test_planted():
    data = synth_data(seed=2, plant="cont")
    df = ps.run_scan(data, "H1", log=lambda *_: None)
    c = planted_cell(df, "F1_barbesar", "1.0", 1)
    check("tanam 'lanjut setelah bar besar': F1 k=1,0 h=1 terdeteksi (t>6, arah +)", c is not None and c["t"] > 6 and c["mean"] > 0,
          f"t={c['t']:.1f} ekses={c['mean']:+.3f}" if c is not None else "tidak ada")
    check("tanam 'lanjut': lolos kriteria kandidat (validasi sama arah, net>0)", c is not None and c["cls"] in ("kandidat", "kandidat-kuat"),
          f"cls={c['cls']} v_t={c['v_t']:.1f} v_net={c['v_net']:+.3f}" if c is not None else "")
    # placebo: geser hasil-ke-depan -> pola hilang
    dfc = ps.run_scan(data, "H1", control="hour", log=lambda *_: None)
    cc = planted_cell(dfc, "F1_barbesar", "1.0", 1)
    check("kontrol jam: pola 'lanjut' yang ditanam TETAP terdeteksi (t>6)", cc is not None and cc["t"] > 6,
          f"t={cc['t']:.1f}" if cc is not None else "")
    dfp = ps.run_scan(data, "H1", shift_k=37, log=lambda *_: None)
    cp = planted_cell(dfp, "F1_barbesar", "1.0", 1)
    check("placebo geser pekan: efek yang ditanam HILANG (|t|<3)", cp is not None and abs(cp["t"]) < 3,
          f"t={cp['t']:.2f}" if cp is not None else "")
    data_h = synth_data(seed=3, plant="hour")
    dfh = ps.run_scan(data_h, "H1", log=lambda *_: None)
    ch = planted_cell(dfh, "F8_jamNY", "NY10", 1, "SYN0")
    others = dfh[(dfh["fam"] == "F8_jamNY") & (dfh["sym"] == "SYN0") & (dfh["prm"] != "NY10")]
    check("tanam drift jam NY10: sel F8 NY10 terdeteksi (t>5)", ch is not None and ch["t"] > 5,
          f"t={ch['t']:.1f}" if ch is not None else "")
    check("tanam drift jam NY10: jam lain tidak ikut menonjol (maks |t|<4)", float(others["t"].abs().max()) < 4,
          f"{float(others['t'].abs().max()):.2f}")
    data_g = synth_data(seed=4, plant="gapfade", beta=0.5)
    dfg = ps.run_scan(data_g, "H1", log=lambda *_: None)
    cg = planted_cell(dfg, "F11_celah", "gap>=0.5ATR", 1)
    check("tanam 'celah terisi': F11 h=1 terdeteksi dengan tanda + (fade benar)", cg is not None and cg["t"] > 4 and cg["mean"] > 0,
          f"t={cg['t']:.1f} ekses={cg['mean']:+.3f} n={int(cg['n'])}" if cg is not None else "tidak ada")
    dfgp = ps.run_scan(data_g, "H1", shift_k=29, log=lambda *_: None)
    cgp = planted_cell(dfgp, "F11_celah", "gap>=0.5ATR", 1)
    check("placebo: efek 'celah terisi' HILANG setelah digeser", cgp is not None and abs(cgp["t"]) < 3,
          f"t={cgp['t']:.2f}" if cgp is not None else "")
    dfhp = ps.run_scan(data_h, "H1", shift_k=41, log=lambda *_: None)
    chp = planted_cell(dfhp, "F8_jamNY", "NY10", 1, "SYN0")
    check("placebo kalender: drift jam NY10 HILANG setelah digeser", chp is not None and abs(chp["t"]) < 3,
          f"t={chp['t']:.2f}" if chp is not None else "")


def test_cost_and_gate():
    idx = make_grid("2026-01-05", "2026-03-27", "5min")
    n = len(idx)
    hr = np.asarray(idx.tz_localize("UTC").tz_convert("America/New_York").hour)
    pt = 1e-5
    rng = np.random.default_rng(2)
    c = 1.1 + rng.normal(0, 5 * pt, n)
    o = np.concatenate(([1.1], c[:-1]))
    spread = np.where(hr >= 18, 28, 7)
    m5 = pd.DataFrame({"open": o, "high": np.maximum(o, c) + 55 * pt, "low": np.minimum(o, c) - 55 * pt, "close": c,
                       "tick_volume": 100.0, "spread": spread}, index=idx)
    h1 = synth_symbol(make_grid("2020-01-01", "2026-03-27", "1h"), 4, 0.0009)
    tab = ps.time_cost_map({"TST": {"M5": m5, "H1": h1, "point": pt}}, {"TST": 20.0}, log=lambda *_: None)
    g = tab.set_index("nyh")["gate_share"]
    check("peta biaya: gerbang bot lolos (spread 7) di jam NY 0-16", float(g.loc[1:16].min()) > 0.9, f"min={float(g.loc[1:16].min()):.2f}")
    check("peta biaya: gerbang bot gagal (spread 28 > 20 dan TP < 5x spread) di jam NY 18-23", float(g.loc[18:23].max()) < 0.05,
          f"maks={float(g.loc[18:23].max()):.2f}")
    sp = tab.set_index("nyh")["spread_pts"]
    check("peta biaya: median spread per jam sesuai data", float(sp.loc[10]) == 7 and float(sp.loc[20]) == 28)
    tbl = ps.spread_table({"TST": {"M5": m5, "point": pt}})
    check("spread_table: 24 jam, nilai sesuai", len(tbl["TST"]) == 24 and tbl["TST"][3] == 7 and tbl["TST"][22] == 28)


def test_vol_room():
    data = synth_data(seed=5, plant=None, nsym=2, h1_end="2025-06-30", with_m5=True)
    r2df, comp = ps.vol_room(data, log=lambda *_: None)
    check("ruang gerak: ATR memprediksi range 1 jam ke depan (R2 > 0,15) di data dengan klaster volatilitas",
          bool((r2df["R2_atr"] > 0.15).all()), str(r2df[["sym", "R2_atr", "R2_atr_jam"]].round(3).to_dict("records")))
    check("ruang gerak: menambah jam NY tidak merusak (R2 jam >= R2 ATR - 0,01) dan memperbaiki (musiman ditanam)",
          bool((r2df["R2_atr_jam"] >= r2df["R2_atr"] - 0.01).all()))
    if len(comp):
        top = comp[comp["kuintil_rasio_atr"] == 5]["range1j_per_ATR"].mean()
        bot = comp[comp["kuintil_rasio_atr"] == 1]["range1j_per_ATR"].mean()
        # ATR menciut (Q1) -> range ke depan RELATIF terhadap ATR saat ini lebih besar (volatilitas kembali ke rata-rata);
        # ATR melonjak (Q5) -> lebih kecil. Ini sifat klaster volatilitas yang ditanam di data sintetis.
        check("kompresi->ekspansi: range/ATR ke depan di kuintil ATR-menciut (Q1) > kuintil ATR-melonjak (Q5)",
              bot > top, f"Q1={bot:.2f} Q5={top:.2f}")


def test_mu_by_hour():
    rng = np.random.default_rng(8)
    n = 24 * 800
    hr = np.arange(n) % 24
    x = rng.normal(0, 1, n) + 0.5 * (hr == 10)
    base = np.ones(n, bool)
    isv = np.arange(n) >= n // 2
    mu = ps.mu_by_hour(x, base, isv, hr)
    check("mu_by_hour: rata-rata jam 10 ~ +0,5 dan jam lain ~ 0", abs(mu[hr == 10].mean() - 0.5) < 0.12 and abs(mu[hr == 3].mean()) < 0.12,
          f"{mu[hr == 10].mean():+.3f} / {mu[hr == 3].mean():+.3f}")
    base2 = base.copy()
    base2[hr == 10] = False
    mu2 = ps.mu_by_hour(x, base2, isv, hr)
    check("mu_by_hour: bar di luar basis tidak ikut dihitung (jam tanpa basis -> 0)", float(np.abs(mu2[hr == 10]).max()) == 0.0)


def test_placebo_utils():
    t = np.arange(0, 20 * ps.WEEK_SEC, 3600)
    j = ps.shift_map(t, 3)
    check("shift_map: bar i -> bar persis 3 pekan kemudian (lingkar di ujung)", int(j[0]) == 3 * 168 and 0 <= int(j[-1]) < len(t))
    j2 = ps.shift_map(t, 5)
    check("shift_map: bar di ujung data dilipat ke awal (bukan menumpuk di satu bar)", len(np.unique(j2[-100:])) > 60 and int(j2[-1]) <= 5 * 168,
          f"unik={len(np.unique(j2[-100:]))}, j[-1]={int(j2[-1])}")
    x = np.arange(200.0)
    for p in (5, 24):
        y = ps.placebo_roll(x, 7, (p,))
        off = int(np.flatnonzero(y == 0)[0])
        check(f"placebo_roll: offset bukan kelipatan {p}", off % p != 0 and off != 0, f"off={off}")


def main() -> int:
    ps.lower_priority()
    t0 = time.time()
    for fn in (test_clock, test_fwd, test_mean_t, test_classify, test_no_lookahead, test_event_semantics,
               test_mu_by_hour, test_placebo_utils, test_cost_and_gate, test_null_calibration, test_planted, test_vol_room):
        print(f"--- {fn.__name__}", flush=True)
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            import traceback

            traceback.print_exc()
            check(f"{fn.__name__}: tidak ada exception", False, repr(e))
    try:
        import pattern_omnibus_selftest as po  # noqa: F401

        print("--- omnibus", flush=True)
        po.run(check)
    except ImportError:
        pass
    print(f"\nselesai dalam {time.time() - t0:.0f}s; gagal: {len(FAILS)}")
    for f in FAILS:
        print("  GAGAL:", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
