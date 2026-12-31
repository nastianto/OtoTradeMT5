"""Model belajar mesin walk-forward untuk riset_besar. PRE-REGISTRASI: ditulis sebelum hasil ML dihitung.

Tujuan: memakai semua ciri harga sekaligus (bukan satu indikator) untuk memperkirakan hasil net per trade, lalu hanya masuk bila
perkiraan tinggi. Ini cara paling serius untuk "memaksimalkan rasio untung" yang bisa dilakukan dengan data ini.

Aturan (dibekukan):
 - TF M5, M15, H1. Model keluar E2 (0.6/0.6) dan E4 (TP 2.0 / SL 1.0). Sampel = bar yang lolos gerbang riset_besar.
 - Ciri hanya dari bar <= i (lihat features()). Arah simetris: data JUAL = cermin data BELI (ciri berarah dinegatifkan /
   dipertukarkan), sehingga model tidak bisa sekadar menebak tren panjang (mis. emas naik sepanjang 2025-2026).
 - Walk-forward bulanan: latih pada 8 bulan sebelumnya (H1: 12 bulan), uji bulan berikutnya. Trade latih yang keluarnya jatuh di
   bulan uji dibuang (embargo). M5/M15 diuji 2026-03..2026-12; H1 2024-10..2026-12.
 - Dua model: regresi logistik L2 (label net > 0) dan pohon boosting (kedalaman 3, 80 pohon, lr 0.07, daun min 400, target
   net R). Latih M5 memakai tiap baris ke-2 (waktu hitung).
 - Ambang masuk dipilih pada 25% akhir data latih: kuantil {0.90, 0.95, 0.98, 0.99} prediksi dengan rata-rata net tertinggi
   (min 100 baris); bila tidak ada yang positif, bulan itu tidak trading. Juga dilaporkan versi tetap "5% tertinggi" (tanpa
   memilih ambang) dan IC (korelasi prediksi vs hasil) per bulan.
 - Eksekusi uji sama dengan riset_besar: satu posisi per simbol, jeda setelah rugi.
 - LULUS bila seluruh bulan uji: total net > 0, t (klaster hari) >= 2, dan >= 60% bulan positif.

    python scripts/riset_ml.py --selftest
    python scripts/riset_ml.py --tfs M5,M15,H1
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import pickle  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import indicator_tournament as IT  # noqa: E402
import riset_besar as RB  # noqa: E402
import riset_sinyal as RS  # noqa: E402

EXIT_IDS = ("E2", "E4")
TRAIN_M = {"M5": 8, "M15": 8, "H1": 12}
TEST_FROM = {"M5": "2026-03", "M15": "2026-03", "H1": "2024-10"}
TRAIN_STRIDE = {"M5": 2, "M15": 1, "H1": 1}
NBINS = 32
QUANTS = (0.90, 0.95, 0.98, 0.99)

ODD = ["r1", "r3", "r6", "r12", "r24", "r96", "rsi2", "rsi7", "rsi14", "stoch", "z20", "z100", "d20", "d50", "d200", "macdh",
       "didiff", "vwapd", "rangepos", "pdc", "body", "dir1", "dir2", "dir3"]
SWAPNEG = [("pdh", "pdl")]
SWAP = [("htf_up", "htf_dn"), ("htf2_up", "htf2_dn"), ("uw", "lw")]
EVEN = ["adx", "atr_ratio", "bbw_rel", "hsin", "hcos", "dow", "vol_rel", "spr_atr", "rng_atr", "is_metal", "is_index"]
NAMES = ODD + [x for p in SWAPNEG + SWAP for x in p] + EVEN


def features(P: "RB.Frame") -> np.ndarray:
    o, h, l, c, v = P.o, P.h, P.l, P.c, P.v
    atr = np.where(P.atr > 0, P.atr, np.nan)
    F = {}
    for k in (1, 3, 6, 12, 24, 96):
        F[f"r{k}"] = (c - RS.prev(c, k)) / atr
    for k in (2, 7, 14):
        F[f"rsi{k}"] = IT.rsi_calc(c, k) / 100.0 - 0.5
    ll, hh = IT.rmin(l, 14), IT.rmax(h, 14)
    F["stoch"] = (c - ll) / np.where(hh - ll > 0, hh - ll, np.nan) - 0.5
    for n in (20, 100):
        F[f"z{n}"] = (c - IT.sma(c, n)) / np.where(RS.rstd(c, n) > 0, RS.rstd(c, n), np.nan)
    for n in (20, 50, 200):
        F[f"d{n}"] = (c - IT.ema(c, n)) / atr
    macd = IT.ema(c, 12) - IT.ema(c, 26)
    F["macdh"] = (macd - IT.ema(macd, 9)) / atr
    pdi, mdi, adx = IT.adx_di(h, l, c, 14)
    F["didiff"], F["adx"] = (pdi - mdi) / 100.0, adx / 100.0
    F["vwapd"] = (c - RS.vwap_tday(P.T, h, l, c, v)) / atr
    day = pd.DataFrame({"d": P.T["tday"], "h": h, "l": l})
    dh = day.groupby("d")["h"].cummax().to_numpy()
    dl = day.groupby("d")["l"].cummin().to_numpy()
    F["rangepos"] = (c - dl) / np.where(dh - dl > 0, dh - dl, np.nan) - 0.5
    pdh, pdl, pdc = RS.prev_day_levels(P.T, h, l, c)
    F["pdh"], F["pdl"], F["pdc"] = (c - pdh) / atr, (c - pdl) / atr, (c - pdc) / atr
    F["body"] = (c - o) / atr
    s = np.sign(c - o)
    F["dir1"], F["dir2"], F["dir3"] = s, RS.prev(s, 1), RS.prev(s, 2)
    F["htf_up"], F["htf_dn"] = P.up.astype(float), P.dn.astype(float)
    F["htf2_up"], F["htf2_dn"] = P.F2["up_s"] > 0.5, P.F2["dn_s"] > 0.5
    rng = np.where(h - l > 0, h - l, np.nan)
    F["uw"], F["lw"] = (h - np.maximum(o, c)) / rng, (np.minimum(o, c) - l) / rng
    F["atr_ratio"] = P.atr / pd.Series(P.atr).rolling(50).mean().to_numpy()
    sd20 = RS.rstd(c, 20)
    bbw = sd20 / c
    F["bbw_rel"] = bbw / pd.Series(bbw).rolling(100).median().to_numpy()
    hour = np.r_[P.T["utc_hour"][1:], 0]
    F["hsin"], F["hcos"] = np.sin(2 * np.pi * hour / 24), np.cos(2 * np.pi * hour / 24)
    F["dow"] = P.T["dow"].astype(float) / 4.0
    F["vol_rel"] = v / pd.Series(v).rolling(50).mean().to_numpy()
    F["spr_atr"] = P.spr / atr
    F["rng_atr"] = (h - l) / atr
    F["is_metal"] = np.full(len(c), float(P.sym in ("XAUUSD", "XAGUSD")))
    F["is_index"] = np.full(len(c), float(P.sym in ("US500", "US30", "DE40")))
    X = np.column_stack([np.asarray(F[k], np.float32) for k in NAMES])
    return np.nan_to_num(np.clip(X, -20, 20))


def mirror(X: np.ndarray) -> np.ndarray:
    Y = X.copy()
    idx = {n: i for i, n in enumerate(NAMES)}
    for n in ODD:
        Y[:, idx[n]] = -X[:, idx[n]]
    for a, b in SWAPNEG:
        Y[:, idx[a]], Y[:, idx[b]] = -X[:, idx[b]], -X[:, idx[a]]
    for a, b in SWAP:
        Y[:, idx[a]], Y[:, idx[b]] = X[:, idx[b]], X[:, idx[a]]
    return Y


# ----------------------------------------------------------------------------- model
def bin_edges(X: np.ndarray) -> list[np.ndarray]:
    q = np.linspace(0, 1, NBINS + 1)[1:-1]
    return [np.unique(np.quantile(X[:, j], q)) for j in range(X.shape[1])]


def binned(X: np.ndarray, edges: list) -> np.ndarray:
    return np.column_stack([np.searchsorted(e, X[:, j], side="left") for j, e in enumerate(edges)]).astype(np.int64)


def fit_gbdt(B: np.ndarray, y: np.ndarray, trees=80, depth=3, lr=0.07, min_leaf=400, lam=20.0):
    n, F = B.shape
    base = float(y.mean())
    pred = np.full(n, base)
    cols = [B[:, j] for j in range(F)]
    model = []
    rows = np.arange(n)
    for _ in range(trees):
        g = y - pred
        node = np.zeros(n, np.int64)
        splits = []
        for d in range(depth):
            nn = 2 ** d
            best_gain = np.zeros(nn)
            best_f = np.zeros(nn, np.int64)
            best_t = np.zeros(nn, np.int64)
            off = node * NBINS
            for j in range(F):
                code = off + cols[j]
                G = np.bincount(code, weights=g, minlength=nn * NBINS).reshape(nn, NBINS)
                H = np.bincount(code, minlength=nn * NBINS).reshape(nn, NBINS)
                GL, HL = np.cumsum(G, 1), np.cumsum(H, 1)
                GT, HT = GL[:, -1:], HL[:, -1:]
                GR, HR = GT - GL, HT - HL
                gain = GL ** 2 / (HL + lam) + GR ** 2 / (HR + lam) - GT ** 2 / (HT + lam)
                gain[(HL < min_leaf) | (HR < min_leaf)] = -np.inf
                t = gain.argmax(1)
                gv = gain[np.arange(nn), t]
                better = gv > best_gain
                best_gain = np.where(better, gv, best_gain)
                best_f = np.where(better, j, best_f)
                best_t = np.where(better, t, best_t)
            ok = best_gain > 0
            right = (B[rows, best_f[node]] > best_t[node]) & ok[node]
            node = node * 2 + right
            splits.append((best_f, best_t, ok))
        L = 2 ** depth
        leaf = lr * np.bincount(node, weights=g, minlength=L) / (np.bincount(node, minlength=L) + lam)
        pred += leaf[node]
        model.append((splits, leaf))
    return base, model


def predict_gbdt(m, B: np.ndarray) -> np.ndarray:
    base, model = m
    n = len(B)
    rows = np.arange(n)
    pred = np.full(n, base)
    for splits, leaf in model:
        node = np.zeros(n, np.int64)
        for f, t, ok in splits:
            node = node * 2 + ((B[rows, f[node]] > t[node]) & ok[node])
        pred += leaf[node]
    return pred


def fit_logit(X: np.ndarray, y01: np.ndarray, lam: float = 10.0, iters: int = 8):
    mu, sd = X.mean(0), X.std(0)
    sd = np.where(sd > 0, sd, 1.0)
    Z = np.column_stack([np.ones(len(X)), (X - mu) / sd]).astype(np.float64)
    w = np.zeros(Z.shape[1])
    reg = np.r_[0.0, np.full(Z.shape[1] - 1, lam)]
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-Z @ w))
        grad = Z.T @ (p - y01) + reg * w
        H = (Z * (p * (1 - p))[:, None]).T @ Z + np.diag(reg + 1e-6)
        w -= np.linalg.solve(H, grad)
    return mu, sd, w


def predict_logit(m, X: np.ndarray) -> np.ndarray:
    mu, sd, w = m
    Z = (X - mu) / sd
    return 1.0 / (1.0 + np.exp(-(w[0] + Z @ w[1:])))


# ----------------------------------------------------------------------------- data dan walk-forward
def collect(tf: str, symbols=None, log=print) -> list[dict]:
    exits = dict(RB.EXITS)
    out = []
    for sym in symbols or RB.SYMBOLS:
        P = RB.prepare(sym, tf)
        idx = np.flatnonzero(P.gate)
        X = features(P)[idx]
        rec = {"sym": sym, "bar": idx, "X": X, "ts": P.ts, "tsig": P.ts[idx],
               "day": np.r_[P.T["tday"][1:], P.T["tday"][-1]][idx], "cd": max(900, RB.TF_MIN[tf] * 60)}
        for e in EXIT_IDS:
            for buy in (True, False):
                r, _, xi = RB.outcomes(P, exits[e], buy, idx)
                k = f"{e}{'b' if buy else 's'}"
                rec[k] = r.astype(np.float32)
                rec[k + "x"] = xi
        out.append(rec)
        log(f"  data {tf} {sym}: {len(idx)} sampel", flush=True)
    return out


def month_of(day_codes: np.ndarray) -> np.ndarray:
    return day_codes // 100


def month_add(m: int, k: int) -> int:
    y, mm = divmod(m, 100)
    t = y * 12 + (mm - 1) + k
    return (t // 12) * 100 + t % 12 + 1


def month_start_ts(m: int) -> int:
    y, mm = divmod(m, 100)
    return int(pd.Timestamp(year=y, month=mm, day=1).timestamp()) - 7 * 3600      # awal hari trading (17:00 NY sehari sebelumnya)


def training_set(data: list, e: str, m_test: int, tf: str):
    lo, hi = month_add(m_test, -TRAIN_M[tf]), m_test
    Xs, ys, ts = [], [], []
    for rec in data:
        mon = month_of(rec["day"])
        sel = (mon >= lo) & (mon < hi)
        for side in ("b", "s"):
            r, x = rec[f"{e}{side}"], rec[f"{e}{side}x"]
            exit_ts = np.where(x >= 0, rec["ts"][np.maximum(x, 0)], np.iinfo(np.int64).max)
            ok = np.flatnonzero(sel & np.isfinite(r) & (exit_ts < month_start_ts(m_test)))[::TRAIN_STRIDE[tf]]
            X = rec["X"][ok]
            Xs.append(X if side == "b" else mirror(X))
            ys.append(r[ok])
            ts.append(rec["tsig"][ok])
    X, y, t = np.concatenate(Xs), np.concatenate(ys).astype(np.float64), np.concatenate(ts)
    order = np.argsort(t, kind="mergesort")
    return X[order], y[order]


def pick_threshold(p: np.ndarray, r: np.ndarray) -> float | None:
    best, thr = 0.0, None
    for q in QUANTS:
        t = np.quantile(p, q)
        m = p > t
        if m.sum() >= 100 and r[m].mean() > best:
            best, thr = float(r[m].mean()), float(t)
    return thr


def simulate_month(data: list, e: str, m: int, preds: list, thr: float | None) -> tuple[list, list]:
    """preds[i] = (pred_beli, pred_jual) untuk baris bulan m simbol i. -> (hari, r) per trade."""
    days, rs = [], []
    if thr is None:
        return days, rs
    for rec, pr in zip(data, preds):
        if pr is None:
            continue
        rows, pb, ps = pr
        buy = (pb > thr) & (pb >= ps)
        sell = (ps > thr) & (ps > pb)
        sel = np.flatnonzero(buy | sell)
        if not len(sel):
            continue
        rr = rows[sel]
        is_buy = buy[sel]
        x = np.where(is_buy, rec[f"{e}bx"][rr], rec[f"{e}sx"][rr])
        r = np.where(is_buy, rec[f"{e}b"][rr], rec[f"{e}s"][rr]).astype(float)
        bars = rec["bar"][rr]
        keep = RB.greedy(bars.tolist(), x.tolist(), np.nan_to_num(r).tolist(), rec["ts"].tolist(), rec["cd"])
        keep = [k for k in keep if np.isfinite(r[k])]
        days.extend(rec["day"][rr][keep].tolist())
        rs.extend(r[keep].tolist())
    return days, rs


def cluster_t(days: list, r: list) -> tuple[int, float, float, float]:
    n = len(r)
    if n < 2:
        return n, float("nan"), float("nan"), float(np.sum(r))
    s = pd.Series(r).groupby(pd.Series(days)).agg(["sum", "count"])
    mean = float(np.mean(r))
    g = len(s)
    res = s["sum"] - s["count"] * mean
    se = np.sqrt(g / max(g - 1, 1) * float((res ** 2).sum())) / n
    return n, mean, mean / se if se > 0 else float("nan"), float(np.sum(r))


def walk_forward(data: list, tf: str, e: str, log=print) -> dict:
    last = max(int(month_of(rec["day"]).max()) for rec in data)
    m = int(TEST_FROM[tf].replace("-", ""))
    res = {k: {"days": [], "r": [], "months": []} for k in ("logit", "logit_top5", "gbdt", "gbdt_top5")}
    ic = {"logit": [], "gbdt": []}
    while m <= last:
        t0 = time.time()
        Xtr, ytr = training_set(data, e, m, tf)
        cut = int(len(ytr) * 0.75)
        edges = bin_edges(Xtr[::7])
        Btr = binned(Xtr, edges)
        models = {"logit": fit_logit(Xtr[:cut], (ytr[:cut] > 0).astype(float)), "gbdt": fit_gbdt(Btr[:cut], ytr[:cut])}
        thr, thr5 = {}, {}
        for name, mdl in models.items():
            pt = predict_logit(mdl, Xtr[cut:]) if name == "logit" else predict_gbdt(mdl, Btr[cut:])
            thr[name] = pick_threshold(pt, ytr[cut:])
            thr5[name] = float(np.quantile(pt, 0.95))
        # prediksi bulan uji
        test_rows = []
        for rec in data:
            rows = np.flatnonzero(month_of(rec["day"]) == m)
            test_rows.append(rows)
        for name, mdl in models.items():
            preds, allp, ally = [], [], []
            for rec, rows in zip(data, test_rows):
                if not len(rows):
                    preds.append(None)
                    continue
                X = rec["X"][rows]
                Xm = mirror(X)
                if name == "logit":
                    pb, ps = predict_logit(mdl, X), predict_logit(mdl, Xm)
                else:
                    pb, ps = predict_gbdt(mdl, binned(X, edges)), predict_gbdt(mdl, binned(Xm, edges))
                preds.append((rows, pb, ps))
                allp.append(np.r_[pb, ps])
                ally.append(np.r_[rec[f"{e}b"][rows], rec[f"{e}s"][rows]])
            if allp:
                p, y = np.concatenate(allp), np.concatenate(ally)
                ok = np.isfinite(y)
                if ok.sum() > 100:
                    ic[name].append(float(np.corrcoef(p[ok], y[ok])[0, 1]))
            for key, th in ((name, thr[name]), (name + "_top5", thr5[name])):
                d, r = simulate_month(data, e, m, preds, th)
                res[key]["days"] += d
                res[key]["r"] += r
                res[key]["months"].append((m, len(r), float(np.sum(r)), th is not None))
        log(f"  {tf} {e} uji {m}: latih {len(ytr)}, ambang logit {thr['logit']}, gbdt {thr['gbdt']} ({time.time() - t0:.0f}s)",
            flush=True)
        m = month_add(m, 1)
    out = {}
    for key, v in res.items():
        n, mean, t, tot = cluster_t(v["days"], v["r"])
        traded = [x for x in v["months"] if x[1] > 0]
        pos = sum(1 for x in traded if x[2] > 0)
        win = float(np.mean(np.asarray(v["r"]) > 0)) if v["r"] else float("nan")
        out[key] = dict(n=n, net=mean, t=t, total=tot, win=win, bulan_trading=len(traded), bulan_positif=pos,
                        bulan_uji=len(v["months"]), months=v["months"])
    for name in ic:
        out[name]["ic"] = float(np.mean(ic[name])) if ic[name] else float("nan")
    return out


# ----------------------------------------------------------------------------- uji mandiri
def selftest() -> bool:
    ok = True

    def check(name, cond, extra=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"  [{'OK' if cond else 'GAGAL'}] {name} {extra}")

    rng = np.random.default_rng(3)
    X = rng.normal(0, 1, (30000, len(NAMES))).astype(np.float32)
    idx = {n: i for i, n in enumerate(NAMES)}
    y = 0.3 * (X[:, idx["r1"]] > 0.5) - 0.3 * (X[:, idx["rsi14"]] > 0.5) + rng.normal(0, 1, 30000)
    edges = bin_edges(X)
    B = binned(X, edges)
    g = fit_gbdt(B[:20000], y[:20000])
    pg = predict_gbdt(g, B[20000:])
    check("boosting menemukan sinyal tanam (luar sampel)", np.corrcoef(pg, y[20000:])[0, 1] > 0.15,
          f"(IC {np.corrcoef(pg, y[20000:])[0, 1]:.3f})")
    lg = fit_logit(X[:20000], (y[:20000] > 0).astype(float))
    pl = predict_logit(lg, X[20000:])
    check("logistik menemukan sinyal tanam", np.corrcoef(pl, y[20000:])[0, 1] > 0.1, f"(IC {np.corrcoef(pl, y[20000:])[0, 1]:.3f})")
    yn = rng.normal(0, 1, 30000)
    g0 = fit_gbdt(B[:20000], yn[:20000])
    check("boosting tidak menemukan apa-apa pada label acak", abs(np.corrcoef(predict_gbdt(g0, B[20000:]), yn[20000:])[0, 1]) < 0.03)
    # cermin dua kali = asli, dan ciri cermin = ciri dari harga yang dibalik
    check("cermin dua kali = asli", np.allclose(mirror(mirror(X)), X))
    df, pt = RB.load_bars("EURUSD", "M5")
    df = df.iloc[:30000]
    P = RB.Frame("EURUSD", "M5", df, pt)
    inv = df.copy()
    k = float(df["close"].iloc[0]) ** 2
    inv["open"], inv["close"] = k / df["open"], k / df["close"]
    inv["high"], inv["low"] = k / df["low"], k / df["high"]
    Q = RB.Frame("EURUSD", "M5", inv, pt)
    A, Bm = features(P)[2000:], mirror(features(Q))[2000:]
    cols = [idx[n] for n in ("r1", "r12", "rsi14", "z20", "d50", "pdh", "pdl", "vwapd", "uw", "lw", "htf_up")]
    err = {NAMES[j]: float(np.median(np.abs(A[:, j] - Bm[:, j]))) for j in cols}
    check("ciri cermin ~ ciri harga terbalik", max(err.values()) < 0.05, str({a: round(b, 3) for a, b in err.items()}))
    # kausalitas ciri
    a = features(P)
    b = features(RB.Frame("EURUSD", "M5", df.iloc[:20000], pt))
    check("ciri kausal", np.allclose(a[:19999], b[:19999], atol=1e-5))
    print("UJI MANDIRI ML:", "LULUS" if ok else "ADA YANG GAGAL")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--tfs", default="M5,M15,H1")
    ap.add_argument("--symbols", default="")
    a = ap.parse_args()
    RB.lower_priority()
    if a.selftest:
        return 0 if selftest() else 1
    syms = [s for s in a.symbols.split(",") if s] or None
    for tf in a.tfs.split(","):
        data = collect(tf, syms)
        results = {}
        for e in EXIT_IDS:
            results[e] = walk_forward(data, tf, e)
            RB.CACHE.mkdir(parents=True, exist_ok=True)
            with open(RB.CACHE / f"ml_{tf}.pkl", "wb") as f:
                pickle.dump(results, f)
            for k, v in results[e].items():
                print(f"{tf} {e} {k:11s} n={v['n']} net={v['net']:+.4f} t={v['t']:+.2f} total={v['total']:+.1f}R win={v['win']:.3f} "
                      f"bulan+ {v['bulan_positif']}/{v['bulan_trading']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
