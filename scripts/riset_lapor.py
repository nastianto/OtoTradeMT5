"""Penilaian hasil riset_besar menurut aturan beku di docstring riset_besar.py, lalu tabel untuk laporan.

    python scripts/riset_lapor.py                 (menulis data/lab/riset/nilai.pkl dan docs/riset_besar_tabel.md)
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json  # noqa: E402
import pickle  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import riset_besar as RB  # noqa: E402

NOISE_SEEDS = (101, 102, 103)
NFINAL = 40
EPS = 1e-9


def splits_of(res: dict) -> list:
    return res["bounds"]


def label(cfg: tuple) -> str:
    s, m, f, e = cfg
    return f"{s} / {m} / {f} / {e}"                  # tanpa "|" supaya tidak memecah kolom tabel markdown


def stats_table(res: dict, part: int) -> pd.DataFrame:
    lo, hi = res["bounds"][part]
    return RB.split_stats(res["S"], res["N"], lo, hi, extra=res)


def rc_pvalues(S: np.ndarray, N: np.ndarray, lo: int, hi: int, nmin: int) -> tuple[np.ndarray, float]:
    """p terkoreksi (langkah tunggal) per konfigurasi ber-n >= nmin; NaN untuk lainnya. -> (p, kritis 95%)."""
    n = N[:, lo:hi].sum(1)
    elig = np.flatnonzero(n >= nmin)
    p = np.full(len(S), np.nan)
    if not len(elig):
        return p, float("nan")
    stat, boot = RB.reality_check(S[elig, lo:hi].T)
    p[elig] = [(boot >= x).mean() for x in stat]
    return p, float(np.quantile(boot, 0.95))


def finalists_of(is_t: pd.DataFrame, nmin: int, k: int = NFINAL) -> list[int]:
    ok = is_t[(is_t.n >= nmin) & (is_t.net > 0) & (is_t.t >= 2.0)].sort_values("t", ascending=False)
    seen, out = set(), []
    for i, r in ok.iterrows():
        key = (int(r.n), round(float(r.total), 3))
        if key in seen:
            continue
        seen.add(key)
        out.append(int(i))
        if len(out) >= k:
            break
    return out


def judge(res: dict, IS: pd.DataFrame, VAL: pd.DataFrame, HOLD: pd.DataFrame, final: list[int], nmin: int,
          rc_p: np.ndarray, noise_best: float) -> pd.DataFrame:
    rows = []
    for i in final:
        v, h = VAL.loc[i], HOLD.loc[i]
        val_ok = bool(v.net > 0 and v.n >= nmin / 4)
        rows.append(dict(cfg=i, val_ok=val_ok, hold_p=float(RB.one_sided_p(np.array([h.t]))[0]) if val_ok else np.nan))
    J = pd.DataFrame(rows, columns=["cfg", "val_ok", "hold_p"])
    if len(J):
        m = J.val_ok.to_numpy()
        q = np.full(len(J), np.nan)
        q[m] = RB.bh_q(J.hold_p[m].to_numpy())
        J["hold_q"] = q
        J["hold_ok"] = [bool(J.val_ok[k] and HOLD.net[i] > 0 and HOLD.t[i] >= 1.65 and J.hold_q[k] <= 0.10)
                        for k, i in enumerate(J.cfg)]
        J["uji_ulang_ok"] = [bool((np.isfinite(rc_p[i]) and rc_p[i] < 0.05) or (np.isfinite(noise_best) and IS.t[i] > noise_best))
                             for i in J.cfg]
        J["status"] = np.where(J.hold_ok & J.uji_ulang_ok, "TERBUKTI",
                               np.where(J.hold_ok, "KANDIDAT UJI MAJU", "tidak terbukti"))
    return J


# ----------------------------------------------------------------------------- peringkat deskriptif (seluruh data; bukan bukti)
def peringkat(res: dict, nmin: int) -> dict:
    """Median per sinyal/arah/filter/keluar di SELURUH data, hanya konfigurasi ber-n >= nmin. Tanpa memilih pemenang."""
    T = RB.split_stats(res["S"], res["N"], 0, len(res["days"]), extra=res)
    C = pd.DataFrame(res["cfgs"], columns=["sinyal", "arah", "filter", "keluar"])
    E = pd.concat([C, T], axis=1)
    E = E[E.n >= nmin]
    out = {}
    for col in ("sinyal", "arah", "filter", "keluar"):
        g = E.groupby(col)
        out[col] = pd.DataFrame({"konfig": g.size(), "median_net": g.net.median(), "positif": g.net.apply(lambda s: float((s > 0).mean())),
                                 "median_win": g.win.median(), "median_pf": g.pf.median()}).sort_values("median_net", ascending=False)
    out["pf_atas"] = E.sort_values("pf", ascending=False).head(10).index.tolist()
    out["semua"] = E[["n", "win", "pf", "net", "t"]]
    return out


def tabel_peringkat(ev: dict) -> list[str]:
    P, cfgs, meta = ev["peringkat"], ev["res"]["cfgs"], ev["res"]["meta"]
    L = ["### Peringkat indikator/metode (seluruh data, median semua varian; deskriptif, bukan bukti)", ""]
    S = P["sinyal"].head(15)
    L += [md([[name, meta[name][0], int(r.konfig), f(r.median_net), pct(r.positif), pct(r.median_win), f(r.median_pf, 2, False)]
              for name, r in S.iterrows()], ["sinyal", "keluarga", "konfig", "median net (R)", "varian net > 0", "median win", "median PF"]), ""]
    for col, judul in (("arah", "Cara menentukan arah"), ("filter", "Filter"), ("keluar", "Model keluar")):
        L += [f"**{judul}** (median semua konfigurasi):", "",
              md([[name, int(r.konfig), f(r.median_net), pct(r.positif), pct(r.median_win), f(r.median_pf, 2, False)] for name, r in P[col].iterrows()],
                 [col, "konfig", "median net (R)", "net > 0", "median win", "median PF"]), ""]
    H, A = ev["HOLD"], P["semua"]
    L += ["**10 konfigurasi dengan PF tertinggi di seluruh data** (dipilih setelah melihat semua data, jadi pasti terlalu optimistis):", "",
          md([[label(cfgs[i]), int(A.n[i]), pct(A.win[i]), f(A.pf[i], 2, False), f(A.net[i]), f(A.t[i], 2), int(H.n[i]), f(H.net[i])]
              for i in P["pf_atas"]], ["konfigurasi", "n", "win", "PF", "net (R)", "t", "n holdout", "net holdout (R)"]), ""]
    return L


# ----------------------------------------------------------------------------- per TF
def evaluate_tf(tf: str, log=print) -> dict:
    t0 = time.time()
    res = RB.load_screen(RB.CACHE / f"{tf}.npz")
    nmin = RB.NMIN[tf]
    IS, VAL, HOLD = (stats_table(res, p) for p in range(3))
    lo, hi = res["bounds"][0]
    rc_p, rc_crit = rc_pvalues(res["S"], res["N"], lo, hi, nmin)
    noise = {}
    for seed in NOISE_SEEDS:
        p = RB.CACHE / f"{tf}_acak{seed}.npz"
        if p.exists():
            r2 = RB.load_screen(p)
            t2 = RB.split_stats(r2["S"], r2["N"], *r2["bounds"][0])
            e2 = t2[t2.n >= nmin]
            noise[seed] = dict(t_max=float(np.nanmax(e2.t)), n_t2=int(((e2.net > 0) & (e2.t >= 2)).sum()),
                               frac_pos=float((e2.net > 0).mean()), net_med=float(e2.net.median()))
    noise_best = max((v["t_max"] for v in noise.values()), default=float("nan"))
    final = finalists_of(IS, nmin)
    J = judge(res, IS, VAL, HOLD, final, nmin, rc_p, noise_best)
    elig = IS[IS.n >= nmin]
    summary = dict(tf=tf, n_cfg=len(IS), n_elig=len(elig), frac_pos=float((elig.net > 0).mean()), net_med=float(elig.net.median()),
                   gross_med=float(elig.gross.median()), n_t2=int(((elig.net > 0) & (elig.t >= 2)).sum()),
                   t_max=float(np.nanmax(elig.t)), rc_crit=rc_crit, rc_min_p=float(np.nanmin(rc_p)) if np.isfinite(rc_p).any() else np.nan,
                   noise=noise, noise_best=noise_best, days=len(res["days"]), bounds=res["bounds"],
                   first=int(res["days"][0]), last=int(res["days"][-1]))
    log(f"{tf}: gabungan selesai ({time.time() - t0:.0f}s), finalis {len(final)}", flush=True)
    out = dict(res=res, IS=IS, VAL=VAL, HOLD=HOLD, final=final, J=J, rc_p=rc_p, summary=summary, peringkat=peringkat(res, nmin))
    out["per_symbol"] = per_symbol(res, nmin, log)
    log(f"{tf}: per simbol selesai ({time.time() - t0:.0f}s)", flush=True)
    out["meta"] = walk_forward_selection(res, months=12 if tf == "H1" else 3)
    return out


def per_symbol(res: dict, nmin: int, log=print) -> dict:
    half = nmin // 2
    out = {}
    for si, sym in enumerate(res["symbols"]):
        S, N = res["sS"][si], res["sN"][si].astype(np.float32)
        parts = [RB.split_stats(S, N, *res["bounds"][p]) for p in range(3)]
        IS, VAL, HOLD = parts
        final = finalists_of(IS, half, k=20)
        lo, hi = res["bounds"][0]
        rc_p, _ = rc_pvalues(S, N, lo, hi, half)
        rc_p = np.minimum(rc_p * len(res["symbols"]), 1.0)
        J = judge(res, IS, VAL, HOLD, final, half, rc_p, float("nan"))
        st = res["st"][si]                                       # (cfg, split, [W, GP, G])
        rows = []
        for i in final:
            row = dict(cfg=i)
            for k, T in enumerate(parts):
                n = T.n[i]
                gp, tot = float(st[i, k, 1]), float(T.total[i])
                row.update({f"n{k}": int(n), f"net{k}": float(T.net[i]), f"t{k}": float(T.t[i]),
                            f"win{k}": float(st[i, k, 0] / n) if n else np.nan,
                            f"pf{k}": gp / (gp - tot) if gp - tot > EPS else np.nan})
            rows.append(row)
        best_is = IS[IS.n >= half].sort_values("t", ascending=False).head(1)
        out[sym] = dict(final=rows, J=J, n_elig=int((IS.n >= half).sum()), frac_pos=float((IS[IS.n >= half].net > 0).mean())
                        if (IS.n >= half).any() else np.nan, best_t=float(best_is.t.iloc[0]) if len(best_is) else np.nan,
                        rc_min=float(np.nanmin(rc_p)) if np.isfinite(rc_p).any() else np.nan,
                        net_median=float(IS[IS.n >= half].net.median()) if (IS.n >= half).any() else np.nan)
    return out


def walk_forward_selection(res: dict, months: int, K: int = 10, min_n: int = 60) -> dict:
    days = res["days"]
    mon = days // 100
    ms = np.unique(mon)
    S, N = res["S"], res["N"]
    rows, pooled_days, pooled_sum, pooled_cnt = [], [], [], []
    for a in range(months, len(ms)):
        lo = int(np.searchsorted(mon, ms[a - months]))
        mid = int(np.searchsorted(mon, ms[a]))
        hi = int(np.searchsorted(mon, ms[a], side="right"))
        tr = RB.split_stats(S, N, lo, mid)
        cand = tr[tr.n >= min_n]
        top = cand.sort_values("t", ascending=False).head(K).index.to_numpy()
        if not len(top):
            continue
        s_d = S[top, mid:hi].astype(float).sum(0)
        n_d = N[top, mid:hi].astype(float).sum(0)
        all_s = S[cand.index.to_numpy(), mid:hi].astype(float).sum()
        all_n = N[cand.index.to_numpy(), mid:hi].astype(float).sum()
        rows.append(dict(bulan=int(ms[a]), n=int(n_d.sum()), total=float(s_d.sum()), net=float(s_d.sum() / max(n_d.sum(), 1)),
                         net_semua=float(all_s / max(all_n, 1)), train_t_min=float(tr.t[top].min())))
        pooled_days += list(days[mid:hi])
        pooled_sum += s_d.tolist()
        pooled_cnt += n_d.tolist()
    s, n = np.array(pooled_sum), np.array(pooled_cnt)
    tot, cnt = s.sum(), n.sum()
    if cnt > 1:
        mean = tot / cnt
        g = (n > 0).sum()
        se = np.sqrt(g / max(g - 1, 1) * ((s - n * mean) ** 2).sum()) / cnt
        t = mean / se
    else:
        mean, t = np.nan, np.nan
    df = pd.DataFrame(rows)
    return dict(rows=rows, n=int(cnt), net=float(mean), t=float(t), total=float(tot),
                bulan_pos=float((df.total > 0).mean()) if len(df) else np.nan, months=len(df),
                net_semua=float(df.net_semua.mean()) if len(df) else np.nan)


# ----------------------------------------------------------------------------- suara bersama
def ensemble(tf: str, ev: dict, log=print) -> dict:
    cfgs = ev["res"]["cfgs"]
    picks, seen = [], set()
    for i in ev["final"]:
        s, m, f, e = cfgs[i]
        if s in seen:
            continue
        seen.add(s)
        picks.append((s, m, f))
        if len(picks) == 10:
            break
    if len(picks) < 2:
        return dict(picks=picks, hasil={})
    days, bounds = ev["res"]["days"], ev["res"]["bounds"]
    D = len(days)
    exits = dict(RB.EXITS)
    acc = {e: (np.zeros(D), np.zeros(D), np.zeros(D), np.zeros(D)) for e in ("E2", "E4")}       # sum r, n, menang, laba kotor
    for sym in ev["res"]["symbols"]:
        P = RB.prepare(sym, tf)
        eday = RB.entry_day(P, days)
        P.gate = P.gate & (eday >= 0)
        S, _ = RB.signals(P)
        mL, mS = P.masks()
        vl = np.zeros(len(P.c), np.int16)
        vs = np.zeros(len(P.c), np.int16)
        for s, m, f in picks:
            fi = RB.FILTERS.index(f)
            b, sl = S[s] if m == "ikut" else (S[s][1], S[s][0])
            for arr, sig, mask in ((vl, b, mL[fi]), (vs, sl, mS[fi])):
                x = pd.Series((sig & mask).astype(np.int8)).rolling(3, min_periods=1).max().to_numpy()
                arr += x.astype(np.int16)
        lm = RB.RS.first_of((vl >= 2) & (vl > vs)) & P.gate
        sm = RB.RS.first_of((vs >= 2) & (vs > vl)) & P.gate
        idx = np.flatnonzero(lm | sm)
        if not len(idx):
            continue
        ts, cd = P.ts.tolist(), max(900, RB.TF_MIN[tf] * 60)
        for e in ("E2", "E4"):
            rb, _, xb = RB.outcomes(P, exits[e], True, idx)
            rs, _, xs = RB.outcomes(P, exits[e], False, idx)
            isl = lm[idx]
            r = np.where(isl, rb, rs)
            x = np.where(isl, xb, xs)
            keep = np.array(RB.greedy(idx.tolist(), x.tolist(), np.nan_to_num(r).tolist(), ts, cd), np.int64)
            if not len(keep):
                continue
            d, rr = eday[idx[keep]], r[keep]
            acc[e][0][:] += np.bincount(d, weights=rr, minlength=D)
            acc[e][1][:] += np.bincount(d, minlength=D)
            acc[e][2][:] += np.bincount(d, weights=(rr > 0).astype(float), minlength=D)
            acc[e][3][:] += np.bincount(d, weights=np.maximum(rr, 0), minlength=D)
    hasil = {}
    for e, (s, n, w, gp) in acc.items():
        for part, name in enumerate(("IS", "VALIDASI", "HOLDOUT")):
            lo, hi = bounds[part]
            T = RB.split_stats(s[None, :], n[None, :], lo, hi)
            cnt, tot = n[lo:hi].sum(), s[lo:hi].sum()
            hasil[(e, name)] = dict(n=int(cnt), net=float(T.net[0]), t=float(T.t[0]), win=float(w[lo:hi].sum() / cnt) if cnt else np.nan,
                                    pf=float(gp[lo:hi].sum() / (gp[lo:hi].sum() - tot)) if cnt and gp[lo:hi].sum() - tot > EPS else np.nan,
                                    total=float(tot))
    log(f"{tf}: suara bersama selesai", flush=True)
    return dict(picks=picks, hasil=hasil)


# ----------------------------------------------------------------------------- martingale (hanya untuk menunjukkan risiko)
def martingale_demo(win: float, pf: float, net: float, base_risk: float, trades: int = 2000, paths: int = 4000,
                    cap: int = 10, seed: int = 1) -> dict:
    """Ukuran digandakan setelah rugi (kembali ke dasar setelah menang). Bangkrut = saldo turun 50% -> berhenti."""
    gl = net / (pf - 1.0)
    w_r, l_r = pf * gl / win, gl / (1.0 - win)
    out = {}
    for name, double in (("ukuran tetap", False), ("martingale", True)):
        rng = np.random.default_rng(seed)
        bal = np.ones(paths)
        mult = np.ones(paths)
        alive = np.ones(paths, bool)
        for _ in range(trades):
            won = rng.random(paths) < win
            pnl = np.where(won, w_r, -l_r) * base_risk * mult
            bal = bal + np.where(alive, pnl, 0.0)
            alive &= bal > 0.5
            if double:
                mult = np.where(won, 1.0, np.minimum(mult * 2.0, 2.0 ** cap))
        out[name] = dict(bangkrut=float(1.0 - alive.mean()), median=float(np.median(bal)), rata=float(bal.mean()))
    out["asumsi"] = dict(win=win, pf=pf, net=net, w_r=w_r, l_r=l_r)
    return out


# ----------------------------------------------------------------------------- tambahan: mesin extreme_fade (nonaktif) di emas M1
def extreme_fade_check() -> list[dict]:
    """Aturan masuk backend/app/extreme_scalp.py (parameter default) dengan model keluar riset E1-E6. Di luar semesta beku."""
    res = RB.load_screen(RB.CACHE / "M1.npz")
    days, bounds = res["days"], res["bounds"]
    P = RB.prepare("XAUUSD", "M1")
    eday = RB.entry_day(P, days)
    P.gate = P.gate & (eday >= 0)
    o, h, l, c = P.o, P.h, P.l, P.c
    rsi7 = RB.IT.rsi_calc(c, 7)
    mid, sd = RB.IT.sma(c, 20), RB.RS.rstd(c, 20)
    hh, ll = RB.RS.prev(RB.IT.rmax(h, 20)), RB.RS.prev(RB.IT.rmin(l, 20))
    atr1 = RB.IT.rma(RB.IT.true_range(h, l, c), 14)
    rng = np.where(h - l > 0, h - l, np.nan)
    big_up = RB.RS.prev(pd.Series(((c - o) > 1.5 * atr1).astype(float)).rolling(5).sum().to_numpy())
    big_dn = RB.RS.prev(pd.Series(((o - c) > 1.5 * atr1).astype(float)).rolling(5).sum().to_numpy())
    calm = (P.F1["adx"] < 22) & (atr1 / 0.1 >= 4) & (atr1 / 0.1 <= 15)
    sell = calm & (h >= hh) & (h > mid + 2 * sd) & (rsi7 > 80) & (c < hh) & ((h - np.maximum(o, c)) / rng >= 0.5) & (big_up < 3)
    buy = calm & (l <= ll) & (l < mid - 2 * sd) & (rsi7 < 20) & (c > ll) & ((np.minimum(o, c) - l) / rng >= 0.5) & (big_dn < 3)
    mL, mS = P.masks()
    rows = []
    idx = np.flatnonzero((buy | sell) & P.gate)
    ts = P.ts.tolist()
    for name, ex in RB.EXITS:
        rb, _, xb = RB.outcomes(P, ex, True, idx)
        rs, _, xs = RB.outcomes(P, ex, False, idx)
        isl = (buy & P.gate)[idx]
        r, x = np.where(isl, rb, rs), np.where(isl, xb, xs)
        keep = np.array(RB.greedy(idx.tolist(), x.tolist(), np.nan_to_num(r).tolist(), ts, 900), np.int64)
        d, rr = eday[idx[keep]], r[keep]
        for part, pname in enumerate(("IS", "VALIDASI", "HOLDOUT")):
            lo, hi = bounds[part]
            v = rr[(d >= lo) & (d < hi)]
            rows.append(dict(keluar=name, bagian=pname, n=len(v), win=float((v > 0).mean()) if len(v) else np.nan,
                             net=float(v.mean()) if len(v) else np.nan, total=float(v.sum())))
    return rows


# ----------------------------------------------------------------------------- ML, musiman, ringkasan untuk skill
def muat_ml() -> list[dict]:
    rows = []
    for tf in ("M5", "M15", "H1"):
        p = RB.CACHE / f"ml_{tf}.pkl"
        if not p.exists():
            continue
        with open(p, "rb") as fh:
            res = pickle.load(fh)
        for e, models in res.items():
            for name, v in models.items():
                # aturan beku: total > 0, t >= 2, >= 60% dari SEMUA bulan uji positif (bulan tanpa trade tidak dihitung positif)
                lulus = bool(v["total"] > 0 and np.isfinite(v["t"]) and v["t"] >= 2.0 and v["bulan_positif"] >= 0.6 * v["bulan_uji"])
                rows.append(dict(tf=tf, keluar=e, model=name, n=v["n"], win=v["win"], net=v["net"], t=v["t"], total=v["total"],
                                 bulan_pos=v["bulan_positif"], bulan_trading=v["bulan_trading"], bulan_uji=v["bulan_uji"],
                                 ic=v.get("ic"), lulus=lulus))
    return rows


def muat_musiman() -> list[dict]:
    p = RB.CACHE / "musiman.pkl"
    if not p.exists():
        return []
    with open(p, "rb") as fh:
        out = pickle.load(fh)
    by: dict = {}
    for r in out["rows"]:
        by.setdefault((r["aturan"], r["tf"]), {})[r["bagian"]] = r
    rows = []
    for (aturan, tf), d in by.items():
        semua, oos = d.get("semua"), d.get("OOS")
        lulus = bool(semua and semua["net"] > 0 and semua["t"] >= 2 and oos and oos["net"] > 0)
        rows.append(dict(aturan=aturan, tf=tf, semua=semua or {}, oos=oos or {}, lulus=lulus))
    return rows


def baris_status(result: dict) -> tuple[list, list]:
    """Semua konfigurasi berstatus TERBUKTI / KANDIDAT UJI MAJU, gabungan dan per simbol."""
    terbukti, kandidat = [], []
    for tf in RB.TFS:
        if tf not in result:
            continue
        ev = result[tf]
        cfgs = ev["cfgs"]
        groups = [("gabungan", ev["J"], None)] + [(sym, v["J"], v["final"]) for sym, v in ev["per_symbol"].items()]
        for where, J, final in groups:
            if not len(J):
                continue
            for r in J.itertuples():
                if r.status == "tidak terbukti":
                    continue
                if final is None:
                    H = ev["HOLD"]
                    x = dict(n=int(H.n[r.cfg]), net=float(H.net[r.cfg]), t=float(H.t[r.cfg]), win=float(H.win[r.cfg]), pf=float(H.pf[r.cfg]))
                else:
                    q = next(q for q in final if q["cfg"] == r.cfg)
                    x = dict(n=q["n2"], net=q["net2"], t=q["t2"], win=q["win2"], pf=q["pf2"])
                item = dict(tf=tf, di=where, konfigurasi=label(cfgs[r.cfg]), cfg=list(cfgs[r.cfg]), **x)
                (terbukti if r.status == "TERBUKTI" else kandidat).append(item)
    return terbukti, kandidat


def stres_biaya(result: dict, items: list, batas: int = 12) -> list[dict]:
    """Konfigurasi yang lolos diulang dengan spread x1.5 dan x2 (mewakili slippage/pelebaran). Hasil holdout dan seluruh data."""
    exits, cache, out = dict(RB.EXITS), {}, []
    for x in items[:batas]:
        tf, (s, m, flt, e) = x["tf"], x["cfg"]
        days, bounds = result[tf]["days"], result[tf]["summary"]["bounds"]
        D = len(days)
        syms = RB.SYMBOLS if x["di"] == "gabungan" else [x["di"]]
        acc = {k: (np.zeros(D), np.zeros(D)) for k in (1.0, 1.5, 2.0)}
        for sym in syms:
            if (sym, tf) not in cache:
                P = RB.prepare(sym, tf)
                eday = RB.entry_day(P, days)
                P.gate = P.gate & (eday >= 0)
                cache[(sym, tf)] = (P, eday, RB.signals(P)[0])
            P, eday, S = cache[(sym, tf)]
            b, sl = S[s] if m == "ikut" else (S[s][1], S[s][0])
            mL, mS = P.masks()
            fi = RB.FILTERS.index(flt)
            lm, sm = b & mL[fi], sl & mS[fi]
            both = lm & sm
            lm, sm = lm & ~both, sm & ~both
            idx = np.flatnonzero(lm | sm)
            if not len(idx):
                continue
            isl, ts = lm[idx], P.ts.tolist()
            for scale, (ss, nn) in acc.items():
                rb, _, xb = RB.outcomes(P, exits[e], True, idx, scale)
                rs, _, xs = RB.outcomes(P, exits[e], False, idx, scale)
                r, xi = np.where(isl, rb, rs), np.where(isl, xb, xs)
                keep = np.array(RB.greedy(idx.tolist(), xi.tolist(), np.nan_to_num(r).tolist(), ts, max(900, RB.TF_MIN[tf] * 60)), np.int64)
                if not len(keep):
                    continue
                d = eday[idx[keep]]
                ss += np.bincount(d, weights=np.nan_to_num(r[keep]), minlength=D)
                nn += np.bincount(d, minlength=D)
        row = dict(tf=tf, di=x["di"], konfigurasi=x["konfigurasi"])
        for scale, (ss, nn) in acc.items():
            for name, lo, hi in (("hold", bounds[2][0], D), ("semua", 0, D)):
                T = RB.split_stats(ss[None, :], nn[None, :], lo, hi)
                row[f"{name}_{scale}"] = dict(n=int(T.n[0]), net=float(T.net[0]), t=float(T.t[0]))
        out.append(row)
    return out


def ringkasan(result: dict, ml: list, mus: list) -> dict:
    tabel = []
    for tf in RB.TFS:
        if tf not in result:
            continue
        ev = result[tf]
        s, J = ev["summary"], ev["J"]
        tabel.append(dict(tf=tf, hari=s["days"], konfigurasi=s["n_cfg"], layak=s["n_elig"], median_net=s["net_med"],
                          positif=s["frac_pos"], t_maks=s["t_max"], t_acak=s["noise_best"],
                          t2_asli=s["n_t2"], t2_acak=[v["n_t2"] for v in s["noise"].values()], rc_p=s["rc_min_p"],
                          finalis=len(ev["final"]), lolos_val=int(J.val_ok.sum()) if len(J) else 0,
                          lolos_hold=int(J.hold_ok.sum()) if len(J) else 0))
    terbukti, kandidat = baris_status(result)
    bot, keluar = [], {}
    for tf in RB.TFS:
        if tf not in result:
            continue
        ev = result[tf]
        c = ("B00_bot_pullback", "ikut", "bot", "E1")
        if c in ev["cfgs"]:
            i = ev["cfgs"].index(c)
            bot.append(dict(tf=tf, hold_net=float(ev["HOLD"].net[i]), hold_win=float(ev["HOLD"].win[i]), hold_n=int(ev["HOLD"].n[i])))
        for name, r in ev["peringkat"]["keluar"].iterrows():
            keluar.setdefault(name, []).append(float(r.median_net))
    return dict(tanggal=time.strftime("%Y-%m-%d"), tabel=tabel, terbukti=terbukti, kandidat=kandidat,
                bot=bot, keluar={k: float(np.mean(v)) for k, v in keluar.items()},
                ml=dict(jumlah=len(ml), lulus=[r for r in ml if r["lulus"]]),
                musiman=dict(jumlah=len(mus), lulus=[r["aturan"] for r in mus if r["lulus"]]))


# ----------------------------------------------------------------------------- tabel
def f(x, d=3, sign=True) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


def pct(x) -> str:
    return "-" if x is None or not np.isfinite(x) else f"{100 * x:.1f}%"


def md(rows: list[list], head: list[str]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join(["---"] * len(head)) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def cfg_row(ev: dict, i: int, status: str = "") -> list:
    s, m, flt, e = ev["res"]["cfgs"][i]
    IS, V, H = ev["IS"], ev["VAL"], ev["HOLD"]
    return [s, m, flt, e, int(IS.n[i]), pct(IS.win[i]), f(IS.pf[i], 2, False), f(IS.net[i]), f(IS.t[i], 2),
            int(V.n[i]), f(V.net[i]), int(H.n[i]), pct(H.win[i]), f(H.pf[i], 2, False), f(H.net[i]), f(H.t[i], 2), status]


HEAD = ["sinyal", "arah", "filter", "keluar", "n IS", "win IS", "PF IS", "net IS (R)", "t IS", "n VAL", "net VAL", "n HOLD",
        "win HOLD", "PF HOLD", "net HOLD", "t HOLD", "status"]


def tables_tf(ev: dict, ens: dict) -> str:
    s, res = ev["summary"], ev["res"]
    cfgs = res["cfgs"]
    IS = ev["IS"]
    nmin = RB.NMIN[s["tf"]]
    L = [f"## {s['tf']}", "",
         f"Hari trading {s['first']}..{s['last']} ({s['days']}). Konfigurasi: {s['n_cfg']:,}; dengan n IS >= {nmin}: {s['n_elig']:,}. "
         f"Median net IS {f(s['net_med'])} R (kotor {f(s['gross_med'])} R); {pct(s['frac_pos'])} konfigurasi net > 0; "
         f"{s['n_t2']} dengan net > 0 dan t >= 2.",
         f"t IS terbaik: data asli {f(s['t_max'], 2)}; data acak " + (", ".join(f(v['t_max'], 2) for v in s['noise'].values()) or "-")
         + f". Jumlah net>0 dan t>=2 pada data acak: " + (", ".join(str(v['n_t2']) for v in s['noise'].values()) or "-")
         + f". Reality Check: p terkecil {f(s['rc_min_p'], 3, False)}.", ""]
    J = ev["J"]
    if len(J):
        L += ["### Finalis (aturan beku)", "", md([cfg_row(ev, int(r.cfg), r.status) for r in J.itertuples()], HEAD), ""]
    else:
        L += ["### Finalis", "", "Tidak ada konfigurasi yang memenuhi n, net > 0, dan t >= 2 di IS.", ""]
    elig = IS[IS.n >= nmin]
    for title, col in (("Win rate tertinggi di IS (jebakan win rate)", "win"), ("Profit factor tertinggi di IS", "pf")):
        top = elig.sort_values(col, ascending=False).head(8).index
        L += [f"### {title}", "", md([cfg_row(ev, int(i)) for i in top], HEAD), ""]
    fam = {}
    for i in elig.sort_values("t", ascending=False).index:
        k = res["meta"][cfgs[i][0]][0]
        fam.setdefault(k, int(i))
    L += ["### Terbaik (t IS) per keluarga metode", "",
          md([[k] + cfg_row(ev, i) for k, i in sorted(fam.items())], ["keluarga"] + HEAD), ""]
    skill = [n for n in res["names"] if res["meta"][n][0].startswith("skill/lab")]
    rows = []
    names_arr = np.array([c[0] for c in cfgs])
    for name in skill:
        sub = elig[names_arr[elig.index] == name]
        if len(sub):
            i = int(sub.sort_values("t", ascending=False).index[0])
            rows.append(cfg_row(ev, i))
    bot = [k for k, c in enumerate(cfgs) if c == ("B00_bot_pullback", "ikut", "bot", "E1")]
    if bot:
        rows.append(cfg_row(ev, bot[0], "= aturan bot sekarang"))
    L += ["### 30 aturan skill/lab (varian IS terbaik tiap aturan)", "", md(rows, HEAD), ""]
    L += tabel_peringkat(ev)
    W = ev["meta"]
    L += ["### Seleksi berjalan bulanan (10 konfigurasi terbaik periode lalu)", "",
          f"{W['months']} bulan uji, {W['n']} trade, net {f(W['net'])} R per trade (t {f(W['t'], 2)}), total {f(W['total'], 1)} R, "
          f"{pct(W['bulan_pos'])} bulan positif. Rata-rata semua konfigurasi pada bulan yang sama: {f(W['net_semua'])} R.", "",
          md([[r["bulan"], r["n"], f(r["net"]), f(r["total"], 1), f(r["net_semua"])] for r in W["rows"]],
             ["bulan", "trade", "net (R)", "total (R)", "net semua konfigurasi"]), ""]
    if ens["hasil"]:
        L += ["### Suara bersama (>= 2 dari 10 finalis, sinyal berbeda)", "",
              "Anggota: " + "; ".join(f"{a} ({b}, {c})" for a, b, c in ens["picks"]), "",
              md([[e, part, v["n"], pct(v["win"]), f(v["pf"], 2, False), f(v["net"]), f(v["t"], 2), f(v["total"], 1)]
                  for (e, part), v in ens["hasil"].items()],
                 ["keluar", "bagian", "n", "win", "PF", "net (R)", "t", "total (R)"]), ""]
    else:
        L += ["### Suara bersama", "", "Kurang dari 2 finalis, tidak bisa dibentuk.", ""]
    L += ["### Per simbol", ""]
    rows, winners = [], []
    for sym, v in ev["per_symbol"].items():
        J2 = v["J"]
        nv = int(J2.val_ok.sum()) if len(J2) else 0
        nh = int(J2.hold_ok.sum()) if len(J2) else 0
        nt = int((J2.status == "TERBUKTI").sum()) if len(J2) else 0
        rows.append([sym, v["n_elig"], pct(v["frac_pos"]), f(v["net_median"]), f(v["best_t"], 2), f(v["rc_min"], 3, False),
                     len(v["final"]), nv, nh, nt])
        if len(J2):
            for r in J2[J2.hold_ok].itertuples():
                x = next(q for q in v["final"] if q["cfg"] == r.cfg)
                winners.append([sym, label(cfgs[r.cfg]), x["n0"], f(x["net0"]), f(x["t0"], 2), x["n1"], f(x["net1"]), x["n2"],
                                pct(x["win2"]), f(x["pf2"], 2, False), f(x["net2"]), f(x["t2"], 2), r.status])
    L += [md(rows, ["simbol", "konfig n>=n_min/2", "net>0 IS", "median net IS", "t IS maks", "p RC x13 terkecil", "finalis",
                    "lolos VAL", "lolos HOLD", "terbukti"]), ""]
    if winners:
        L += ["Lolos validasi dan holdout per simbol:", "",
              md(winners, ["simbol", "konfigurasi", "n IS", "net IS", "t IS", "n VAL", "net VAL", "n HOLD", "win HOLD", "PF HOLD",
                           "net HOLD", "t HOLD", "status"]), ""]
    return "\n".join(L)


def main() -> int:
    RB.lower_priority()
    result = {}
    for tf in RB.TFS:
        if not (RB.CACHE / f"{tf}.npz").exists():
            continue
        ev = evaluate_tf(tf)
        ens = ensemble(tf, ev)
        keep = {k: ev[k] for k in ("IS", "VAL", "HOLD", "final", "J", "rc_p", "summary", "per_symbol", "meta", "peringkat")}
        keep["cfgs"], keep["sig_meta"], keep["ensemble"] = ev["res"]["cfgs"], ev["res"]["meta"], ens
        keep["days"] = ev["res"]["days"]
        result[tf] = keep
        result[tf]["_tables"] = tables_tf(ev, ens)
    demo = {}
    if "M1" in result:
        cfgs = result["M1"]["cfgs"]
        i = cfgs.index(("B00_bot_pullback", "ikut", "bot", "E1"))
        res = RB.load_screen(RB.CACHE / "M1.npz")
        T = RB.split_stats(res["S"], res["N"], 0, len(res["days"]), extra=res)
        demo = dict(bot=dict(n=int(T.n[i]), win=float(T.win[i]), pf=float(T.pf[i]), net=float(T.net[i])))
        for r in (0.001, 0.005):
            demo[r] = martingale_demo(float(T.win[i]), float(T.pf[i]), float(T.net[i]), r)
    result["_martingale"] = demo
    fade = extreme_fade_check() if "M1" in result else []
    result["_extreme_fade"] = fade
    with open(RB.CACHE / "nilai.pkl", "wb") as fh:
        pickle.dump(result, fh)
    head = ["# Riset besar: tabel lengkap (dibuat scripts/riset_lapor.py, jangan diedit tangan)", "",
            "Aturan uji dibekukan di docstring scripts/riset_besar.py. Net dalam R (jarak SL) setelah spread. PF = profit factor. "
            "IS = penyaringan, VAL = validasi, HOLD = holdout.", ""]
    tail = []
    if demo:
        a = demo["bot"]
        tail = ["## Martingale (hanya demonstrasi risiko, tidak dipasang)", "",
                f"Masukan: aturan bot di M1 (n={a['n']}, win {pct(a['win'])}, PF {f(a['pf'], 2, False)}, net {f(a['net'])} R). "
                "2000 trade, ukuran digandakan setelah rugi (maks 10 kali), bangkrut = saldo turun 50%.", "",
                md([[pct(r), name, pct(demo[r][name]["bangkrut"]), f(100 * (demo[r][name]["median"] - 1), 1) + "%",
                     f(100 * (demo[r][name]["rata"] - 1), 1) + "%"]
                    for r in (0.001, 0.005) for name in ("ukuran tetap", "martingale")],
                   ["risiko dasar", "cara", "peluang turun 50%", "saldo median", "saldo rata-rata"]), ""]
    if fade:
        tail += ["## Tambahan: mesin extreme_fade bot (nonaktif), emas M1", "",
                 md([[r["keluar"], r["bagian"], r["n"], pct(r["win"]), f(r["net"]), f(r["total"], 1)] for r in fade],
                    ["keluar", "bagian", "n", "win", "net (R)", "total (R)"]), ""]
    ml, mus = muat_ml(), muat_musiman()
    if ml:
        tail += ["## Model belajar mesin (walk-forward bulanan)", "",
                 md([[r["tf"], r["keluar"], r["model"], r["n"], pct(r["win"]), f(r["net"]), f(r["t"], 2), f(r["total"], 1),
                      f"{r['bulan_pos']}/{r['bulan_uji']} (trading {r['bulan_trading']})", f(r["ic"], 3) if r["ic"] is not None else "-",
                      "LULUS" if r["lulus"] else "tidak"] for r in ml],
                    ["TF", "keluar", "model", "trade", "win", "net (R)", "t", "total (R)", "bulan positif", "IC", "status"]), ""]
    if mus:
        tail += ["## Pola jam, musiman, dan ORB (net setelah spread; bps, ORB dalam R)", "",
                 md([[r["aturan"], r["tf"], r["semua"].get("n", r["oos"].get("n", "-")), f(r["semua"].get("net")), f(r["semua"].get("t"), 2),
                      f(r["oos"].get("net")), f(r["oos"].get("t"), 2), "LULUS" if r["lulus"] else "tidak"] for r in mus],
                    ["aturan", "TF", "trade", "net semua", "t semua", "net OOS", "t OOS", "status"]), ""]
    sig_meta = next((result[tf]["sig_meta"] for tf in ("M5", "M1", "M15", "H1") if tf in result), {})
    if sig_meta:
        tail += ["## Lampiran: semua sinyal yang diuji", "",
                 md([[fam, name, desc] for fam, name, desc in sorted((m[0], n, m[1]) for n, m in sig_meta.items())],
                    ["keluarga", "sinyal", "arti"]), ""]
    ring = ringkasan(result, ml, mus)
    stres = stres_biaya(result, ring["terbukti"] + ring["kandidat"])
    result["_stres"] = stres
    ring["stres"] = stres
    with open(RB.CACHE / "nilai.pkl", "wb") as fh:
        pickle.dump(result, fh)
    if stres:
        tail += ["## Stres biaya (spread 1.5x dan 2x) untuk konfigurasi yang lolos", "",
                 md([[r["tf"], r["di"], r["konfigurasi"]] + [f"{f(r[f'{p}_{k}']['net'])} (t {f(r[f'{p}_{k}']['t'], 2)})"
                                                              for p in ("hold", "semua") for k in (1.0, 1.5, 2.0)] for r in stres],
                    ["TF", "di", "konfigurasi", "hold 1x", "hold 1.5x", "hold 2x", "semua 1x", "semua 1.5x", "semua 2x"]), ""]
    (RB.CACHE.parent / "riset_ringkasan.json").write_text(json.dumps(ring, indent=1, default=float), encoding="utf-8")
    out = ROOT / "docs" / "riset_besar_tabel.md"
    out.write_text("\n".join(head + [result[tf]["_tables"] for tf in RB.TFS if tf in result] + tail) + "\n", encoding="utf-8")
    print("tulis", out)
    print("terbukti:", len(ring["terbukti"]), "| kandidat:", len(ring["kandidat"]), "| ML lulus:", len(ring["ml"]["lulus"]),
          "| musiman lulus:", len(ring["musiman"]["lulus"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
