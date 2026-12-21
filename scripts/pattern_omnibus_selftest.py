r"""Self-test scripts/pattern_omnibus.py pada data SINTETIK.

Syarat sebelum hasil omnibus pada data nyata dipercaya:
  - AUC benar (contoh buku teks) dan ~0,5 pada skor acak;
  - interaksi XOR yang ditanam DITEMUKAN boosting tetapi TIDAK oleh regresi logistik (membuktikan boosting memang
    mampu menangkap interaksi, jadi 'tidak ada struktur' pada data nyata bukan karena modelnya terlalu lemah);
  - label acak -> AUC ~0,5 untuk kedua model (tidak mengarang struktur);
  - jalur lengkap (fitur -> walk-forward -> nol -> keputusan) menyatakan 'ada struktur' pada data dengan pola lanjutan
    yang ditanam, dan 'tidak ada' pada data tanpa pola.

    .venv\Scripts\python.exe scripts\pattern_omnibus_selftest.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pattern_omnibus as po  # noqa: E402
import pattern_study as ps  # noqa: E402


def run(check) -> None:
    from pattern_study_selftest import synth_data

    rng = np.random.default_rng(0)
    y = np.array([0, 0, 1, 1])
    s = np.array([0.1, 0.4, 0.35, 0.8])
    check("omnibus auc_rank: contoh buku teks = 0,75", abs(po.auc_rank(s, y) - 0.75) < 1e-12)
    y = rng.integers(0, 2, 6000)
    check("omnibus auc_rank: skor acak ~0,5", abs(po.auc_rank(rng.normal(size=6000), y) - 0.5) < 0.03)

    N = 60000
    X = rng.normal(size=(N, 6)).astype(np.float32)
    tr, te = np.arange(40000), np.arange(40000, N)
    flip = rng.random(N) < 0.2
    yx = (((X[:, 0] * X[:, 1]) > 0) ^ flip).astype(float)
    lg = po.fit_logit(X[tr], yx[tr])
    a_lg = po.auc_rank(po.score_logit(lg, X[te]), yx[te])
    edges = po.make_edges(X[tr], rng)
    xb_tr, xb_te = po.apply_edges(X[tr], edges), po.apply_edges(X[te], edges)
    gb = po.fit_gbm(xb_tr, yx[tr], rounds=60)
    a_gb = po.auc_rank(po.score_gbm(gb, xb_te), yx[te])
    check("omnibus XOR ditanam: boosting menemukan interaksi (AUC > 0,75)", a_gb > 0.75, f"AUC={a_gb:.3f}")
    check("omnibus XOR ditanam: regresi logistik TIDAK (AUC 0,5 +- 0,02)", abs(a_lg - 0.5) < 0.02, f"AUC={a_lg:.3f}")
    top = np.argsort(gb["gain"])[::-1][:2].tolist()
    check("omnibus XOR ditanam: fitur penting boosting = fitur 0 dan 1", sorted(top) == [0, 1], f"top={top}")

    ylin = (rng.random(N) < po.sigmoid(1.2 * X[:, 2] - 0.8 * X[:, 3])).astype(float)
    lg2 = po.fit_logit(X[tr], ylin[tr])
    a2 = po.auc_rank(po.score_logit(lg2, X[te]), ylin[te])
    gb2 = po.fit_gbm(xb_tr, ylin[tr], rounds=60)
    a3 = po.auc_rank(po.score_gbm(gb2, xb_te), ylin[te])
    check("omnibus pola linear ditanam: logistik DAN boosting menemukannya (AUC > 0,70)", a2 > 0.70 and a3 > 0.70,
          f"logit={a2:.3f} gbm={a3:.3f}")

    yn = rng.integers(0, 2, N).astype(float)
    lg3 = po.fit_logit(X[tr], yn[tr])
    gb3 = po.fit_gbm(xb_tr, yn[tr], rounds=60)
    an1 = po.auc_rank(po.score_logit(lg3, X[te]), yn[te])
    an2 = po.auc_rank(po.score_gbm(gb3, xb_te), yn[te])
    check("omnibus label acak: AUC kedua model ~0,5 (+- 0,015)", abs(an1 - 0.5) < 0.015 and abs(an2 - 0.5) < 0.015,
          f"logit={an1:.3f} gbm={an2:.3f}")

    # jalur lengkap: fitur sintetis dari bar -> walk-forward -> nol -> keputusan
    folds = [(str(y_), ps.epoch_s(f"{y_}-01-01"), ps.epoch_s(f"{y_ + 1}-01-01")) for y_ in (2022, 2023, 2024, 2025)]
    quiet = lambda *_: None  # noqa: E731
    d_plant = synth_data(seed=11, plant="cont", beta=0.8)
    r1 = po.run_omnibus(d_plant, "H1", h=1, rounds=40, max_train=120_000, n_null=12, log=quiet, folds=folds)
    g = r1.get("gbm", {})
    check("omnibus jalur lengkap: pola lanjutan ditanam -> boosting menyatakan ADA struktur arah",
          bool(g.get("ada_struktur_arah")), f"AUC={g.get('auc', float('nan')):.4f} p99 nol={g.get('auc_nol_p99', float('nan')):.4f} "
          f"desil t={g.get('desil_t', float('nan')):.1f}")
    d_null = synth_data(seed=12, plant=None)
    r0 = po.run_omnibus(d_null, "H1", h=1, rounds=40, max_train=120_000, n_null=12, log=quiet, folds=folds)
    bad = [m for m in ("logit", "gbm") if r0.get(m, {}).get("ada_struktur_arah")]
    check("omnibus jalur lengkap: data tanpa pola -> TIDAK ada struktur arah (kedua model)", not bad,
          ", ".join(f"{m}: AUC={r0[m]['auc']:.4f} t={r0[m]['desil_t']:.1f}" for m in ("logit", "gbm") if m in r0))
    # drift pada satu jam NY (analog artefak rollover): omnibus menemukannya lewat fitur jam; membuang jam itu menghilangkannya
    d_hour = synth_data(seed=13, plant="hour", beta=0.8)
    rh = po.run_omnibus(d_hour, "H1", h=1, rounds=40, max_train=120_000, n_null=12, log=quiet, folds=folds)
    gh = rh.get("gbm", {})
    check("omnibus: drift jam NY10 ditanam -> boosting menemukan struktur (AUC > p99 nol, desil bersih > 0)",
          bool(gh.get("ada_struktur_arah")), f"AUC={gh.get('auc', float('nan')):.4f} p99 nol={gh.get('auc_nol_p99', float('nan')):.4f} "
          f"bersih={gh.get('desil_bersih', float('nan')):+.3f} t={gh.get('desil_t', float('nan')):.1f}")
    rx = po.run_omnibus(d_hour, "H1", h=1, rounds=40, max_train=120_000, n_null=12, log=quiet, folds=folds, exclude_hours=(10,))
    bad2 = [m for m in ("logit", "gbm") if rx.get(m, {}).get("ada_struktur_arah")]
    check("omnibus: setelah jam NY10 dibuang, struktur itu HILANG", not bad2 and rx["n_rows"] < rh["n_rows"],
          f"baris {rh['n_rows']} -> {rx['n_rows']}; " + ", ".join(f"{m}: AUC={rx[m]['auc']:.4f}" for m in ("logit", "gbm") if m in rx))
    nul_ok = all(abs(r0[m]["auc_nol_rata2"] - 0.5) < 0.01 for m in ("logit", "gbm") if m in r0)
    check("omnibus jalur lengkap: distribusi AUC nol berpusat di 0,5", nul_ok,
          ", ".join(f"{m}: nol={r0[m]['auc_nol_rata2']:.4f}" for m in ("logit", "gbm") if m in r0))


if __name__ == "__main__":
    fails: list[str] = []

    def _check(name, cond, detail=""):
        print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)
        if not cond:
            fails.append(name)

    ps.lower_priority()
    run(_check)
    print(f"gagal: {len(fails)}")
    sys.exit(1 if fails else 0)
