r"""Bagian E: apakah POLA masuk quick scalp (tren M5 + tarikan ke EMA20 M1 + candle pemicu) memberi informasi
dibanding entri ACAK yang memakai aturan keluar, jendela waktu, dan penyaring yang sama?

Pra-registrasi (dibekukan sebelum hasil):
  Data   : M1 dari long13.pkl (UTC), 9 simbol bot, ~100.000 bar per simbol (sekitar 3,3 bulan terakhir).
  Mesin  : scripts/quick_scalp_backtest.py apa adanya (features/signals/simulate), DEFAULT_PARAMS bot, spread nyata
           per bar. Penyaring (jendela jam, TP >= 5x spread, batas spread, rasio ATR 0,8-1,6) sama untuk semua varian.
  Ukuran : R rata-rata per trade (ekspektasi) dan win rate, seluruh simbol digabung.
  Varian pembanding, B replikasi acak masing-masing (B = 100):
    V1 arah-acak : waktu sinyal bot persis sama, arah BUY/SELL diundi 50:50.
    V2 acak-penuh: waktu & arah acak dari bar yang memenuhi penyaring, jumlah per (simbol, jam UTC) = jumlah sinyal bot.
    V3 hanya-tren: bar penyaring dengan tren M5 searah (tanpa syarat tarikan/pemicu), jumlah per (simbol, jam) sama.
    V4 tarikan-tanpa-tren: syarat tarikan EMA20 M1 + candle pemicu tanpa syarat tren M5, jumlah per (simbol, jam) sama.
    V5 dibalik   : arah semua sinyal bot dibalik (satu kali, deterministik).
  p = (1 + banyak replikasi acak dengan ekspektasi >= bot) / (B + 1)  (satu sisi: apakah bot LEBIH BAIK dari acak).
  Pola 'berinformasi' bila p <= 0,01 melawan V1 DAN V2 sekaligus; p <= 0,01 hanya vs V3/V4 menunjukkan syarat tambahan
  (tarikan / tren) yang berguna, tetapi tidak membuktikan keunggulan absolut: ekspektasi bot sendiri juga harus > 0.
  Pemeriksaan geometri (kontrol): tanpa spread, tanpa kunci profit, tanpa time stop, entri acak -> win rate ~ SL/(TP+SL)
  dan ekspektasi ~ 0R. Bila tidak, mesin simulasi memerlukan koreksi sebelum perbandingan dipercaya.

    .venv\Scripts\python.exe scripts\pattern_placebo.py --long long13.pkl --reps 100 --out hasil_pola
"""
from __future__ import annotations

import os

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "2")

import argparse
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import quick_scalp_backtest as qb  # noqa: E402  (menambah backend ke sys.path & mengimpor DEFAULT_PARAMS)
from pattern_study import lower_priority  # noqa: E402

DEFAULT_PARAMS = qb.DEFAULT_PARAMS
KEEP_COLS = ["open", "high", "low", "close", "spread"]


def load_m1(path: str, symbols: list[str]) -> dict:
    with open(path, "rb") as fh:
        data = pickle.load(fh)
    out = {}
    for s in symbols:
        e = data.get(s)
        if not e or e.get("M1") is None:
            continue
        m1 = e["M1"]
        m1 = m1[~m1.index.duplicated(keep="first")].sort_index().iloc[:-1]
        m1 = m1[KEEP_COLS].copy()
        m1.index.name = "time"  # quick_scalp_backtest.features mengharapkan indeks bernama 'time'
        out[s] = (m1, float(e["point"]))
    del data
    return out


def pieces(f: pd.DataFrame, p: dict, point: float, max_spread_pts: float) -> dict:
    """Komponen aturan masuk (rumus sama dengan quick_scalp_backtest.signals) sebagai array numpy bool."""
    hour = f.index.hour
    up = ((f.m5_ema20 > f.m5_ema50) & (f.m5_close > f.m5_ema20) & (f.m5_ema20_slope3 > 0)).to_numpy()
    dn = ((f.m5_ema20 < f.m5_ema50) & (f.m5_close < f.m5_ema20) & (f.m5_ema20_slope3 < 0)).to_numpy()
    bull = ((f.m1_close > f.m1_open) & (f.m1_close > f.m1_ema9)).to_numpy()
    bear = ((f.m1_close < f.m1_open) & (f.m1_close < f.m1_ema9)).to_numpy()
    tu, td = f.touch_up.to_numpy(bool), f.touch_dn.to_numpy(bool)
    ok = ((hour >= p["session_start_utc_hour"]) & (hour < p["session_end_utc_hour"]) & (f.m5_atr14 > 0)).to_numpy().copy()
    tp = p["tp_atr_mult"] * f.m5_atr14
    ok &= (tp >= p["min_tp_spread_multiple"] * f.spread * point).to_numpy()
    ok &= (f.spread <= max_spread_pts).to_numpy()
    ok &= ((f.atr_ratio >= 0.8) & (f.atr_ratio <= 1.6)).to_numpy()
    return {"up": up, "dn": dn, "bull": bull, "bear": bear, "tu": tu, "td": td, "ok": ok,
            "hour": np.asarray(hour), "atr": f.m5_atr14.to_numpy(float)}


def bot_set(pc: dict) -> tuple[np.ndarray, np.ndarray]:
    """(posisi bar, arah 1=BUY / -1=SELL) sinyal bot."""
    buy = pc["up"] & pc["tu"] & pc["bull"] & pc["ok"]
    sell = pc["dn"] & pc["td"] & pc["bear"] & pc["ok"]
    pos = np.flatnonzero(buy | sell)
    return pos, np.where(buy[pos], 1, -1)


def trend_only_set(pc: dict):
    buy, sell = pc["up"] & pc["ok"], pc["dn"] & pc["ok"]
    pos = np.flatnonzero(buy | sell)
    return pos, np.where(buy[pos], 1, -1)


def pullback_only_set(pc: dict):
    buy, sell = pc["tu"] & pc["bull"] & pc["ok"], pc["td"] & pc["bear"] & pc["ok"]
    pos = np.flatnonzero(buy | sell)
    return pos, np.where(buy[pos], 1, -1)


def all_ok_set(pc: dict, rng: np.random.Generator):
    pos = np.flatnonzero(pc["ok"])
    return pos, np.where(rng.random(pos.size) < 0.5, 1, -1)


def hour_counts(pos: np.ndarray, hour: np.ndarray) -> dict[int, int]:
    u, c = np.unique(hour[pos], return_counts=True)
    return {int(h): int(k) for h, k in zip(u, c)}


def stratified_draw(rng: np.random.Generator, pool_pos: np.ndarray, pool_dir: np.ndarray, hour: np.ndarray,
                    counts: dict[int, int]) -> tuple[np.ndarray, np.ndarray]:
    """Undi tanpa pengembalian dari kolam (posisi, arah), sejumlah counts[jam] per jam UTC."""
    hh = hour[pool_pos]
    pick_pos, pick_dir = [], []
    for h, k in counts.items():
        idx = np.flatnonzero(hh == h)
        if idx.size == 0:
            continue
        sel = rng.choice(idx, size=min(k, idx.size), replace=False)
        pick_pos.append(pool_pos[sel])
        pick_dir.append(pool_dir[sel])
    if not pick_pos:
        return np.array([], int), np.array([], int)
    pos, d = np.concatenate(pick_pos), np.concatenate(pick_dir)
    order = np.argsort(pos)
    return pos[order], d[order]


def to_signal_frame(f: pd.DataFrame, atr: np.ndarray, pos: np.ndarray, dirn: np.ndarray) -> pd.DataFrame:
    return pd.DataFrame({"m5_atr14": atr[pos], "direction": np.where(dirn > 0, "BUY", "SELL")}, index=f.index[pos])


def run_sim(m1: pd.DataFrame, sig: pd.DataFrame, p: dict, point: float) -> list[dict]:
    return qb.simulate(m1, sig, p, point) if len(sig) else []


def stats_of(rs: list[float]) -> dict:
    if not rs:
        return {"n": 0, "wr": float("nan"), "exp": float("nan")}
    a = np.asarray(rs, float)
    return {"n": int(a.size), "wr": float((a > 0).mean() * 100), "exp": float(a.mean())}


def evaluate(data: dict, feats: dict, pcs: dict, plan: dict, p: dict, rng, variant: str) -> list[float]:
    """Satu replikasi satu varian: gabungkan R semua simbol."""
    rs: list[float] = []
    for s, (m1, point) in data.items():
        f, pc = feats[s], pcs[s]
        pos_b, dir_b = plan[s]["bot"]
        if pos_b.size == 0:
            continue
        if variant == "bot":
            pos, d = pos_b, dir_b
        elif variant == "V1":
            pos, d = pos_b, np.where(rng.random(pos_b.size) < 0.5, 1, -1)
        elif variant == "V5":
            pos, d = pos_b, -dir_b
        else:
            pool = {"V2": plan[s]["all"], "V3": plan[s]["trend"], "V4": plan[s]["pull"]}[variant]
            pp, dd = pool
            if variant == "V2":
                dd = np.where(rng.random(pp.size) < 0.5, 1, -1)
            pos, d = stratified_draw(rng, pp, dd, pc["hour"], plan[s]["counts"])
        sig = to_signal_frame(f, pc["atr"], pos, d)
        rs.extend(t["r"] for t in run_sim(m1, sig, p, point))
    return rs


def geometry_check(data: dict, feats: dict, pcs: dict, rng, n_per_symbol: int = 400) -> dict:
    """Kontrol: tanpa spread/kunci/time stop, entri acak -> win rate ~ SL/(TP+SL), ekspektasi ~ 0."""
    p0 = dict(DEFAULT_PARAMS, lock_at_tp_fraction=9.0, time_stop_minutes=600, hard_time_stop_minutes=600)
    rs: list[float] = []
    for s, (m1, point) in data.items():
        pc = pcs[s]
        pos = np.flatnonzero(pc["ok"])
        if pos.size == 0:
            continue
        pos = np.sort(rng.choice(pos, size=min(n_per_symbol, pos.size), replace=False))
        d = np.where(rng.random(pos.size) < 0.5, 1, -1)
        sig = to_signal_frame(feats[s], pc["atr"], pos, d)
        rs.extend(t["r"] for t in qb.simulate(m1.assign(spread=0), sig, p0, point))
    st = stats_of(rs)
    st["wr_teori"] = float(100 * DEFAULT_PARAMS["sl_atr_mult"] / (DEFAULT_PARAMS["sl_atr_mult"] + DEFAULT_PARAMS["tp_atr_mult"]))
    return st


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--long", required=True)
    ap.add_argument("--reps", type=int, default=100)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--out", default="hasil_pola")
    args = ap.parse_args()
    lower_priority()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = yaml.safe_load((ROOT / "config" / "symbols.yaml").read_text(encoding="utf-8"))["symbols"]
    t0 = time.time()
    data = load_m1(args.long, qb.SYMBOLS)
    p = dict(DEFAULT_PARAMS)
    print(f"M1: {len(data)} simbol; {min(d.index[0] for d, _ in data.values()):%Y-%m-%d} s/d "
          f"{max(d.index[-1] for d, _ in data.values()):%Y-%m-%d}")
    feats, pcs, plan = {}, {}, {}
    rng = np.random.default_rng(args.seed)
    for s, (m1, point) in data.items():
        f = qb.features(m1)
        mx = float(cfg.get(s, {}).get("max_spread_points", 30))
        pc = pieces(f, p, point, mx)
        ref = qb.signals(f, p, point, mx)
        pos_b, dir_b = bot_set(pc)
        if not (len(ref) == pos_b.size and np.array_equal(ref.index.values, f.index.values[pos_b])
                and np.array_equal((ref["direction"] == "BUY").to_numpy(), dir_b > 0)):
            raise SystemExit(f"{s}: rekonstruksi sinyal bot TIDAK sama dengan quick_scalp_backtest.signals; hentikan.")
        feats[s], pcs[s] = f, pc
        plan[s] = {"bot": (pos_b, dir_b), "trend": trend_only_set(pc), "pull": pullback_only_set(pc),
                   "all": all_ok_set(pc, rng), "counts": hour_counts(pos_b, pc["hour"])}
    print(f"rekonstruksi sinyal bot = quick_scalp_backtest.signals: OK; mempersiapkan {time.time() - t0:.0f}s")
    print("sinyal mentah bot per simbol:", {s: int(plan[s]["bot"][0].size) for s in data})

    geo = geometry_check(data, feats, pcs, rng)
    print(f"[kontrol geometri] n={geo['n']} win rate={geo['wr']:.1f}% (teori tanpa biaya {geo['wr_teori']:.1f}%) "
          f"ekspektasi={geo['exp']:+.3f}R (harapan ~0)")

    res = {"geometri": geo}
    bot_rs = evaluate(data, feats, pcs, plan, p, rng, "bot")
    bot = stats_of(bot_rs)
    res["bot"] = bot
    print(f"[bot] n={bot['n']} win rate={bot['wr']:.1f}% ekspektasi={bot['exp']:+.4f}R")
    per_sym_bot = {}
    for s, (m1, point) in data.items():
        pos, d = plan[s]["bot"]
        rs = [t["r"] for t in run_sim(m1, to_signal_frame(feats[s], pcs[s]["atr"], pos, d), p, point)]
        per_sym_bot[s] = stats_of(rs)
    res["bot_per_simbol"] = per_sym_bot
    inv = stats_of(evaluate(data, feats, pcs, plan, p, rng, "V5"))
    res["V5_dibalik"] = inv
    print(f"[V5 dibalik] n={inv['n']} win rate={inv['wr']:.1f}% ekspektasi={inv['exp']:+.4f}R")
    rows = []
    for v, nm in (("V1", "arah-acak (waktu sama)"), ("V2", "acak-penuh"), ("V3", "hanya-tren"), ("V4", "tarikan-tanpa-tren")):
        ex, wr, nn = [], [], []
        for _ in range(args.reps):
            st = stats_of(evaluate(data, feats, pcs, plan, p, rng, v))
            ex.append(st["exp"])
            wr.append(st["wr"])
            nn.append(st["n"])
            rows.append({"varian": v, "exp": st["exp"], "wr": st["wr"], "n": st["n"]})
        ex = np.asarray(ex, float)
        pval = float((1 + np.sum(ex >= bot["exp"])) / (len(ex) + 1))
        res[v] = {"nama": nm, "exp_rata2": float(np.nanmean(ex)), "exp_sd": float(np.nanstd(ex, ddof=1)),
                  "exp_p05": float(np.nanpercentile(ex, 5)), "exp_p95": float(np.nanpercentile(ex, 95)),
                  "wr_rata2": float(np.nanmean(wr)), "n_rata2": float(np.mean(nn)), "p_bot_lebih_baik": pval,
                  "z": float((bot["exp"] - np.nanmean(ex)) / np.nanstd(ex, ddof=1))}
        r = res[v]
        print(f"[{v} {nm}] ekspektasi acak {r['exp_rata2']:+.4f}R (sd {r['exp_sd']:.4f}; 5-95%: {r['exp_p05']:+.4f}..{r['exp_p95']:+.4f}) "
              f"wr {r['wr_rata2']:.1f}% n~{r['n_rata2']:.0f} | bot {bot['exp']:+.4f}R z={r['z']:+.2f} p={pval:.3f} "
              f"({time.time() - t0:.0f}s)", flush=True)
    pd.DataFrame(rows).to_csv(out / "E_replikasi.csv", index=False)
    (out / "E_hasil.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    verdict = ("POLA BERINFORMASI vs acak (V1 & V2 p<=0,01)" if res["V1"]["p_bot_lebih_baik"] <= 0.01 and res["V2"]["p_bot_lebih_baik"] <= 0.01
               else "pola TIDAK terbukti lebih baik dari entri acak")
    print("KESIMPULAN E:", verdict)


if __name__ == "__main__":
    main()
