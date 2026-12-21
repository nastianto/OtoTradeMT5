r"""Bagian D: uji OMNIBUS walk-forward. Pertanyaan: adakah struktur ARAH yang dapat diprediksi dari gabungan ~24 fitur
harga/waktu yang diketahui pada close bar, setelah drift dibuang dan biaya spread dikurangkan?

Pemindaian pola per-keluarga (Bagian C) hanya melihat satu pola sekaligus. Uji ini membiarkan model mencari kombinasi
dan interaksi fitur apa pun; bila model yang fleksibel pun tidak mampu memprediksi arah di luar sampel, kemungkinan
besar tidak ada struktur arah yang bisa dimanfaatkan dari fitur-fitur ini.

PRA-REGISTRASI (dibekukan sebelum hasil):
  Data     : long13.pkl, 13 simbol digabung; H1 mulai 2011-01-01 (bar ke-250 ke atas), M5 seluruh riwayat.
  Fitur    : 24, semua kausal (hanya bar <= t), diskalakan ATR14 Wilder bar t (s = ATR termasuk bar t):
             body, return 2/4/8/24 bar, lag-1 dan lag-2 return, sumbu atas/bawah, range, posisi dalam range 24 bar,
             jarak ke high/low 24 bar, jarak ke EMA20/50/200, pemisahan EMA20-50, kemiringan EMA20, RSI14, log rasio
             ATR vs rata-rata (H1: 120 bar, M5: 288 bar), sin/cos jam NY, sin/cos hari server.
  Target   : tanda return h bar ke depan (entry open t+1, exit close t+h); H1 h=4, M5 h=6. Jendela yang melintasi
             celah dibuang. Uji tambahan menyeluruh pada z (return dalam ATR).
  Model    : (1) regresi logistik L2 (Newton, fitur di-z-score & dipotong +-5);
             (2) gradient boosting histogram, pohon kedalaman 2, 32 bin, 100 putaran, lr 0,1, daun minimal 400, L2 10.
  Walk-forward: H1 uji per tahun 2016..akhir (latih semua baris sebelum tahun uji dikurangi embargo 5 hari);
             M5 uji per kuartal setelah 8 bulan pertama (embargo 1 hari). Latih maksimum 300.000 baris (sampel acak tetap).
  Metrik   : AUC (peringkat); strategi desil: long bila skor >= persentil-90 skor latih, short bila <= persentil-10;
             hasil bersih per posisi = arah x (z - rata-rata z fold uji) - spread/ATR; t dengan galat baku klaster per pekan.
  Nol      : label dan z digeser melingkar kelipatan pekan (sama untuk semua simbol), 30 kali; model tetap.
  KEPUTUSAN: 'ada struktur arah yang bisa dimanfaatkan' hanya bila (a) AUC gabungan > persentil-99 distribusi nol,
             (b) hasil bersih desil (drift dibuang) > 0 dengan t klaster >= 3,0, DAN (c) AUC > 0,5 pada >= 70% fold.
             Selain itu: tidak ada struktur arah yang dapat dimanfaatkan dari fitur-fitur ini pada data ini.

    .venv\Scripts\python.exe scripts\pattern_omnibus.py --long long13.pkl --tf H1,M5 --out hasil_pola
"""
from __future__ import annotations

import os

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "2")

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pattern_study as ps  # noqa: E402

FEATURES = ["body", "ret2", "ret4", "ret8", "ret24", "lag1", "lag2", "wick_up", "wick_dn", "range", "pos24",
            "dist_hi24", "dist_lo24", "dist20", "dist50", "dist200", "sep2050", "slope20", "rsi", "atr_ratio",
            "hour_sin", "hour_cos", "dow_sin", "dow_cos"]
H_DEFAULT = {"H1": 4, "M5": 6}
ATR_WIN = {"H1": 120, "M5": 288}
EMBARGO_S = {"H1": 5 * 86400, "M5": 86400}
NBINS = 32


# --------------------------------------------------------------------------- fitur & target per simbol
def feature_matrix(b: ps.Bars, tf: str) -> np.ndarray:
    C, O, H, L = b.C, b.O, b.H, b.L
    with np.errstate(divide="ignore", invalid="ignore"):
        s = np.where(b.atr > 0, b.atr, np.nan)
        hh = pd.Series(H).rolling(24).max().to_numpy()
        ll = pd.Series(L).rolling(24).min().to_numpy()
        e20, e50, e200 = b.ema(20), b.ema(50), b.ema(200)
        top, bot = np.maximum(O, C), np.minimum(O, C)
        atr_mean = pd.Series(s).rolling(ATR_WIN[tf]).mean().to_numpy()
        cols = [
            (C - O) / s,
            (C - ps.shift1(C, 2)) / s,
            (C - ps.shift1(C, 4)) / s,
            (C - ps.shift1(C, 8)) / s,
            (C - ps.shift1(C, 24)) / s,
            (ps.shift1(C, 1) - ps.shift1(C, 2)) / s,
            (ps.shift1(C, 2) - ps.shift1(C, 3)) / s,
            (H - top) / s,
            (bot - L) / s,
            (H - L) / s,
            (C - ll) / (hh - ll) - 0.5,
            (hh - C) / s,
            (C - ll) / s,
            (C - e20) / s,
            (C - e50) / s,
            (C - e200) / s,
            (e20 - e50) / s,
            (e20 - ps.shift1(e20, 3)) / s,
            (b.rsi() - 50.0) / 50.0,
            np.log(s / atr_mean),
            np.sin(2 * np.pi * b.nyh / 24.0),
            np.cos(2 * np.pi * b.nyh / 24.0),
            np.sin(2 * np.pi * b.dow / 7.0),
            np.cos(2 * np.pi * b.dow / 7.0),
        ]
    return np.column_stack(cols).astype(np.float32)


def build_pool(data: dict, tf: str, h: int, log=print, exclude_hours=()) -> dict:
    """Gabungkan semua simbol: fitur X, z (return/ATR), biaya/ATR, waktu, pekan, simbol, posisi bar."""
    spr = ps.spread_table(data)
    parts, full = [], {}
    for k, s in enumerate(data):
        if tf not in data[s]:
            continue
        b = ps.Bars(data[s][tf], tf, sym=s)
        X = feature_matrix(b, tf)
        ret, ok = b.fwd(h)
        with np.errstate(divide="ignore", invalid="ignore"):
            sc = np.where(b.atr > 0, b.atr, np.nan)
            z = ret / sc
            cost = ps.cost_array(b, spr.get(s, np.full(24, np.nan)), data[s]["point"]) / sc
        valid_lab = ok & np.isfinite(z)
        zf = np.where(valid_lab, z, np.nan)
        full[s] = {"z": zf, "t": b.t, "ok": valid_lab}
        rows = b.inrange & valid_lab & np.isfinite(X).all(axis=1) & np.isfinite(cost)
        if exclude_hours:  # buang baris yang bar sinyal atau jendela labelnya menyentuh jam NY tertentu (mis. rollover 16-18)
            ex = np.zeros(b.n, bool)
            for k in range(0, h + 1):
                ex |= np.isin(np.roll(b.nyh, -k), list(exclude_hours))
            rows &= ~ex
        idx = np.flatnonzero(rows)
        parts.append({"X": X[idx], "z": z[idx], "cost": cost[idx], "t": b.t[idx], "week": b.week[idx],
                      "sym": np.full(idx.size, k, np.int16), "bar": idx})
        log(f"  [D] {tf} {s}: {idx.size} baris")
    pool = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    pool["syms"] = [s for s in data if tf in data[s]]
    pool["full"] = full
    order = np.argsort(pool["t"], kind="stable")
    for k in ("X", "z", "cost", "t", "week", "sym", "bar"):
        pool[k] = pool[k][order]
    return pool


# --------------------------------------------------------------------------- model
def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def fit_logit(X, y, l2: float = 1.0, iters: int = 12):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = np.clip((X - mu) / sd, -5, 5)
    Zb = np.column_stack([np.ones(len(Z)), Z]).astype(np.float64)
    w = np.zeros(Zb.shape[1])
    reg = np.full(Zb.shape[1], l2)
    reg[0] = 0.0
    for _ in range(iters):
        p = sigmoid(Zb @ w)
        g = Zb.T @ (p - y) + reg * w
        Hm = (Zb.T * (p * (1 - p))) @ Zb + np.diag(reg)
        step = np.linalg.solve(Hm, g)
        w -= step
        if np.abs(step).max() < 1e-6:
            break
    return {"mu": mu, "sd": sd, "w": w}


def score_logit(m, X):
    Z = np.clip((X - m["mu"]) / m["sd"], -5, 5)
    return m["w"][0] + Z @ m["w"][1:]


def make_edges(X, rng, sample: int = 200_000):
    idx = rng.choice(len(X), size=min(sample, len(X)), replace=False)
    qs = np.linspace(0, 1, NBINS + 1)[1:-1]
    return [np.unique(np.quantile(X[idx, f], qs)) for f in range(X.shape[1])]


def apply_edges(X, edges):
    Xb = np.empty(X.shape, dtype=np.uint8, order="F")
    for f, e in enumerate(edges):
        Xb[:, f] = np.searchsorted(e, X[:, f], side="right")
    return Xb


def _best_split_col(col, g, h, min_leaf, l2, parent):
    Gh = np.bincount(col, weights=g, minlength=NBINS)
    Hh = np.bincount(col, weights=h, minlength=NBINS)
    Ch = np.bincount(col, minlength=NBINS)
    cg, ch, cc = np.cumsum(Gh), np.cumsum(Hh), np.cumsum(Ch)
    GL, HL, CL = cg[:-1], ch[:-1], cc[:-1]
    GR, HR, CR = cg[-1] - GL, ch[-1] - HL, cc[-1] - CL
    gain = GL * GL / (HL + l2) + GR * GR / (HR + l2) - parent
    gain[(CL < min_leaf) | (CR < min_leaf)] = -np.inf
    b = int(np.argmax(gain))
    return float(gain[b]), b


def grow_tree(Xb, g, h, min_leaf: int, l2: float, lr: float, feat_gain):
    F = Xb.shape[1]

    def best(idx):
        gg = g if idx is None else g[idx]
        hh = h if idx is None else h[idx]
        parent = float(gg.sum()) ** 2 / (float(hh.sum()) + l2)
        top = (-np.inf, -1, -1)
        for f in range(F):
            col = Xb[:, f] if idx is None else Xb[idx, f]
            gain, b = _best_split_col(col, gg, hh, min_leaf, l2, parent)
            if gain > top[0]:
                top = (gain, f, b)
        return top

    def leaf(idx):
        return float(-lr * g[idx].sum() / (h[idx].sum() + l2))

    g0, f0, b0 = best(None)
    if f0 < 0 or g0 <= 1e-9:
        return None
    feat_gain[f0] += g0
    col0 = Xb[:, f0]
    kids = []
    for idx in (np.flatnonzero(col0 <= b0), np.flatnonzero(col0 > b0)):
        gain, f, b = best(idx)
        if f >= 0 and gain > 1e-9:
            feat_gain[f] += gain
            c = Xb[idx, f]
            kids.append((f, b, leaf(idx[c <= b]), leaf(idx[c > b])))
        else:
            v = leaf(idx)
            kids.append((-1, 0, v, v))
    return (f0, b0, kids[0], kids[1])


def tree_apply(Xb, tree):
    f0, b0, (fl, bl, vll, vlr), (fr, br, vrl, vrr) = tree
    left = Xb[:, f0] <= b0
    out_l = np.where(Xb[:, fl] <= bl, vll, vlr) if fl >= 0 else np.full(len(Xb), vll)
    out_r = np.where(Xb[:, fr] <= br, vrl, vrr) if fr >= 0 else np.full(len(Xb), vrl)
    return np.where(left, out_l, out_r)


def fit_gbm(Xb, y, rounds: int = 100, lr: float = 0.1, min_leaf: int = 400, l2: float = 10.0):
    base = float(np.log(y.mean() / (1 - y.mean())))
    f = np.full(len(y), base)
    trees, gain = [], np.zeros(Xb.shape[1])
    for _ in range(rounds):
        p = sigmoid(f)
        t = grow_tree(Xb, p - y, p * (1 - p), min_leaf, l2, lr, gain)
        if t is None:
            break
        trees.append(t)
        f += tree_apply(Xb, t)
    return {"base": base, "trees": trees, "gain": gain}


def score_gbm(m, Xb):
    f = np.full(len(Xb), m["base"])
    for t in m["trees"]:
        f += tree_apply(Xb, t)
    return f


# --------------------------------------------------------------------------- metrik
def auc_rank(score, y) -> float:
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = pd.Series(score).rank(method="average").to_numpy()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def decile_net(score, lo, hi, z, mu, cost, week):
    """Posisi long bila skor >= hi, short bila <= lo. Hasil bersih = arah x (z - mu) - biaya (satuan ATR)."""
    pos = np.where(score >= hi, 1.0, np.where(score <= lo, -1.0, 0.0))
    sel = pos != 0
    if not sel.any():
        return {"n": 0, "net": float("nan"), "gross": float("nan"), "t": float("nan")}
    net = pos[sel] * (z[sel] - mu) - cost[sel]
    m = ps.mean_t(net, week[sel])
    return {"n": int(sel.sum()), "net": m["mean"], "gross": float((pos[sel] * (z[sel] - mu)).mean()), "t": m["t"]}


def make_folds(t, tf: str):
    if tf == "H1":
        years = range(2016, int(pd.Timestamp(int(t.max()), unit="s").year) + 1)
        return [(f"{y}", ps.epoch_s(f"{y}-01-01"), ps.epoch_s(f"{y + 1}-01-01")) for y in years]
    qs = [("2026Q2", "2026-04-01", "2026-07-01"), ("2026Q3", "2026-07-01", "2026-10-01"), ("2026Q4", "2026-10-01", "2027-01-01")]
    return [(n, ps.epoch_s(a), ps.epoch_s(b)) for n, a, b in qs]


def shifted_labels(pool, k_weeks: int):
    """Label dan z yang digeser melingkar k pekan pada garis waktu tiap simbol (sama untuk semua simbol)."""
    n = len(pool["z"])
    z_sh = np.full(n, np.nan)
    for k, s in enumerate(pool["syms"]):
        rows = np.flatnonzero(pool["sym"] == k)
        full = pool["full"][s]
        j = ps.shift_map(full["t"], k_weeks)[pool["bar"][rows]]
        z_sh[rows] = full["z"][j]
    return z_sh


# --------------------------------------------------------------------------- jalankan
def run_omnibus(data: dict, tf: str, h: int | None = None, rounds: int = 100, max_train: int = 300_000,
                n_null: int = 30, seed: int = 5, log=print, models=("logit", "gbm"), folds=None,
                exclude_hours=()) -> dict:
    h = h or H_DEFAULT[tf]
    rng = np.random.default_rng(seed)
    t0 = time.time()
    pool = build_pool(data, tf, h, log, exclude_hours)
    X, z, cost, t, week = pool["X"], pool["z"], pool["cost"], pool["t"], pool["week"]
    y = (z > 0).astype(np.float64)
    fold_list = folds or make_folds(t, tf)
    emb = EMBARGO_S[tf]
    log(f"  [D] {tf}: {len(z)} baris, {len(fold_list)} fold, h={h}, siap {time.time() - t0:.0f}s")
    test_rows = {m: [] for m in models}
    fold_stats = {m: [] for m in models}
    gain_total = np.zeros(X.shape[1])
    for name, a, b in fold_list:
        te = (t >= a) & (t < b)
        tr = np.flatnonzero(t < a - emb)
        if te.sum() < 500 or tr.size < 5000:
            continue
        if tr.size > max_train:
            tr = np.sort(rng.choice(tr, size=max_train, replace=False))
        tei = np.flatnonzero(te)
        mu_te = float(z[tei].mean())
        scores = {}
        if "logit" in models:
            m = fit_logit(X[tr], y[tr])
            scores["logit"] = (score_logit(m, X[tr]), score_logit(m, X[tei]))
        if "gbm" in models:
            edges = make_edges(X[tr], rng)
            Xb_tr, Xb_te = apply_edges(X[tr], edges), apply_edges(X[tei], edges)
            g = fit_gbm(Xb_tr, y[tr], rounds=rounds)
            gain_total += g["gain"]
            scores["gbm"] = (score_gbm(g, Xb_tr), score_gbm(g, Xb_te))
        for mname, (s_tr, s_te) in scores.items():
            lo, hi = np.quantile(s_tr, [0.10, 0.90])
            dec = decile_net(s_te, lo, hi, z[tei], mu_te, cost[tei], week[tei])
            st = {"fold": name, "n": int(tei.size), "auc": auc_rank(s_te, y[tei]), **{f"dec_{k}": v for k, v in dec.items()}}
            fold_stats[mname].append(st)
            test_rows[mname].append((tei, s_te, lo, hi, mu_te))
            log(f"  [D] {tf} fold {name} {mname}: AUC={st['auc']:.4f} desil n={dec['n']} bersih={dec['net']:+.4f} t={dec['t']:+.2f} ({time.time() - t0:.0f}s)")
    out = {"tf": tf, "h": h, "n_rows": int(len(z)), "folds": fold_stats, "exclude_hours": list(exclude_hours),
           "fitur_gain": {FEATURES[i]: float(v) for i, v in enumerate(gain_total / max(gain_total.sum(), 1e-9))} if "gbm" in models else {}}
    for mname in models:
        if not test_rows[mname]:
            continue
        idx = np.concatenate([r[0] for r in test_rows[mname]])
        sc = np.concatenate([r[1] for r in test_rows[mname]])
        auc_real = auc_rank(sc, y[idx])
        net = []
        for tei, s_te, lo, hi, mu in test_rows[mname]:
            pos = np.where(s_te >= hi, 1.0, np.where(s_te <= lo, -1.0, 0.0))
            sel = pos != 0
            gr = pos[sel] * (z[tei][sel] - mu)
            net.append((gr - cost[tei][sel], week[tei][sel], gr))
        nn = np.concatenate([a for a, _, _ in net])
        ww = np.concatenate([w for _, w, _ in net])
        gg = np.concatenate([c for _, _, c in net])
        dec = ps.mean_t(nn, ww)
        dec_g = ps.mean_t(gg, ww)
        # nol: geser label & z (sama semua simbol); skor model tetap
        null_auc, null_t = [], []
        for _ in range(n_null):
            kshift = int(rng.integers(*ps.SHIFT_RANGE[tf]))
            z_sh = shifted_labels(pool, kshift)
            ok = np.isfinite(z_sh[idx])
            null_auc.append(auc_rank(sc[ok], (z_sh[idx][ok] > 0).astype(float)))
            parts_n, parts_w = [], []
            for tei, s_te, lo, hi, _mu in test_rows[mname]:
                zz = z_sh[tei]
                ok2 = np.isfinite(zz)
                mu_sh = float(zz[ok2].mean()) if ok2.any() else 0.0
                pos = np.where(s_te >= hi, 1.0, np.where(s_te <= lo, -1.0, 0.0))
                sel = (pos != 0) & ok2
                parts_n.append(pos[sel] * (zz[sel] - mu_sh))  # kotor: nol terpusat di 0
                parts_w.append(week[tei][sel])
            mt = ps.mean_t(np.concatenate(parts_n), np.concatenate(parts_w))
            null_t.append(mt["t"])
        frac_pos = float(np.mean([s["auc"] > 0.5 for s in fold_stats[mname]]))
        nul = np.asarray(null_auc, float)
        p99 = float(np.nanpercentile(nul, 99))
        keputusan = bool(auc_real > p99 and np.isfinite(dec["t"]) and dec["mean"] > 0 and dec["t"] >= 3.0 and frac_pos >= 0.70)
        out[mname] = {"auc": auc_real, "auc_nol_rata2": float(np.nanmean(nul)), "auc_nol_p99": p99, "auc_nol_maks": float(np.nanmax(nul)),
                      "desil_n": int(nn.size), "desil_bersih": dec["mean"], "desil_t": dec["t"],
                      "desil_kotor": dec_g["mean"], "desil_kotor_t": dec_g["t"],
                      "t_kotor_nol_sd": float(np.nanstd(np.asarray(null_t, float), ddof=1)),
                      "t_kotor_nol_maks_abs": float(np.nanmax(np.abs(np.asarray(null_t, float)))),
                      "frac_fold_auc_di_atas_0.5": frac_pos, "ada_struktur_arah": keputusan}
        log(f"  [D] {tf} {mname}: AUC={auc_real:.4f} (nol {np.nanmean(nul):.4f}, p99 {p99:.4f}) desil kotor={dec_g['mean']:+.4f} t={dec_g['t']:+.2f}; bersih={dec['mean']:+.4f} t={dec['t']:+.2f} "
            f"fold AUC>0.5: {frac_pos:.0%} -> {'ADA struktur' if keputusan else 'tidak ada struktur arah'}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--long", required=True)
    ap.add_argument("--tf", default="H1,M5")
    ap.add_argument("--out", default="hasil_pola")
    ap.add_argument("--rounds", type=int, default=100)
    ap.add_argument("--max-train", type=int, default=300_000)
    ap.add_argument("--null", type=int, default=30)
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--exclude-hours", default="", help="jam NY yang dibuang, mis. 16,17,18 (uji tanpa rollover)")
    args = ap.parse_args()
    excl = tuple(int(x) for x in args.exclude_hours.split(",") if x.strip())
    ps.lower_priority()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    data = ps.load_long(args.long)
    res = {}
    for tf in args.tf.split(","):
        print(f"== D: omnibus {tf}", flush=True)
        res[tf] = run_omnibus(data, tf, rounds=args.rounds, max_train=args.max_train, n_null=args.null, seed=args.seed,
                              exclude_hours=excl)
        fname = "D_hasil.json" if not excl else "D_hasil_tanpa_rollover.json"
        (out / fname).write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    print("selesai")


if __name__ == "__main__":
    main()
